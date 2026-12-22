"""Map v4 layout (EXP-1): v3 plus one shade darker water, quiet background
streets and expressways, and a few grey landmark icons (ballparks, Soldier
Field, United Center, Navy Pier, the airports). Station and line geometry is
exactly v3's (the topology and core tables don't change).

Streets are placed relative to the stations and lines, not by true
coordinates: the map is a loose schematic, so a street bends where the lines
do and jogs along a crossing road where the schematic shifts sideways.

v3 notes: v2 with darker water, a bolder river, wider tracks, a margin on
every side, a small legend and the Purple Express stretch tagged `pexp`.

v2 notes: compact, landscape, loosely geographic (NYC-subway style).

Lines follow their real routes roughly and bend at any angle with smooth
curves. Downtown is enlarged (the Loop is drawn big enough to label the
State and Dearborn subway stations inside it) and the long north and south
tails are squeezed, so the whole network fills a ~1.6:1 browser window.
Shared track is drawn as parallel bands at pitch P.

Coordinates: map units, x east, y south, origin at the centre of the Loop.
"""
from maplayout import B, J, S, path

def pexp(*args, **kw):
    """A path (or nodes for one) on the Purple Express stretch."""
    p = args[0] if len(args) == 1 and isinstance(args[0], dict) and "nodes" in args[0] else path(*args, **kw)
    return dict(p, cls="pexp")


CHECK_ANGLES = False

# ---- Palette and sizes ----------------------------------------------------
LAND = "#F6F4EF"            # warm off-white (same as the page background)
WATER = "#81A9C9"           # one shade darker than v3, still grey-blue (Blue Line renders ~#5DC0E4)
LABEL = "#454545"           # station names
LABEL_SOFT = "#7A8590"      # title
STATION_STROKE = "#3A3A3A"
ST_STROKE_W = 1.35
LINE_OPACITY = 0.62         # lines stay well below the full-colour train dots
LANE = 2.9                  # lane offset from a line's centreline
LANE_W = 3.8                # lane stroke: two lanes read as one band with a seam
CORNER = 22                 # bend radius
P = 12                      # pitch between parallel lines (band 9.6 + gap 2.4)
ST_R = 4.3                  # station marker radius
LABEL_FS = 9.5
LABEL_EXTRA_CSS = ";font-weight:500"
LABEL_GAP = 3.5
LABEL_BASE = 3.3
LABEL_BELOW = 11
LNAME_FS = 13
LNAME_WEIGHT = "700"
LNAME_OPACITY = "1"
LNAME_COLORS = {"Y": "#B39B00"}   # official yellow is unreadable as text
RIVER_W = 17
RIVER_R = 40
LAKE_R = 60
HATCH = "#9A9A9A"
DEMO_R = (3.7, 3.7)
IN = 8.5                    # font size for labels inside the Loop

SHORT = {
    "Merchandise Mart": "Merch. Mart",
}

# ---- The Loop -------------------------------------------------------------
LX0, LX1, LY0, LY1 = -122, 122, -80, 80
# Pink is next to Green (they share Lake St); Orange jogs in beside Green
# south of the Loop.
RING_K = {"G": 0, "Pink": 1, "Org": 2, "Brn": 3, "P": 4}
CL_X, SL_X = -40, 58              # north side: Clark/Lake, State/Lake
WW_Y, AW_Y = -25, 25              # east side: Washington/Wabash, Adams/Wabash
LIB_X, LVB_X = 60, -62            # south side: Library, LaSalle/Van Buren
WWL_Y, QU_Y = -25, 25             # west side: Washington/Wells, Quincy
RX = 22                           # Red (State St subway) through the Loop
BLX = -8                         # Blue (Dearborn subway) through the Loop
BLY = LY0 - P                     # Blue alongside Lake St, north of Green
IY = 18                           # Red/Blue subway stations inside the Loop at y -IY, 0, IY


def ring(line, start):
    """Closed ring for a Loop line, starting at junction corner `start`."""
    k = RING_K[line]
    x0, y0, x1, y1 = LX0 + k * P, LY0 + k * P, LX1 - k * P, LY1 - k * P
    nodes = [
        ("NW", J(f"{line}-NW", x0, y0)),
        ("", S("Clark/Lake", CL_X, y0)),
        ("", S("State/Lake", SL_X, y0)),
        ("NE", J(f"{line}-NE", x1, y0)),
        ("", S("Washington/Wabash", x1, WW_Y)),
        ("", S("Adams/Wabash", x1, AW_Y)),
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


LOOP_LABELS = {
    "Clark/Lake": "t",
    "State/Lake": "t",
    "Washington/Wabash": "r",
    "Adams/Wabash": "r",
    "Harold Washington Library-State/Van Buren": "b",
    "LaSalle/Van Buren": "b",
    "Quincy/Wells": "l",
    "Washington/Wells": "l",
}


def run(names, p0, p1, lab=None, first=0, last=None):
    """Stations evenly spaced from p0 to p1 (inclusive)."""
    n = len(names)
    out = []
    for i, nm in enumerate(names):
        t = i / (n - 1) if n > 1 else 0
        x = p0[0] + (p1[0] - p0[0]) * t
        y = p0[1] + (p1[1] - p0[1]) * t
        if isinstance(nm, tuple):
            nm, lb = nm
        else:
            lb = lab
        out.append(S(nm, round(x, 2), round(y, 2), lb))
    return out


# ---- North side corridor --------------------------------------------------
BX, PX, RNX, YX = LX0 + 3 * P, LX0 + 4 * P, LX0 + 5 * P, LX0 + 2 * P   # -92 -82 -72 -102
Y_MM, Y_CHI, Y_SED, Y_ARM = -123, -140, -162, -186
Y_FUL, Y_DIV, Y_WEL, Y_BEL = -208, -226, -244, -262
STEP_N = 12.5
RED_N = ["Addison", "Sheridan", "Wilson", "Lawrence", "Argyle", "Berwyn",
         "Bryn Mawr", "Thorndale", "Granville", "Loyola", "Morse", "Jarvis"]
Y_N = {nm: Y_BEL - STEP_N * (i + 1) for i, nm in enumerate(RED_N)}
Y_HOW = Y_BEL - STEP_N * 13
P_N = ["South Boulevard", "Main", "Dempster", "Davis", "Foster", "Noyes", "Central|P"]
Y_LIN = Y_HOW - STEP_N * 8

# ---- South side ------------------------------------------------------------
Y_ROOS = 122
GX = LX1                          # Green south along the east side line


LAYOUT = {
    "Red": [path(
        S("Howard", RNX, Y_HOW, "r"),
        *[S(nm, RNX, Y_N[nm], "r") for nm in reversed(RED_N)],
        S("Belmont", RNX, Y_BEL, "r"), S("Fullerton", RNX, Y_FUL, "r"),
        B(RNX, -196), S("North/Clybourn", -30, -178, "r"), B(RX, -158),
        S("Clark/Division", RX, -150, "r"), S("Chicago", RX, -134, "r"),
        S("Grand", RX, Y_MM, "r"),
        S("Lake", RX, -IY, "r", IN), S("Monroe|E", RX, 0, "r", IN),
        S("Jackson|E", RX, IY, "r", IN),
        S("Harrison", RX, 100, "r"), S("Roosevelt", RX, Y_ROOS),
        S("Cermak-Chinatown", RX, 153, "r"), S("Sox-35th", RX, 180, "r"),
        S("47th", RX, 204, "r"), S("Garfield", RX, 228, "r"),
        S("63rd", RX, 252, "r"), S("69th", RX, 274, "r"),
        S("79th", RX, 306, "r"), S("87th", RX, 328, "r"),
        S("95th/Dan Ryan", RX, 350, "r"),
    )],
    "P": [
        path(
            S("Linden", PX, Y_LIN, "r"),
            *run(list(reversed(P_N)), (PX, Y_HOW - STEP_N * 7), (PX, Y_HOW - STEP_N), "r"),
            S("Howard", PX, Y_HOW),
        ),
        # Purple Express stretch (Howard to the Loop): class "pexp" so the
        # page can fade it when no express trains run.
        pexp(
            S("Howard", PX, Y_HOW),
            S("Wilson", PX, Y_N["Wilson"]), S("Belmont", PX, Y_BEL),
            S("Wellington", PX, Y_WEL), S("Diversey", PX, Y_DIV),
            S("Fullerton", PX, Y_FUL), S("Armitage", PX, Y_ARM),
            S("Sedgwick", PX, Y_SED, "r"), S("Chicago|BP", PX, Y_CHI, "r"),
            S("Merchandise Mart", PX, Y_MM, "r"), J("P-NW", *ringpt("P", "NW")),
        ),
        pexp(ring("P", "NW")),
    ],
    "Brn": [
        path(
            *run(["Kimball", "Kedzie|Brn", "Francisco", "Rockwell", "Western|Brn",
                  "Damen|Brn"], (-380, -392), (-200, -392), "u"),
            B(-162, -392),
            S("Montrose|Brn", -162, -370, "l"), S("Irving Park|Brn", -162, -350, "l"),
            S("Addison|Brn", -162, -330, "l"), B(-162, -318),
            S("Paulina", -136, -302, "l"), S("Southport", -110, -284, "l"),
            B(BX, -272), S("Belmont", BX, Y_BEL),
            S("Wellington", BX, Y_WEL, "l"), S("Diversey", BX, Y_DIV, "l"),
            S("Fullerton", BX, Y_FUL), S("Armitage", BX, Y_ARM, "l"),
            S("Sedgwick", BX, Y_SED), S("Chicago|BP", BX, Y_CHI),
            S("Merchandise Mart", BX, Y_MM), J("Brn-NW", *ringpt("Brn", "NW")),
        ),
        ring("Brn", "NW"),
    ],
    "Y": [path(
        S("Dempster-Skokie", -270, -492, "l"), B(-232, -470),
        S("Oakton-Skokie", -190, -452, "t"), B(-130, Y_HOW),
        S("Howard", YX, Y_HOW),
    )],
    "Blue": [path(
        S("O'Hare", -900, -412, "u"), S("Rosemont", -820, -412, "u"),
        S("Cumberland", -740, -412, "u"), S("Harlem|N", -660, -412, "u"),
        S("Jefferson Park", -580, -412, "u"), B(-545, -412),
        *run(["Montrose|Blue", "Irving Park|Blue", "Addison|Blue", "Belmont|Blue",
              "Logan Square", "California|Blue", "Western|N", "Damen|Blue",
              "Division", "Chicago|Blue"], (-515, -386), (-196, -146), "r"),
        S("Grand|Blue", -164, -124, "r"), B(-134, BLY),
        S("Clark/Lake", CL_X, BLY), B(BLX, BLY),
        S("Washington|Blue", BLX, -IY, "l", IN), S("Monroe|W", BLX, 0, "l", IN),
        S("Jackson|W", BLX, IY, "l", IN), B(BLX, 120),
        S("LaSalle", -50, 120, "d"), S("Clinton|Blue", -158, 120, "d"),
        S("UIC-Halsted", -194, 120, "d"), S("Racine", -222, 120, "u"),
        S("Illinois Medical District", -285, 120, "d"),
        S("Western|S", -340, 120, "d"), S("Kedzie-Homan", -390, 120, "d"),
        S("Pulaski|Blue", -460, 120, "d"), S("Cicero|Blue", -515, 120, "d"),
        S("Austin|Blue", -590, 120, "d"), S("Oak Park|Blue", -640, 120, "d"),
        S("Harlem|S", -690, 120, "d"), S("Forest Park", -740, 120, "d"),
    )],
    "G": [
        path(
            *run(["Harlem/Lake", "Oak Park|G", "Ridgeland", "Austin|G", "Central|G",
                  "Laramie", "Cicero|G", "Pulaski|G", "Conservatory", "Kedzie|G",
                  "California|G", "Damen|G"], (-770, LY0), (-275, LY0), "u"),
            S("Ashland|G", -230, LY0, "u"), S("Morgan", -196, LY0, "d"),
            S("Clinton|G", -158, LY0, "d"),
            S("Clark/Lake", CL_X, LY0), S("State/Lake", SL_X, LY0),
            B(GX, LY0),
            S("Washington/Wabash", GX, WW_Y), S("Adams/Wabash", GX, AW_Y),
            S("Roosevelt", GX, Y_ROOS), S("Cermak-McCormick Place", GX, 163, "r"),
            S("35th-Bronzeville-IIT", GX, 185, "r"), S("Indiana", GX, 202, "r"),
            S("43rd", GX, 219, "r"), S("47th|G", GX, 236, "r"),
            S("51st", GX, 252, "r"), S("Garfield|G", GX, 270, "r"),
        ),
        path(
            S("Garfield|G", GX, 270), B(GX, 290),
            S("Halsted|G", -30, 290, "b"), S("Ashland/63rd", -90, 290, "b"),
        ),
        path(
            S("Garfield|G", GX, 270), B(GX, 290),
            S("King Drive", 165, 290, "b"), S("Cottage Grove", 235, 290, "b"),
        ),
    ],
    "Pink": [
        path(
            *run(["54th/Cermak", "Cicero|Pink", "Kostner", "Pulaski|Pink", "Central Park",
                  "Kedzie|Pink", "California|Pink", "Western|Pink", "Damen|Pink"],
                 (-640, 210), (-280, 210), "d"),
            B(-250, 210),
            S("18th", -250, 186, "l"), S("Polk", -250, 160, "l"),
            B(-250, LY0 + P),
            S("Ashland|G", -230, LY0 + P), S("Morgan", -196, LY0 + P),
            S("Clinton|G", -158, LY0 + P), J("Pink-NW", *ringpt("Pink", "NW")),
        ),
        ring("Pink", "NW"),
    ],
    "Org": [
        path(
            S("Midway", -420, 310, "b"), S("Pulaski|Org", -330, 286, "r"),
            S("Kedzie|Org", -260, 263, "r"), S("Western|Org", -205, 241, "r"),
            S("35th/Archer", -150, 216, "r"), S("Ashland|Org", -95, 191, "r"),
            S("Halsted|Org", -40, 166, "r"), B(10, 140), B(GX - P, 136),
            S("Roosevelt", GX - P, Y_ROOS), B(GX - P, 106), B(GX - 2 * P, 84),
            J("Org-SE", *ringpt("Org", "SE")),
        ),
        ring("Org", "SE"),
    ],
}

# Line-name labels near terminals: (line, x, y, anchor)
LINE_NAMES = [
    ("Red", RX - 12, 354.5, "end"), ("Blue", -900, -388, "middle"),
    ("Blue", -752, 124.5, "end"), ("Brn", -392, -388, "end"),
    ("G", -782, LY0 + 4.5, "end"), ("G", -60, 322, "middle"),
    ("G", 200, 324, "middle"), ("Org", -420, 338, "middle"),
    ("P", PX - 12, Y_LIN + 4.5, "end"), ("Pink", -652, 214.5, "end"),
    ("Y", -270, -508, "middle"),
]

# ---- Water ----------------------------------------------------------------
LAKE = [(40, -3000), (40, -330), (85, -215), (160, -150), (240, -118),
        (252, 40), (262, 150), (345, 420), (430, 3000), (6000, 3000), (6000, -3000)]
RIV_Y = -109                       # main stem: between Lake St (Blue) and Grand/Merch. Mart
RIVER = [
    # main stem along the north edge of the Loop, into the lake
    [(262, RIV_Y), (-138, RIV_Y)],
    # North Branch, north-west
    [(-138, RIV_Y), (-148, -150), (-190, -235), (-250, -330), (-275, -450), (-290, -3000)],
    # South Branch: south along the Loop's west side, then south-west
    [(-138, RIV_Y), (-138, 170), (-175, 228), (-330, 318), (-520, 352), (-3000, 380)],
]

TITLE = (30, 50, 34)                  # x, y offset from viewBox corner; size
SUBTITLE = (33, 70, 11)
LAKE_TEXT = (290, -260, 18, "#3B6A91")
# No fixed viewBox: build_map fits it around every station, label and line
# name, adds VIEW_MARGIN on all four sides, then widens to VIEW_ASPECT.
VIEW_MARGIN = 44
VIEW_ASPECT = 1.6

# Legend (lower right, in the lake): top-left of its first row, map units.
LEGEND = (350, 272)
LEGEND_TEXT = "#5B6873"       # grey, readable on the lake
AMBER = "#E0A030"


# ===========================================================================
# EXP-1: streets, expressways and landmarks (decorative, pointer-events none)
# ===========================================================================
import math as _m


def _off(pts, d):
    """Offset a polyline by d to the right of travel (SVG, y down); miter joins."""
    def nrm(a, b):
        dx, dy = b[0] - a[0], b[1] - a[1]
        h = _m.hypot(dx, dy)
        return -dy / h, dx / h
    out = []
    for i, p in enumerate(pts):
        if i == 0:
            nx, ny = nrm(pts[0], pts[1])
        elif i == len(pts) - 1:
            nx, ny = nrm(pts[-2], pts[-1])
        else:
            a, b = nrm(pts[i - 1], p), nrm(p, pts[i + 1])
            k = 1 + a[0] * b[0] + a[1] * b[1]
            nx, ny = (a[0] + b[0]) / k, (a[1] + b[1]) / k
        out.append((round(p[0] + nx * d, 2), round(p[1] + ny * d, 2)))
    return out


def _y_at(pts, x):
    """y of a polyline where it crosses x (first crossing)."""
    for a, b in zip(pts, pts[1:]):
        if min(a[0], b[0]) <= x <= max(a[0], b[0]) and a[0] != b[0]:
            return round(a[1] + (b[1] - a[1]) * (x - a[0]) / (b[0] - a[0]), 2)
    raise ValueError(x)


def _cut_y(pts, y):
    """Polyline cut where it first reaches y (going down the list)."""
    out = [pts[0]]
    for a, b in zip(pts, pts[1:]):
        if (a[1] - y) * (b[1] - y) <= 0 and a[1] != b[1]:
            t = (y - a[1]) / (b[1] - a[1])
            out.append((round(a[0] + (b[0] - a[0]) * t, 2), y))
            return out
        out.append(b)
    return out


# ---- Palette --------------------------------------------------------------
STREET_COLOR = "#DAD6CD"     # quiet: one step off the #F6F4EF land
STREET_W = 1.7
STREET_R = 16                # bend radius
EXPY_COLOR = "#CBC6BA"       # expressways: a little darker and wider
EXPY_W = 3.0
EXPY_R = 26
STREET_LABEL = "#A8A39A"     # lighter than station names (#454545)
STREET_LABEL_FS = 7.5
LANDMARK = "#9B9890"         # one muted grey for every icon
LANDMARK_LABEL = "#9B9890"
LANDMARK_LABEL_FS = 7
FAR = 3000                   # streets run off the map; the viewport clips them

# ---- Expressways ------------------------------------------------------------
# Kennedy: beside the Blue Line's O'Hare branch on the side away from its
# labels (south / south-west), then south between Morgan and Clinton to the
# Circle Interchange west of the river.
CIRCLE = (-175, 108)                       # Kennedy / Eisenhower / Dan Ryan
_k = _off([(-905, -412), (-545, -412), (-515, -386), (-196, -146)], 13)
_kd = (0.8, 0.6)                           # direction of the diagonal run
_t = (CIRCLE[0] - _k[-1][0]) / _kd[0]
KENNEDY = [(-858, _k[0][1])] + _k[1:] + [
    (round(_k[-1][0] + _kd[0] * _t, 2), round(_k[-1][1] + _kd[1] * _t, 2)), CIRCLE]
# Eisenhower: just north of the Blue Line's Forest Park branch (its labels
# hang below the line).
EISENHOWER = [(-FAR, 108), (-748, 108), CIRCLE]
# Dan Ryan: south from the Circle across the Forest Park branch, south-east
# under Roosevelt and the Orange Line, then down the Red Line's west side
# (the Red Line runs in its median).
DR_X = 12
DAN_RYAN = [CIRCLE, (CIRCLE[0], 124), (DR_X, 150), (DR_X, 338)]
# Stevenson: north-west of the Orange Line (whose labels sit south-east),
# well north of Midway, then along the river / canal to the south-west.
_org = [(-420, 310), (-330, 286), (-260, 263), (-205, 241), (-150, 216), (-95, 191), (-40, 166)]
_s = _off(_org, -17)
STEVENSON = [(-FAR, 360), (-540, 322)] + _s[1:] + [(-31, 146.4)]
EXPRESSWAYS = [
    dict(slug="kennedy", name="Kennedy Expy", pts=KENNEDY, near=[(-720, -396)]),
    dict(slug="eisenhower", name="Eisenhower Expy", pts=EISENHOWER, near=[(-560, 104)]),
    dict(slug="dan-ryan", name="Dan Ryan Expy", pts=DAN_RYAN, near=[(4, 262)]),
    dict(slug="stevenson", name="Stevenson Expy", pts=STEVENSON, near=[(-290, 258)]),
]

# ---- Streets --------------------------------------------------------------
def _roos(x):
    """Roosevelt Rd runs from Roosevelt station (y 122) west-south-west to
    the Pink Line between Polk and 18th."""
    if x >= -20:
        return round(122 + (17 - x) * 12 / 37, 2)
    return round(134 + (-20 - x) * (173 - 134) / (250 - 20), 2)


def _stev(x):
    return _y_at(STEVENSON, x)


SHORE = [(40, -380), (40, -330), (85, -215), (160, -150), (240, -118),
         (252, 40), (262, 150), (345, 420)]
LSD = _cut_y(_off(SHORE, 10), 300)          # Lake Shore Dr: 10 inside the shore

STREETS = [
    # north-south, west to east
    dict(slug="cicero", name="Cicero Ave", near=[(-528, -250)], pts=[
        (-555, -FAR), (-555, -412), (-500, -80), (-515, 120), (-595, 210), (-595, FAR)]),
    dict(slug="western", name="Western Ave", near=[(-300, -150)], pts=[
        (-236, -FAR), (-236, -392), (-302, -226), (-297, -80), (-340, 120),
        (-325, 210), (-325, _stev(-325))] + [p for p in _s if -325 < p[0] < -205] + [
        (-205, _stev(-205)), (-205, 241), (-205, FAR)]),
    dict(slug="ashland", name="Ashland Ave", near=[(-125, -430)], pts=[
        (-125, -FAR), (-125, -296), (-231, -173), (-230, -80), (-230, -68),
        (-250, -50), (-250, 173), (-95, _roos(-95)), (-95, 191), (-90, 290), (-90, FAR)]),
    dict(slug="halsted", name="Halsted St", near=[(-40, 222)], pts=[
        (-194, 108), (-194, _roos(-194)), (-40, _roos(-40)), (-40, 166), (-30, 290), (-30, FAR)]),
    # State St: the Red Line's subway runs under it, so the street is hidden
    # beneath the line; its name sits just west of the Red Line south of the Loop.
    dict(slug="state", name="State St", near=[(14, 100)], label_gap=11, pts=[(22, -176), (22, 150)]),
    dict(slug="michigan", name="Michigan Ave", near=[(150, 60)], pts=[
        (142, 150), (142, -126), (160, -146)]),
    dict(slug="lake-shore", name="Lake Shore Dr", near=[(70, -300), (262, 230)], pts=LSD),
    # east-west, north to south
    dict(slug="irving-park", name="Irving Park Rd", near=[(-780, -362)], pts=[
        (-FAR, -359), (-480, -359), (-162, -350), (-125, -350)]),
    dict(slug="belmont", name="Belmont Ave", near=[(-660, -309)], pts=[
        (-FAR, -306), (-409, -306), (-90, -262), (FAR, -262)]),
    dict(slug="north", name="North Ave", near=[(-610, -202)], pts=[
        (-FAR, -199), (-267, -199), (-120, -176), (-30, -178), (FAR, -178)]),
    dict(slug="chicago", name="Chicago Ave", near=[(-400, -149)], pts=[
        (-FAR, -146), (-196, -146), (-80, -140), (22, -134), (FAR, -134)]),
    dict(slug="madison", name="Madison St", near=[(-640, -12), (190, -12)], pts=[
        (-FAR, -9), (FAR, -9)]),
    dict(slug="roosevelt", name="Roosevelt Rd", near=[(180, 125)], pts=[
        (-266, _roos(-266)), (-250, 173), (-20, 134), (17, 122), (FAR, 122)]),
]

# ---- Land added on the lake: Museum Campus / Northerly Island (Soldier Field
# sits on it, east of Lake Shore Dr). Navy Pier is a landmark (below).
LANDFILL = [[(256, 96), (304, 100), (318, 172), (268, 184)]]
LANDFILL_R = 12

# ---- Landmarks --------------------------------------------------------------
# kind: ballpark | field | arena | airport | pier. Label hint t/b/l/r or None.
LANDMARKS = [
    dict(slug="wrigley-field", name="Wrigley Field", kind="ballpark", x=-103, y=-298, size=11, label="t",
         label_rows=["Wrigley", "Field"]),
    dict(slug="rate-field", name="Rate Field", kind="ballpark", x=-12, y=180, size=12, label="b"),
    dict(slug="soldier-field", name="Soldier Field", kind="field", x=288, y=134, size=15, label="b"),
    dict(slug="united-center", name="United Center", kind="arena", x=-287, y=3, size=14, label="b"),
    # x, size: the pier runs from inside the shore (x - size/2) out into the lake
    dict(slug="navy-pier", name="Navy Pier", kind="pier", x=238, y=-128, size=64, label="t",
         label_dx=12, label_color=LEGEND_TEXT),
    dict(slug="ohare", name="O'Hare", kind="airport", x=-927, y=-413, size=16, label=None),
    dict(slug="midway", name="Midway", kind="airport", x=-452, y=318.5, size=10.5, label=None),
]
