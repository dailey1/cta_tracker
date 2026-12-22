#!/usr/bin/env python3
"""Build the schematic 'L' network: one source of truth for the map and core.

Inputs:  data/cta_l_stops.json  (City of Chicago open data: ids, names, lat/lon)
         the LAYOUT below        (schematic x/y, bends, label hints)
Outputs: data/network.json                (human-readable dump)
         crates/core/src/network_gen.rs   (static tables for core)
         crates/app/web/map.svg           (served by the app)
         artifacts/map_v<N>.svg           (review copy)
         artifacts/map_v<N>_preview.svg   (review copy with demo trains)

Standard library only. Run from the repo root:
    python3 tools/build_map.py --version 1
"""
import argparse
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

# Palette (SPEC: only colour is the lines and dots).
LAND = "#F6F4EF"
WATER = "#DADEE2"
LABEL = "#8E8E8E"
LABEL_SOFT = "#A9A9A9"
STATION_STROKE = "#A3A3A3"
LINE_OPACITY = 0.42
LANE = 2.3          # lane offset from a line's centreline
LANE_W = 1.7        # lane stroke width
CORNER = 14         # bend radius
P = 12              # pitch between parallel lines on shared track
ST_R = 4.4          # station marker radius

# Display-name overrides (data keeps the official name).
SHORT = {
    "Harold Washington Library-State/Van Buren": "Library",
    "Illinois Medical District": "Medical District",
    "Cermak-McCormick Place": "Cermak-McCormick Pl.",
}

# --------------------------------------------------------------------------
# Layout helpers. A path is a list of nodes:
#   S(name, x, y, lab)  station (name resolved against open data for the line)
#   B(x, y)             bend
#   J(id, x, y)         junction shared between paths of one line (Loop corner)
# Label hints: r l t b  u (rotated -45 up-right)  d (rotated -45, below-left)
# A name may be "Name|N" / "Name|S" to pick the northern/southern duplicate.
# --------------------------------------------------------------------------
def S(name, x, y, lab=None, size=None):
    return {"k": "s", "name": name, "x": x, "y": y, "lab": lab, "size": size}


def B(x, y):
    return {"k": "b", "x": x, "y": y}


def J(jid, x, y):
    return {"k": "j", "id": jid, "x": x, "y": y}


def path(*nodes, closed=False):
    return {"closed": closed, "nodes": list(nodes)}


# ---- The Loop -----------------------------------------------------------
LX0, LX1, LY0, LY1 = 890, 1170, 740, 980
RING_K = {"G": 0, "Org": 1, "Pink": 2, "Brn": 3, "P": 4}
CL_X, SL_X = 990, 1050            # north side: Clark/Lake, State/Lake
WW_Y, AW_Y = 820, 900             # east side: Washington/Wabash, Adams/Wabash
LIB_X, LVB_X = 1110, 960          # south side: Library, LaSalle/Van Buren
WWL_Y, QU_Y = 820, 900            # west side: Washington/Wells, Quincy
IN = 7                            # font size for labels inside the Loop


def ring(line, start):
    """Closed ring for a Loop line, starting at junction corner `start`."""
    k = RING_K[line]
    x0, y0, x1, y1 = LX0 + k * P, LY0 + k * P, LX1 - k * P, LY1 - k * P
    outer = k == 0
    nodes = [
        ("NW", J(f"{line}-NW", x0, y0)),
        ("", S("Clark/Lake", CL_X, y0, "u" if k == 0 else None)),
        ("", S("State/Lake", SL_X, y0, "u" if k == 0 else None)),
        ("NE", J(f"{line}-NE", x1, y0)),
        ("", S("Washington/Wabash", x1, WW_Y, "r" if outer else None)),
        ("", S("Adams/Wabash", x1, AW_Y, "r" if outer else None)),
        ("SE", J(f"{line}-SE", x1, y1)),
        ("", S("Harold Washington Library-State/Van Buren", LIB_X, y1)),
        ("", S("LaSalle/Van Buren", LVB_X, y1)),
        ("SW", J(f"{line}-SW", x0, y1)),
        ("", S("Quincy/Wells", x0, QU_Y)),
        ("", S("Washington/Wells", x0, WWL_Y)),
    ]
    i = [n[0] for n in nodes].index(start)
    seq = [n[1] for n in nodes[i:] + nodes[:i]]
    return path(*seq, closed=True)


def ringpt(line, corner):
    k = RING_K[line]
    x0, y0, x1, y1 = LX0 + k * P, LY0 + k * P, LX1 - k * P, LY1 - k * P
    return {"NW": (x0, y0), "NE": (x1, y0), "SE": (x1, y1), "SW": (x0, y1)}[corner]


# Label hints for Loop stations are set once on the outermost line serving
# each side; the remaining lines inherit them.
LOOP_LABELS = {
    "Harold Washington Library-State/Van Buren": "b",
    "LaSalle/Van Buren": "d",
    "Quincy/Wells": "l",
    "Washington/Wells": "l",
}

# ---- Lines ---------------------------------------------------------------
# North side, Red/Purple trunk: Red x=1010, Purple Express x=998.
RX_N = 1010
RX = 1080                        # Red through downtown and south side
BX, PX = 986, 998                # Brown / Purple corridor south of Belmont
Y_BEL, Y_WIL, Y_FUL = 456, 380, 540


def red_north_stations():
    names = ["Granville", "Thorndale", "Bryn Mawr", "Berwyn", "Argyle",
             "Lawrence", "Wilson", "Sheridan", "Addison"]
    out = [S("Loyola", RX_N, 212, "r")]
    for i, n in enumerate(names):
        out.append(S(n, RX_N, 236 + 24 * i, "r"))
    return out


LAYOUT = {
    "Red": [path(
        S("Howard", 950, 125, "r"), B(950, 135),
        S("Jarvis", 965, 150, "r"), S("Morse", 985, 170, "r"), B(1010, 195),
        *red_north_stations(),
        S("Belmont", RX_N, Y_BEL, "r"), S("Fullerton", RX_N, Y_FUL, "r"),
        B(RX_N, 555), S("North/Clybourn", 1045, 590, "r"), B(RX, 625),
        S("Clark/Division", RX, 645, "r"), S("Chicago", RX, 672, "r"),
        S("Grand", RX, 700, "r"),
        S("Lake", RX, 825, "r", IN), S("Monroe|E", RX, 862, "r", IN),
        S("Jackson|E", RX, 900, "r", IN),
        S("Harrison", RX, 1025, "l"), S("Roosevelt", RX, 1070, "l"),
        S("Cermak-Chinatown", RX, 1120, "l"), S("Sox-35th", RX, 1170, "l"),
        S("47th", RX, 1220, "l"), S("Garfield", RX, 1275, "l"),
        S("63rd", RX, 1330, "l"), S("69th", RX, 1410, "l"),
        S("79th", RX, 1455, "l"), S("87th", RX, 1500, "l"),
        S("95th/Dan Ryan", RX, 1545, "l"),
    )],
    "P": [
        path(
            S("Linden", 918, -60, "l"), B(938, -40),
            S("Central|P", 938, -29, "r"), S("Noyes", 938, -7, "r"),
            S("Foster", 938, 15, "r"), S("Davis", 938, 37, "r"),
            S("Dempster", 938, 59, "r"), S("Main", 938, 81, "r"),
            S("South Boulevard", 938, 103, "r"), S("Howard", 938, 125),
            B(938, 140), B(PX, 200),
            S("Wilson", PX, Y_WIL), S("Belmont", PX, Y_BEL),
            S("Wellington", PX, 484), S("Diversey", PX, 512),
            S("Fullerton", PX, Y_FUL), S("Armitage", PX, 568),
            B(PX, 587), B(938, 647),
            S("Sedgwick", 938, 660), S("Chicago|BP", 938, 686),
            S("Merchandise Mart", 938, 712), J("P-NW", *ringpt("P", "NW")),
        ),
        ring("P", "NW"),
    ],
    "Brn": [
        path(
            S("Kimball", 780, 300, "u"), S("Kedzie|Brn", 810, 300, "u"),
            S("Francisco", 840, 300, "u"), S("Rockwell", 870, 300, "u"),
            S("Western|Brn", 900, 300, "u"), S("Damen|Brn", 930, 300, "u"),
            B(950, 300), S("Montrose|Brn", 950, 325, "l"),
            S("Irving Park|Brn", 950, 350, "l"), S("Addison|Brn", 950, 375, "l"),
            B(950, 390), S("Paulina", 966, 406, "l"), B(BX, 426),
            S("Southport", BX, 436, "l"), S("Belmont", BX, Y_BEL),
            S("Wellington", BX, 484, "l"), S("Diversey", BX, 512, "l"),
            S("Fullerton", BX, Y_FUL), S("Armitage", BX, 568, "l"),
            B(BX, 582), B(926, 642),
            S("Sedgwick", 926, 660, "l"), S("Chicago|BP", 926, 686, "l"),
            S("Merchandise Mart", 926, 712, "l"), J("Brn-NW", *ringpt("Brn", "NW")),
        ),
        ring("Brn", "NW"),
    ],
    "Y": [path(
        S("Dempster-Skokie", 760, 69, "l"), B(790, 99),
        S("Oakton-Skokie", 840, 99, "u"), B(913, 99), B(926, 112),
        S("Howard", 926, 125),
    )],
    "Blue": [path(
        S("O'Hare", 270, 295, "u"), S("Rosemont", 350, 295, "u"),
        S("Cumberland", 430, 295, "u"), S("Harlem|N", 510, 295, "u"),
        S("Jefferson Park", 590, 295, "u"), B(620, 295),
        S("Montrose|Blue", 645, 320, "l"), S("Irving Park|Blue", 680, 355, "l"),
        S("Addison|Blue", 715, 390, "l"), S("Belmont|Blue", 750, 425, "l"),
        S("Logan Square", 785, 460, "l"), S("California|Blue", 820, 495, "l"),
        S("Western|N", 855, 530, "l"), S("Damen|Blue", 890, 565, "l"),
        S("Division", 925, 600, "l"), S("Chicago|Blue", 960, 635, "r"),
        B(CL_X, 665), S("Grand|Blue", CL_X, 690, "l"),
        S("Clark/Lake", CL_X, 728),
        S("Washington|Blue", CL_X, 825, "l", IN), S("Monroe|W", CL_X, 862, "l", IN),
        S("Jackson|W", CL_X, 900, "l", IN), B(CL_X, 1040),
        S("LaSalle", 955, 1040, "d"), S("Clinton|Blue", 915, 1040, "d"),
        S("UIC-Halsted", 875, 1040, "d"), S("Racine", 835, 1040, "d"),
        S("Illinois Medical District", 795, 1040, "u"),
        S("Western|S", 715, 1040, "d"), S("Kedzie-Homan", 675, 1040, "d"),
        S("Pulaski|Blue", 635, 1040, "d"), S("Cicero|Blue", 595, 1040, "d"),
        S("Austin|Blue", 555, 1040, "d"), S("Oak Park|Blue", 515, 1040, "d"),
        S("Harlem|S", 475, 1040, "d"), S("Forest Park", 435, 1040, "d"),
    )],
    "G": [
        path(
            S("Harlem/Lake", 318, LY0, "u"), S("Oak Park|G", 356, LY0, "u"),
            S("Ridgeland", 394, LY0, "u"), S("Austin|G", 432, LY0, "u"),
            S("Central|G", 470, LY0, "u"), S("Laramie", 508, LY0, "u"),
            S("Cicero|G", 546, LY0, "u"), S("Pulaski|G", 584, LY0, "u"),
            S("Conservatory", 622, LY0, "u"), S("Kedzie|G", 660, LY0, "u"),
            S("California|G", 698, LY0, "u"), S("Damen|G", 736, LY0, "u"),
            S("Ashland|G", 774, LY0, "u"), S("Morgan", 812, LY0, "u"),
            S("Clinton|G", 850, LY0, "u"),
            S("Clark/Lake", CL_X, LY0, "u"), S("State/Lake", SL_X, LY0, "b", IN),
            B(LX1, LY0),
            S("Washington/Wabash", LX1, WW_Y, "r"), S("Adams/Wabash", LX1, AW_Y, "r"),
            S("Roosevelt", LX1, 1070), S("Cermak-McCormick Place", LX1, 1120, "r"),
            S("35th-Bronzeville-IIT", LX1, 1170, "r"), S("Indiana", LX1, 1200, "r"),
            S("43rd", LX1, 1230, "r"), S("47th|G", LX1, 1260, "r"),
            S("51st", LX1, 1290, "r"), S("Garfield|G", LX1, 1320, "r"),
        ),
        path(
            S("Garfield|G", LX1, 1320), B(LX1, 1340), B(1140, 1370),
            S("Halsted|G", 1010, 1370, "b"), S("Ashland/63rd", 950, 1370, "b"),
        ),
        path(
            S("Garfield|G", LX1, 1320), B(LX1, 1340), B(1200, 1370),
            S("King Drive", 1240, 1370, "b"), S("Cottage Grove", 1290, 1370, "b"),
        ),
    ],
    "Pink": [
        path(
            S("54th/Cermak", 408, 1135, "d"), S("Cicero|Pink", 446, 1135, "d"),
            S("Kostner", 484, 1135, "d"), S("Pulaski|Pink", 522, 1135, "d"),
            S("Central Park", 560, 1135, "d"), S("Kedzie|Pink", 598, 1135, "d"),
            S("California|Pink", 636, 1135, "d"), S("Western|Pink", 674, 1135, "d"),
            S("Damen|Pink", 712, 1135, "d"), B(750, 1135),
            S("18th", 750, 1102, "r"), S("Polk", 750, 1072, "r"),
            B(750, LY0 + 2 * P),
            S("Ashland|G", 774, LY0 + 2 * P), S("Morgan", 812, LY0 + 2 * P),
            S("Clinton|G", 850, LY0 + 2 * P), J("Pink-NW", *ringpt("Pink", "NW")),
        ),
        ring("Pink", "NW"),
    ],
    "Org": [
        path(
            S("Midway", 650, 1275, "l"), B(690, 1235),
            S("Pulaski|Org", 720, 1235, "u"), S("Kedzie|Org", 770, 1235, "u"),
            S("Western|Org", 820, 1235, "u"), B(870, 1235),
            S("35th/Archer", 895, 1210, "l"), S("Ashland|Org", 935, 1170, "l"),
            S("Halsted|Org", 975, 1130, "l"), B(1010, 1095), B(1158, 1095),
            S("Roosevelt", 1158, 1070), J("Org-SE", *ringpt("Org", "SE")),
        ),
        ring("Org", "SE"),
    ],
}

# Disambiguation for names that occur more than once on the same line, or
# whose plain name is shared by different stations on different lines.
#   "Name|<line id>" -> that line's station
#   "Name|N"/"S"/"E"/"W" -> extreme by latitude/longitude among candidates
#   "Name|BP" -> the station served by Brown+Purple
#   "Name|G" for Green/Pink shared ones -> resolved with the Green flag
LINE_TAGS = {"Red", "Blue", "Brn", "G", "Org", "P", "Pink", "Y"}

# Line-name labels near terminals: (line, x, y, anchor)
LINE_NAMES = [
    ("Red", RX, 1572, "middle"), ("Blue", 258, 298.5, "end"),
    ("Blue", 423, 1043.5, "end"), ("Brn", 768, 303.5, "end"),
    ("G", 306, LY0 + 3.5, "end"), ("G", 980, 1398, "middle"),
    ("G", 1265, 1398, "middle"), ("Org", 650, 1298, "middle"),
    ("P", 918, -76, "middle"), ("Pink", 396, 1138.5, "end"),
    ("Y", 760, 53, "middle"),
]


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


def rounded(pts, r=CORNER, closed=False):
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
def build():
    stations = load_stations()
    used = {}        # map_id -> station record
    line_pts = {}    # map_id -> {line: (x, y)}
    labels = {}      # map_id -> (hint, size)
    art = {}         # line -> [(pts, closed)]
    segments = {}    # (line, a, b) -> pts (a<b)

    for lid, *_ in LINES:
        edges = []   # (key_u, key_v, pts)
        art[lid] = []
        for pth in LAYOUT[lid]:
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
                    hint = node["lab"] or LOOP_LABELS.get(e["name"])
                    if hint and m not in labels:
                        labels[m] = (hint, node["size"])
                    keys.append((len(pts), ("s", m)))
                elif node["k"] == "j":
                    keys.append((len(pts), ("j", node["id"])))
                pts.append(pt)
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
LAKE = [(1075, -3000), (1075, 470), (1195, 590), (1195, 1180), (1335, 1320),
        (1335, 5000), (6000, 5000), (6000, -3000)]
RIVER = [
    [(1240, 725), (880, 725), (820, 665), (820, 500), (770, 450), (770, 200), (720, 150), (720, -3000)],
    [(880, 725), (880, 1060), (840, 1100), (840, 1160), (700, 1300), (-3000, 1300)],
]


def esc(s):
    return s.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;").replace("'", "&#39;")


def svg(version, used, line_pts, labels, art, segments, demo=False):
    xs = [p[0] for d in line_pts.values() for p in d.values()]
    ys = [p[1] for d in line_pts.values() for p in d.values()]
    minx, maxx, miny, maxy = min(xs) - 120, max(xs) + 230, min(ys) - 110, max(ys) + 70
    w, h = maxx - minx, maxy - miny
    o = []
    o.append(f'<svg xmlns="http://www.w3.org/2000/svg" id="cta-map" '
             f'viewBox="{f(minx)} {f(miny)} {f(w)} {f(h)}" '
             f'font-family="\'Helvetica Neue\', Helvetica, Arial, sans-serif" '
             f'data-map-version="{version}">')
    o.append("<title>Chicago 'L' schematic</title>")
    o.append("<defs>"
             '<pattern id="hatch" width="5" height="5" patternUnits="userSpaceOnUse" '
             'patternTransform="rotate(45)"><rect width="5" height="5" fill="' + LAND + '"/>'
             '<line x1="0" y1="0" x2="0" y2="5" stroke="#B5B5B5" stroke-width="2"/></pattern>'
             "<style>"
             ".lbl{fill:" + LABEL + ";font-size:8px;letter-spacing:.15px}"
             ".lname{font-size:9.5px;font-weight:600;letter-spacing:.4px}"
             ".st{fill:#fff;stroke:" + STATION_STROKE + ";stroke-width:1.05}"
             ".lane{fill:none;stroke-width:" + f(LANE_W) + ";stroke-linecap:round;stroke-linejoin:round}"
             "</style></defs>")
    o.append(f'<rect id="land" x="{f(minx - 4000)}" y="{f(miny - 4000)}" '
             f'width="{f(w + 8000)}" height="{f(h + 8000)}" fill="{LAND}"/>')
    o.append('<g id="water">')
    o.append(f'<path d="{rounded(LAKE, 40, True)}" fill="{WATER}"/>')
    for r in RIVER:
        o.append(f'<path d="{rounded(r, 30)}" fill="none" stroke="{WATER}" '
                 f'stroke-width="5" stroke-linecap="round" stroke-linejoin="round"/>')
    o.append("</g>")
    o.append(f'<text x="{f(minx + 40)}" y="{f(miny + 64)}" fill="{LABEL_SOFT}" '
             f'font-size="30" font-weight="300" letter-spacing="1">Chicago &#8216;L&#8217;</text>')
    o.append(f'<text x="{f(minx + 42)}" y="{f(miny + 84)}" fill="{LABEL_SOFT}" '
             f'font-size="10" letter-spacing="2.4">LIVE TRAIN MAP</text>')
    o.append(f'<text x="{f(1300)}" y="{f(760)}" fill="#B9BEC4" font-size="15" '
             f'font-weight="300" letter-spacing="3">LAKE MICHIGAN</text>')

    # Visible line art: two lanes per route, grouped so overlaps don't darken.
    o.append('<g id="lines">')
    for lid, _, color, _, _ in LINES:
        o.append(f'<g id="line-{lid}" class="line" stroke="{color}" opacity="{LINE_OPACITY}">')
        for pts, closed in art[lid]:
            for side in (-LANE, LANE):
                o.append(f'<path class="lane" d="{rounded(offset(pts, side, closed), CORNER, closed)}"/>')
        o.append("</g>")
    o.append("</g>")

    # Blockage overlay layer, filled by the page (dashed / hatched).
    o.append('<g id="status"></g>')

    # Hidden per-segment geometry for dot placement and status overlays.
    o.append('<g id="segments" fill="none" stroke="none" visibility="hidden">')
    for (lid, a, b), pts in sorted(segments.items()):
        o.append(f'<path id="segc-{lid}-{a}-{b}" d="{rounded(pts, CORNER)}"/>')
        o.append(f'<path id="seg-{lid}-{a}-{b}-f" d="{rounded(offset(pts, LANE), CORNER)}"/>')
        rev = list(reversed(pts))
        o.append(f'<path id="seg-{lid}-{a}-{b}-r" d="{rounded(offset(rev, LANE), CORNER)}"/>')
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
            r = ST_R
            o.append(f'<rect class="st" x="{f(x0 - r)}" y="{f(y0 - r)}" width="{f(x1 - x0 + 2 * r)}" '
                     f'height="{f(y1 - y0 + 2 * r)}" rx="{f(r)}"/>')
        else:  # not aligned: circles joined by a thin bar
            o.append(f'<path d="M{f(pts[0][0])} {f(pts[0][1])}' +
                     "".join(f"L{f(p[0])} {f(p[1])}" for p in pts[1:]) +
                     f'" stroke="{STATION_STROKE}" stroke-width="3"/>')
            for p in pts:
                o.append(f'<circle class="st" cx="{f(p[0])}" cy="{f(p[1])}" r="{f(ST_R)}"/>')
        o.append("</g>")
    o.append("</g>")

    # Labels.
    o.append('<g id="labels">')
    for m in sorted(used):
        e = used[m]
        pts = list(line_pts[m].values())
        x0, x1 = min(p[0] for p in pts) - ST_R, max(p[0] for p in pts) + ST_R
        y0, y1 = min(p[1] for p in pts) - ST_R, max(p[1] for p in pts) + ST_R
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        hint, size = labels[m]
        name = esc(SHORT.get(e["name"], e["name"]))
        fs = f' style="font-size:{size}px"' if size else ""
        if hint == "r":
            a = f'x="{f(x1 + 4)}" y="{f(cy + 2.8)}"'
        elif hint == "l":
            a = f'x="{f(x0 - 4)}" y="{f(cy + 2.8)}" text-anchor="end"'
        elif hint == "t":
            a = f'x="{f(cx)}" y="{f(y0 - 4)}" text-anchor="middle"'
        elif hint == "b":
            a = f'x="{f(cx)}" y="{f(y1 + 10)}" text-anchor="middle"'
        elif hint == "u":
            x, y = cx + 3, y0 - 3
            a = f'x="{f(x)}" y="{f(y)}" transform="rotate(-45 {f(x)} {f(y)})"'
        elif hint == "d":
            x, y = cx - 3, y1 + 3
            a = f'x="{f(x)}" y="{f(y)}" text-anchor="end" transform="rotate(-45 {f(x)} {f(y)})"'
        else:
            sys.exit(f"build_map: bad label hint {hint!r}")
        o.append(f'<text id="lbl-{m}" class="lbl" {a}{fs}>{name}</text>')
    for lid, x, y, anchor in LINE_NAMES:
        _, name, color, _, _ = LINE_BY_ID[lid]
        o.append(f'<text class="lname" x="{f(x)}" y="{f(y)}" text-anchor="{anchor}" '
                 f'fill="{color}" opacity=".75">{name} Line</text>')
    o.append("</g>")

    o.append('<g id="trains"></g>')
    if demo:
        o.append(demo_trains(segments, line_pts))
    o.append("</svg>")
    return "\n".join(o) + "\n"


def demo_trains(segments, line_pts):
    """A few static demo trains for the review preview (not live data)."""
    colors = {l[0]: l[2] for l in LINES}
    keys = sorted(segments)
    out = ['<g id="demo-trains">']
    # in-transit: deterministic spread over segments
    for i, key in enumerate(keys[::7]):
        lid = key[0]
        t = ((i * 37) % 100) / 100
        fwd = i % 2 == 0
        pts = segments[key] if fwd else list(reversed(segments[key]))
        x, y = along(offset(pts, LANE), t)
        period = 2.0 - 1.5 * t
        out.append(f'<circle cx="{f(x)}" cy="{f(y)}" r="2.6" fill="{colors[lid]}" opacity=".72">'
                   f'<animate attributeName="opacity" values=".72;.18;.72" dur="{period:.2f}s" '
                   f'repeatCount="indefinite"/></circle>')
    # at-station: solid dots
    for i, key in enumerate(keys[3::11]):
        lid, a, _ = key
        x, y = line_pts[a][lid]
        nx, ny = 0, 0
        pts = segments[key]
        nx, ny = normal(pts[0], pts[1])
        out.append(f'<circle cx="{f(x + nx * LANE)}" cy="{f(y + ny * LANE)}" r="3.6" '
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
    print("wrote", os.path.relpath(path_, ROOT))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--version", type=int, required=True, help="map version N for artifacts/map_vN.svg")
    ap.add_argument("--no-rust", action="store_true", help="skip network_gen.rs")
    args = ap.parse_args()
    _, used, line_pts, labels, art, segments = build()
    write(os.path.join(ROOT, "data", "network.json"),
          json.dumps(network_json(used, line_pts, segments), indent=1) + "\n")
    base = svg(args.version, used, line_pts, labels, art, segments)
    write(os.path.join(ROOT, "crates", "app", "web", "map.svg"), base)
    write(os.path.join(ROOT, "artifacts", f"map_v{args.version}.svg"), base)
    write(os.path.join(ROOT, "artifacts", f"map_v{args.version}_preview.svg"),
          svg(args.version, used, line_pts, labels, art, segments, demo=True))
    if not args.no_rust:
        import rustgen  # noqa: E402  (sibling module)
        write(os.path.join(ROOT, "crates", "core", "src", "network_gen.rs"),
              rustgen.render(LINES, used, line_pts, segments))
    per_line = {}
    for (lid, _, _) in segments:
        per_line[lid] = per_line.get(lid, 0) + 1
    print(f"stations: {len(used)}  segments: {len(segments)}  per line: {per_line}")


if __name__ == "__main__":
    sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    main()
