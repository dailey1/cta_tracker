"""Map v4 layout (EXP-1): v3 plus one shade darker water, quiet background
streets and expressways, and a few grey landmark icons (ballparks, Soldier
Field, United Center, Navy Pier, the airports). Station and line geometry is
exactly v3's (imported, not copied: the topology and core tables don't change).

Streets are placed relative to the stations and lines, not by true
coordinates: the map is a loose schematic, so a street bends where the lines
do and jogs along a crossing road where the schematic shifts sideways.
"""
from layout_v3 import *  # noqa: F401,F403  (stations, lines, palette, water)

WATER = "#81A9C9"           # one shade darker than v3, still grey-blue (Blue Line renders ~#5DC0E4)
LAKE_TEXT = (290, -260, 18, "#3B6A91")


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


# ---- Station references (single source) -------------------------------------
# Decoration follows the stations: every street waypoint meant to pass a
# station, and every landmark, is computed from the station nodes above, so
# moving a station moves its streets. build_map checks the result (`through`
# and `near`) and fails the build if anything drifted.
def node(ref):
    """(line, node name) for a station reference "Name|Line", e.g.
    "Cicero|Blue", "Addison|Red", "Chicago|Brn" (matches "Chicago|BP"), or
    with the layout's own tag when a line has two: "Western|S|Blue"."""
    name, _, line = ref.rpartition("|")
    if line not in LAYOUT:
        raise ValueError(f"station ref {ref!r}: no line {line!r}")
    hits = {n["name"]: (n["x"], n["y"]) for pth in LAYOUT[line] for n in pth["nodes"]
            if n["k"] == "s" and name in (n["name"], n["name"].partition("|")[0])}
    if len(hits) != 1:
        raise ValueError(f"station ref {ref!r}: {len(hits)} matches {sorted(hits)}")
    return line, next(iter(hits))


def at(ref, dx=0, dy=0):
    """Map position of a station reference (see node), plus an offset."""
    line, name = node(ref)
    x, y = next((n["x"], n["y"]) for pth in LAYOUT[line] for n in pth["nodes"]
                if n["k"] == "s" and n["name"] == name)
    return (round(x + dx, 2), round(y + dy, 2))


def _simplify(pts):
    """Drop points that sit on the straight line through their neighbours."""
    out = [pts[0]]
    for p, q in zip(pts[1:], pts[2:]):
        a = out[-1]
        if abs((p[0] - a[0]) * (q[1] - a[1]) - (p[1] - a[1]) * (q[0] - a[0])) > 0.5 * _m.dist(a, q):
            out.append(p)
    return out + [pts[-1]]


def line_run(a, b):
    """The drawn line's points (stations and bends) from station a to b,
    both on one layout path of the same line, e.g. ("Midway|Org", "Halsted|Org")."""
    la, na = node(a)
    lb, nb = node(b)
    assert la == lb, (a, b)
    for pth in LAYOUT[la]:
        names = [n.get("name") for n in pth["nodes"]]
        if na in names and nb in names:
            i, j = names.index(na), names.index(nb)
            seq = pth["nodes"][i:j + 1] if i <= j else pth["nodes"][j:i + 1][::-1]
            return _simplify([(n["x"], n["y"]) for n in seq])
    raise ValueError(f"no single {la} path from {a} to {b}")


def _mid(p, q):
    return (round((p[0] + q[0]) / 2, 2), round((p[1] + q[1]) / 2, 2))


def _x_at(pts, y):
    """x of a polyline where it first reaches y."""
    for a, b in zip(pts, pts[1:]):
        if min(a[1], b[1]) <= y <= max(a[1], b[1]) and a[1] != b[1]:
            return round(a[0] + (b[0] - a[0]) * (y - a[1]) / (b[1] - a[1]), 2)
    raise ValueError(y)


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
# labels (south / south-west; Q64), then south between Morgan and Clinton to
# the Circle Interchange west of the river.
_BLUE_W = at("UIC-Halsted|Blue")                   # the Forest Park branch, y 120
CIRCLE = (_mid(_BLUE_W, at("Clinton|Blue"))[0], _BLUE_W[1] - P)   # Kennedy / Eisenhower / Dan Ryan
_k = _off(line_run("O'Hare|Blue", "Chicago|Blue"), 13)
_kd = (0.8, 0.6)                           # direction of the diagonal run
_t = (CIRCLE[0] - _k[-1][0]) / _kd[0]
KENNEDY = [(at("O'Hare|Blue")[0] + 42, _k[0][1])] + _k[1:] + [
    (round(_k[-1][0] + _kd[0] * _t, 2), round(_k[-1][1] + _kd[1] * _t, 2)), CIRCLE]
# Eisenhower: just north of the Blue Line's Forest Park branch (its labels
# hang below the line).
EISENHOWER = [(-FAR, CIRCLE[1]), (at("Forest Park|Blue")[0] - 8, CIRCLE[1]), CIRCLE]
# Stevenson: north-west of the Orange Line (whose labels sit south-east),
# well north of Midway, then along the river / canal to the south-west. It
# ends where it merges into the Dan Ryan, just north-west of Halsted (Orange).
_s = _off(line_run("Midway|Org", "Halsted|Org"), -17)
STEVENSON = [(-FAR, 360), (-540, 322)] + _s[1:]
# Dan Ryan: due south from the Circle (crossing the Forest Park branch and
# Roosevelt at right angles), east along the Stevenson's end (parallel to
# Roosevelt, north of Halsted (Orange)), then down the Red Line's west side
# (the Red Line runs in its median). A tighter bend radius keeps the
# Roosevelt crossing on the straight.
DR_X = RX - 10
DR_Y = _s[-1][1]
DAN_RYAN = [CIRCLE, (CIRCLE[0], DR_Y), (DR_X, DR_Y), (DR_X, at("95th/Dan Ryan|Red")[1] - 12)]
EXPRESSWAYS = [
    dict(slug="kennedy", name="Kennedy Expy", pts=KENNEDY, label_at=[(-720, -396)]),
    dict(slug="eisenhower", name="Eisenhower Expy", pts=EISENHOWER, label_at=[(-560, 104)]),
    dict(slug="dan-ryan", name="Dan Ryan Expy", pts=DAN_RYAN, label_at=[(4, 262)], radius=12,
         through=[("Sox-35th|Red", RX - DR_X), ("87th|Red", RX - DR_X)]),
    dict(slug="stevenson", name="Stevenson Expy", pts=STEVENSON, label_at=[(-290, 258)]),
]

# ---- Streets --------------------------------------------------------------
# `through`: stations the street must pass (checked by build_map, within
# ST_R + 2 of the drawn path); `label_at`: where its name should go.
# Roosevelt Rd: from Roosevelt station west, one lane-pitch south of the
# Forest Park branch, to Racine, then down to the Pink Line between Polk
# and 18th (where it stops under the line, Q59). Flat through the Circle
# Interchange so the Dan Ryan and Halsted cross it at right angles.
_ROOS_PINK = _mid(at("Polk|Pink"), at("18th|Pink"))   # Roosevelt meets the Pink Line
_ROOS_E = at("Roosevelt|Red", -5)                     # just west of Roosevelt (Red)
ROOS_W_Y = Y_ROOS + P                                 # west of the Loop: south of the Blue Line
ROOSEVELT = [_ROOS_PINK, (at("Racine|Blue")[0] - 4, ROOS_W_Y), (-20, ROOS_W_Y), _ROOS_E, (FAR, _ROOS_E[1])]


def _stev(x):
    return _y_at(STEVENSON, x)


# Lake Shore Dr: 10 inside the shoreline (the lake polygon's land edge).
SHORE = [(LAKE[0][0], -380)] + [p for p in LAKE[1:] if abs(p[0]) < 1000 and abs(p[1]) < 1000]
LSD = _cut_y(_off(SHORE, 10), 300)

_ASH_N = at("Paulina|Brn", 11, 6)          # Ashland Ave, between Paulina and Southport
_WEST_G = (_mid(at("California|G"), at("Damen|G"))[0], LY0)   # Western: no Green station
_WEST_STEV = [p for p in _s if at("Western|Pink")[0] < p[0] < at("Western|Org")[0]]
_X_WP, _X_WO = at("Western|Pink")[0], at("Western|Org")[0]
_PINK_X = at("Polk|Pink")[0]
_X_HAL, _X_HALO, _X_ASHO = at("UIC-Halsted|Blue")[0], at("Halsted|Org")[0], at("Ashland|Org")[0]
_X_CIC = at("Jefferson Park|Blue", 25)[0]  # Cicero crosses the O'Hare branch here
_X_CP, _X_MW = at("Cicero|Pink")[0], at("Midway|Org")[0]
MICHIGAN_X = LX1 + 20                      # a block east of Wabash (the Loop's east side)
MADISON_Y = -9                             # between Washington and Monroe (no station on it)

STREETS = [
    # north-south, west to east
    # Cicero: Midway station is on Cicero, but the schematic draws Midway
    # east of Pink Cicero, so south of the Pink Line the street jogs east
    # along the Stevenson (hidden under it, like Western) and runs south
    # through Midway station, past the plane.
    dict(slug="cicero", name="Cicero Ave", label_at=[(-528, -250)],
         through=["Cicero|G", "Cicero|Blue", "Cicero|Pink", "Midway|Org"], pts=[
             (_X_CIC, -FAR), (_X_CIC, at("O'Hare|Blue")[1]), at("Cicero|G"), at("Cicero|Blue"),
             at("Cicero|Pink"), (_X_CP, _stev(_X_CP))] + [p for p in STEVENSON if _X_CP < p[0] < _X_MW] + [
             (_X_MW, _stev(_X_MW)), at("Midway|Org"), (_X_MW, FAR)]),
    dict(slug="western", name="Western Ave", label_at=[(-300, -150)],
         through=["Western|Brn", "Western|N|Blue", "Western|S|Blue", "Western|Pink", "Western|Org"], pts=[
             (at("Western|Brn")[0], -FAR), at("Western|Brn"), at("Western|N|Blue"), _WEST_G,
             at("Western|S|Blue"), at("Western|Pink"), (_X_WP, _stev(_X_WP))] + _WEST_STEV + [
             (_X_WO, _stev(_X_WO)), at("Western|Org"), (_X_WO, FAR)]),
    # Ashland and Halsted: the schematic draws the Orange Line east of
    # their true positions, so each jogs east along the Stevenson (hidden
    # under it, like Western) instead of along Roosevelt (Q55: short jogs
    # along a crossing road). Neither crosses the Dan Ryan, as in life.
    dict(slug="ashland", name="Ashland Ave", label_at=[(-125, -430)],
         through=["Division|Blue", "Ashland|G", "Polk|Pink", "18th|Pink", "Ashland|Org", "Ashland/63rd|G"], pts=[
             (_ASH_N[0], -FAR), _ASH_N, at("Division|Blue"), at("Ashland|G"), at("Ashland|G|Pink"),
             (_PINK_X, at("Ashland|G|Pink")[1] + 18), (_PINK_X, _stev(_PINK_X))] + [
             p for p in STEVENSON if _PINK_X < p[0] < _X_ASHO] + [
             (_X_ASHO, _stev(_X_ASHO)), at("Ashland|Org"), at("Ashland/63rd|G"), (at("Ashland/63rd|G")[0], FAR)]),
    dict(slug="halsted", name="Halsted St", label_at=[(-40, 222)],
         through=["UIC-Halsted|Blue", "Halsted|Org", "Halsted|G"], pts=[
             (_X_HAL, CIRCLE[1]), (_X_HAL, _stev(_X_HAL))] + [p for p in STEVENSON if _X_HAL < p[0]] + [
             (_X_HALO, DR_Y), at("Halsted|Org"), at("Halsted|G"), (at("Halsted|G")[0], FAR)]),
    # State St: the Red Line's subway runs under it, so the street is hidden
    # beneath the line; its name sits just west of the Red Line south of the Loop.
    dict(slug="state", name="State St", label_at=[(14, 100)], label_gap=11,
         through=["Chicago|Red", "Lake|Red", "Harrison|Red"],
         pts=[at("Clark/Division|Red", 0, -26), at("Cermak-Chinatown|Red", 0, -3)]),
    # Michigan Ave runs north until it meets Lake Shore Dr (at Oak St).
    dict(slug="michigan", name="Michigan Ave", label_at=[(150, 60)], pts=[
        (MICHIGAN_X, 150), (MICHIGAN_X, _y_at(LSD, MICHIGAN_X))]),
    dict(slug="lake-shore", name="Lake Shore Dr", label_at=[(70, -300), (262, 230)], pts=LSD),
    # east-west, north to south
    # Irving Park Rd stops at Ashland: further east the schematic squeezes
    # the Red Line's north side, so y -350 there is Bryn Mawr, about two
    # miles north of the real Irving Park; drawn on, it would cross the
    # Purple/Red stack at the wrong station (Q59).
    dict(slug="irving-park", name="Irving Park Rd", label_at=[(-780, -362)],
         through=["Irving Park|Blue", "Irving Park|Brn"], pts=[
             (-FAR, at("Irving Park|Blue")[1]), at("Irving Park|Blue"), at("Irving Park|Brn"),
             (_ASH_N[0], at("Irving Park|Brn")[1])]),
    dict(slug="belmont", name="Belmont Ave", label_at=[(-660, -309)],
         through=["Belmont|Blue", "Belmont|Brn", "Belmont|Red"], pts=[
             (-FAR, at("Belmont|Blue")[1]), at("Belmont|Blue"), at("Belmont|Brn"), (FAR, Y_BEL)]),
    dict(slug="north", name="North Ave", label_at=[(-610, -202)],
         through=["Damen|Blue", "North/Clybourn|Red"], pts=[
             (-FAR, at("Damen|Blue")[1]), at("Damen|Blue"), (-120, (Y_ARM + Y_SED) / 2),
             at("North/Clybourn|Red"), (FAR, at("North/Clybourn|Red")[1])]),
    dict(slug="chicago", name="Chicago Ave", label_at=[(-400, -149)],
         through=["Chicago|Blue", "Chicago|Brn", "Chicago|Red"], pts=[
             (-FAR, at("Chicago|Blue")[1]), at("Chicago|Blue"), _mid(at("Chicago|Brn"), at("Chicago|P")),
             at("Chicago|Red"), (FAR, at("Chicago|Red")[1])]),
    dict(slug="madison", name="Madison St", label_at=[(-640, -12), (190, -12)], pts=[
        (-FAR, MADISON_Y), (FAR, MADISON_Y)]),
    dict(slug="roosevelt", name="Roosevelt Rd", label_at=[(180, 125)],
         through=["Roosevelt|Red", "Roosevelt|Org", "Roosevelt|G"], pts=ROOSEVELT),
]

# ---- Land added on the lake: Museum Campus / Northerly Island (Soldier Field
# sits on it, east of Lake Shore Dr). Navy Pier is a landmark (below).
LANDFILL = [[(256, 96), (304, 100), (318, 172), (268, 184)]]
LANDFILL_R = 12

# ---- Landmarks --------------------------------------------------------------
# kind: ballpark | field | arena | airport | pier. Label hint t/b/l/r or None.
# near: the station the icon is placed from (x, y = station + dx, dy; build_map
# checks it stays within `within`, default 60), or "landfill" / "shore".
def _lm(near, dx=0, dy=0, **kw):
    x, y = at(near, dx, dy)
    return dict(kw, near=near, dx=dx, dy=dy, x=x, y=y)


NAVY_PIER_Y = -128
_PIER_LEN = 64
LANDMARKS = [
    # Wrigley Field is at Clark & Addison, just west of the Red Line, but on
    # the schematic the Purple and Brown Lines fill that side; so it sits
    # level with Addison (Red), just east of the station's label (Q61).
    _lm("Addison|Red", 54, 0, within=60, slug="wrigley-field", name="Wrigley Field", kind="ballpark",
        size=11, label="r", label_rows=["Wrigley", "Field"]),
    _lm("Sox-35th|Red", -34, 0, slug="rate-field", name="Rate Field", kind="ballpark", size=12, label="b"),
    dict(slug="soldier-field", name="Soldier Field", kind="field", near="landfill", x=288, y=134, size=15,
         label="b"),
    # United Center: Madison St between Damen and Ashland (the Green Line
    # stations), south of Madison, west of the Pink Line (Ashland Ave).
    _lm("Damen|G", 11, 84, within=90, slug="united-center", name="United Center", kind="arena", size=14,
        label="l", label_rows=["United", "Center"]),
    # The pier runs from just inside the shore (x - size/2) out into the
    # lake. Its label sits on the water, so it takes the legend's darker
    # grey (LEGEND_TEXT): the landmark grey is too faint on the lake blue.
    dict(slug="navy-pier", name="Navy Pier", kind="pier", near="shore",
         x=round(_x_at(SHORE, NAVY_PIER_Y) - 9 + _PIER_LEN / 2, 2), y=NAVY_PIER_Y, size=_PIER_LEN, label="t",
         label_dx=12, label_color=LEGEND_TEXT),
    _lm("O'Hare|Blue", -27, -1, slug="ohare", name="O'Hare", kind="airport", size=16, label=None),
    _lm("Midway|Org", -22, 0, slug="midway", name="Midway", kind="airport", size=10.5, label=None),
]
