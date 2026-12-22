"""Tiny deterministic SVG diagram kit (stdlib only). Edit the specs in build_diagrams.py, not the SVG."""
from xml.sax.saxutils import escape

FONT = "'Noto Sans','Segoe UI','Helvetica Neue',Arial,sans-serif"
MONO = "'Cascadia Mono','Consolas','DejaVu Sans Mono',monospace"
INK, MUTED, PAPER = "#162c46", "#5b6b80", "#fbfdff"
# Original palette of the Gate 2 / README diagrams: (accent, tint)
PAL = {
    "navy": ("#162c46", "#eef2f7"), "teal": ("#008a73", "#eaf6f2"), "blue": ("#2459e0", "#eef3ff"),
    "purple": ("#7b35d6", "#f3edfc"), "amber": ("#b9690a", "#fdf5e7"), "red": ("#d24c46", "#fdeeed"),
    "slate": ("#69788e", "#f1f4f8"), "indigo": ("#4b3fb5", "#efedfb"),
}
CHAR = 0.55  # conservative average glyph width / font-size for the overflow check


def est(text, size):
    return sum(size * (1.0 if ord(c) > 0x2E80 else CHAR) for c in text)


class Diagram:
    def __init__(self, name, w, h, title, subtitle=""):
        self.name, self.w, self.h, self.title, self.subtitle = name, w, h, title, subtitle
        self.back, self.mid, self.front = [], [], []
        self.nodes, self.warnings, self.colors = {}, [], set()

    # --- primitives -------------------------------------------------------
    def lane(self, x, y, w, h, title, color="slate", note="", tx=None):
        a, t = PAL[color]
        self.back.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="14" fill="{t}" stroke="{a}" stroke-opacity=".35" stroke-width="1.5"/>')
        anc, px = ("middle", tx) if tx is not None else ("start", x + 16)
        self.back.append(f'<text x="{px}" y="{y+24}" font-size="15" font-weight="700" fill="{a}" letter-spacing=".3" text-anchor="{anc}">{escape(title)}</text>')
        if note:
            self.back.append(f'<text x="{x+w-16}" y="{y+24}" font-size="12" fill="{MUTED}" text-anchor="end">{escape(note)}</text>')

    def node(self, id, x, y, w, title, lines=(), color="blue", h=None, dashed=False, tag="", mono=False, head=30):
        a, t = PAL[color]
        lh = 17
        body = max(1, len(lines)) * lh + 14
        h = h or head + body
        self.nodes[id] = (x, y, w, h)
        dash = ' stroke-dasharray="7 4"' if dashed else ""
        g = [f'<g id="n-{id}">',
             f'<rect x="{x}" y="{y}" width="{w}" height="{h}" rx="9" fill="#fff" stroke="{a}" stroke-width="1.8"{dash}/>',
             f'<path d="M{x} {y+head} V{y+9} a9 9 0 0 1 9 -9 H{x+w-9} a9 9 0 0 1 9 9 V{y+head} Z" fill="{a}"/>',
             f'<text x="{x+12}" y="{y+head/2+5}" font-size="14.5" font-weight="700" fill="#fff">{escape(title)}</text>']
        if est(title, 14.5) + 24 + (est(tag, 11) + 8 if tag else 0) > w:
            self.warnings.append(f"{self.name}:{id} title wide")
        if tag:
            g.append(f'<text x="{x+w-10}" y="{y+head/2+4}" font-size="11" fill="#fff" fill-opacity=".92" text-anchor="end">{escape(tag)}</text>')
        for i, ln in enumerate(lines):
            fam = MONO if mono else FONT
            size = 12 if not mono else 11.5
            g.append(f'<text x="{x+12}" y="{y+head+22+i*lh-4}" font-size="{size}" fill="{INK}" font-family="{fam}">{escape(ln)}</text>')
            if est(ln, size) + 24 > w:
                self.warnings.append(f"{self.name}:{id} line wide: {ln[:40]}")
        g.append("</g>")
        self.mid.append("".join(g))
        return id

    def text(self, x, y, s, size=12, color=MUTED, anchor="start", weight=400, mono=False):
        fam = f' font-family="{MONO}"' if mono else ""
        self.front.append(f'<text x="{x}" y="{y}" font-size="{size}" fill="{color}" text-anchor="{anchor}" font-weight="{weight}"{fam}>{escape(s)}</text>')

    def pill(self, x, y, s, color="teal", w=None):
        a, t = PAL[color]
        w = w or est(s, 11.5) + 20
        self.front.append(f'<rect x="{x}" y="{y}" width="{w:.0f}" height="22" rx="11" fill="{t}" stroke="{a}" stroke-width="1.2"/>'
                          f'<text x="{x+w/2:.0f}" y="{y+15}" font-size="11.5" font-weight="600" fill="{a}" text-anchor="middle">{escape(s)}</text>')
        return w

    # --- edges ------------------------------------------------------------
    def anchor(self, id, side, off=0):
        x, y, w, h = self.nodes[id]
        return {"t": (x + w / 2 + off, y), "b": (x + w / 2 + off, y + h),
                "l": (x, y + h / 2 + off), "r": (x + w, y + h / 2 + off)}[side]

    def edge(self, a, sa, b, sb, color="slate", label="", oa=0, ob=0, mid=None, dashed=False, both=False,
             width=1.8, lx=None, ly=None, pts=None):
        p1, p2 = self.anchor(a, sa, oa), self.anchor(b, sb, ob)
        if pts is None:
            if sa in "tb" and sb in "tb":
                m = mid if mid is not None else (p1[1] + p2[1]) / 2
                pts = [p1, (p1[0], m), (p2[0], m), p2]
            elif sa in "lr" and sb in "lr":
                m = mid if mid is not None else (p1[0] + p2[0]) / 2
                pts = [p1, (m, p1[1]), (m, p2[1]), p2]
            elif sa in "tb":  # vertical out, horizontal in
                pts = [p1, (p1[0], p2[1]), p2]
            else:
                pts = [p1, (p2[0], p1[1]), p2]
        else:
            pts = [p1] + list(pts) + [p2]
        clean = [pts[0]]
        for p in pts[1:]:
            if abs(p[0] - clean[-1][0]) > .01 or abs(p[1] - clean[-1][1]) > .01:
                clean.append(p)
        pts = clean
        a_col = PAL[color][0] if color in PAL else color
        self.colors.add(a_col)
        d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        dash = ' stroke-dasharray="8 5"' if dashed else ""
        mk = f'marker-end="url(#ah-{a_col[1:]})"' + (f' marker-start="url(#as-{a_col[1:]})"' if both else "")
        self.front.append(f'<path d="{d}" fill="none" stroke="{a_col}" stroke-width="{width}" stroke-linejoin="round"{dash} {mk}/>')
        if label:
            if lx is None or ly is None:
                segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
                s = max(segs, key=lambda q: abs(q[0][0] - q[1][0]) + abs(q[0][1] - q[1][1]))
                lx, ly = (s[0][0] + s[1][0]) / 2, (s[0][1] + s[1][1]) / 2
            self.label(lx, ly, label, a_col)

    def path(self, pts, color="slate", label="", dashed=False, both=False, width=1.8, lx=None, ly=None, arrow=True):
        """Edge with absolute points (first point = tail, last = arrow tip)."""
        a_col = PAL[color][0] if color in PAL else color
        self.colors.add(a_col)
        d = "M" + " L".join(f"{x:.1f} {y:.1f}" for x, y in pts)
        dash = ' stroke-dasharray="8 5"' if dashed else ""
        mk = (f'marker-end="url(#ah-{a_col[1:]})"' if arrow else "") + (f' marker-start="url(#as-{a_col[1:]})"' if both else "")
        self.front.append(f'<path d="{d}" fill="none" stroke="{a_col}" stroke-width="{width}" stroke-linejoin="round"{dash} {mk}/>')
        if label:
            if lx is None:
                segs = [(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
                sg = max(segs, key=lambda q: abs(q[0][0] - q[1][0]) + abs(q[0][1] - q[1][1]))
                lx, ly = (sg[0][0] + sg[1][0]) / 2, (sg[0][1] + sg[1][1]) / 2
            self.label(lx, ly, label, a_col)

    def vlink(self, a, b, x, color="slate", label="", **kw):
        """Straight vertical arrow at absolute x from bottom of a to top of b."""
        ya = self.nodes[a][1] + self.nodes[a][3]; yb = self.nodes[b][1]
        self.path([(x, ya), (x, yb)], color, label, **kw)

    def label(self, x, y, s, color=MUTED):
        parts = s.split("\n")
        w = max(est(p, 11) for p in parts) + 12
        h = 15 * len(parts) + 4
        self.front.append(f'<rect x="{x-w/2:.1f}" y="{y-h/2:.1f}" width="{w:.1f}" height="{h}" rx="5" fill="#fff" fill-opacity=".94" stroke="{color}" stroke-opacity=".25"/>')
        for i, p in enumerate(parts):
            self.front.append(f'<text x="{x:.1f}" y="{y-h/2+14+i*15:.1f}" font-size="11" fill="{color}" text-anchor="middle" font-weight="600">{escape(p)}</text>')

    def legend(self, x, y, items):
        cx = x
        for color, text, dashed in items:
            a = PAL[color][0] if color in PAL else color
            dash = ' stroke-dasharray="8 5"' if dashed else ""
            self.front.append(f'<line x1="{cx}" y1="{y}" x2="{cx+34}" y2="{y}" stroke="{a}" stroke-width="3"{dash}/>')
            self.front.append(f'<text x="{cx+42}" y="{y+4}" font-size="12" fill="{INK}">{escape(text)}</text>')
            cx += 42 + est(text, 12) + 26

    # --- output -----------------------------------------------------------
    def svg(self):
        defs = []
        for col in sorted(self.colors):
            k = col[1:]
            defs.append(f'<marker id="ah-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{col}"/></marker>')
            defs.append(f'<marker id="as-{k}" viewBox="0 0 10 10" refX="9" refY="5" markerWidth="8" markerHeight="8" orient="auto-start-reverse"><path d="M0 0 L10 5 L0 10 z" fill="{col}"/></marker>')
        head = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {self.w} {self.h}" width="{self.w}" height="{self.h}" font-family="{FONT}" role="img" aria-labelledby="t-{self.name}">',
                f'<title id="t-{self.name}">{escape(self.title)}</title>', f"<defs>{''.join(defs)}</defs>",
                f'<rect width="{self.w}" height="{self.h}" fill="{PAPER}"/>',
                f'<text x="{self.w/2}" y="40" font-size="27" font-weight="800" fill="{INK}" text-anchor="middle">{escape(self.title)}</text>']
        if self.subtitle:
            head.append(f'<text x="{self.w/2}" y="64" font-size="13.5" fill="{MUTED}" text-anchor="middle">{escape(self.subtitle)}</text>')
        return "\n".join(head + self.back + self.mid + self.front + ["</svg>"]) + "\n"
