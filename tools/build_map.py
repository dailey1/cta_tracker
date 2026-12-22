#!/usr/bin/env python3
"""Build the schematic 'L' network: one source of truth for the map and core.

Inputs:  data/cta_l_stops.json  (City of Chicago open data: ids, names, lat/lon)
         tools/layout_v<N>.py    (map x/y, bends, label hints, palette);
                                 v4 (default for --version 4+) is served,
                                 v1-v3 are earlier drafts
Outputs: data/network.json                (human-readable dump)
         crates/core/src/network_gen.rs   (static tables for core)
         crates/app/web/map.svg           (served by the app)
         artifacts/map_v<N>.svg           (review copy)
         artifacts/map_v<N>_preview.svg   (review copy with demo trains)

Standard library only. Run from the repo root:
    python3 tools/build_map.py --version 4
"""
import argparse
import importlib
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import mapgeom as G  # noqa: E402  (sibling module)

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
    return stations, used, line_pts, labels, art, segments, seg_cls


# --------------------------------------------------------------------------
# SVG
# --------------------------------------------------------------------------

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;")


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
    attrs = label_attrs(L, hint, box)
    vals = dict(kv.split("=", 1) for kv in attrs.replace('"', "").split(" ") if "=" in kv)
    x, y = float(vals["x"]), float(vals["y"])
    return text_box(x, y, text, fs, vals.get("text-anchor", "start"), rot="transform" in attrs)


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
        boxes.extend(G.bbox(poly) for poly in landmark(L, lm)[1])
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


def label_attrs(L, hint, box, nudge=(0, 0)):
    """SVG text attributes for a label next to a station box (x0, y0, x1, y1)."""
    x0, y0, x1, y1 = box
    cx, cy = (x0 + x1) / 2 + nudge[0], (y0 + y1) / 2 + nudge[1]
    x0, x1, y0, y1 = x0 + nudge[0], x1 + nudge[0], y0 + nudge[1], y1 + nudge[1]
    g = getattr(L, "LABEL_GAP", 4)
    base = getattr(L, "LABEL_BASE", 2.8)      # baseline drop to centre text
    below = getattr(L, "LABEL_BELOW", 10)
    if hint == "r":
        return f'x="{f(x1 + g)}" y="{f(cy + base)}"'
    if hint == "l":
        return f'x="{f(x0 - g)}" y="{f(cy + base)}" text-anchor="end"'
    if hint == "t":
        return f'x="{f(cx)}" y="{f(y0 - g)}" text-anchor="middle"'
    if hint == "b":
        return f'x="{f(cx)}" y="{f(y1 + below)}" text-anchor="middle"'
    if hint == "u":
        x, y = cx + 3, y0 - 3
        return f'x="{f(x)}" y="{f(y)}" transform="rotate(-45 {f(x)} {f(y)})"'
    if hint == "d":
        x, y = cx - 3, y1 + 3
        return f'x="{f(x)}" y="{f(y)}" text-anchor="end" transform="rotate(-45 {f(x)} {f(y)})"'
    sys.exit(f"build_map: bad label hint {hint!r}")


def svg(L, version, used, line_pts, labels, art, segments, seg_cls=None, demo=False):
    seg_cls = seg_cls or {}
    minx, miny, w, h = viewbox(L, line_pts, labels, used)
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
    if getattr(L, "STREETS", None):                 # map v4+: under the water and the lines
        o.append(streets_svg(L, (minx, miny, w, h), used, line_pts, labels, art))
    o.append('<g id="water">')
    o.append(f'<path d="{rounded(L.LAKE, L.LAKE_R, True)}" fill="{L.WATER}"/>')
    for r in L.RIVER:
        o.append(f'<path d="{rounded(r, getattr(L, "RIVER_R", 30))}" fill="none" stroke="{L.WATER}" '
                 f'stroke-width="{f(L.RIVER_W)}" stroke-linecap="round" stroke-linejoin="round"/>')
    for poly in getattr(L, "LANDFILL", []):
        o.append(f'<path d="{rounded(poly, L.LANDFILL_R, True)}" fill="{L.LAND}"/>')
    o.append("</g>")
    if getattr(L, "LANDMARKS", None):
        o.append('<g id="landmarks" pointer-events="none">')
        o.extend(landmark(L, lm)[0] for lm in L.LANDMARKS)
        o.append("</g>")
    tx, ty, tfs = L.TITLE
    o.append(f'<text x="{f(minx + tx)}" y="{f(miny + ty)}" fill="{L.LABEL_SOFT}" '
             f'font-size="{f(tfs)}" font-weight="300" letter-spacing="1">Chicago &#8216;L&#8217;</text>')
    sub = getattr(L, "SUBTITLE", (tx + 2, ty + 20, 10))
    o.append(f'<text x="{f(minx + sub[0])}" y="{f(miny + sub[1])}" fill="{L.LABEL_SOFT}" '
             f'font-size="{f(sub[2])}" letter-spacing="2.4">LIVE TRAIN MAP</text>')
    lx, ly, lfs, lcol = L.LAKE_TEXT
    o.append(f'<text x="{f(lx)}" y="{f(ly)}" fill="{lcol}" font-size="{f(lfs)}" '
             f'font-weight="300" letter-spacing="3">LAKE MICHIGAN</text>')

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
# Map v4+: streets, expressways and landmarks (decorative; no pointer events)
# --------------------------------------------------------------------------
def label_geom(L, hint, box, nudge=(0, 0)):
    """(x, y, anchor, angle) of a station label, from label_attrs."""
    attrs = label_attrs(L, hint, box, nudge)
    vals = dict(kv.split("=", 1) for kv in attrs.replace('"', "").split(" ") if "=" in kv)
    return (float(vals["x"]), float(vals["y"]), vals.get("text-anchor", "start"),
            -45 if "transform" in attrs else 0)


def station_label_polys(L, used, line_pts, labels, pad=0.0):
    short = dict(SHORT, **getattr(L, "SHORT", {}))
    nudges = getattr(L, "LABEL_NUDGE", {})
    out = []
    for m in sorted(used):
        hint, size = labels[m]
        x, y, anchor, angle = label_geom(L, hint, station_box(L, line_pts[m]), nudges.get(m, (0, 0)))
        out.append(G.text_poly(x, y, short.get(used[m]["name"], used[m]["name"]),
                               size or L.LABEL_FS, anchor, angle, pad, spacing=0.15))
    return out


def fixed_text_polys(L, vb, pad=0.0):
    """Line names, title, subtitle, lake name and legend."""
    minx, miny = vb[0], vb[1]
    out = [G.text_poly(x, y, LINE_BY_ID[lid][1] + " Line", L.LNAME_FS, anchor, 0, pad, 0.4)
           for lid, x, y, anchor in L.LINE_NAMES]
    tx, ty, tfs = L.TITLE
    out.append(G.text_poly(minx + tx, miny + ty, "Chicago 'L'", tfs, pad=pad, spacing=1))
    sub = getattr(L, "SUBTITLE", (tx + 2, ty + 20, 10))
    out.append(G.text_poly(minx + sub[0], miny + sub[1], "LIVE TRAIN MAP", sub[2], pad=pad, spacing=2.4))
    lx, ly, lfs, _ = L.LAKE_TEXT
    out.append(G.text_poly(lx, ly, "LAKE MICHIGAN", lfs, pad=pad, spacing=3))
    if getattr(L, "LEGEND", None):
        out.append(G.box_poly(*legend_box(L), pad=pad))
    return out


# Plane seen from above, nose up, in a 20 x 21 box centred on (0, 0).
PLANE = ("M0 -10.5C1.1 -10.5 1.6 -9.4 1.6 -8.2L1.6 -3.2L10 1.8L10 4.2L1.6 1.7L1.6 6.4L4.2 8.4"
         "L4.2 10.3L0 9.2L-4.2 10.3L-4.2 8.4L-1.6 6.4L-1.6 1.7L-10 4.2L-10 1.8L-1.6 -3.2L-1.6 -8.2"
         "C-1.6 -9.4 -1.1 -10.5 0 -10.5Z")


def landmark(L, lm):
    """(svg, polygons) for one landmark: icon, then its label if any."""
    x, y, s, kind = lm["x"], lm["y"], lm["size"], lm["kind"]
    ink, land = L.LANDMARK, L.LAND
    o = [f'<g id="lm-{lm["slug"]}" data-name="{esc(lm["name"])}">']
    if kind == "ballpark":
        # outfield fan (90 degrees) from home plate, infield diamond cut out
        k = s / 1.19
        hx, hy, r = x, y + 0.42 * k, 0.84 * k
        lx_, ly_ = hx - r * math.sqrt(0.5), hy - r * math.sqrt(0.5)
        rx_ = hx + r * math.sqrt(0.5)
        o.append(f'<path d="M{f(hx)} {f(hy)}L{f(lx_)} {f(ly_)}A{f(r)} {f(r)} 0 0 1 {f(rx_)} {f(ly_)}Z" '
                 f'fill="{ink}" fill-opacity=".55" stroke="{ink}" stroke-width=".8" stroke-linejoin="round"/>')
        d = 0.2 * k
        o.append(f'<path d="M{f(hx)} {f(hy - 0.04 * k)}l{f(d)} {f(-d)}l{f(-d)} {f(-d)}l{f(-d)} {f(d)}Z" '
                 f'fill="{land}"/>')
        w, h = 1.19 * k, 0.84 * k
    elif kind == "field":
        w, h = 0.62 * s, s                     # Soldier Field's long axis runs north-south
        o.append(f'<rect x="{f(x - w / 2)}" y="{f(y - h / 2)}" width="{f(w)}" height="{f(h)}" rx="{f(s * 0.08)}" '
                 f'fill="{ink}" fill-opacity=".3" stroke="{ink}" stroke-width="1"/>')
        o.append(f'<path d="M{f(x - w / 2)} {f(y)}H{f(x + w / 2)}" stroke="{ink}" stroke-width=".8"/>')
        o.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="{f(s * 0.11)}" fill="none" stroke="{ink}" stroke-width=".8"/>')
    elif kind == "arena":
        w, h = s, 0.72 * s
        o.append(f'<rect x="{f(x - w / 2)}" y="{f(y - h / 2)}" width="{f(w)}" height="{f(h)}" rx="{f(h / 2)}" '
                 f'fill="{ink}" fill-opacity=".3" stroke="{ink}" stroke-width="1.1"/>')
        o.append(f'<rect x="{f(x - 0.22 * s)}" y="{f(y - 0.13 * s)}" width="{f(0.44 * s)}" height="{f(0.26 * s)}" '
                 f'rx="{f(0.04 * s)}" fill="{land}" stroke="{ink}" stroke-width=".7"/>')
    elif kind == "airport":
        k = s / 21
        o.append(f'<path d="{PLANE}" transform="translate({f(x)} {f(y)}) rotate(45) scale({f(k)})" fill="{ink}"/>')
        w = h = s * 0.95                       # rotated 45: the plane's extent
    elif kind == "pier":
        w, h = s, getattr(L, "PIER_W", 7)
        o.append(f'<rect x="{f(x - w / 2)}" y="{f(y - h / 2)}" width="{f(w)}" height="{f(h)}" '
                 f'rx="{f(h / 2)}" fill="{land}"/>')
    else:
        sys.exit(f"build_map: unknown landmark kind {kind!r}")
    polys = [G.box_poly(x - w / 2, y - h / 2, x + w / 2, y + h / 2)]
    hint, fs, gap = lm.get("label"), L.LANDMARK_LABEL_FS, 2.5
    if hint:
        rows = lm.get("label_rows", [lm["name"]])   # e.g. two short rows where space is tight
        lead = fs * 1.1
        lx, ly, anchor = {      # ly: baseline of the first row
            "b": (x + lm.get("label_dx", 0), y + h / 2 + gap + fs * 0.72, "middle"),
            "t": (x + lm.get("label_dx", 0), y - h / 2 - gap - fs * 0.2 - lead * (len(rows) - 1), "middle"),
            "l": (x - w / 2 - gap, y + fs * 0.35, "end"),
            "r": (x + w / 2 + gap, y + fs * 0.35, "start"),
        }[hint]
        fill = lm.get("label_color", L.LANDMARK_LABEL)
        spans = "".join(f'<tspan x="{f(lx)}" dy="{f(lead)}">{esc(r)}</tspan>' if i else esc(r)
                        for i, r in enumerate(rows))
        o.append(f'<text x="{f(lx)}" y="{f(ly)}" text-anchor="{anchor}" font-size="{f(fs)}" '
                 f'fill="{fill}" letter-spacing=".3">{spans}</text>')
        polys.extend(G.text_poly(lx, ly + i * lead, r, fs, anchor, spacing=0.3) for i, r in enumerate(rows))
    o.append("</g>")
    return "\n".join(o), polys


def deco_obstacles(L, vb, used, line_pts, labels, art):
    """Everything a street label or landmark must stay clear of."""
    lanes = []
    half = L.LANE + L.LANE_W / 2
    for lid in art:
        for pts, closed, _ in art[lid]:
            lanes.append((pts + pts[:1] if closed else pts, half))
    river = [(r, L.RIVER_W / 2) for r in L.RIVER]
    return {
        "labels": station_label_polys(L, used, line_pts, labels),
        "markers": [G.box_poly(*station_box(L, line_pts[m])) for m in used],
        "lanes": lanes,
        "river": river,
        "fixed": fixed_text_polys(L, vb),
        "landmarks": [p for lm in getattr(L, "LANDMARKS", []) for p in landmark(L, lm)[1]],
    }


def clear_of(poly, obs, streets, placed, gaps, lake):
    for key in ("labels", "markers", "fixed", "landmarks"):
        if any(G.poly_poly(poly, q) < gaps[key] for q in obs[key]):
            return False
    for key in ("lanes", "river"):
        if any(G.poly_polyline(poly, pts) < hw + gaps[key] for pts, hw in obs[key]):
            return False
    if any(G.poly_polyline(poly, pts) < hw + gaps["streets"] for pts, hw in streets):
        return False
    if any(G.inside(p, lake) for p in poly) or any(
            G.seg_seg(a, b, c, d) < gaps["lake"] for a, b in G.edges(poly) for c, d in G.edges(lake)):
        return False
    return all(G.poly_poly(poly, q) >= gaps["placed"] for q in placed)


def place_street_labels(L, vb, obs, roads):
    """One label per `near` point, beside the road on its nearest straight
    stretch that fits and collides with nothing. Returns [(slug, text, x, y, angle, poly)]."""
    fs = L.STREET_LABEL_FS
    gaps = dict(labels=2.5, markers=3, fixed=3, landmarks=3, lanes=2.5, river=1.5,
                streets=1.2, lake=2, placed=6)
    minx, miny, w, h = vb
    inner = (minx + 14, miny + 14, minx + w - 14, miny + h - 14)
    bands = [(r["pts"], r["w"] / 2) for r in roads]
    placed, out = [], []
    for road in roads:
        text = road["name"]
        tw = len(text) * (fs * G.CHAR_W + 0.3)
        for near in road.get("near", []):
            best = None
            for a, b in zip(road["pts"], road["pts"][1:]):
                seg = math.dist(a, b)
                if seg < tw + 2 * road.get("r", 16):
                    continue
                ang = math.degrees(math.atan2(b[1] - a[1], b[0] - a[0]))
                if ang > 90.01:
                    ang -= 180
                elif ang <= -90.01:
                    ang += 180
                if ang > 75:
                    ang -= 180                       # steep: read bottom to top
                ux, uy = (b[0] - a[0]) / seg, (b[1] - a[1]) / seg
                nx, ny = -math.sin(math.radians(ang)), math.cos(math.radians(ang))  # text "down"
                t = road.get("r", 16) + tw / 2
                lo, hi = t, seg - t
                # walk outward from the point of the stretch nearest `near`
                proj = max(lo, min(hi, (near[0] - a[0]) * ux + (near[1] - a[1]) * uy))
                steps = sorted({round(proj + k * 3, 3) for k in range(-400, 401)
                                if lo <= proj + k * 3 <= hi}, key=lambda v: (abs(v - proj), v))
                for d in steps:
                    cx, cy = a[0] + ux * d, a[1] + uy * d
                    if not (inner[0] < cx < inner[2] and inner[1] < cy < inner[3]):
                        continue
                    if best and math.dist((cx, cy), near) >= best[0]:
                        break
                    for side in (-1, 1):            # above, then below the road
                        off = (road["w"] / 2 + road.get("label_gap", 2.2) +
                               (fs * G.ASCENT if side > 0 else fs * G.DESCENT))
                        x, y = cx + nx * off * side, cy + ny * off * side
                        poly = G.text_poly(x, y, text, fs, "middle", ang, spacing=0.3)
                        if not all(inner[0] < p[0] < inner[2] and inner[1] < p[1] < inner[3] for p in poly):
                            continue
                        if clear_of(poly, obs, bands, placed, gaps, L.LAKE):
                            best = (math.dist((cx, cy), near), (road["slug"], text, x, y, ang, poly))
                            break
                    if best and best[0] == math.dist((cx, cy), near):
                        break
            if best is None:
                print(f"build_map: warning: no room for a {text!r} label near {near}")
                continue
            placed.append(best[1][5])
            out.append(best[1])
    return out


def streets_svg(L, vb, used, line_pts, labels, art):
    """#streets: thin grey streets and slightly darker, wider expressways
    under the water, lines and stations, knocked out under every label."""
    roads = ([dict(r, w=L.STREET_W, r=L.STREET_R, kind="street") for r in L.STREETS] +
             [dict(r, w=L.EXPY_W, r=L.EXPY_R, kind="expy") for r in getattr(L, "EXPRESSWAYS", [])])
    obs = deco_obstacles(L, vb, used, line_pts, labels, art)
    names = place_street_labels(L, vb, obs, roads)
    # Mask: streets disappear under station labels, line names, landmark
    # labels and street names (the way printed maps knock roads out behind text).
    holes = (station_label_polys(L, used, line_pts, labels, pad=1.4) + fixed_text_polys(L, vb, pad=2) +
             [G.box_poly(*G.bbox(p), pad=2) for lm in getattr(L, "LANDMARKS", []) for p in landmark(L, lm)[1][1:]] +
             [G.text_poly(x, y, t, L.STREET_LABEL_FS, "middle", a, pad=1.2, spacing=0.3)
              for _, t, x, y, a, _ in names])
    far = L.FAR + 500
    o = ['<g id="streets" pointer-events="none">',
         f'<defs><mask id="streetmask" maskUnits="userSpaceOnUse" x="{-far}" y="{-far}" '
         f'width="{2 * far}" height="{2 * far}">'
         f'<rect x="{-far}" y="{-far}" width="{2 * far}" height="{2 * far}" fill="#fff"/>',
         "<path fill=\"#000\" d=\"" + "".join(
             "M" + "L".join(f"{f(px)} {f(py)}" for px, py in p) + "Z" for p in holes) + "\"/>",
         "</mask></defs>",
         '<g mask="url(#streetmask)" fill="none" stroke-linecap="round" stroke-linejoin="round">']
    for r in roads:
        color = L.STREET_COLOR if r["kind"] == "street" else L.EXPY_COLOR
        o.append(f'<path id="{r["kind"]}-{r["slug"]}" d="{rounded(r["pts"], r["r"])}" '
                 f'stroke="{color}" stroke-width="{f(r["w"])}"/>')
    o.append("</g>")
    o.append(f'<g id="streetnames" font-size="{f(L.STREET_LABEL_FS)}" fill="{L.STREET_LABEL}" '
             f'letter-spacing=".3" text-anchor="middle">')
    for slug, text, x, y, ang, _ in names:
        rot = f' transform="rotate({f(ang)} {f(x)} {f(y)})"' if abs(ang) > 0.01 else ""
        o.append(f'<text x="{f(x)}" y="{f(y)}"{rot}>{esc(text)}</text>')
    o.append("</g>")
    o.append("</g>")
    return "\n".join(o)


def check_landmarks(L, vb, used, line_pts, labels, art):
    """Landmark icons and labels must not cover a station, label or lane."""
    if not getattr(L, "LANDMARKS", None):
        return
    obs = deco_obstacles(L, vb, used, line_pts, labels, art)
    for lm in L.LANDMARKS:
        for poly in landmark(L, lm)[1]:
            bad = [k for k in ("labels", "markers", "fixed") if any(G.poly_poly(poly, q) < 1.5 for q in obs[k])]
            bad += [k for k in ("lanes",) if any(G.poly_polyline(poly, p) < hw + 1.5 for p, hw in obs[k])]
            if bad:
                print(f"build_map: warning: landmark {lm['slug']} touches {bad}")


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, required=True, help="map version N for artifacts/map_vN.svg")
    ap.add_argument("--no-rust", action="store_true", help="skip network_gen.rs")
    ap.add_argument("--layout", type=int, help="layout to use (default: same as --version; 4 for 4+)")
    ap.add_argument("--out", help="write into this directory instead of the repo (for review)")
    args = ap.parse_args()
    out = os.path.abspath(args.out) if args.out else ROOT
    default = {1: 1, 2: 2, 3: 3}.get(args.version, 4)
    L = importlib.import_module(f"layout_v{args.layout or default}")
    _, used, line_pts, labels, art, segments, seg_cls = build(L)
    check_landmarks(L, viewbox(L, line_pts, labels, used), used, line_pts, labels, art)
    write(os.path.join(out, "data", "network.json"),
          json.dumps(network_json(used, line_pts, segments), indent=1) + "\n")
    base = svg(L, args.version, used, line_pts, labels, art, segments, seg_cls)
    write(os.path.join(out, "crates", "app", "web", "map.svg"), base)
    write(os.path.join(out, "artifacts", f"map_v{args.version}.svg"), base)
    write(os.path.join(out, "artifacts", f"map_v{args.version}_preview.svg"),
          svg(L, args.version, used, line_pts, labels, art, segments, seg_cls, demo=True))
    if not args.no_rust:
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
