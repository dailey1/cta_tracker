"""Map v5 decoration: landmarks, Navy Pier and its Ferris wheel, airport
runway diagrams, faint neighbourhood names and a compass; station label
side flips; and the strict checks that fail the build on overlaps.

Decorative only: every group here has pointer-events none and carries no
class and no page hook id (app.js finds stations, labels and lanes by class
and id). Positions come from the layout (tools/layout_v5.py), anchored to
station nodes with at(); catalogs come from tools/landmarks_v5.py and
tools/neighborhoods_v5.py; icon drawings from tools/icons.py.

Called from build_map.py (`BM.x` helpers by module reference). Standard
library only.
"""
import math

import build_map as BM
import mapdeco
import mapgeom as G

try:
    import icons
except ImportError:          # until tools/icons.py lands: plain stand-ins
    icons = None
try:
    import neighborhoods_v5 as hoodmod
except ImportError:          # until tools/neighborhoods_v5.py lands: plain text
    hoodmod = None

GAP = 1.5                    # clearance between decoration and stations, labels, lanes
HOOD_GAP = 2.0               # neighbourhood names: clearance from labels, markers, icons
FLIP_LANE_GAP = 0.3          # a flipped station label keeps off every lane (the stock t/b sides sit ~0.5 off)


# --------------------------------------------------------------------------
# Icons: the shared module, or stand-ins (stubs) while it is missing
# --------------------------------------------------------------------------
def _stub_box(kind, x, y, s):
    w, h = {"field": (0.62 * s, s), "arena": (s, 0.72 * s), "diamond": (s, 0.8 * s),
            "ferris_wheel": (s, s * 1.15)}.get(kind, (s, s))
    if kind == "ferris_wheel":           # wheel centred on (x, y), legs below
        return x - w / 2, y - s / 2, x + w / 2, y - s / 2 + h
    return x - w / 2, y - h / 2, x + w / 2, y + h / 2


def _stub_icon(L, kind, x, y, s):
    f, ink, sw, fo = BM.f, L.LM_INK, L.LM_STROKE_W, L.LM_FILL_OPACITY
    x0, y0, x1, y1 = _stub_box(kind, x, y, s)
    if kind == "diamond":
        hx, hy, r = x, y1, (y1 - y0)
        k = math.sqrt(0.5)
        o = (f'<path d="M{f(hx)} {f(hy)}L{f(hx - r * k)} {f(hy - r * k)}A{f(r)} {f(r)} 0 0 1 '
             f'{f(hx + r * k)} {f(hy - r * k)}Z" fill="{ink}" fill-opacity="{fo}" stroke="{ink}" '
             f'stroke-width="{f(sw)}" stroke-linejoin="round"/>')
        d = 0.22 * r
        o += (f'<path d="M{f(hx)} {f(hy - 0.08 * r)}l{f(d)} {f(-d)}l{f(-d)} {f(-d)}l{f(-d)} {f(d)}Z" '
              f'fill="{L.LAND}" stroke="{ink}" stroke-width="{f(sw * 0.6)}"/>')
        return o
    if kind == "field":
        w, h = x1 - x0, y1 - y0
        return (f'<rect x="{f(x0)}" y="{f(y0)}" width="{f(w)}" height="{f(h)}" rx="{f(w * 0.3)}" '
                f'fill="{ink}" fill-opacity="{fo}" stroke="{ink}" stroke-width="{f(sw)}"/>'
                f'<rect x="{f(x0 + w * 0.22)}" y="{f(y0 + h * 0.16)}" width="{f(w * 0.56)}" '
                f'height="{f(h * 0.68)}" fill="{L.LAND}" stroke="{ink}" stroke-width="{f(sw * 0.6)}"/>'
                f'<path d="M{f(x0 + w * 0.22)} {f(y)}H{f(x0 + w * 0.78)}" stroke="{ink}" '
                f'stroke-width="{f(sw * 0.6)}"/>')
    if kind == "arena":
        w, h = x1 - x0, y1 - y0
        return (f'<rect x="{f(x0)}" y="{f(y0)}" width="{f(w)}" height="{f(h)}" rx="{f(h / 2)}" '
                f'fill="{ink}" fill-opacity="{fo}" stroke="{ink}" stroke-width="{f(sw)}"/>'
                f'<rect x="{f(x - w * 0.24)}" y="{f(y - h * 0.2)}" width="{f(w * 0.48)}" '
                f'height="{f(h * 0.4)}" rx="{f(h * 0.06)}" fill="{L.LAND}" stroke="{ink}" '
                f'stroke-width="{f(sw * 0.6)}"/>')
    if kind == "ferris_wheel":
        r = s / 2
        o = [f'<path d="M{f(x - r * 0.55)} {f(y1)}L{f(x)} {f(y)}L{f(x + r * 0.55)} {f(y1)}" fill="none" '
             f'stroke="{ink}" stroke-width="{f(sw)}" stroke-linejoin="round"/>',
             f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r)}" fill="none" stroke="{ink}" stroke-width="{f(sw)}"/>']
        spokes = "".join(f"M{f(x)} {f(y)}L{f(x + r * math.cos(a))} {f(y + r * math.sin(a))}"
                         for a in (i * math.pi / 6 for i in range(12)))
        o.append(f'<path d="{spokes}" stroke="{ink}" stroke-width="{f(sw * 0.45)}"/>')
        o.extend(f'<circle cx="{f(x + r * math.cos(a))}" cy="{f(y + r * math.sin(a))}" r="{f(s * 0.045)}" '
                 f'fill="{ink}"/>' for a in (i * math.pi / 6 for i in range(12)))
        o.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(s * 0.06)}" fill="{ink}"/>')
        return "".join(o)
    return (f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(s / 2)}" fill="{ink}" fill-opacity="{fo}" '
            f'stroke="{ink}" stroke-width="{f(sw)}"/>')


def icon_svg(L, kind, x, y, s):
    if icons is not None:
        return icons.icon(kind, x, y, s, L.LM_INK)
    return _stub_icon(L, kind, x, y, s)


def icon_box(L, kind, x, y, s):
    if icons is not None:
        return icons.icon_box(kind, x, y, s)
    return _stub_box(kind, x, y, s)


# --------------------------------------------------------------------------
# Shapes
# --------------------------------------------------------------------------
def bar_poly(a, b, w):
    """A straight bar from a to b, w wide, as a polygon."""
    dx, dy = b[0] - a[0], b[1] - a[1]
    n = math.hypot(dx, dy)
    nx, ny = -dy / n * w / 2, dx / n * w / 2
    return [(a[0] + nx, a[1] + ny), (b[0] + nx, b[1] + ny), (b[0] - nx, b[1] - ny), (a[0] - nx, a[1] - ny)]


def rounded_closed(pts, radii, steps=10):
    """A closed polygon with each corner rounded by its own radius (0: sharp),
    sampled as points: drawn as is and used by the checks, so what is
    checked is what is drawn."""
    n, out = len(pts), []
    for i in range(n):
        p, v, q = pts[i - 1], pts[i], pts[(i + 1) % n]
        d1, d2 = math.dist(p, v), math.dist(v, q)
        r = min(radii[i], d1 / 2, d2 / 2)
        if r <= 0 or d1 == 0 or d2 == 0:
            out.append(v)
            continue
        a = (v[0] + (p[0] - v[0]) / d1 * r, v[1] + (p[1] - v[1]) / d1 * r)
        b = (v[0] + (q[0] - v[0]) / d2 * r, v[1] + (q[1] - v[1]) / d2 * r)
        for k in range(steps + 1):
            t = k / steps
            out.append(((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * v[0] + t * t * b[0],
                        (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * v[1] + t * t * b[1]))
    return out


def disc(cx, cy, r, n=36):
    return [(cx + r * math.cos(2 * math.pi * i / n), cy + r * math.sin(2 * math.pi * i / n)) for i in range(n)]


def polyline_dist(a, b):
    """Distance between two polylines (closed polygons: repeat the first point)."""
    return min(G.seg_seg(p, q, c, d) for p, q in zip(a, a[1:]) for c, d in zip(b, b[1:]))


def path_d(pts):
    f = BM.f
    return "M" + "L".join(f"{f(x)} {f(y)}" for x, y in pts) + "Z"


def squircle(x0, y0, x1, y1, r, n=5.0, steps=24):
    """Closed outline of a squircle (iOS-style continuous rounded square)
    filling the box: each corner is a quarter superellipse
    |u/r|^n + |v/r|^n = 1 of radius r, so the curvature eases in from the
    straight sides instead of jumping as a circular arc does. With r half
    the short side, a square box gives the full superellipse."""
    r = min(r, (x1 - x0) / 2, (y1 - y0) / 2)
    pts = []
    for i in range(4 * steps):          # clockwise on screen (y down), from the right side
        t = 2 * math.pi * (i + 0.5) / (4 * steps)
        c, sn = math.cos(t), math.sin(t)
        cx = x1 - r if c >= 0 else x0 + r
        cy = y1 - r if sn >= 0 else y0 + r
        pts.append((cx + math.copysign(r * abs(c) ** (2 / n), c),
                    cy + math.copysign(r * abs(sn) ** (2 / n), sn)))
    return pts


def label_rows(text):
    return text.split("\n")


class Deco5:
    """Everything mapdeco_v5 draws for one build, placed once (the served
    map and the review preview share it)."""

    def __init__(self, L, vb, stations, used, line_pts, labels, art):
        self.L, self.vb, self.stations = L, vb, stations
        self.used, self.line_pts, self.labels, self.art = used, line_pts, labels, art
        self.problems = []
        self.short = dict(BM.SHORT, **getattr(L, "SHORT", {}))
        self.nudges = getattr(L, "LABEL_NUDGE", {})
        self.lanes, self.lanes_by_line = [], []
        half = L.LANE + L.LANE_W / 2
        for lid in art:
            for pts, closed, _ in art[lid]:
                self.lanes.append((pts + pts[:1] if closed else pts, half))
                self.lanes_by_line.append((lid, pts + pts[:1] if closed else pts, half))
        self.river = [(r, L.RIVER_W / 2) for r in L.RIVER]
        # the shore as drawn (rounded corners), for the water checks
        self.lake = mapdeco.rounded_pts(L.LAKE + L.LAKE[:1], L.LAKE_R)
        self.markers = {m: G.box_poly(*BM.station_box(L, line_pts[m])) for m in used}
        k = getattr(L, "LM_SIZE_SCALE", 1)
        catalog = [dict(lm, **L.LM_ADJUST.get(lm["slug"], {})) for lm in L.LANDMARKS_V5
                   if lm["slug"] not in L.LM_DROP]
        self.landmarks = [self.place_landmark(dict(lm, size=round(lm["size"] * k, 2))) for lm in catalog]
        self.pier = self.place_pier()
        self.campus = self.place_campus()
        self.airports = [self.place_airport(a) for a in L.AIRPORTS]
        self.hoods = [self.place_hood(h) for h in L.NEIGHBORHOODS]
        self.flips = self.flip_labels()

    # ---- helpers ---------------------------------------------------------
    def station_ref(self, ref):
        line, name = self.L.node(ref)
        m = BM.resolve(self.stations, line, name)["map_id"]
        return m, self.line_pts[m][line]

    def label_poly(self, m, hint=None, pad=0.0):
        h, size = self.labels[m]
        x, y, anchor, angle = BM.label_pos(self.L, hint or h, BM.station_box(self.L, self.line_pts[m]),
                                           self.nudges.get(m, (0, 0)))
        name = self.used[m]["name"]
        return G.text_poly(x, y, self.short.get(name, name), size or self.L.LABEL_FS, anchor, angle, pad, 0.15)

    def text_rows(self, box, side, rows, fs, spacing, gap=None):
        """Baseline anchor, anchor kind and row polygons for a label beside box."""
        x0, y0, x1, y1 = box
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        gap = self.L.LM_LABEL_GAP if gap is None else gap
        lead = fs * 1.1
        n = len(rows)
        lx, ly, anchor = {
            "below": (cx, y1 + gap + fs * G.ASCENT, "middle"),
            "above": (cx, y0 - gap - fs * G.DESCENT - lead * (n - 1), "middle"),
            "left": (x0 - gap, cy + fs * 0.35 - lead * (n - 1) / 2, "end"),
            "right": (x1 + gap, cy + fs * 0.35 - lead * (n - 1) / 2, "start"),
        }[side]
        polys = [G.text_poly(lx, ly + i * lead, r, fs, anchor, spacing=spacing) for i, r in enumerate(rows)]
        return lx, ly, anchor, lead, polys

    # ---- placement -------------------------------------------------------
    def place_landmark(self, lm):
        L = self.L
        _, anchor = self.station_ref(lm["near"])
        x, y = anchor[0] + lm.get("dx", 0), anchor[1] + lm.get("dy", 0)
        box = icon_box(L, lm["kind"], x, y, lm["size"])
        rows = label_rows(lm.get("label", ""))
        out = dict(lm, x=x, y=y, anchor=anchor, box=box, rows=rows, icon_polys=[G.box_poly(*box)])
        if rows and rows[0]:
            lx, ly, a, lead, polys = self.text_rows(box, lm.get("label_side", "below"), rows,
                                                    L.LM_LABEL_FS, L.LM_LABEL_SPACING, lm.get("label_gap"))
            out.update(lx=lx, ly=ly, la=a, lead=lead, label_polys=polys)
        else:
            out.update(label_polys=[])
        return out

    def shore_x(self, y):
        """x of the drawn shore at height y (the lake's west edge near the city)."""
        xs = []
        for (x1, y1), (x2, y2) in zip(self.lake, self.lake[1:]):
            if (y1 > y) != (y2 > y):
                xs.append(x1 + (y - y1) * (x2 - x1) / (y2 - y1))
        return min(x for x in xs if x > -500)

    def land_edge(self, ya, yb, step=2.0):
        """Points LAKEFRONT_LAND inside the shore, from y=ya to y=yb."""
        n = max(1, int(abs(yb - ya) / step))
        return [(self.shore_x(ya + (yb - ya) * i / n) - self.L.LAKEFRONT_LAND, ya + (yb - ya) * i / n)
                for i in range(n + 1)]

    def place_pier(self):
        """Navy Pier, Polk Bros Park, Olive Park and Ohio Street Beach: shapes
        (name, fill, points, outlined), the Ferris wheel and the label."""
        L = self.L
        y, w, x1 = L.NAVY_PIER_Y, L.PIER_W, L.PIER_X1
        hl, hw = L.PIER_HEAD
        top, bot, hx = y - w / 2, y + w / 2, x1 - hl
        edge = self.land_edge(bot, top)                      # land end, south to north
        pts = edge + [(hx, top), (hx, y - hw / 2), (x1, y - hw / 2), (x1, y + hw / 2), (hx, y + hw / 2), (hx, bot)]
        rr = [0] * len(edge) + [L.PIER_R, L.PIER_R, L.PIER_R, hw * 0.4, hw * 0.4, L.PIER_R, L.PIER_R]
        body = rounded_closed(pts, rr)
        px, ph = L.POLK_BROS
        e = self.land_edge(bot, bot - ph)
        polk = rounded_closed(e + [(px, bot - ph), (px, bot)], [0] * len(e) + [L.PIER_R, 0])
        ox, oy0, oy1 = L.OLIVE_PARK
        e = self.land_edge(oy1, oy0)
        olive = rounded_closed(e + [(ox, oy0), (ox, oy1)], [0] * len(e) + [6, 6])
        bl, bd = L.OHIO_BEACH
        e = self.land_edge(oy1, oy1 - bd)
        sx = self.shore_x(oy1)
        beach = rounded_closed(e + [(sx + bl, oy1 - bd), (sx + bl, oy1)], [0] * len(e) + [bd / 2, 0])
        fx, fs = L.FERRIS["x"], L.FERRIS["size"]
        b0 = icon_box(L, "ferris_wheel", fx, 0, fs)
        fy = y - (b0[1] + b0[3]) / 2                         # the wheel's box centred on the pier
        fbox = icon_box(L, "ferris_wheel", fx, fy, fs)
        lfs = L.LM_LABEL_FS
        ly = y + lfs * 0.35
        lpolys = [G.text_poly(L.PIER_LABEL_X, ly, "Navy Pier", lfs, "middle", spacing=L.LM_LABEL_SPACING)]
        shapes = [("pier", L.LAND, body, True), ("olive-park", L.PARK_GREEN, olive, True),
                  ("polk-bros-park", L.PARK_GREEN, polk, False), ("ohio-street-beach", L.SAND, beach, False)]
        return dict(shapes=shapes, land_end=edge[len(edge) // 2], tip=(x1 - 2, y), fx=fx, fy=fy, fs=fs,
                    fbox=fbox, lx=L.PIER_LABEL_X, ly=ly, la="middle", label_polys=lpolys)

    def place_campus(self):
        """Museum Campus: causeway, Adler's round point, Northerly Island
        (beach, lagoon) and the Burnham Harbor label on the water."""
        L = self.L
        cy0, cy1, cx = L.CAUSEWAY
        e = self.land_edge(cy1, cy0)
        causeway = e + [(cx, cy0), (cx, cy1)]
        ax, ay, ar = L.ADLER_POINT
        adler = disc(ax, ay, ar)
        isl = L.NORTHERLY_ISLAND
        island = rounded_closed(isl, [L.ISLAND_R] * len(isl))
        beach = rounded_closed(L.NORTHERLY_BEACH, [2] * len(L.NORTHERLY_BEACH))
        lagoon = rounded_closed(L.NORTHERLY_LAGOON, [4] * len(L.NORTHERLY_LAGOON))
        hb = L.BURNHAM_HARBOR
        lead = hb["fs"] * 1.25
        hpolys = [G.text_poly(hb["x"], hb["y"] + i * lead, r, hb["fs"], "middle", spacing=hb["spacing"])
                  for i, r in enumerate(hb["text"])]
        # island first, so the causeway and the round point cross its north end
        shapes = [("northerly-island", L.PARK_GREEN, island, True), ("northerly-beach", L.SAND, beach, False),
                  ("northerly-lagoon", L.WATER, lagoon, False),
                  ("causeway", L.LAND, causeway, True), ("adler-point", L.LAND, adler, True)]
        return dict(shapes=shapes, land_end=e[len(e) // 2], tip=(ax, ay), lead=lead, harbor_polys=hpolys)

    def lakefront_land(self):
        """Outlines of the lakefront land (pier, parks, island, causeway)."""
        return [pts for part in (self.pier, self.campus) for name, fill, pts, outer in part["shapes"] if outer]

    def place_airport(self, ap):
        L = self.L
        _, anchor = self.station_ref(ap["near"])
        ox, oy = anchor[0] + ap["dx"], anchor[1] + ap["dy"]
        k = L.RWY_SCALE
        rwys = []
        for name, cx, cy, hdg, ln in ap["runways"]:
            ux, uy = math.sin(math.radians(hdg)), -math.cos(math.radians(hdg))   # y south
            a = (ox + k * (cx - ux * ln / 2), oy + k * (cy - uy * ln / 2))
            b = (ox + k * (cx + ux * ln / 2), oy + k * (cy + uy * ln / 2))
            rwys.append((name, a, b, bar_poly(a, b, L.RWY_W)))
        term, _ = self.station_ref(ap["near"])
        return dict(ap, anchor=anchor, ox=ox, oy=oy, rwys=rwys, terminal=term, apron=self.apron(rwys, ap.get("apron_pad", L.APRON_PAD),
                                                                    ap.get("apron_r", L.APRON_R)))

    def apron(self, rwys, pad, radius):
        """Squircle behind a runway diagram: the runways' box plus `pad`
        (APRON_PAD, or the airport's apron_pad), corner radius APRON_R (or apron_r) x half
        the short side; grown until every runway end sits
        inside it (the eased corners cut in further than a round rect's)."""
        L = self.L
        pts = [q for r in rwys for q in r[3]]
        x0, y0, x1, y1 = G.bbox(pts)
        want = pad
        while True:
            box = (x0 - pad, y0 - pad, x1 + pad, y1 + pad)
            r = min(box[2] - box[0], box[3] - box[1]) / 2 * radius
            poly = squircle(*box, r, L.APRON_N)
            ring = poly + poly[:1]
            if all(G.inside(q, poly) and min(G.point_seg(q, ring[i], ring[i + 1]) for i in range(len(poly)))
                   >= want - 1 for q in pts):
                return poly
            pad += 0.5

    def place_hood(self, h):
        L = self.L
        _, anchor = self.station_ref(h["near"])
        x, y = anchor[0] + h.get("dx", 0), anchor[1] + h.get("dy", 0)
        if hoodmod is not None:
            poly = hoodmod.polygon(L, h)
        else:
            fs = L.HOOD_FONT_SIZE
            poly = G.text_poly(x, y + fs * 0.35, h["name"], fs, "middle", h.get("angle", 0),
                               spacing=L.HOOD_LETTER_SPACING)
        return dict(h, x=x, y=y, poly=poly)

    # ---- polygons by kind ------------------------------------------------
    def deco_polys(self, hoods=True):
        """(what, polygon) for every decoration that station labels must avoid."""
        out = []
        for lm in self.landmarks:
            out += [(f"landmark {lm['slug']}", p) for p in lm["icon_polys"] + lm["label_polys"]]
        out += self.lakefront_polys()
        for ap in self.airports:
            out += [(f"airport {ap['slug']}", r[3]) for r in ap["rwys"]]
            out.append((f"airport {ap['slug']} apron", ap["apron"]))
        if hoods:
            out += [(f"neighbourhood {h['name']}", h["poly"]) for h in self.hoods]
        return out

    def lakefront_polys(self):
        """(what, polygon) for the lakefront land and its labels; the land
        outlines are non-convex, which G.poly_poly handles (edges + containment)."""
        p, c = self.pier, self.campus
        out = [("lakefront navy-pier", q) for _, _, q, outer in p["shapes"] if outer]
        out += [("lakefront navy-pier", G.box_poly(*p["fbox"]))]
        out += [("lakefront navy-pier", q) for q in p["label_polys"]]
        out += [("lakefront museum-campus", q) for _, _, q, outer in c["shapes"] if outer]
        out += [("lakefront burnham-harbor", q) for q in c["harbor_polys"]]
        return out

    def fixed_polys(self):
        L = self.L
        out = mapdeco.fixed_text_polys(L, self.vb)[:len(L.LINE_NAMES)]   # line names
        minx, miny = self.vb[0], self.vb[1]
        tx, ty, tfs = L.TITLE
        out.append(G.text_poly(minx + tx, miny + ty, L.TITLE_PLAIN, tfs, spacing=1))
        sx, sy, sfs = L.SUBTITLE
        out.append(G.text_poly(minx + sx, miny + sy, L.SUBTITLE_PLAIN, sfs, spacing=2.4))
        tag = getattr(L, "TAGLINE", None)
        if tag:
            out.append(G.text_poly(minx + tag[0], miny + tag[1], tag[4], tag[2], spacing=2.4))
        lx, ly, lfs, _ = L.LAKE_TEXT
        out.append(G.text_poly(lx, ly, "LAKE MICHIGAN", lfs, spacing=3))
        out.append(G.box_poly(*BM.legend_box(L)))
        out.append(self.compass_box())
        return out

    def compass_box(self):
        cx, cy, n = self.L.COMPASS
        return G.box_poly(cx - n * 0.2, cy - n / 2 - 12, cx + n * 0.2, cy + n / 2)

    # ---- label flips -----------------------------------------------------
    def flip_labels(self):
        """Move a station label to the other side of its line when a landmark,
        runway or the pier sits on it and the other side is clear."""
        L = self.L
        flips = {}
        own = {f"airport {ap['slug']} apron": ap["terminal"] for ap in self.airports}
        deco_all = self.deco_polys(hoods=False)
        for m in sorted(self.used):
            deco = [(w, q) for w, q in deco_all if own.get(w) != m]
            poly = self.label_poly(m)
            if not any(G.poly_poly(poly, q) < GAP for _, q in deco):
                continue
            hint = self.labels[m][0]
            alt = L.FLIP.get(hint)
            if not alt:
                continue
            cand = self.label_poly(m, alt)
            others = [self.label_poly(o) for o in self.used if o != m]
            clear = (not any(G.poly_poly(cand, q) < GAP for _, q in deco) and
                     not any(G.poly_poly(cand, q) < GAP for q in others) and
                     not any(G.poly_poly(cand, q) < GAP for o, q in self.markers.items() if o != m) and
                     not any(G.poly_polyline(cand, pts) < hw + FLIP_LANE_GAP for pts, hw in self.lanes))
            if clear:
                self.labels[m] = (alt, self.labels[m][1])
                flips[m] = (hint, alt)
        return flips

    # ---- checks ----------------------------------------------------------
    def on_water(self, poly, gap=0.0):
        L = self.L
        land = self.lakefront_land() if hasattr(self, "campus") else []
        if any(G.inside(p, self.lake) and not any(G.inside(p, q) for q in land) for p in poly):
            return True
        if G.poly_polyline(poly, self.lake) < gap:
            return True
        return any(G.poly_polyline(poly, pts) < hw + gap for pts, hw in self.river)

    def mostly_on_water(self, poly):
        """A label row whose middle is on the lake or a river: drawn in the
        darker on-water ink (a row that only grazes the shore stays grey)."""
        x0, y0, x1, y1 = G.bbox(poly)
        c = ((x0 + x1) / 2, (y0 + y1) / 2)
        return G.inside(c, self.lake) or any(G.point_seg(c, a, b) < hw
                                                  for pts, hw in self.river for a, b in zip(pts, pts[1:]))

    def hits(self, poly, gap, skip_marker=None, lanes=True):
        """Names of the base map things `poly` comes within `gap` of."""
        bad = []
        labels = [self.label_poly(m) for m in self.used]
        if any(G.poly_poly(poly, q) < gap for q in labels):
            bad.append("station labels")
        if any(G.poly_poly(poly, q) < gap for m, q in self.markers.items() if m != skip_marker):
            bad.append("station markers")
        if lanes and any(G.poly_polyline(poly, pts) < hw + gap for pts, hw in self.lanes):
            bad.append("lanes")
        if any(G.poly_poly(poly, q) < gap for q in self.fixed_polys()):
            bad.append("titles/legend/compass")
        return bad

    def in_frame(self, poly):
        minx, miny, w, h = self.vb
        m = self.L.FRAME_MARGIN
        return all(minx + m <= x <= minx + w - m and miny + m <= y <= miny + h - m for x, y in poly)

    def check_lakefront(self, deco):
        """Pier and Museum Campus: grow out of the shore, reach the lake, keep
        off the river, the frame and everything else; the harbor label sits
        on open water."""
        out = []
        allowed = {"lakefront burnham-harbor"} | {f"landmark {slug}"
                                                  for slug in getattr(self.L, "LAKEFRONT_LANDMARKS", ())}
        for key, part in (("navy-pier", self.pier), ("museum-campus", self.campus)):
            if G.inside(part["land_end"], self.lake):
                out.append(f"lakefront {key}: land end {part['land_end']} is not on land")
            if not G.inside(part["tip"], self.lake):
                out.append(f"lakefront {key}: does not reach the lake")
            mine = [q for w, q in self.lakefront_polys() if w == f"lakefront {key}"]
            if key == "museum-campus":
                mine += self.campus["harbor_polys"]
            for poly in mine:
                bad = self.hits(poly, GAP)
                bad += sorted({w for w, q in deco if w != f"lakefront {key}" and G.poly_poly(poly, q) < GAP
                               and not (key == "museum-campus" and w in allowed)})
                if any(polyline_dist(poly + poly[:1], pts) < hw + GAP for pts, hw in self.river):
                    bad.append("river")
                if not self.in_frame(poly):
                    bad.append("frame")
                if bad:
                    out.append(f"lakefront {key} overlaps {bad}")
                    break
        land = self.lakefront_land()
        for poly in self.campus["harbor_polys"]:
            if not all(G.inside(v, self.lake) for v in poly):
                out.append("burnham harbor label: not on the water")
            if any(G.poly_poly(poly, q) < GAP for q in land) or G.poly_polyline(poly, self.lake) < GAP:
                out.append("burnham harbor label: touches land")
        return out

    def check(self):
        L, out = self.L, list(self.problems)
        deco = deco_all = self.deco_polys()
        if not getattr(L, "HOOD_CHECK_LANDMARKS", True):
            deco = [(w, q) for w, q in deco if not w.startswith("neighbourhood ")]
        on_lf = getattr(L, "LAKEFRONT_LANDMARKS", set())   # icons that may sit on the lakefront land
        for lm in self.landmarks:
            slug = lm["slug"]
            d = math.dist((lm["x"], lm["y"]), lm["anchor"])
            lim = lm.get("within", L.LM_WITHIN)
            if d > lim:
                out.append(f"landmark {slug}: {d:.0f} from {lm['near']} (limit {lim})")
            mine = lm["icon_polys"] + lm["label_polys"]
            for poly in mine:
                bad = self.hits(poly, GAP)
                bad += sorted({w for w, q in deco if w != f"landmark {slug}" and G.poly_poly(poly, q) < GAP
                               and not (slug in on_lf and w == "lakefront museum-campus")})
                if bad:
                    out.append(f"landmark {slug} overlaps {bad}")
                    break
            for poly in lm["icon_polys"]:
                if self.on_water(poly, GAP) and not lm.get("on_water"):
                    out.append(f"landmark {slug}: icon on the water")
            if not all(self.in_frame(p) for p in mine):
                out.append(f"landmark {slug}: outside the frame")
        out += self.check_lakefront(deco)
        for ap in self.airports:
            for name, a, b, poly in ap["rwys"]:
                bad = self.hits(poly, GAP)
                bad += sorted({w for w, q in deco if not w.startswith("airport ") and G.poly_poly(poly, q) < GAP})
                if self.on_water(poly, GAP):
                    bad.append("water")
                if not self.in_frame(poly):
                    bad.append("frame")
                if bad:
                    out.append(f"airport {ap['slug']} runway {name} overlaps {bad}")
            # The apron (light squircle) is part of the airport: under the
            # lines, so its own terminal station, label and line may cross it;
            # nothing else may.
            poly, term = ap["apron"], ap["terminal"]
            bad = []
            if any(G.poly_poly(poly, self.label_poly(m)) < GAP for m in self.used if m != term):
                bad.append("station labels")
            if any(G.poly_poly(poly, q) < GAP for m, q in self.markers.items() if m != term):
                bad.append("station markers")
            own_lines = set(self.line_pts[term])
            if any(G.poly_polyline(poly, pts) < hw + GAP for lid, pts, hw in self.lanes_by_line
                   if lid not in own_lines):
                bad.append("lanes")
            if any(G.poly_poly(poly, q) < GAP for q in self.fixed_polys()):
                bad.append("titles/legend/compass")
            bad += sorted({w for w, q in deco if not w.startswith("airport ") and G.poly_poly(poly, q) < GAP})
            if self.on_water(poly, GAP):
                bad.append("water")
            if not self.in_frame(poly):
                bad.append("frame")
            if bad:
                out.append(f"airport {ap['slug']} apron overlaps {bad}")
            d = math.dist((ap["ox"], ap["oy"]), ap["anchor"])
            if d > ap.get("within", 90):
                out.append(f"airport {ap['slug']}: {d:.0f} from {ap['near']}")
        for h in self.hoods:
            # Owner (2026-12-22): names are background, so they may sit behind
            # station labels, markers and lanes; only fixed text is checked.
            bad = [w for w in self.hits(h["poly"], HOOD_GAP, lanes=False)
                   if w not in ("station labels", "station markers")]
            if getattr(L, "HOOD_CHECK_LANDMARKS", True):
                bad += sorted({w for w, q in deco if not w.startswith("neighbourhood ")
                               and G.poly_poly(h["poly"], q) < HOOD_GAP})
            else:   # icons may sit on the faint wash, never runways or the pier
                bad += sorted({w for w, q in deco if w.startswith(("airport ", "lakefront "))
                               and G.poly_poly(h["poly"], q) < HOOD_GAP})
            bad += sorted({f"neighbourhood {o['name']}" for o in self.hoods
                           if o is not h and G.poly_poly(h["poly"], o["poly"]) < HOOD_GAP})
            if self.on_water(h["poly"]):
                bad.append("water")
            if not self.in_frame(h["poly"]):
                bad.append("frame")
            if bad:
                out.append(f"neighbourhood {h['name']!r} overlaps {bad}")
        # Line titles: on land, clear of station labels and decoration.
        names = mapdeco.fixed_text_polys(L, self.vb)[:len(L.LINE_NAMES)]
        labels = [self.label_poly(m) for m in self.used]
        for (lid, *_), poly in zip(L.LINE_NAMES, names):
            bad = []
            if self.on_water(poly, 1.0):
                bad.append("water")
            if any(G.poly_poly(poly, q) < GAP for q in labels):
                bad.append("station labels")
            bad += sorted({w for w, q in deco_all if G.poly_poly(poly, q) < GAP})
            if bad:
                out.append(f"line title {lid} overlaps {bad}")
        # Station labels: inside the frame, clear of each other's markers.
        for m in self.used:
            poly = self.label_poly(m)
            if not self.in_frame(poly):
                out.append(f"label {self.used[m]['name']}: outside the frame")
        return out

    # ---- drawing ---------------------------------------------------------
    def neighborhoods_svg(self):
        L, f = self.L, BM.f
        if hoodmod is not None:
            return hoodmod.svg_group(L, L.NEIGHBORHOODS)
        o = [f'<g id="neighborhoods" pointer-events="none" font-size="{f(L.HOOD_FONT_SIZE)}" '
             f'fill="{L.HOOD_FILL}" opacity="{L.HOOD_OPACITY}" letter-spacing="{f(L.HOOD_LETTER_SPACING)}" '
             f'text-anchor="middle">']
        fs = L.HOOD_FONT_SIZE
        for h in self.hoods:
            x, y = h["x"], h["y"] + fs * 0.35
            ang = h.get("angle", 0)
            rot = f' transform="rotate({f(ang)} {f(x)} {f(y)})"' if ang else ""
            o.append(f'<text x="{f(x)}" y="{f(y)}"{rot}>{BM.esc(h["name"])}</text>')
        o.append("</g>")
        return "\n".join(o)

    def _label(self, lx, ly, anchor, lead, rows, fill):
        L, f, esc = self.L, BM.f, BM.esc
        spans = "".join(f'<tspan x="{f(lx)}" dy="{f(lead)}">{esc(r)}</tspan>' if i else esc(r)
                        for i, r in enumerate(rows))
        a = f' text-anchor="{anchor}"' if anchor != "start" else ""
        return (f'<text x="{f(lx)}" y="{f(ly)}"{a} font-size="{f(L.LM_LABEL_FS)}" '
                f'font-weight="{L.LM_LABEL_WEIGHT}" fill="{fill}" '
                f'letter-spacing="{f(L.LM_LABEL_SPACING)}">{spans}</text>')

    def landmarks_svg(self):
        L, f, esc = self.L, BM.f, BM.esc
        o = [f'<g id="landmarks" pointer-events="none" color="{L.LM_INK}">']
        # Airports first (largest, quietest), then the pier, then icons.
        for ap in self.airports:
            o.append(f'<g id="lm-{ap["slug"]}" data-name="{esc(ap["name"])}" stroke="{L.RWY_INK}" '
                     f'stroke-width="{f(L.RWY_W)}" fill="none">')
            d = "M" + "L".join(f"{f(x)} {f(y)}" for x, y in ap["apron"]) + "Z"
            o.append(f'<path id="lm-{ap["slug"]}-apron" d="{d}" fill="{L.APRON_FILL}" stroke="none"/>')
            for name, a, b, _ in ap["rwys"]:
                o.append(f'<path id="lm-{ap["slug"]}-rwy-{name}" d="M{f(a[0])} {f(a[1])}L{f(b[0])} {f(b[1])}"/>')
            o.append("</g>")
        o.append(self.lakefront_svg())
        for lm in self.landmarks:
            o.append(f'<g id="lm-{lm["slug"]}" data-name="{esc(lm["label"].replace(chr(10), " "))}">')
            o.append(icon_svg(L, lm["kind"], lm["x"], lm["y"], lm["size"]))
            if lm["label_polys"]:
                wet = any(self.mostly_on_water(q) for q in lm["label_polys"])
                o.append(self._label(lm["lx"], lm["ly"], lm["la"], lm["lead"], lm["rows"],
                                     lm.get("label_color", L.LM_ON_WATER if wet else L.LM_LABEL)))
            o.append("</g>")
        o.append("</g>")
        return "\n".join(o)

    def lakefront_svg(self):
        """Navy Pier and the Museum Campus. Outlines first (twice the edge
        width, so only the outer half shows), then the fills over them; all
        clipped to the lake so each shape grows out of the shore."""
        L, f, esc = self.L, BM.f, BM.esc
        clip = "lm-lakefront-clip"
        o = [f'<clipPath id="{clip}"><path d="{BM.rounded(L.LAKE, L.LAKE_R, True)}"/></clipPath>']

        def shapes(key, part):
            # land-coloured fills are not clipped: their land end lies on the
            # mainland, so no seam shows at the shore; outlines and the
            # coloured parks/beaches are.
            g = [f'<g id="lm-{key}-land">',
                 f'<g fill="none" stroke="{L.LM_INK}" stroke-opacity=".5" stroke-width="{f(2 * L.LAKEFRONT_EDGE)}" '
                 f'stroke-linejoin="round" clip-path="url(#{clip})">']
            g += [f'<path d="{path_d(pts)}"/>' for _, _, pts, outer in part["shapes"] if outer]
            g.append("</g>")
            for name, fill, pts, _ in part["shapes"]:
                c = "" if fill == L.LAND else f' clip-path="url(#{clip})"'
                g.append(f'<path id="lm-{key}-{name}" d="{path_d(pts)}" fill="{fill}"{c}/>')
            g.append("</g>")
            return g

        p = self.pier
        o.append('<g id="lm-navy-pier" data-name="Navy Pier">')
        o += shapes("navy-pier", p)
        o.append(f'<g id="lm-navy-pier-ferris-wheel">{icon_svg(L, "ferris_wheel", p["fx"], p["fy"], p["fs"])}</g>')
        o.append(self._label(p["lx"], p["ly"], p["la"], 0, ["Navy Pier"], L.LM_LABEL))
        o.append("</g>")
        c, hb = self.campus, L.BURNHAM_HARBOR
        o.append('<g id="lm-museum-campus" data-name="Museum Campus">')
        o += shapes("museum-campus", c)
        spans = "".join(f'<tspan x="{f(hb["x"])}" dy="{f(c["lead"])}">{esc(r)}</tspan>' if i else esc(r)
                        for i, r in enumerate(hb["text"]))
        o.append(f'<text id="lm-burnham-harbor" data-name="Burnham Harbor" x="{f(hb["x"])}" y="{f(hb["y"])}" '
                 f'text-anchor="middle" font-size="{f(hb["fs"])}" fill="{hb["fill"]}" '
                 f'fill-opacity="{hb["opacity"]}" letter-spacing="{f(hb["spacing"])}">{spans}</text>')
        o.append("</g>")
        return "\n".join(o)

    def compass_svg(self):
        L, f = self.L, BM.f
        cx, cy, n = L.COMPASS
        ink, h, w = L.COMPASS_INK, n / 2, n * 0.16
        return "\n".join([
            f'<g id="compass" pointer-events="none" transform="translate({f(cx)} {f(cy)})" fill="{ink}" '
            f'stroke="{ink}" stroke-width=".9" stroke-linejoin="round">',
            f'<path d="M0 {f(-h)}L{f(w)} 0H{f(-w)}Z"/>',
            f'<path d="M0 {f(h)}L{f(w)} 0H{f(-w)}Z" fill="none"/>',
            f'<text y="{f(-h - 4)}" text-anchor="middle" font-size="10" font-weight="500" stroke="none" '
            f'letter-spacing=".5">N</text>',
            "</g>"])
