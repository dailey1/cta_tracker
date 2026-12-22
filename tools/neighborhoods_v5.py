"""Map v5: faint neighbourhood names (decorative).

Big, widely tracked, very faint capitals in the open land beside the lines,
so a viewer can tell which neighbourhoods each line runs through without the
names competing with station labels. The map is a schematic, so every name
is placed relative to a station of that neighbourhood ("Name|Line", the same
reference convention as layout_v4.at / mapdeco), never by true coordinates:
if the layout moves a station, its neighbourhood name moves with it.

Each entry's anchor + (dx, dy) is the visual centre of the name. Every name
is horizontal (owner, 2026-12-22: no vertical or diagonal names); a "\n" in
a two-word name wraps it onto two centred lines so it fills a compact block
rather than a long strip. `size` (and, rarely, `spacing`) override HOOD_FONT_SIZE and
HOOD_LETTER_SPACING where the open space is tight.
`optional=True` marks a name the base map may already draw itself
(THE LOOP); `svg_group(..., include_optional=False)` leaves it out.

    python3 tools/neighborhoods_v5.py --check [--layout N]
    python3 tools/neighborhoods_v5.py --preview in.svg out.svg [--layout N] [--no-optional]

--check resolves every anchor against the layout and reports approximate
overlaps with station labels and markers, line lanes, the river, the lake,
fixed text (title, line names, legend), landmarks and the other names.
--preview inserts the names into an existing map SVG (just after the water
group, so they sit under the lines and labels) and drops any #streets /
#streetnames groups. Standard library only; uses build_map, mapdeco and
mapgeom read-only.
"""
import argparse
import importlib
import math
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

# --------------------------------------------------------------------------
# Style
# --------------------------------------------------------------------------
HOOD_FONT_SIZE = 18          # map units; station labels are 9.5
HOOD_FILL = "#3E4C59"        # slate: reads as a cool grey wash on the #F6F4EF land
HOOD_OPACITY = 0.11          # a touch lower: the heavier face carries more ink
HOOD_LETTER_SPACING = 2.4    # map units: the heavy face is wider, so tracking is tighter (same total width)
HOOD_WEIGHT = "800"          # heavier than station names (owner, 2026-12-22)
HOOD_FONT_FAMILY = "'Avenir Next', Futura, 'Trebuchet MS', sans-serif"  # a different face from the station labels
HOOD_CAP_W = 0.74            # rough heavy Avenir capital advance, em (for the checks; generous)
HOOD_CAP_H = 0.72            # cap height, em
HOOD_LINE_HEIGHT = 1.0       # wrapped names: baseline to baseline, em (cap height + a 0.28 em gap)

# name: display case (the map renders it uppercase)
# near: "Station|Line" anchor; dx, dy: offset to the name's visual centre
NEIGHBORHOODS = [
    # ---- north: Yellow, Purple, Red ------------------------------------
    dict(name="Skokie", near="Dempster-Skokie|Y", dx=-80, dy=-42),
    dict(name="Evanston", near="Davis|P", dx=-82, dy=-24),
    dict(name="Rogers\nPark", near="Howard|Red", dx=-64, dy=13, size=12, spacing=1),
    dict(name="Edgewater", near="Thorndale|Red", dx=-57, dy=-22, size=11, spacing=0.8),
    dict(name="Uptown", near="Wilson|Red", dx=-60, dy=-11, size=13, spacing=1.2),
    dict(name="Lakeview", near="Belmont|Red", dx=66, dy=18, size=16),
    dict(name="Lincoln\nPark", near="Fullerton|Red", dx=150, dy=43, size=12, spacing=1),
    # ---- northwest: Brown, Blue (O'Hare) --------------------------------
    dict(name="Albany\nPark", near="Kedzie|Brn", dx=-68, dy=-53, size=16),
    dict(name="Norwood\nPark", near="Harlem|N|Blue", dx=-20, dy=55, size=16),
    # Owner (2026-12-22): keep names that repeat a station name too; the
    # faint heavy face reads as a different layer from the station label.
    dict(name="Rosemont", near="Rosemont|Blue", dx=0, dy=48, size=15),
    dict(name="Jefferson\nPark", near="Jefferson Park|Blue", dx=25, dy=80, size=14),
    dict(name="Avondale", near="Irving Park|Blue", dx=-10, dy=65, size=16),
    dict(name="Logan\nSquare", near="California|Blue", dx=-80, dy=30, size=16),
    dict(name="Wicker\nPark", near="Division|Blue", dx=-85, dy=15, size=16),
    # ---- west: Green (Lake), Blue (Forest Park), Pink --------------------
    dict(name="Oak\nPark", near="Oak Park|G", dx=-30, dy=58),
    dict(name="Austin", near="Austin|G", dx=20, dy=90),
    dict(name="Garfield\nPark", near="Conservatory|G", dx=-5, dy=109),
    dict(name="West\nLoop", near="Morgan|G", dx=-32, dy=95, size=14),
    dict(name="Forest\nPark", near="Forest Park|Blue", dx=-90, dy=72, size=16),
    dict(name="Cicero", near="54th/Cermak|Pink", dx=-10, dy=72, size=16),
    dict(name="Little\nVillage", near="Central Park|Pink", dx=10, dy=62, size=16),
    dict(name="Pilsen", near="18th|Pink", dx=32, dy=27, size=13, spacing=1.6),
    # ---- south: Orange, Red, Green --------------------------------------
    dict(name="Bridgeport", near="Halsted|Org", dx=-25, dy=74, size=16),
    dict(name="Bronzeville", near="47th|G", dx=45, dy=-27, size=12, spacing=1),
    dict(name="Englewood", near="Ashland/63rd|G", dx=-25, dy=45, size=15),
    dict(name="Chinatown", near="Cermak-Chinatown|Red", dx=-50, dy=2, size=12, spacing=1.2),
    dict(name="Chatham", near="87th|Red", dx=73, dy=44, size=16),
    dict(name="Woodlawn", near="Cottage Grove|G", dx=-10, dy=55, size=16),
    # ---- the Loop: the base map may letter it itself --------------------
    dict(name="The\nLoop", near="Washington/Wabash|G", dx=38, dy=89, size=14, optional=True),
]


# --------------------------------------------------------------------------
# Geometry and drawing
# --------------------------------------------------------------------------
def _f(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;").replace('"', "&quot;")


def size_of(h):
    return h.get("size") or HOOD_FONT_SIZE


def centre(L, h):
    """Visual centre (x, y) of a name: its anchor station plus (dx, dy)."""
    x, y = L.at(h["near"])
    return x + h.get("dx", 0), y + h.get("dy", 0)


def spacing_of(h):
    return h.get("spacing", HOOD_LETTER_SPACING)


def lines_of(h):
    """The name's lines: a "\\n" in the name wraps it (two-word names)."""
    return h["name"].split("\n")


def lead_of(h):
    """Baseline-to-baseline distance between wrapped lines."""
    return size_of(h) * HOOD_LINE_HEIGHT


def line_width(h, text):
    fs, ls = size_of(h), spacing_of(h)
    return len(text) * (fs * HOOD_CAP_W + ls) - ls


def text_width(h):
    """Width of the widest line."""
    return max(line_width(h, t) for t in lines_of(h))


def text_height(h):
    """Cap top of the first line to the baseline of the last."""
    return size_of(h) * HOOD_CAP_H + (len(lines_of(h)) - 1) * lead_of(h)


def polygon(L, h, pad=0.0):
    """Approximate box of the capitals (all lines), for checks. Names are
    always horizontal (owner, 2026-12-22), so this is an upright rectangle."""
    import mapgeom as G
    if h.get("angle"):
        raise ValueError(f"{h['name']!r}: neighbourhood names are horizontal; drop angle")
    cx, cy = centre(L, h)
    w, ch = text_width(h), text_height(h)
    return G.box_poly(cx - w / 2, cy - ch / 2, cx + w / 2, cy + ch / 2, pad)


def text_svg(L, h):
    """One <text>, one line per <tspan>: the block of lines is centred on
    centre(); each baseline sits a cap height below its line's top."""
    cx, cy = centre(L, h)
    fs = size_of(h)
    rows = lines_of(h)
    by = cy - text_height(h) / 2 + fs * HOOD_CAP_H
    # SVG letter-spacing also trails the last glyph: shift left by half of it
    x = cx + spacing_of(h) / 2
    attrs = f'x="{_f(x)}" y="{_f(by)}"'
    if h.get("size"):
        attrs += f' font-size="{_f(fs)}"'
    if "spacing" in h:
        attrs += f' letter-spacing="{_f(h["spacing"])}"'
    if len(rows) == 1:
        return f'<text {attrs}>{_esc(rows[0].upper())}</text>'
    spans = "".join(f'<tspan x="{_f(x)}" dy="{_f(lead_of(h))}">{_esc(r.upper())}</tspan>' if i
                    else f'<tspan x="{_f(x)}">{_esc(r.upper())}</tspan>'
                    for i, r in enumerate(rows))
    return f'<text {attrs}>{spans}</text>'


def svg_group(L, hoods=None, include_optional=True):
    """<g id="neighborhoods">: inert (pointer-events none), no classes or page
    hooks; draw it after the water and before the lines."""
    hoods = NEIGHBORHOODS if hoods is None else hoods
    o = [f'<g id="neighborhoods" pointer-events="none" font-size="{_f(HOOD_FONT_SIZE)}" '
         f'font-family="{HOOD_FONT_FAMILY}" font-weight="{HOOD_WEIGHT}" fill="{HOOD_FILL}" fill-opacity="{HOOD_OPACITY}" '
         f'letter-spacing="{_f(HOOD_LETTER_SPACING)}" text-anchor="middle">']
    o += [text_svg(L, h) for h in hoods if include_optional or not h.get("optional")]
    o.append("</g>")
    return "\n".join(o)


# --------------------------------------------------------------------------
# Checks
# --------------------------------------------------------------------------
# Owner (2026-12-22): names live in the background, so they may sit behind
# station labels, markers and train lines (faint, drawn underneath). They
# must still stay off the water, fixed text, landmarks and each other.
GAPS = dict(labels=-math.inf, markers=-math.inf, lanes=-math.inf, river=2, lake=3, fixed=4, landmarks=3, hoods=8)


def check(L, include_optional=True):
    """[(name, problem)] for every name that misses its anchor or crowds
    something. Approximate: text boxes are estimates."""
    import build_map as BM
    import mapdeco as D
    import mapgeom as G
    _, used, line_pts, labels, art, _, _ = BM.build(L)
    vb = BM.viewbox(L, line_pts, labels, used)
    lab = D.station_label_polys(L, used, line_pts, labels)
    mk = [G.box_poly(*BM.station_box(L, line_pts[m])) for m in used]
    half = L.LANE + L.LANE_W / 2
    lanes = [(pts + pts[:1] if closed else pts, half) for lid in art for pts, closed, _ in art[lid]]
    river = [(r, L.RIVER_W / 2) for r in getattr(L, "RIVER", [])]
    fixed = D.fixed_text_polys(L, vb)
    lms = [p for lm in getattr(L, "LANDMARKS", []) for p in D.landmark(L, lm)[1]]
    frame = None
    if getattr(L, "DECO", None) == "v5":
        # Map v5 draws its own decoration: names keep off the runways, the
        # lakefront land and landmark labels always, off landmark icons only
        # if the layout asks (owner: icons may sit on the faint wash), and
        # inside the drawing frame. Same rules as the strict build.
        import mapdeco_v5 as D5
        deco = D5.Deco5(L, vb, BM.load_stations(), used, line_pts, labels, art)
        icons_too = getattr(L, "HOOD_CHECK_LANDMARKS", True)
        lms += [q for what, q in deco.deco_polys(hoods=False)
                if icons_too or what.startswith(("airport ", "lakefront "))]
        lms += [q for lm in deco.landmarks for q in lm["label_polys"]]
        frame = deco.in_frame
    lake = getattr(L, "LAKE", None)
    out, placed = [], []
    minx, miny, w, h_ = vb
    for h in NEIGHBORHOODS:
        if h.get("optional") and not include_optional:
            continue
        try:
            poly = polygon(L, h)
        except ValueError as e:
            out.append((h["name"].replace("\n", " "), f"anchor: {e}"))
            continue
        bad = []
        for key, polys in (("labels", lab), ("markers", mk), ("fixed", fixed), ("landmarks", lms)):
            d = min((G.poly_poly(poly, q) for q in polys), default=math.inf)
            if d < GAPS[key]:
                bad.append(f"{key} ({d:.1f})")
        for key, bands in (("lanes", lanes), ("river", river)):
            d = min((G.poly_polyline(poly, p) - hw for p, hw in bands), default=math.inf)
            if d < GAPS[key]:
                bad.append(f"{key} ({max(d, 0):.1f})")
        if lake:
            if any(G.inside(p, lake) for p in poly):
                bad.append("in the lake")
            else:
                d = min(G.seg_seg(a, b, c, e) for a, b in G.edges(poly) for c, e in G.edges(lake))
                if d < GAPS["lake"]:
                    bad.append(f"lake ({d:.1f})")
        for nm, q in placed:
            d = G.poly_poly(poly, q)
            if d < GAPS["hoods"]:
                bad.append(f"name {nm} ({d:.1f})")
        if any(not (minx < p[0] < minx + w and miny < p[1] < miny + h_) for p in poly):
            bad.append("outside the viewBox")
        elif frame and not frame(poly):
            bad.append("outside the frame")
        if bad:
            out.append((h["name"].replace("\n", " "), ", ".join(bad)))
        placed.append((h["name"].replace("\n", " "), poly))
    return out


# --------------------------------------------------------------------------
# Preview
# --------------------------------------------------------------------------
def _drop_group(s, gid):
    m = re.search(rf'<g id="{gid}"', s)
    if not m:
        return s
    depth, i = 0, m.start()
    for t in re.finditer(r"<g[\s>]|</g>", s[i:]):
        depth += 1 if t.group().startswith("<g") else -1
        if depth == 0:
            return s[:i] + s[i + t.end():].lstrip("\n")
    return s


def _group_end(s, gid):
    m = re.search(rf'<g id="{gid}"', s)
    if not m:
        return None
    depth, i = 0, m.start()
    for t in re.finditer(r"<g[\s>]|</g>", s[i:]):
        depth += 1 if t.group().startswith("<g") else -1
        if depth == 0:
            return i + t.end()
    return None


def preview(L, src, dst, include_optional=True):
    s = open(src).read()
    for gid in ("streets", "streetnames", "neighborhoods"):
        s = _drop_group(s, gid)
    at = _group_end(s, "water") or s.index('<g id="lines"')
    s = s[:at] + "\n" + svg_group(L, include_optional=include_optional) + "\n" + s[at:].lstrip("\n")
    with open(dst, "w") as fh:
        fh.write(s)
    print("wrote", dst)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--layout", type=int, default=5, help="layout_vN to resolve anchors against (default 5)")
    ap.add_argument("--check", action="store_true")
    ap.add_argument("--preview", nargs=2, metavar=("IN_SVG", "OUT_SVG"))
    ap.add_argument("--no-optional", action="store_true", help="leave out optional names (THE LOOP)")
    args = ap.parse_args()
    L = importlib.import_module(f"layout_v{args.layout}")
    if args.preview:
        preview(L, args.preview[0], args.preview[1], not args.no_optional)
    if args.check or not args.preview:
        problems = check(L, not args.no_optional)
        for nm, p in problems:
            print(f"neighborhoods: {nm}: {p}")
        n = sum(1 for h in NEIGHBORHOODS if not h.get("optional") or not args.no_optional)
        print(f"neighborhoods: {n} names, {len(problems)} with problems")
        sys.exit(1 if problems else 0)


if __name__ == "__main__":
    main()
