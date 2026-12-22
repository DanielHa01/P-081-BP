"""Compare table payloads and sequence values without emitting record data."""

import hashlib
import re
import sys
from pathlib import Path


def summarize(path, schema):
    tables = {}
    sequences = {}
    current = None
    with Path(path).open("rb") as sql:
        for line in sql:
            if current is not None:
                if line.rstrip(b"\r\n") == b"\\.":
                    current = None
                else:
                    current.append(hashlib.sha256(line).digest())
                continue
            if line.startswith(b"COPY ") and line.rstrip().endswith(b" FROM stdin;"):
                table = line.split(b" (", 1)[0].removeprefix(b"COPY ")
                if table in tables:
                    raise ValueError("Repeated COPY table")
                tables[table] = current = []
            if match := re.fullmatch(rb"SELECT pg_catalog\.setval\(('.*?'), (\d+), (true|false)\);\s*", line):
                sequences[match.group(1)] = match.group(2, 3)
    required = [f"{schema}.{table}".encode() for table in ("bookings", "idempotency_records")]
    if current is not None or any(table not in tables for table in required):
        raise ValueError("Incomplete SQL data dump")
    return {name: sorted(rows) for name, rows in tables.items()}, sequences


schema = sys.argv[3] if len(sys.argv) > 3 else "public"
expected, actual = (summarize(path, schema) for path in sys.argv[1:3])
if expected != actual:
    differing = sorted(
        name.decode() for name in expected[0].keys() | actual[0].keys()
        if expected[0].get(name) != actual[0].get(name)
    )
    raise SystemExit(f"Restore integrity mismatch, tables={differing}, sequence_mismatch={expected[1] != actual[1]}")
print(f"Verified multiset of rows on {len(expected[0])} tables and {len(expected[1])} sequence values")
