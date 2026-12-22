#!/usr/bin/env python3
"""Build the schematic 'L' network: one source of truth for the map and core.

Inputs:  data/cta_l_stops.json  (City of Chicago open data: ids, names, lat/lon)
         tools/layout_v<N>.py    (map x/y, bends, label hints, palette);
                                 v5 (default for --version 5+) is served,
                                 v1-v4 are earlier drafts
         tools/mapdeco.py        (map v4: streets, expressways, landmarks)
         tools/mapdeco_v5.py     (map v5: landmarks, runways, neighbourhoods,
                                 compass, label flips)
                                 Decoration checks fail the build (v4+),
                                 --lenient for drafts.
Outputs: data/network.json                (human-readable dump)        } served version
         crates/core/src/network_gen.rs   (static tables for core)     } only (SERVED_VERSION,
         crates/app/web/map.svg           (served by the app)          } or --serve / --out)
         artifacts/map_v<N>.svg           (review copy)
         artifacts/map_v<N>_preview.svg   (review copy with demo trains)

Rebuilding an older draft (--version 1-4) only rewrites its artifacts, so
it can't replace the served map or core's tables by accident.

Standard library only. Run from the repo root:
    python3 tools/build_map.py --version 5
"""
import argparse
import importlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# mapdeco (streets and landmarks) calls back into this module by name, also
# when it runs as a script.
sys.modules.setdefault("build_map", sys.modules[__name__])
import mapgeom as G  # noqa: E402  (sibling module)
import mapdeco  # noqa: E402  (sibling module)
import mapdeco_v5  # noqa: E402  (sibling module)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# --------------------------------------------------------------------------
# Lines. `route` is the CTA Train Tracker route code (positions `rt=` / the
# `@name` in responses, lower-cased). `flag` is the open-data column.
# --------------------------------------------------------------------------
LINES = [
    # id,     name,     color,     route,  flag
    ("Red",    "Red",    "#C60C30", "red",  "red"),
    ("Blue",   "Blue",   "#00A1DE", "blue", "blue"),
    ("Brn",    "Brown",  "#62361B", "brn",  "brn"),
    ("G",      "Green",  "#009B3A", "g",    "g"),
    ("Org",    "Orange", "#F9461C", "org",  "o"),
    ("P",      "Purple", "#522398", "p",    "p"),
    ("Pink",   "Pink",   "#E27EA6", "pink", "pnk"),
    ("Y",      "Yellow", "#F9E300", "y",    "y"),
]
LINE_BY_ID = {l[0]: l for l in LINES}

# Display-name overrides (data keeps the official name).
SHORT = {
    "Harold Washington Library-State/Van Buren": "Library",
    "Illinois Medical District": "Medical District",
    "Cermak-McCormick Place": "Cermak-McCormick Pl.",
}

# Disambiguation for names that occur more than once on the same line, or
# whose plain name is shared by different stations on different lines.
#   "Name|<line id>" -> that line's station
#   "Name|N"/"S"/"E"/"W" -> extreme by latitude/longitude among candidates
#   "Name|BP" -> the station served by Brown+Purple
#   "Name|G" for Green/Pink shared ones -> resolved with the Green flag
LINE_TAGS = {"Red", "Blue", "Brn", "G", "Org", "P", "Pink", "Y"}


# --------------------------------------------------------------------------
# Open data
# --------------------------------------------------------------------------
def load_stations():
    with open(os.path.join(ROOT, "data", "cta_l_stops.json")) as f:
        stops = json.load(f)["stops"]
    st = {}
    for r in stops:
        m = int(r["map_id"])
        e = st.setdefault(m, {"map_id": m, "name": r["station_name"],
                              "lat": [], "lon": [], "flags": set()})
        e["lat"].append(float(r["lat"]))
        e["lon"].append(float(r["lon"]))
        for flag in ("red", "blue", "g", "brn", "p", "y", "pnk", "o"):
            if r.get(flag):
                e["flags"].add(flag)
    for e in st.values():
        e["lat"] = round(sum(e["lat"]) / len(e["lat"]), 6)
        e["lon"] = round(sum(e["lon"]) / len(e["lon"]), 6)
    return st


def resolve(stations, line, name):
    base, _, tag = name.partition("|")
    flag = LINE_BY_ID[line][4]
    if tag == "BP":
        cands = [e for e in stations.values() if e["name"] == base
                 and "brn" in e["flags"] and "p" in e["flags"]]
    elif tag in LINE_TAGS:
        f2 = LINE_BY_ID[tag][4]
        cands = [e for e in stations.values() if e["name"] == base and f2 in e["flags"]]
    else:
        cands = [e for e in stations.values() if e["name"] == base and flag in e["flags"]]
        if not cands:  # e.g. Purple Express stops not flagged 'p' in open data
            cands = [e for e in stations.values() if e["name"] == base]
    if tag in ("N", "S", "E", "W") and len(cands) > 1:
        key = {"N": lambda e: -e["lat"], "S": lambda e: e["lat"],
               "E": lambda e: -e["lon"], "W": lambda e: e["lon"]}[tag]
        cands = sorted(cands, key=key)[:1]
    if len(cands) != 1:
        sys.exit(f"build_map: cannot resolve {name!r} on {line}: "
                 f"{[(c['map_id'], c['name']) for c in cands]}")
    return cands[0]


# --------------------------------------------------------------------------
# Geometry
# --------------------------------------------------------------------------
def dedupe(pts):
    out = []
    for p in pts:
        if not out or (abs(out[-1][0] - p[0]) > 1e-6 or abs(out[-1][1] - p[1]) > 1e-6):
            out.append(p)
    return out


def check_angles(pts, closed, what):
    n = len(pts)
    rng = range(n if closed else n - 1)
    for i in rng:
        a, b = pts[i], pts[(i + 1) % n]
        dx, dy = b[0] - a[0], b[1] - a[1]
        if abs(dx) > 1e-6 and abs(dy) > 1e-6 and abs(abs(dx) - abs(dy)) > 0.6:
            sys.exit(f"build_map: {what}: run {a}->{b} is not 0/45/90 degrees")


def normal(a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l = math.hypot(dx, dy)
    return (-dy / l, dx / l)   # right-hand side in SVG (y down)


def offset(pts, d, closed=False):
    """Offset a polyline by d to the right of travel, with miter joins."""
    n = len(pts)
    out = []
    for i in range(n):
        if not closed and i == 0:
            nx, ny = normal(pts[0], pts[1])
        elif not closed and i == n - 1:
            nx, ny = normal(pts[-2], pts[-1])
        else:
            n1 = normal(pts[i - 1], pts[i])
            n2 = normal(pts[i], pts[(i + 1) % n])
            dot = n1[0] * n2[0] + n1[1] * n2[1]
            nx, ny = (n1[0] + n2[0]) / (1 + dot), (n1[1] + n2[1]) / (1 + dot)
        out.append((pts[i][0] + nx * d, pts[i][1] + ny * d))
    return out


def f(v):
    s = f"{v:.2f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def rounded(pts, r, closed=False):
    """SVG path data with rounded bends."""
    n = len(pts)
    if n < 2:
        return ""

    def corner(i):
        p, v, q = pts[(i - 1) % n], pts[i], pts[(i + 1) % n]
        d1, d2 = math.dist(p, v), math.dist(v, q)
        ux, uy = (p[0] - v[0]) / d1, (p[1] - v[1]) / d1
        wx, wy = (q[0] - v[0]) / d2, (q[1] - v[1]) / d2
        if abs(ux * wy - uy * wx) < 1e-6:   # straight through
            return None
        rr = min(r, d1 / 2, d2 / 2)
        return (v[0] + ux * rr, v[1] + uy * rr), v, (v[0] + wx * rr, v[1] + wy * rr)

    if closed:
        c0 = corner(0)
        start = c0[2] if c0 else pts[0]
        d = [f"M{f(start[0])} {f(start[1])}"]
        for i in list(range(1, n)) + [0]:
            c = corner(i)
            if c:
                a, v, b = c
                d.append(f"L{f(a[0])} {f(a[1])}Q{f(v[0])} {f(v[1])} {f(b[0])} {f(b[1])}")
            else:
                d.append(f"L{f(pts[i][0])} {f(pts[i][1])}")
        d.append("Z")
        return "".join(d)
    d = [f"M{f(pts[0][0])} {f(pts[0][1])}"]
    for i in range(1, n - 1):
        c = corner(i)
        if c:
            a, v, b = c
            d.append(f"L{f(a[0])} {f(a[1])}Q{f(v[0])} {f(v[1])} {f(b[0])} {f(b[1])}")
        else:
            d.append(f"L{f(pts[i][0])} {f(pts[i][1])}")
    d.append(f"L{f(pts[-1][0])} {f(pts[-1][1])}")
    return "".join(d)


def along(pts, t):
    """Point at fraction t of a polyline's length (for demo trains)."""
    segs = [math.dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    goal = t * sum(segs)
    for i, s in enumerate(segs):
        if goal <= s or i == len(segs) - 1:
            u = 0 if s == 0 else min(1, goal / s)
            return (pts[i][0] + (pts[i + 1][0] - pts[i][0]) * u,
                    pts[i][1] + (pts[i + 1][1] - pts[i][1]) * u)
        goal -= s
    return pts[-1]


# --------------------------------------------------------------------------
# Build the network model
# --------------------------------------------------------------------------
def build(L):
    stations = load_stations()
    used = {}        # map_id -> station record
    line_pts = {}    # map_id -> {line: (x, y)}
    labels = {}      # map_id -> (hint, size)
    art = {}         # line -> [(pts, closed)]
    segments = {}    # (line, a, b) -> pts (a<b)
    seg_cls = {}     # (line, a, b) -> extra class from the layout path(s), e.g. "pexp"

    for lid, *_ in LINES:
        edges = []   # (key_u, key_v, pts, cls)
        art[lid] = []
        for pth in L.LAYOUT[lid]:
            pts, keys = [], []
            for node in pth["nodes"]:
                pt = (node["x"], node["y"])
                if node["k"] == "s":
                    e = resolve(stations, lid, node["name"])
                    m = e["map_id"]
                    used[m] = e
                    prev = line_pts.setdefault(m, {}).get(lid)
                    if prev and prev != pt:
                        sys.exit(f"build_map: {lid} {e['name']} placed twice: {prev} vs {pt}")
                    line_pts[m][lid] = pt
                    hint = node["lab"] or L.LOOP_LABELS.get(e["name"])
                    if hint and m not in labels:
                        labels[m] = (hint, node["size"])
                    keys.append((len(pts), ("s", m)))
                elif node["k"] == "j":
                    keys.append((len(pts), ("j", node["id"])))
                pts.append(pt)
            if L.CHECK_ANGLES:
                check_angles(dedupe(pts), pth["closed"], f"{lid} path")
            cls = pth.get("cls")
            art[lid].append((dedupe(pts), pth["closed"], cls))
            for (i, u), (j, v) in zip(keys, keys[1:]):
                edges.append((u, v, pts[i:j + 1], cls))
            if pth["closed"]:
                (i, u), (j, v) = keys[-1], keys[0]
                edges.append((u, v, pts[i:] + pts[:j + 1], cls))
        # station-to-station segments, walking through junctions
        adj = {}
        for u, v, p, c in edges:
            adj.setdefault(u, []).append((v, p, c))
            adj.setdefault(v, []).append((u, list(reversed(p)), c))

        def walk(node, geom, seen, classes):
            for nxt, p, c in adj.get(node, []):
                if nxt in seen:
                    continue
                g = geom + p[1:] if geom else list(p)
                cs = classes + [c]
                if nxt[0] == "s":
                    yield nxt[1], g, cs
                else:
                    yield from walk(nxt, g, seen | {nxt}, cs)

        for node in list(adj):
            if node[0] != "s":
                continue
            for other, g, cs in walk(node, [], {node}, []):
                a, b = node[1], other
                if a == b:
                    continue
                key = (lid, min(a, b), max(a, b))
                if key not in segments:
                    segments[key] = dedupe(g if a < b else list(reversed(g)))
                    # a segment takes a class only if every piece of it has it
                    if cs and cs[0] and all(c == cs[0] for c in cs):
                        seg_cls[key] = cs[0]

    for m in used:
        if m not in labels:
            labels[m] = ("r", None)
    for ref, hint in getattr(L, "LABEL_SIDE", {}).items():   # map v5: either side of the line
        line, name = L.node(ref)
        m = resolve(stations, line, name)["map_id"]
        labels[m] = (hint, labels[m][1])
    return stations, used, line_pts, labels, art, segments, seg_cls


# --------------------------------------------------------------------------
# SVG
# --------------------------------------------------------------------------

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;").replace('"', "&quot;")


def text_box(x, y, text, fs, anchor="start", rot=0):
    """Rough bounding box (x0, y0, x1, y1) of a text run; good enough for fitting."""
    w, h = len(text) * fs * 0.56, fs
    if rot:   # -45 degrees, about (x, y)
        k = math.sqrt(0.5)
        if anchor == "end":
            ex, ey = x - w * k, y + w * k
        else:
            ex, ey = x + w * k, y - w * k
        return min(x, ex) - h, min(y, ey) - h, max(x, ex) + h, max(y, ey) + h
    x0 = {"start": x, "middle": x - w / 2, "end": x - w}[anchor]
    return x0, y - h, x0 + w, y + h * 0.3


def label_box(L, hint, box, text, fs):
    x, y, anchor, angle = label_pos(L, hint, box)
    return text_box(x, y, text, fs, anchor, rot=angle)


def content_box(L, used, line_pts, labels):
    """Bounding box of every station, station label and line name."""
    boxes = [station_box(L, line_pts[m]) for m in used]
    short = dict(SHORT, **getattr(L, "SHORT", {}))
    for m in used:
        hint, size = labels[m]
        boxes.append(label_box(L, hint, station_box(L, line_pts[m]),
                               short.get(used[m]["name"], used[m]["name"]), size or L.LABEL_FS))
    for lid, x, y, anchor in L.LINE_NAMES:
        boxes.append(text_box(x, y, LINE_BY_ID[lid][1] + " Line", L.LNAME_FS, anchor))
    lx, ly, lfs, _ = L.LAKE_TEXT
    x0, y0, x1, y1 = text_box(lx, ly, "LAKE MICHIGAN", lfs)
    boxes.append((x0, y0, x1 + 13 * 3, y1))        # letter-spacing 3
    if getattr(L, "LEGEND", None):
        boxes.append(legend_box(L))
    for lm in getattr(L, "LANDMARKS", []):          # map v4+
        boxes.extend(G.bbox(poly) for poly in mapdeco.landmark(L, lm)[1])
    return (min(b[0] for b in boxes), min(b[1] for b in boxes),
            max(b[2] for b in boxes), max(b[3] for b in boxes))


def viewbox(L, line_pts, labels=None, used=None):
    if getattr(L, "VIEWBOX", None):
        return L.VIEWBOX
    if getattr(L, "VIEW_MARGIN", None) is not None:
        # Fit around stations, labels and line names, then a margin on all
        # four sides, then widen (or heighten) to the target aspect ratio.
        x0, y0, x1, y1 = content_box(L, used, line_pts, labels)
        m = L.VIEW_MARGIN
        x0, y0, x1, y1 = x0 - m, y0 - m, x1 + m, y1 + m
        w, h = x1 - x0, y1 - y0
        aspect = getattr(L, "VIEW_ASPECT", w / h)
        if w / h < aspect:
            grow = h * aspect - w
            x0, w = x0 - grow / 2, w + grow
        else:
            grow = w / aspect - h
            y0, h = y0 - grow / 2, h + grow
        return round(x0), round(y0), round(w), round(h)
    xs = [p[0] for d in line_pts.values() for p in d.values()]
    ys = [p[1] for d in line_pts.values() for p in d.values()]
    pl, pr, pt, pb = L.VIEW_PAD
    minx, maxx, miny, maxy = min(xs) - pl, max(xs) + pr, min(ys) - pt, max(ys) + pb
    return minx, miny, maxx - minx, maxy - miny


def label_pos(L, hint, box, nudge=(0, 0)):
    """(x, y, anchor, angle) of a label next to a station box (x0, y0, x1, y1).
    The one place label geometry lives: label_attrs writes it as SVG, the
    viewBox fit and the decoration placer (mapdeco) measure it."""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2 + nudge[0], (y0 + y1) / 2 + nudge[1]
    x0, x1, y0, y1 = x0 + nudge[0], x1 + nudge[0], y0 + nudge[1], y1 + nudge[1]
    g = getattr(L, "LABEL_GAP", 4)
    base = getattr(L, "LABEL_BASE", 2.8)      # baseline drop to centre text
    below = getattr(L, "LABEL_BELOW", 10)
    if hint == "r":
        return x1 + g, cy + base, "start", 0
    if hint == "l":
        return x0 - g, cy + base, "end", 0
    if hint == "t":
        return cx, y0 - g, "middle", 0
    if hint == "b":
        return cx, y1 + below, "middle", 0
    if hint == "u":
        return cx + 3, y0 - 3, "start", -45
    if hint == "d":
        return cx - 3, y1 + 3, "end", -45
    sys.exit(f"build_map: bad label hint {hint!r}")


def label_attrs(L, hint, box, nudge=(0, 0)):
    """SVG text attributes for a label next to a station box."""
    x, y, anchor, angle = label_pos(L, hint, box, nudge)
    a = f'x="{f(x)}" y="{f(y)}"'
    if anchor != "start":
        a += f' text-anchor="{anchor}"'
    if angle:
        a += f' transform="rotate({angle} {f(x)} {f(y)})"'
    return a


def svg(L, version, used, line_pts, labels, art, segments, seg_cls=None, demo=False, deco=None):
    seg_cls = seg_cls or {}
    minx, miny, w, h = viewbox(L, line_pts, labels, used)
    v5 = getattr(L, "DECO", None) == "v5"
    if deco is None and v5:
        deco = mapdeco_v5.Deco5(L, (minx, miny, w, h), load_stations(), used, line_pts, labels, art)
    if deco is None and getattr(L, "STREETS", None):
        deco = mapdeco.Deco(L, (minx, miny, w, h), used, line_pts, labels, art)
    lane, corner, st_r = L.LANE, L.CORNER, L.ST_R
    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" id="cta-map" '
             f'viewBox="{f(minx)} {f(miny)} {f(w)} {f(h)}" '
             f'font-family="\'Helvetica Neue\', Helvetica, Arial, sans-serif" '
             f'data-map-version="{version}">')
    o.append("<title>Chicago 'L' schematic</title>")
    o.append("<defs>"
             '<pattern id="hatch" width="5" height="5" patternUnits="userSpaceOnUse" '
             'patternTransform="rotate(45)"><rect width="5" height="5" fill="' + L.LAND + '"/>'
             '<line x1="0" y1="0" x2="0" y2="5" stroke="' + L.HATCH + '" stroke-width="2"/></pattern>'
             "<style>"
             ".lbl{fill:" + L.LABEL + ";font-size:" + f(L.LABEL_FS) + "px;letter-spacing:.15px"
             + getattr(L, "LABEL_EXTRA_CSS", "") + "}"
             ".lname{font-size:" + f(L.LNAME_FS) + "px;font-weight:" + getattr(L, "LNAME_WEIGHT", "600")
             + ";letter-spacing:.4px}"
             ".st{fill:#fff;stroke:" + L.STATION_STROKE + ";stroke-width:" + f(L.ST_STROKE_W) + "}"
             ".lane{fill:none;stroke-width:" + f(L.LANE_W) + ";stroke-linecap:round;stroke-linejoin:round}"
             "</style></defs>")
    o.append(f'<rect id="land" x="{f(minx - 4000)}" y="{f(miny - 4000)}" '
             f'width="{f(w + 8000)}" height="{f(h + 8000)}" fill="{L.LAND}"/>')
    if deco and not v5:                             # map v4: under the water and the lines
        o.append(deco.streets_svg())
    o.append('<g id="water">')
    o.append(f'<path d="{rounded(L.LAKE, L.LAKE_R, True)}" fill="{L.WATER}"/>')
    for r in L.RIVER:
        o.append(f'<path d="{rounded(r, getattr(L, "RIVER_R", 30))}" fill="none" stroke="{L.WATER}" '
                 f'stroke-width="{f(L.RIVER_W)}" stroke-linecap="round" stroke-linejoin="round"/>')
    for poly in getattr(L, "LANDFILL", []):
        o.append(f'<path d="{rounded(poly, L.LANDFILL_R, True)}" fill="{L.LAND}"/>')
    o.append("</g>")
    if deco and not v5:
        o.append(deco.streetnames_svg())
    if v5:                                          # map v5: under the lines, over the water
        o.append(deco.neighborhoods_svg())
        o.append(deco.landmarks_svg())
    if getattr(L, "LANDMARKS", None):
        o.append('<g id="landmarks" pointer-events="none">')
        o.extend(mapdeco.landmark(L, lm)[0] for lm in L.LANDMARKS)
        o.append("</g>")
    tx, ty, tfs = L.TITLE
    o.append(f'<text x="{f(minx + tx)}" y="{f(miny + ty)}" fill="{L.LABEL_SOFT}" '
             f'font-size="{f(tfs)}" font-weight="300" letter-spacing="1">'
             f'{getattr(L, "TITLE_TEXT", "Chicago &#8216;L&#8217;")}</text>')
    sub = getattr(L, "SUBTITLE", (tx + 2, ty + 20, 10))
    o.append(f'<text x="{f(minx + sub[0])}" y="{f(miny + sub[1])}" fill="{L.LABEL_SOFT}" '
             f'font-size="{f(sub[2])}" letter-spacing="2.4">{getattr(L, "SUBTITLE_TEXT", "LIVE TRAIN MAP")}</text>')
    tag = getattr(L, "TAGLINE", None)               # optional third tier (map v5)
    if tag:
        o.append(f'<text x="{f(minx + tag[0])}" y="{f(miny + tag[1])}" fill="{L.LABEL_SOFT}" '
                 f'font-size="{f(tag[2])}" letter-spacing="2.4">{tag[3]}</text>')
    lx, ly, lfs, lcol = L.LAKE_TEXT
    o.append(f'<text x="{f(lx)}" y="{f(ly)}" fill="{lcol}" font-size="{f(lfs)}" '
             f'font-weight="300" letter-spacing="3">LAKE MICHIGAN</text>')
    if v5:
        o.append(deco.compass_svg())

    # Visible line art: two lanes per route, grouped so overlaps don't darken.
    o.append('<g id="lines">')
    for lid, _, color, _, _ in LINES:
        o.append(f'<g id="line-{lid}" class="line" stroke="{color}" opacity="{L.LINE_OPACITY}">')
        for pts, closed, cls in art[lid]:
            c = f"lane {cls}" if cls else "lane"
            for side in (-lane, lane):
                o.append(f'<path class="{c}" d="{rounded(offset(pts, side, closed), corner, closed)}"/>')
        o.append("</g>")
    o.append("</g>")

    # Blockage overlay layer, filled by the page (dashed / hatched).
    o.append('<g id="status"></g>')

    # Hidden per-segment geometry for dot placement and status overlays.
    o.append('<g id="segments" fill="none" stroke="none" visibility="hidden">')
    for (lid, a, b), pts in sorted(segments.items()):
        # class goes before id: tests and tools match `id="..." d="`
        c = f'class="{seg_cls[(lid, a, b)]}" ' if (lid, a, b) in seg_cls else ""
        o.append(f'<path {c}id="segc-{lid}-{a}-{b}" d="{rounded(pts, corner)}"/>')
        o.append(f'<path {c}id="seg-{lid}-{a}-{b}-f" d="{rounded(offset(pts, lane), corner)}"/>')
        rev = list(reversed(pts))
        o.append(f'<path {c}id="seg-{lid}-{a}-{b}-r" d="{rounded(offset(rev, lane), corner)}"/>')
    o.append("</g>")

    # Stations: capsule spanning every line point of the station.
    o.append('<g id="stations">')
    for m in sorted(used):
        e = used[m]
        pts = list(line_pts[m].values())
        x0, x1 = min(p[0] for p in pts), max(p[0] for p in pts)
        y0, y1 = min(p[1] for p in pts), max(p[1] for p in pts)
        lines = " ".join(sorted(line_pts[m]))
        o.append(f'<g id="st-{m}" class="station" data-name="{esc(e["name"])}" data-lines="{lines}">')
        if len(pts) == 1 or (x1 - x0 < 1 or y1 - y0 < 1):
            r = st_r
            o.append(f'<rect class="st" x="{f(x0 - r)}" y="{f(y0 - r)}" width="{f(x1 - x0 + 2 * r)}" '
                     f'height="{f(y1 - y0 + 2 * r)}" rx="{f(r)}"/>')
        else:  # not aligned: circles joined by a thin bar
            o.append(f'<path d="M{f(pts[0][0])} {f(pts[0][1])}' +
                     "".join(f"L{f(p[0])} {f(p[1])}" for p in pts[1:]) +
                     f'" stroke="{L.STATION_STROKE}" stroke-width="3"/>')
            for p in pts:
                o.append(f'<circle class="st" cx="{f(p[0])}" cy="{f(p[1])}" r="{f(st_r)}"/>')
        o.append("</g>")
    o.append("</g>")

    # Labels.
    short = dict(SHORT, **getattr(L, "SHORT", {}))
    nudges = getattr(L, "LABEL_NUDGE", {})
    o.append('<g id="labels">')
    for m in sorted(used):
        e = used[m]
        hint, size = labels[m]
        name = esc(short.get(e["name"], e["name"]))
        fs = f' style="font-size:{size}px"' if size else ""
        a = label_attrs(L, hint, station_box(L, line_pts[m]), nudges.get(m, (0, 0)))
        o.append(f'<text id="lbl-{m}" class="lbl" {a}{fs}>{name}</text>')
    name_colors = getattr(L, "LNAME_COLORS", {})
    for lid, x, y, anchor in L.LINE_NAMES:
        _, name, color, _, _ = LINE_BY_ID[lid]
        o.append(f'<text class="lname" x="{f(x)}" y="{f(y)}" text-anchor="{anchor}" '
                 f'fill="{name_colors.get(lid, color)}" opacity="{L.LNAME_OPACITY}">{name} Line</text>')
    o.append("</g>")

    if getattr(L, "LEGEND", None):
        o.append(legend(L))

    o.append('<g id="trains"></g>')
    if demo:
        o.append(demo_trains(L, segments, line_pts))
    o.append("</svg>")
    return "\n".join(o) + "\n"


LEGEND_ROW = 17
LEGEND_ROWS = ["moving train", "stopped train", "closed station", "unclear alert", "no service"]


def legend_box(L):
    gx, gy = L.LEGEND
    w = 38 + max(len(t) for t in LEGEND_ROWS) * 9 * 0.56
    return gx, gy - 8, gx + w, gy + (len(LEGEND_ROWS) - 1) * LEGEND_ROW + 8


def legend(L):
    """Small static key, lower right in the lake. Decorative: no pointer events."""
    gx, gy = L.LEGEND
    ink, amber = L.LEGEND_TEXT, getattr(L, "AMBER", "#E0A030")
    red = LINE_BY_ID["Red"][2]
    r, st_r, row = 4.2, L.ST_R, LEGEND_ROW
    o = [f'<g id="legend" pointer-events="none" transform="translate({f(gx)} {f(gy)})" '
         f'font-size="9" fill="{ink}" letter-spacing=".3">',
         f'<defs><linearGradient id="legend-tail" gradientUnits="userSpaceOnUse" x1="2" y1="0" x2="22" y2="0">'
         f'<stop offset="0" stop-color="{red}" stop-opacity="0"/>'
         f'<stop offset="1" stop-color="{red}" stop-opacity=".55"/></linearGradient></defs>']
    cx, tx = 22, 38
    for i, text in enumerate(LEGEND_ROWS):
        y = i * row
        if i == 0:
            o.append(f'<path d="M{f(cx - 20)} {f(y)}H{f(cx)}" stroke="url(#legend-tail)" '
                     f'stroke-width="{f(r * 1.4)}" stroke-linecap="round" fill="none"/>')
            o.append(f'<circle cx="{f(cx)}" cy="{f(y)}" r="{f(r)}" fill="{red}" opacity=".9"/>')
        elif i == 1:
            o.append(f'<circle cx="{f(cx)}" cy="{f(y)}" r="{f(r)}" fill="#8E0A22" '
                     f'stroke="#2A2A2A" stroke-width="1.1"/>')
        elif i == 2:
            k = st_r * 0.55
            o.append(f'<circle cx="{f(cx)}" cy="{f(y)}" r="{f(st_r)}" fill="{L.LAND}" stroke="#9B9B9B" '
                     f'stroke-width="{f(L.ST_STROKE_W)}" stroke-dasharray="2.2 1.6"/>')
            o.append(f'<path d="M{f(cx - k)} {f(y - k)}L{f(cx + k)} {f(y + k)}M{f(cx + k)} {f(y - k)}'
                     f'L{f(cx - k)} {f(y + k)}" stroke="#8A8A8A" stroke-width="1.2" '
                     f'stroke-linecap="round" fill="none"/>')
        elif i == 3:
            o.append(f'<circle cx="{f(cx)}" cy="{f(y)}" r="{f(st_r + 2.6)}" fill="none" stroke="{amber}" '
                     f'stroke-width="1.4" stroke-opacity=".5"/>')
            o.append(f'<circle class="st" cx="{f(cx)}" cy="{f(y)}" r="{f(st_r)}"/>')
        else:
            o.append(f'<path d="M{f(cx - 12)} {f(y)}H{f(cx + 8)}" stroke="url(#hatch)" stroke-width="8" '
                     f'stroke-linecap="round" fill="none"/>')
        o.append(f'<text x="{f(tx)}" y="{f(y + 3.2)}">{text}</text>')
    o.append("</g>")
    return "\n".join(o)


def station_box(L, pts_by_line):
    pts = list(pts_by_line.values())
    return (min(p[0] for p in pts) - L.ST_R, min(p[1] for p in pts) - L.ST_R,
            max(p[0] for p in pts) + L.ST_R, max(p[1] for p in pts) + L.ST_R)


def demo_trains(L, segments, line_pts):
    """A few static demo trains for the review preview (not live data)."""
    colors = {l[0]: l[2] for l in LINES}
    keys = sorted(segments)
    out = ['<g id="demo-trains">']
    r_move, r_stop = getattr(L, "DEMO_R", (2.6, 3.6))
    # in-transit: deterministic spread over segments
    for i, key in enumerate(keys[::7]):
        lid = key[0]
        t = ((i * 37) % 100) / 100
        fwd = i % 2 == 0
        pts = segments[key] if fwd else list(reversed(segments[key]))
        x, y = along(offset(pts, L.LANE), t)
        period = 2.0 - 1.5 * t
        out.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(r_move)}" fill="{colors[lid]}" opacity=".72">'
                   f'<animate attributeName="opacity" values=".72;.18;.72" dur="{period:.2f}s" '
                   f'repeatCount="indefinite"/></circle>')
    # at-station: solid dots
    for i, key in enumerate(keys[3::11]):
        lid, a, _ = key
        x, y = line_pts[a][lid]
        pts = segments[key]
        nx, ny = normal(pts[0], pts[1])
        out.append(f'<circle cx="{f(x + nx * L.LANE)}" cy="{f(y + ny * L.LANE)}" r="{f(r_stop)}" '
                   f'fill="{colors[lid]}"/>')
    out.append("</g>")
    return "\n".join(out)


# --------------------------------------------------------------------------
# Outputs
# --------------------------------------------------------------------------
def network_json(used, line_pts, segments):
    return {
        "generated_by": "tools/build_map.py",
        "lines": [{"id": l[0], "name": l[1], "color": l[2], "route": l[3]} for l in LINES],
        "stations": [{"map_id": m, "name": used[m]["name"], "lat": used[m]["lat"],
                      "lon": used[m]["lon"],
                      "lines": {lid: list(p) for lid, p in sorted(line_pts[m].items())}}
                     for m in sorted(used)],
        "segments": [{"line": k[0], "a": k[1], "b": k[2]} for k in sorted(segments)],
    }


def write(path_, text):
    os.makedirs(os.path.dirname(path_), exist_ok=True)
    with open(path_, "w") as fh:
        fh.write(text)
    print("wrote", path_)


SERVED_VERSION = 5           # the map the app serves and core's tables come from


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, required=True, help="map version N for artifacts/map_vN.svg")
    ap.add_argument("--no-rust", action="store_true", help="skip network_gen.rs")
    ap.add_argument("--layout", type=int, help="layout to use (default: same as --version; 5 for 5+)")
    ap.add_argument("--out", help="write into this directory instead of the repo (for review)")
    ap.add_argument("--serve", action="store_true",
                    help=f"also write map.svg, network.json and network_gen.rs for a version other than "
                         f"{SERVED_VERSION} (replaces the served map)")
    ap.add_argument("--lenient", action="store_true",
                    help="map v4+: report decoration problems as warnings, not errors (drafts only)")
    args = ap.parse_args()
    out = os.path.abspath(args.out) if args.out else ROOT
    default = {1: 1, 2: 2, 3: 3, 4: 4}.get(args.version, 5)
    L = importlib.import_module(f"layout_v{args.layout or default}")
    stations, used, line_pts, labels, art, segments, seg_cls = build(L)
    deco = None
    if getattr(L, "DECO", None) == "v5" or getattr(L, "STREETS", None):   # map v4+: check before writing
        vb = viewbox(L, line_pts, labels, used)
        if getattr(L, "DECO", None) == "v5":
            deco = mapdeco_v5.Deco5(L, vb, stations, used, line_pts, labels, art)
            problems = deco.check()
            for m, (a, b) in sorted(deco.flips.items()):
                print(f"build_map: label {used[m]['name']} ({m}) flipped {a} -> {b}")
        else:
            deco = mapdeco.Deco(L, vb, used, line_pts, labels, art)
            problems = deco.check(stations)
        for p in problems:
            print(f"build_map: {'warning' if args.lenient else 'error'}: {p}", file=sys.stderr)
        if problems and not args.lenient:
            sys.exit(f"build_map: {len(problems)} map problem(s); nothing written "
                     "(fix the layout, or use --lenient for a draft)")
    serve = args.serve or args.out or args.version == SERVED_VERSION
    if not serve:
        print(f"build_map: v{args.version} is a draft: artifacts only (map.svg, network.json and "
              f"network_gen.rs stay v{SERVED_VERSION}; --serve to replace them)")
    if serve:
        write(os.path.join(out, "data", "network.json"),
              json.dumps(network_json(used, line_pts, segments), indent=1) + "\n")
    base = svg(L, args.version, used, line_pts, labels, art, segments, seg_cls, deco=deco)
    if serve:
        write(os.path.join(out, "crates", "app", "web", "map.svg"), base)
    write(os.path.join(out, "artifacts", f"map_v{args.version}.svg"), base)
    write(os.path.join(out, "artifacts", f"map_v{args.version}_preview.svg"),
          svg(L, args.version, used, line_pts, labels, art, segments, seg_cls, demo=True, deco=deco))
    if serve and not args.no_rust:
        import rustgen  # noqa: E402  (sibling module)
        write(os.path.join(out, "crates", "core", "src", "network_gen.rs"),
              rustgen.render(LINES, used, line_pts, segments))
    per_line = {}
    for (lid, _, _) in segments:
        per_line[lid] = per_line.get(lid, 0) + 1
    print(f"stations: {len(used)}  segments: {len(segments)}  per line: {per_line}")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
