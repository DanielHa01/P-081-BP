"""GSM-08 schema tooling: apply SQL migrations to a throwaway PostgreSQL, export the catalog, build and verify the DBML.

  python dbml_tool.py catalog [--migrations DIR] [--out catalog.json]   # needs pixeltable-pgserver + psycopg, or PGURI
  python dbml_tool.py build   [--catalog catalog.json] [--out ../GSM08_MVP_ERD.dbml]
  python dbml_tool.py verify  [--catalog catalog.json] [--dbml ../GSM08_MVP_ERD.dbml]
  python dbml_tool.py selftest [--catalog catalog.json]                  # mutation tests: every mutation must be caught
  python dbml_tool.py export-check [--catalog ...] [--dbml ...] [--cmd "npx dbml2sql"]   # what @dbml/cli really exports

Authoritative sources, in order: the SQL migrations, then catalog.json (PostgreSQL's own view of them). The DBML is a
generated, lossy-by-format view. `verify` parses the DBML back and compares it with the catalog on every property the
generator writes: tables, column order/type/NOT NULL/default/collation, primary keys, foreign keys (columns, parent
columns, ON DELETE/UPDATE, cardinality operator), CHECK name+expression, every index and unique constraint
(name, uniqueness, key order, DESC, expressions, partial predicate) and enum values.

DBML format limits (disclosed, not hidden):
  * DBML has no partial-index predicate. It is kept as `note: 'WHERE ...'` on the index. Exporters such as
    `dbml2sql` ignore notes, so an exported partial UNIQUE index becomes an UNCONDITIONAL unique index. Never run DDL
    exported from this DBML against a database; use src/gsm/migrations/.
  * Column COLLATE is kept as a column note. Expression indexes are kept as backticked expressions with whitespace
    flattened. `dbml2sql` also appends DEFERRABLE INITIALLY IMMEDIATE to every FK and wraps defaults in parentheses.
  * One-to-one relationships (FK columns contain a full non-partial PK/UNIQUE key) use `-` with the parent on the left
    (`Ref n: parent.col - child.fk`); dbml2sql then puts the FK on the child. Many-to-one use `child.fk > parent.col`.
`export-check` runs @dbml/cli and fails on any difference other than the ones listed above.
"""
import argparse, json, os, re, subprocess, sys, tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
DEFAULT_DBML = HERE.parent / "GSM08_MVP_ERD.dbml"
DEFAULT_MIG = HERE.parents[2] / "src" / "gsm" / "migrations"
DEFAULT_CAT = HERE / "catalog.json"

Q_COLS = """SELECT c.relname, a.attname, format_type(a.atttypid, a.atttypmod), a.attnotnull, pg_get_expr(d.adbin, d.adrelid),
  (SELECT collname FROM pg_collation WHERE oid = a.attcollation AND oid <> 100), a.attidentity
  FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid JOIN pg_namespace n ON n.oid=c.relnamespace
  LEFT JOIN pg_attrdef d ON d.adrelid=a.attrelid AND d.adnum=a.attnum
  WHERE n.nspname='public' AND c.relkind='r' AND a.attnum>0 AND NOT a.attisdropped ORDER BY c.relname, a.attnum"""
Q_CONS = """SELECT c.relname, k.conname, k.contype, pg_get_constraintdef(k.oid), k.conkey, k.confkey, r.relname,
  k.confdeltype, k.confupdtype, k.condeferrable, k.condeferred
  FROM pg_constraint k JOIN pg_class c ON c.oid=k.conrelid JOIN pg_namespace n ON n.oid=c.relnamespace
  LEFT JOIN pg_class r ON r.oid=k.confrelid WHERE n.nspname='public' ORDER BY c.relname, k.conname"""
Q_ATT = """SELECT c.relname, a.attnum, a.attname FROM pg_attribute a JOIN pg_class c ON c.oid=a.attrelid
  JOIN pg_namespace n ON n.oid=c.relnamespace WHERE n.nspname='public' AND c.relkind='r' AND a.attnum>0 AND NOT a.attisdropped"""
Q_IDX = """SELECT t.relname, i.relname, x.indisunique, x.indisprimary, pg_get_expr(x.indpred, x.indrelid),
  (SELECT json_agg(json_build_object('key', pg_get_indexdef(x.indexrelid, o, true), 'expr', x.indkey[o-1] = 0,
                                     'desc', (x.indoption[o-1] & 1) = 1) ORDER BY o) FROM generate_series(1, x.indnkeyatts) o),
  EXISTS (SELECT 1 FROM pg_constraint k WHERE k.conindid = x.indexrelid AND k.contype IN ('u','p')), pg_get_indexdef(x.indexrelid)
  FROM pg_index x JOIN pg_class i ON i.oid=x.indexrelid JOIN pg_class t ON t.oid=x.indrelid JOIN pg_namespace n ON n.oid=t.relnamespace
  WHERE n.nspname='public' ORDER BY t.relname, i.relname"""
Q_ENUM = """SELECT t.typname, array_agg(e.enumlabel ORDER BY e.enumsortorder) FROM pg_type t JOIN pg_enum e ON e.enumtypid=t.oid
  JOIN pg_namespace n ON n.oid=t.typnamespace WHERE n.nspname='public' GROUP BY t.typname ORDER BY t.typname"""
ACTION = {"a": "no action", "r": "restrict", "c": "cascade", "n": "set null", "d": "set default"}


def flat(s):
    """Display-only whitespace flattening (messages). Never used on catalog or DBML content."""
    return re.sub(r"\s+", " ", s).strip()


_ESC = {"\\": "\\\\", "\n": "\\n", "\t": "\\t", "\r": "\\r", "\f": "\\f", "\v": "\\v", "`": "\\x60"}
_UNESC = {"n": "\n", "t": "\t", "r": "\r", "f": "\f", "v": "\v", "\\": "\\"}


def enc(s):
    """Lossless one-line encoding of SQL text for DBML: backslash, backtick and control characters become escapes.
    Needed because SQL literals may contain real control characters (users_legacy_email_normalized trims
    space, tab, newline, CR, form feed and vertical tab)."""
    return "".join(_ESC.get(ch) or (f"\\x{ord(ch):02x}" if ord(ch) < 32 else ch) for ch in s)


def dec(s):
    return re.sub(r"\\(x[0-9a-f]{2}|[ntrfv\\])", lambda m: chr(int(m.group(1)[1:], 16)) if m.group(1)[0] == "x" else _UNESC[m.group(1)], s)


# --------------------------------------------------------------------------- catalog
def catalog(mig_dir):
    import psycopg
    srv = None
    uri = os.environ.get("PGURI")
    if not uri:
        import pixeltable_pgserver as pg
        tmp = Path(tempfile.mkdtemp(prefix="gsm08-pg-"))
        srv = pg.get_server(tmp / "data", cleanup_mode="stop")
        uri = srv.get_uri()
    with psycopg.connect(uri) as c:
        files = sorted(Path(mig_dir).glob("*.sql"))
        for f in files:
            c.execute(f.read_text(encoding="utf-8")); c.commit()
        names = {(r, n): a for r, n, a in c.execute(Q_ATT).fetchall()}
        cat = {"migrations": [f.name for f in files], "enums": {n: v for n, v in c.execute(Q_ENUM).fetchall()}, "tables": {}}
        new = lambda: {"columns": [], "pk": {"name": None, "columns": []}, "fks": [], "checks": [], "indexes": []}
        for rel, name, typ, nn, dflt, coll, ident in c.execute(Q_COLS).fetchall():
            cat["tables"].setdefault(rel, new())["columns"].append(
                {"name": name, "type": typ, "not_null": nn, "default": dflt, "collation": coll, "identity": ident})
        for rel, name, typ, definition, ck, fk, ref, dele, upd, dfr, dfd in c.execute(Q_CONS).fetchall():
            t = cat["tables"][rel]
            cn = [names[(rel, n)] for n in (ck or [])]
            if typ == "p":
                t["pk"] = {"name": name, "columns": cn}
            elif typ == "c":
                t["checks"].append({"name": name, "expr": re.sub(r"^CHECK \((.*)\)( NOT VALID)?$", r"\1", definition, flags=re.S)})
            elif typ == "f":
                t["fks"].append({"name": name, "columns": cn, "ref": ref, "ref_columns": [names[(ref, n)] for n in fk],
                                 "on_delete": ACTION[dele], "on_update": ACTION[upd], "deferrable": bool(dfr), "deferred": bool(dfd)})
        for rel, name, uniq, prim, pred, keys, owned, definition in c.execute(Q_IDX).fetchall():
            if prim:
                continue
            cat["tables"][rel]["indexes"].append({"name": name, "kind": "unique_constraint" if owned else "index", "unique": uniq,
                                                  "keys": [{"key": k["key"], "expr": k["expr"], "desc": k["desc"]} for k in keys],
                                                  "where": pred or None, "def": definition})
    if srv:
        srv.cleanup()
    return cat


# --------------------------------------------------------------------------- canonical form (shared by build + verify)
def dbml_type(t):
    t = re.sub(r"^character varying", "varchar", t)
    t = re.sub(r"^character\(", "char(", t)
    t = {"timestamp with time zone": "timestamptz", "timestamp without time zone": "timestamp"}.get(t, t)
    return f'"{t}"' if " " in t else t


def dbml_default(d):
    return None if d is None else (d if re.fullmatch(r"-?\d+(\.\d+)?", d) else "`" + enc(d) + "`")


def unique_keys(t):
    """Column sets that identify a row: the PK and every non-partial, expression-free unique index."""
    out = []
    if t["pk"]["columns"]:
        out.append(tuple(t["pk"]["columns"]))
    for i in t["indexes"]:
        if i["unique"] and not i["where"] and not any(k["expr"] for k in i["keys"]):
            out.append(tuple(k["key"] for k in i["keys"]))
    return out


def card(t, fk):
    cols = set(fk["columns"])
    return "1-1" if any(set(u) <= cols for u in unique_keys(t)) else "n-1"


def canon_catalog(cat):
    out = {"enums": {k: list(v) for k, v in cat["enums"].items()}, "tables": {}, "refs": set()}
    for rel, t in cat["tables"].items():
        out["tables"][rel] = {
            "columns": [(c["name"], dbml_type(c["type"]), bool(c["not_null"]), dbml_default(c["default"]), c["collation"]) for c in t["columns"]],
            "pk": tuple(t["pk"]["columns"]),
            "indexes": {(i["name"], bool(i["unique"]), tuple((k["key"], bool(k["desc"])) for k in i["keys"]), i["where"], i["kind"]) for i in t["indexes"]},
            "checks": {(c["name"], c["expr"]) for c in t["checks"]},
        }
        for f in t["fks"]:
            out["refs"].add((f["name"], rel, tuple(f["columns"]), f["ref"], tuple(f["ref_columns"]), f["on_delete"], f["on_update"], card(t, f)))
    return out


# --------------------------------------------------------------------------- build
def q(s):
    return "'" + str(s).replace("\\", "\\\\").replace("'", "\\'") + "'"


def build(cat, notes):
    lo, hi = cat["migrations"][0][:3], cat["migrations"][-1][:3]
    out = [f"// GENERATED by docs/database/tools/dbml_tool.py from SQL migrations {lo}–{hi} (PostgreSQL catalog). Do not hand-edit.",
           "// Change src/gsm/migrations/ or dbml_notes.json, then run: catalog, build, verify, selftest.",
           "// FORMAT LIMITS: DBML cannot express partial-index predicates or UNIQUE-constraint identity (both kept in index notes),",
           "// so exporters drop the predicates and emit unique constraints as CREATE UNIQUE INDEX. SQL text is stored with",
           "// backslash, backtick and control characters escaped (\\n \\t \\xHH). Never run exported DDL; the SQL migrations are the schema.",
           "Project GSM08_Voice_Booking {", "  database_type: 'PostgreSQL'",
           f"  Note: 'Schema thực thi sau migration {lo}–{hi} (main 733c7c0, REST 1.16.0). Thời gian UTC, giá VND nguyên, khoảng cách mét, thời lượng giây. Predicate của index một phần nằm trong note vì DBML không có cú pháp tương ứng.'", "}", ""]
    for en, vals in sorted(cat["enums"].items()):
        out += [f"Enum {en} {{"] + [f"  {v}" for v in vals] + ["}", ""]
    for rel in sorted(cat["tables"]):
        t = cat["tables"][rel]
        out.append(f"Table {rel} {{")
        for c in t["columns"]:
            st = []
            if len(t["pk"]["columns"]) == 1 and c["name"] == t["pk"]["columns"][0]: st.append("pk")
            if c["not_null"]: st.append("not null")
            if c["default"] is not None: st.append("default: " + dbml_default(c["default"]))
            if c["collation"]: st.append("note: " + q(f'COLLATE "{c["collation"]}"'))
            out.append(f"  {c['name']} {dbml_type(c['type'])}" + (f" [{', '.join(st)}]" if st else ""))
        idx = []
        if len(t["pk"]["columns"]) > 1:
            idx.append(f"({', '.join(t['pk']['columns'])}) [pk, name: {q(t['pk']['name'])}]")
        for i in t["indexes"]:
            ks = [("`" + enc(k["key"]) + "`" if k["expr"] else k["key"]) + (" [desc]" if k["desc"] else "") for k in i["keys"]]
            head = ks[0] if len(ks) == 1 and "[" not in ks[0] else "(" + ", ".join(ks) + ")"
            note = ("WHERE " + enc(i["where"])) if i["where"] else ("UNIQUE CONSTRAINT" if i["kind"] == "unique_constraint" else None)
            st = (["unique"] if i["unique"] else []) + [f"name: {q(i['name'])}"] + ([f"note: {q(note)}"] if note else [])
            idx.append(f"{head} [{', '.join(st)}]")
        if idx:
            out += ["  indexes {"] + [f"    {x}" for x in idx] + ["  }"]
        if t["checks"]:
            out += ["  checks {"] + [f"    `{enc(c['expr'])}` [name: {q(c['name'])}]" for c in t["checks"]] + ["  }"]
        if rel in notes:
            out.append(f"  Note: {q(notes[rel])}")
        out += ["}", ""]
    for rel in sorted(cat["tables"]):
        t = cat["tables"][rel]
        for f in t["fks"]:
            lc = f["columns"][0] if len(f["columns"]) == 1 else "(" + ", ".join(f["columns"]) + ")"
            pc = f["ref_columns"][0] if len(f["ref_columns"]) == 1 else "(" + ", ".join(f["ref_columns"]) + ")"
            tail = f"[delete: {f['on_delete']}, update: {f['on_update']}]"
            out.append(f"Ref {f['name']}: {f['ref']}.{pc} - {rel}.{lc} {tail}" if card(t, f) == "1-1"
                       else f"Ref {f['name']}: {rel}.{lc} > {f['ref']}.{pc} {tail}")
    return "\n".join(out) + "\n"


# --------------------------------------------------------------------------- strict parser for the generated format
def split_top(s, sep=","):
    parts, depth, cur, i, quote = [], 0, [], 0, None
    while i < len(s):
        ch = s[i]
        if quote:
            cur.append(ch)
            if quote == "'" and ch == "\\" and i + 1 < len(s):
                cur.append(s[i + 1]); i += 1
            elif ch == quote:
                quote = None
        elif ch in "'`\"":
            quote = ch; cur.append(ch)
        elif ch in "([":
            depth += 1; cur.append(ch)
        elif ch in ")]":
            depth -= 1; cur.append(ch)
        elif ch == sep and depth == 0:
            parts.append("".join(cur).strip()); cur = []
        else:
            cur.append(ch)
        i += 1
    if cur:
        parts.append("".join(cur).strip())
    return parts


def unq(s):
    s = s.strip()
    return s[1:-1].replace("\\'", "'").replace("\\\\", "\\") if len(s) >= 2 and s[0] == "'" and s[-1] == "'" else s


def settings(raw):
    out = {}
    for part in split_top(raw or ""):
        k, _, v = part.partition(":")
        out[k.strip()] = v.strip() if _ else True
    return out


def parse_dbml(text):
    res = {"enums": {}, "tables": {}, "refs": set(), "errors": []}
    for m in re.finditer(r"^Enum (\w+) \{\n(.*?)^\}", text, re.S | re.M):
        res["enums"][m.group(1)] = re.findall(r"^  (\w+)$", m.group(2), re.M)
    for m in re.finditer(r"^Table (\w+) \{\n(.*?)^\}", text, re.S | re.M):
        name, body = m.group(1), m.group(2)
        t = {"columns": [], "pk": (), "indexes": set(), "checks": set()}
        block = None
        for line in body.split("\n"):
            if not line.strip():
                continue
            if block is None:
                if line == "  indexes {": block = "i"; continue
                if line == "  checks {": block = "c"; continue
                if line.startswith("  Note:"): continue
                cm = re.fullmatch(r'  (\w+) ("[^"]+"|[\w]+(?:\([\d, ]+\))?)(?: \[(.*)\])?', line)
                if not cm:
                    res["errors"].append(f"{name}: unparsable column line {line!r}"); continue
                st = settings(cm.group(3))
                note = unq(st["note"]) if "note" in st else None
                coll = re.fullmatch(r'COLLATE "(\w+)"', note).group(1) if note and re.fullmatch(r'COLLATE "(\w+)"', note) else None
                if "pk" in st: t["pk"] = t["pk"] + (cm.group(1),)
                t["columns"].append((cm.group(1), cm.group(2), "not null" in st, st.get("default"), coll))
            elif line == "  }":
                block = None
            elif block == "c":
                cm = re.fullmatch(r"    `(.*)` \[name: '(.*)'\]", line)
                if not cm: res["errors"].append(f"{name}: unparsable check {line!r}"); continue
                t["checks"].add((cm.group(2), dec(cm.group(1))))
            else:
                im = re.fullmatch(r"    (.*) \[((?:[^\[\]]|\[[^\]]*\])*)\]", line)
                if not im: res["errors"].append(f"{name}: unparsable index {line!r}"); continue
                head, st = im.group(1), settings(im.group(2))
                keys = split_top(head[1:-1]) if head.startswith("(") else [head]
                parsed = []
                for k in keys:
                    desc = k.endswith(" [desc]")
                    k = k[:-7] if desc else k
                    parsed.append((dec(k[1:-1]) if k.startswith("`") else k, desc))
                if "pk" in st:
                    t["pk"] = tuple(k for k, _ in parsed)
                else:
                    note = unq(st["note"]) if "note" in st else ""
                    where = dec(note[6:]) if note.startswith("WHERE ") else None
                    kind = "unique_constraint" if note == "UNIQUE CONSTRAINT" else "index"
                    t["indexes"].add((unq(st["name"]), "unique" in st, tuple(parsed), where, kind))
        res["tables"][name] = t
    for m in re.finditer(r"^Ref (\w+): (\w+)\.(\(.*?\)|\w+) (>|-) (\w+)\.(\(.*?\)|\w+) \[delete: ([\w ]+), update: ([\w ]+)\]$", text, re.M):
        n, lt, lc, op, rt, rc, de, up = m.groups()
        cols = lambda s: tuple(x.strip() for x in s.strip("()").split(","))
        if op == ">":
            res["refs"].add((n, lt, cols(lc), rt, cols(rc), de, up, "n-1"))
        else:  # parent on the left, child on the right
            res["refs"].add((n, rt, cols(rc), lt, cols(lc), de, up, "1-1"))
    return res


def diff(cat_c, dbml_c):
    errs = []
    if cat_c["enums"] != dbml_c["enums"]: errs.append(f"enums differ: {cat_c['enums']} != {dbml_c['enums']}")
    for t in sorted(set(cat_c["tables"]) ^ set(dbml_c["tables"])): errs.append(f"table only on one side: {t}")
    for t in sorted(set(cat_c["tables"]) & set(dbml_c["tables"])):
        a, b = cat_c["tables"][t], dbml_c["tables"][t]
        if a["columns"] != b["columns"]:
            for x in a["columns"]:
                if x not in b["columns"]: errs.append(f"{t}: column differs/missing in DBML: {x}")
            for x in b["columns"]:
                if x not in a["columns"]: errs.append(f"{t}: extra or changed DBML column: {x}")
            if sorted(a["columns"]) == sorted(b["columns"]): errs.append(f"{t}: column order differs")
        if a["pk"] != b["pk"]: errs.append(f"{t}: primary key {a['pk']} != {b['pk']}")
        for k in ("indexes", "checks"):
            for x in sorted(a[k] - b[k], key=str): errs.append(f"{t}: {k[:-1]} missing/different in DBML: {x}")
            for x in sorted(b[k] - a[k], key=str): errs.append(f"{t}: extra/changed DBML {k[:-1]}: {x}")
    for x in sorted(cat_c["refs"] - dbml_c["refs"]): errs.append(f"ref missing/different in DBML: {x}")
    for x in sorted(dbml_c["refs"] - cat_c["refs"]): errs.append(f"extra/changed DBML ref: {x}")
    return errs


def verify(cat, text):
    parsed = parse_dbml(text)
    errs = list(parsed.pop("errors")) + diff(canon_catalog(cat), parsed)
    ct = cat["tables"]
    stats = (len(ct), sum(len(v["columns"]) for v in ct.values()), sum(len(v["fks"]) for v in ct.values()),
             sum(len(v["checks"]) for v in ct.values()), sum(len(v["indexes"]) for v in ct.values()), len(cat["enums"]))
    return errs, stats


# --------------------------------------------------------------------------- mutation self-test
def mutations(text):
    """(name, mutated text). Each is a single, meaningful schema change the verifier must catch."""
    def sub(pat, new, flags=re.M):
        m = re.search(pat, text, flags)
        assert m, f"mutation target not found: {pat}"
        return text[:m.start()] + re.sub(pat, new, m.group(0), count=1, flags=flags) + text[m.end():]
    yield "column type changed", sub(r"^  amount_vnd bigint", "  amount_vnd integer")
    yield "NOT NULL removed", sub(r"^(  context_revision integer) \[not null\]", r"\1")
    yield "default changed", sub(r"default: 0\]", "default: 1]")
    yield "column renamed", sub(r"^  failure_code varchar", "  failure_cod varchar")
    yield "column order swapped", sub(r"^(  finished_at timestamptz\n)(  error_code varchar\(60\)\n)", r"\2\1")
    yield "collation note dropped", sub(r" \[note: 'COLLATE \"C\"'\]", "")
    yield "FK child column changed", sub(r"^(Ref booking_idempotency: .*?bookings\.)idempotency_record_id", r"\1quote_id")
    yield "FK parent column changed", sub(r"^(Ref call_customer: call_sessions\.customer_id > users\.)id", r"\1display_name")
    yield "FK ON DELETE changed", sub(r"(^Ref call_customer: .*)delete: restrict", r"\1delete: cascade")
    yield "FK ON UPDATE changed", sub(r"(^Ref call_customer: .*)update: no action", r"\1update: cascade")
    yield "cardinality operator changed", sub(r"^Ref (call_voice_owners_call_id_fkey): (call_sessions\.id) - (call_voice_owners\.call_id)", r"Ref \1: call_voice_owners.call_id > \2")
    yield "FK removed", sub(r"^Ref tool_call: .*\n", "")
    yield "CHECK expression changed", sub(r"(`\(fare_vnd >= )0\)`", r"\g<1>1)`")
    yield "CHECK name changed", sub(r"name: 'bookings_fare_vnd_check'", "name: 'bookings_fare_vnd_check2'")
    yield "CHECK removed", sub(r"^    `\(fare_vnd >= 0\)` \[name: 'bookings_fare_vnd_check'\]\n", "")
    yield "unique flag removed", sub(r"(booking_code \[)unique, (name: 'bookings_booking_code_key')", r"\1\2")
    yield "unique flag added", sub(r"(\(call_session_id, started_at\) \[)(name: )", r"\1unique, \2")
    yield "unique constraint demoted to plain unique index", sub(r", note: 'UNIQUE CONSTRAINT'\]", "]")
    yield "index literal whitespace changed", sub(r"' \\t\\n\\r\\f\\v'", "' '")
    yield "index literal truncated to one space", sub(r"btrim\(email::text COLLATE \"C\", ' [^']*'::text\)", "btrim(email::text COLLATE \"C\", ' '::text)")
    yield "partial predicate removed", sub(r", note: 'WHERE \(status = ANY \(ARRAY\[\\'PENDING_DISPATCH[^\n]*?\]\)\)'\]", "]")
    yield "partial predicate changed", sub(r"(active_booking_per_call'[^\n]*?)CONFIRMED", r"\1FAILED")
    yield "DESC marker removed", sub(r"claimed_at \[desc\]", "claimed_at")
    yield "index key order changed", sub(r"\(call_session_id, logical_operation_id, attempt_no\)", "(logical_operation_id, call_session_id, attempt_no)")
    yield "index removed", sub(r"^    \(call_session_id, started_at\) \[name: '[^']*'\]\n", "")
    yield "composite PK changed", sub(r"\(handoff_id, note_id\) \[pk", "(note_id, handoff_id) [pk")
    yield "enum value renamed", sub(r"^  PENDING_DISPATCH$", "  PENDING_DISPATCHX")
    yield "table removed", re.sub(r"^Table web_sessions \{\n.*?^\}\n\n", "", text, count=1, flags=re.S | re.M)


def catalog_mutations(cat):
    import copy
    def mut(fn):
        c = copy.deepcopy(cat); fn(c); return c
    yield "catalog: FK dropped", mut(lambda c: c["tables"]["bookings"]["fks"].pop())
    yield "catalog: check expression changed", mut(lambda c: c["tables"]["bookings"]["checks"][0].update(expr="true"))
    yield "catalog: unique index dropped", mut(lambda c: c["tables"]["bookings"]["indexes"].pop(0))
    yield "catalog: column type changed", mut(lambda c: c["tables"]["users"]["columns"][0].update(type="text"))
    yield "catalog: column added", mut(lambda c: c["tables"]["users"]["columns"].append({"name": "x", "type": "text", "not_null": False, "default": None, "collation": None, "identity": ""}))
    yield "catalog: index literal flattened to one space", mut(lambda c: [k.update(key=re.sub(r"E?' [^']*'", "' '", k["key"])) for i in c["tables"]["users"]["indexes"] if i["name"] == "users_legacy_email_normalized" for k in i["keys"]])
    yield "catalog: unique constraint kind changed", mut(lambda c: [i.update(kind="index") for i in c["tables"]["bookings"]["indexes"] if i["kind"] == "unique_constraint"][:1])
    yield "catalog: composite PK reordered", mut(lambda c: c["tables"]["operator_handoff_notes"]["pk"]["columns"].reverse())
    yield "catalog: partial predicate changed", mut(lambda c: [i.update(where="true") for i in c["tables"]["bookings"]["indexes"] if i["where"]])


def selftest(cat):
    text = build(cat, json.loads((HERE / "dbml_notes.json").read_text(encoding="utf-8")))
    errs, stats = verify(cat, text)
    fails = []
    if errs:
        fails.append(f"POSITIVE failed: unmutated DBML does not verify: {errs[:3]}")
    n = 0
    for name, bad in mutations(text):
        n += 1
        assert bad != text, f"mutation did not change the text: {name}"
        e, _ = verify(cat, bad)
        print(("caught " if e else "MISSED ") + name + (f"  -> {e[0][:110]}" if e else ""))
        if not e: fails.append(f"NEGATIVE missed: {name}")
    for name, bad in catalog_mutations(cat):
        n += 1
        e, _ = verify(bad, text)
        print(("caught " if e else "MISSED ") + name)
        if not e: fails.append(f"NEGATIVE missed: {name}")
    literal = [k["key"] for i in cat["tables"]["users"]["indexes"] if i["name"] == "users_legacy_email_normalized" for k in i["keys"]]
    if not (literal and all(ch in literal[0] for ch in " \t\n\r\f\v")):
        fails.append("REGRESSION: catalog lost control characters of the users_legacy_email_normalized btrim literal")
    else:
        print("positive: catalog keeps space, tab, newline, CR, form feed and vertical tab in the btrim literal")
    fails += export_probes(cat)
    print(f"positive: unmutated DBML verifies ({stats[0]} tables, {stats[1]} columns, {stats[2]} FKs, {stats[3]} CHECKs, {stats[4]} index/unique, {stats[5]} enums)")
    print(f"negative: {n - len([f for f in fails if f.startswith('NEGATIVE')])}/{n} mutations caught")
    print("\n".join(fails) or "SELFTEST OK")
    return not fails


# --------------------------------------------------------------------------- export check (@dbml/cli)
FIXTURE = HERE / "dbml2sql-export.sql"


def peel(s):
    """Yield s and s with redundant balanced outer parentheses removed one layer at a time."""
    yield s
    while s.startswith("(") and s.endswith(")"):
        depth = 0
        for i, ch in enumerate(s):
            depth += (ch == "(") - (ch == ")")
            if depth == 0 and i < len(s) - 1:
                return
        s = s[1:-1]
        yield s


def check_export_sql(cat, sql):
    """Compare SQL exported by `dbml2sql --postgres` with the catalog. Returns (errors, known_losses).
    Only differences listed in `known` are tolerated; everything else is an error."""
    errs = []
    known = {"predicate_dropped": [], "partial_unique_became_unconditional": [], "fk_deferrable_added": 0, "collation_dropped": [],
             "constraint_unique_became_unique_index": [], "pk_names_dropped": 0, "escaped_literal_index": []}
    enums = {m.group(1): re.findall(r"'([^']+)'", m.group(2)) for m in re.finditer(r'CREATE TYPE "(\w+)" AS ENUM \((.*?)\);', sql, re.S)}
    if enums != cat["enums"]: errs.append("enums differ in export")
    cc = canon_catalog(cat)
    tables = {m.group(1): m.group(2) for m in re.finditer(r'CREATE TABLE "(\w+)" \((.*?)\n\);', sql, re.S)}
    if set(tables) != set(cc["tables"]): errs.append("table set differs in export")
    if re.search(r'^\s+UNIQUE\b|\bADD (?:CONSTRAINT "\w+" )?UNIQUE\b', sql, re.M):
        errs.append("export now contains UNIQUE constraints: update the documented loss and this checker")
    for rel, body in tables.items():
        if rel not in cc["tables"]:
            continue
        want_t = cc["tables"][rel]
        cols, pk_inline = [], []
        for line in body.split("\n"):
            m = re.match(r'  "(\w+)" ("[^"]+"|[\w]+(?:\([\d, ]+\))?|[\w ]+?)( PRIMARY KEY)?( NOT NULL)?(?: DEFAULT (?:\((.*)\)|(\S+?)))?,?$', line)
            if m and not line.strip().startswith(("CONSTRAINT", "PRIMARY")):
                cols.append((m.group(1), dbml_type(m.group(2).strip('"')), bool(m.group(4)) or bool(m.group(3)), m.group(5) or m.group(6)))
                if m.group(3): pk_inline.append(m.group(1))
        pk_line = re.search(r'^  PRIMARY KEY \((.*)\),?$', body, re.M)
        got_pk = tuple(x.strip().strip('"') for x in pk_line.group(1).split(",")) if pk_line else tuple(pk_inline)
        if got_pk != want_t["pk"]:
            errs.append(f"{rel}: primary key differs in export: {got_pk} vs {want_t['pk']}")
        elif want_t["pk"]:
            known["pk_names_dropped"] += 1
        want = [(n, t, nn or n in want_t["pk"], None if d is None else d.strip("`")) for n, t, nn, d, _c in want_t["columns"]]
        if [(a, b, c) for a, b, c, _ in cols] != [(a, b, c) for a, b, c, _ in want]:
            errs.append(f"{rel}: column names/types/NOT NULL differ in export")
        for (n, _, _, gd), (_, _, _, wd) in zip(cols, want):
            if (gd or None) != (wd or None): errs.append(f"{rel}.{n}: default differs in export: {gd!r} vs {wd!r}")
        got_checks = {(m.group(1), m.group(2)) for m in re.finditer(r'CONSTRAINT "(\w+)" CHECK \((.*)\),?$', body, re.M)}
        want_checks = {(n, enc(e)) for n, e in want_t["checks"]}
        if got_checks != want_checks:
            errs.append(f"{rel}: CHECK names differ in export" if {n for n, _ in got_checks} != {n for n, _ in want_checks}
                        else f"{rel}: CHECK expressions differ in export")
        known["collation_dropped"] += [f"{rel}.{n}" for n, _t, _nn, _d, coll in want_t["columns"] if coll]
    exp_idx = {}
    for m in re.finditer(r'CREATE (UNIQUE )?INDEX "(\w+)" ON "(\w+)" \((.*)\);', sql):
        keys = []
        for k in split_top(m.group(4)):
            desc = k.endswith(" DESC"); k = k[:-5] if desc else k
            keys.append((k.strip('"') if k.startswith('"') else k, desc))
        exp_idx[(m.group(3), m.group(2))] = (bool(m.group(1)), tuple(keys))
    for rel, t in cc["tables"].items():
        for name, uniq, keys, where, kind in t["indexes"]:
            got = exp_idx.pop((rel, name), None)
            if got is None:
                errs.append(f"{rel}.{name}: index missing from export"); continue
            g_uniq, g_keys = got
            want_keys = [(k, d) for k, d in keys]
            ok = g_uniq == uniq and len(g_keys) == len(want_keys)
            if ok:
                for (gk, gd), (wk, wd) in zip(g_keys, want_keys):
                    # expression keys: the exporter wraps them in parentheses and keeps the *escaped* text verbatim
                    if gd != wd or not any(c in (enc(wk), wk) for c in peel(gk)):
                        ok = False
            if not ok: errs.append(f"{rel}.{name}: index differs in export: {got} vs {(uniq, want_keys)}")
            if any(enc(k) != k for k, _ in keys):
                known["escaped_literal_index"].append(f"{rel}.{name}")
            if where:
                known["predicate_dropped"].append(f"{rel}.{name}")
                if uniq: known["partial_unique_became_unconditional"].append(f"{rel}.{name}")
            if kind == "unique_constraint":
                known["constraint_unique_became_unique_index"].append(f"{rel}.{name}")
    errs += [f"unexpected exported index {k}" for k in exp_idx]
    got_fk = set()
    for m in re.finditer(r'ALTER TABLE "(\w+)" ADD CONSTRAINT "(\w+)" FOREIGN KEY \((.*?)\) REFERENCES "(\w+)" \((.*?)\)(?: ON DELETE ([A-Z ]+?))?(?: ON UPDATE ([A-Z ]+?))?( DEFERRABLE INITIALLY IMMEDIATE)?;', sql):
        cols = lambda s: tuple(x.strip().strip('"') for x in s.split(","))
        got_fk.add((m.group(2), m.group(1), cols(m.group(3)), m.group(4), cols(m.group(5)), (m.group(6) or "").lower(), (m.group(7) or "").lower()))
        known["fk_deferrable_added"] += bool(m.group(8))
    want_fk = {(n, ch, cc_, p, pc, d, u) for n, ch, cc_, p, pc, d, u, _c in cc["refs"]}
    for x in sorted(want_fk - got_fk): errs.append(f"FK missing/different in export: {x}")
    for x in sorted(got_fk - want_fk): errs.append(f"unexpected FK in export: {x}")
    n_constraints = sum(1 for t in cat["tables"].values() for i in t["indexes"] if i["kind"] == "unique_constraint")
    if len(known["constraint_unique_became_unique_index"]) != n_constraints:
        errs.append("unique-constraint accounting differs")
    return errs, known


def print_known(known):
    print("known export losses (documented, not failures):")
    print(f"  partial-index predicates dropped: {len(known['predicate_dropped'])} -> {', '.join(known['predicate_dropped'])}")
    print(f"  of which UNIQUE became unconditional: {', '.join(known['partial_unique_became_unconditional'])}")
    print(f"  UNIQUE constraints exported as standalone CREATE UNIQUE INDEX (constraint identity lost): {len(known['constraint_unique_became_unique_index'])} -> {', '.join(known['constraint_unique_became_unique_index'])}")
    print(f"  FK constraints given DEFERRABLE INITIALLY IMMEDIATE: {known['fk_deferrable_added']}")
    print(f"  PRIMARY KEY constraint names dropped (columns and order verified): {known['pk_names_dropped']}")
    print(f"  column COLLATE dropped: {', '.join(known['collation_dropped'])}")
    print(f"  index expressions whose SQL literal holds control characters, exported as backslash escapes in a standard string (PostgreSQL would read them as literal backslashes): {', '.join(known['escaped_literal_index'])}")


def run_cli(dbml_text, cmd):
    with tempfile.TemporaryDirectory() as d:
        src = Path(d) / "m.dbml"; src.write_text(dbml_text, encoding="utf-8")
        r = subprocess.run(f'{cmd} "{src}" --postgres -o "{Path(d) / "o.sql"}"', shell=True, capture_output=True, text=True, stdin=subprocess.DEVNULL)
        if r.returncode:
            print(r.stdout + r.stderr); return None
        return (Path(d) / "o.sql").read_text(encoding="utf-8")


def export_check(cat, dbml_text, cmd, save_fixture=False):
    sql = run_cli(dbml_text, cmd)
    if sql is None:
        return False
    if save_fixture:
        FIXTURE.write_text(sql, encoding="utf-8", newline="\n")
        print(f"saved CLI output to {FIXTURE.name}")
    elif FIXTURE.exists() and FIXTURE.read_text(encoding="utf-8") != sql:
        print(f"WARNING: fresh CLI output differs from {FIXTURE.name} (CLI version drift?); rerun with --save-fixture after review")
    errs, known = check_export_sql(cat, sql)
    print_known(known)
    print("\n".join(errs) or "EXPORT-CHECK OK (only the documented losses differ)")
    return not errs


def export_probes(cat):
    """Regression probes for the export checker itself, run on the committed real @dbml/cli output."""
    if not FIXTURE.exists():
        print(f"MISSED: {FIXTURE.name} missing; run export-check --save-fixture"); return ["fixture missing"]
    sql = FIXTURE.read_text(encoding="utf-8")
    fails = []
    e, _ = check_export_sql(cat, sql)
    print("positive: real CLI export passes the export checker" if not e else f"POSITIVE failed: {e[:3]}")
    if e: fails.append("export positive failed")
    def sub(pat, new, count=1):
        m = re.search(pat, sql, re.M)
        assert m, f"probe target not found: {pat}"
        return re.sub(pat, new, sql, count=count, flags=re.M)
    probes = [
        ("composite PK reversed", sub(r'PRIMARY KEY \("handoff_id", "note_id"\)', 'PRIMARY KEY ("note_id", "handoff_id")')),
        ("composite PK dropped", sub(r'^  PRIMARY KEY \("handoff_id", "note_id"\)\n', "")),
        ("single PK dropped", sub(r'("id" uuid) PRIMARY KEY( NOT NULL,\n  "call_session_id" uuid NOT NULL,\n  "reason_code")', r"\1\2")),
        ("unique index (ex-constraint) removed", sub(r'^CREATE UNIQUE INDEX "bookings_booking_code_key"[^\n]*\n', "")),
        ("unique index made non-unique", sub(r'CREATE UNIQUE INDEX "web_sessions_cookie_digest_key"', 'CREATE INDEX "web_sessions_cookie_digest_key"')),
        ("UNIQUE constraint appears", sub(r'("booking_code" varchar\(32\) NOT NULL)', r'\1 UNIQUE')),
        ("index literal whitespace changed", sub(r"' \\t\\n\\r\\f\\v'", "' '")),
        ("index literal truncated to one space (old flat() bug)", sub(r"' \\t\\n\\r\\f\\v'::text", "' '::text")),
        ("index DESC removed", sub(r'"claimed_at" DESC', '"claimed_at"')),
        ("FK parent column changed", sub(r'REFERENCES "users" \("id"\)', 'REFERENCES "users" ("email")')),
        ("FK action changed", sub(r'ON DELETE RESTRICT', 'ON DELETE CASCADE')),
        ("CHECK expression changed", sub(r'\(fare_vnd >= 0\)', '(fare_vnd >= 1)')),
        ("column type changed", sub(r'"amount_vnd" bigint', '"amount_vnd" integer')),
        ("NOT NULL dropped", sub(r'"fare_vnd" bigint NOT NULL', '"fare_vnd" bigint')),
        ("default changed", sub(r'DEFAULT 0', 'DEFAULT 1')),
        ("enum value changed", sub(r"'PENDING_DISPATCH'", "'PENDING_DISPATCHX'")),
        ("table dropped", re.sub(r'CREATE TABLE "web_sessions" \(.*?\n\);\n', "", sql, count=1, flags=re.S)),
    ]
    caught = 0
    for name, bad in probes:
        assert bad != sql, f"probe did not change the SQL: {name}"
        e, _ = check_export_sql(cat, bad)
        print(("caught " if e else "MISSED ") + "export: " + name + (f"  -> {e[0][:100]}" if e else ""))
        caught += bool(e)
        if not e: fails.append(f"export probe missed: {name}")
    print(f"export negative: {caught}/{len(probes)} probes caught")
    return fails


# --------------------------------------------------------------------------- CLI
def main():
    ap = argparse.ArgumentParser(); sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("catalog"); a.add_argument("--migrations", default=str(DEFAULT_MIG)); a.add_argument("--out", default=str(DEFAULT_CAT))
    for name in ("build", "verify", "selftest", "export-check"):
        p = sub.add_parser(name); p.add_argument("--catalog", default=str(DEFAULT_CAT)); p.add_argument("--dbml", "--out", dest="dbml", default=str(DEFAULT_DBML))
        if name == "export-check":
            p.add_argument("--cmd", default="npx dbml2sql"); p.add_argument("--save-fixture", action="store_true")
    n = ap.parse_args()
    if n.cmd == "catalog":
        Path(n.out).write_text(json.dumps(catalog(n.migrations), indent=1, sort_keys=True) + "\n", encoding="utf-8", newline="\n")
        return
    cat = json.loads(Path(n.catalog).read_text(encoding="utf-8"))
    if n.cmd == "build":
        notes = json.loads((HERE / "dbml_notes.json").read_text(encoding="utf-8"))
        Path(n.dbml).write_text(build(cat, notes), encoding="utf-8", newline="\n")
    elif n.cmd == "verify":
        errs, stats = verify(cat, Path(n.dbml).read_text(encoding="utf-8"))
        print("tables=%d columns=%d fks=%d checks=%d index/unique=%d enums=%d" % stats)
        print("\n".join(errs) or "VERIFY OK")
        sys.exit(1 if errs else 0)
    elif n.cmd == "selftest":
        sys.exit(0 if selftest(cat) else 1)
    else:
        sys.exit(0 if export_check(cat, Path(n.dbml).read_text(encoding="utf-8"), n.cmd, n.save_fixture) else 1)


if __name__ == "__main__":
    main()
