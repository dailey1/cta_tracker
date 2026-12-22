#!/usr/bin/env python3
"""Build the schematic 'L' network: one source of truth for the map and core.

Inputs:  data/cta_l_stops.json  (City of Chicago open data: ids, names, lat/lon)
         tools/layout_v<N>.py    (map x/y, bends, label hints, palette);
                                 v2 (default) is served, v1 is the first draft
Outputs: data/network.json                (human-readable dump)
         crates/core/src/network_gen.rs   (static tables for core)
         crates/app/web/map.svg           (served by the app)
         artifacts/map_v<N>.svg           (review copy)
         artifacts/map_v<N>_preview.svg   (review copy with demo trains)

Standard library only. Run from the repo root:
    python3 tools/build_map.py --version 2
"""
import argparse
import importlib
import json
import math
import os
import sys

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

    for lid, *_ in LINES:
        edges = []   # (key_u, key_v, pts)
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
            art[lid].append((dedupe(pts), pth["closed"]))
            for (i, u), (j, v) in zip(keys, keys[1:]):
                edges.append((u, v, pts[i:j + 1]))
            if pth["closed"]:
                (i, u), (j, v) = keys[-1], keys[0]
                edges.append((u, v, pts[i:] + pts[:j + 1]))
        # station-to-station segments, walking through junctions
        adj = {}
        for u, v, p in edges:
            adj.setdefault(u, []).append((v, p))
            adj.setdefault(v, []).append((u, list(reversed(p))))

        def walk(node, geom, seen):
            for nxt, p in adj.get(node, []):
                if nxt in seen:
                    continue
                g = geom + p[1:] if geom else list(p)
                if nxt[0] == "s":
                    yield nxt[1], g
                else:
                    yield from walk(nxt, g, seen | {nxt})

        for node in list(adj):
            if node[0] != "s":
                continue
            for other, g in walk(node, [], {node}):
                a, b = node[1], other
                if a == b:
                    continue
                key = (lid, min(a, b), max(a, b))
                if key not in segments:
                    segments[key] = dedupe(g if a < b else list(reversed(g)))

    for m in used:
        if m not in labels:
            labels[m] = ("r", None)
    return stations, used, line_pts, labels, art, segments


# --------------------------------------------------------------------------
# SVG
# --------------------------------------------------------------------------

def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;")


def viewbox(L, line_pts):
    if getattr(L, "VIEWBOX", None):
        return L.VIEWBOX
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


def svg(L, version, used, line_pts, labels, art, segments, demo=False):
    minx, miny, w, h = viewbox(L, line_pts)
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
    o.append('<g id="water">')
    o.append(f'<path d="{rounded(L.LAKE, L.LAKE_R, True)}" fill="{L.WATER}"/>')
    for r in L.RIVER:
        o.append(f'<path d="{rounded(r, getattr(L, "RIVER_R", 30))}" fill="none" stroke="{L.WATER}" '
                 f'stroke-width="{f(L.RIVER_W)}" stroke-linecap="round" stroke-linejoin="round"/>')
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
        for pts, closed in art[lid]:
            for side in (-lane, lane):
                o.append(f'<path class="lane" d="{rounded(offset(pts, side, closed), corner, closed)}"/>')
        o.append("</g>")
    o.append("</g>")

    # Blockage overlay layer, filled by the page (dashed / hatched).
    o.append('<g id="status"></g>')

    # Hidden per-segment geometry for dot placement and status overlays.
    o.append('<g id="segments" fill="none" stroke="none" visibility="hidden">')
    for (lid, a, b), pts in sorted(segments.items()):
        o.append(f'<path id="segc-{lid}-{a}-{b}" d="{rounded(pts, corner)}"/>')
        o.append(f'<path id="seg-{lid}-{a}-{b}-f" d="{rounded(offset(pts, lane), corner)}"/>')
        rev = list(reversed(pts))
        o.append(f'<path id="seg-{lid}-{a}-{b}-r" d="{rounded(offset(rev, lane), corner)}"/>')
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

    o.append('<g id="trains"></g>')
    if demo:
        o.append(demo_trains(L, segments, line_pts))
    o.append("</svg>")
    return "\n".join(o) + "\n"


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


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, required=True, help="map version N for artifacts/map_vN.svg")
    ap.add_argument("--no-rust", action="store_true", help="skip network_gen.rs")
    ap.add_argument("--layout", type=int, help="layout to use (default: 1 for --version 1, else 2)")
    ap.add_argument("--out", help="write into this directory instead of the repo (for review)")
    args = ap.parse_args()
    out = os.path.abspath(args.out) if args.out else ROOT
    L = importlib.import_module(f"layout_v{args.layout or (1 if args.version == 1 else 2)}")
    _, used, line_pts, labels, art, segments = build(L)
    write(os.path.join(out, "data", "network.json"),
          json.dumps(network_json(used, line_pts, segments), indent=1) + "\n")
    base = svg(L, args.version, used, line_pts, labels, art, segments)
    write(os.path.join(out, "crates", "app", "web", "map.svg"), base)
    write(os.path.join(out, "artifacts", f"map_v{args.version}.svg"), base)
    write(os.path.join(out, "artifacts", f"map_v{args.version}_preview.svg"),
          svg(L, args.version, used, line_pts, labels, art, segments, demo=True))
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
