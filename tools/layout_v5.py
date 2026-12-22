"""Map v5 layout (EXP-1, third pass): v4's stations, lines and water, with

- no streets or expressways (owner: they only make sense to scale);
- landmarks (stadiums, museums, parks, ...) in one darker grey style, from
  tools/landmarks_v5.py, drawn with the shared icons in tools/icons.py;
- the natural shoreline (no Museum Campus landfill), Soldier Field on the
  mainland, a longer Navy Pier with its Ferris wheel;
- runway diagrams for O'Hare (8 runways) and Midway (5), at one scale;
- faint neighbourhood names (tools/neighborhoods_v5.py);
- station labels on either side of their line (LABEL_SIDE, plus automatic
  flips where a landmark needs the room);
- a compass rose in the lake and "The Loop" in the title.

Drawn and checked by tools/mapdeco_v5.py (the build fails on overlaps; use
--lenient for drafts). Station and line geometry is exactly v3/v4's, so
data/network.json and core's tables don't change.
"""
from layout_v4 import *  # noqa: F401,F403  (stations, lines, palette, water)
from layout_v4 import at, node, _x_at  # noqa: F401  (underscore names aren't star-exported)

DECO = "v5"                  # build_map: draw and check with mapdeco_v5

# v4 decoration off: v5 draws its own (mapdeco_v5).
STREETS = []
EXPRESSWAYS = []
LANDMARKS = []
LANDFILL = []                # natural shoreline: no Museum Campus peninsula

# Fixed frame (v4's fitted viewBox), so flipping a label never moves the
# map; mapdeco_v5 checks that every label and decoration stays inside it.
VIEWBOX = (-1021, -577, 1567, 979)
FRAME_MARGIN = 8

# ---- Title ------------------------------------------------------------------
TITLE_TEXT = "Chicago &#8216;L&#8217;"
TITLE_PLAIN = "Chicago 'L'"            # for measuring
# Owner: three tiers. Title, then "The Loop" at subtitle size, then
# "Live Train Map" smaller (TAGLINE: x, y, size, text, plain).
SUBTITLE = (33, 75, 15)
SUBTITLE_TEXT = "THE LOOP"
SUBTITLE_PLAIN = "THE LOOP"
TAGLINE = (34, 92, 9, "LIVE TRAIN MAP", "LIVE TRAIN MAP")

# ---- River ------------------------------------------------------------------
# v3's river with the confluence and the South Branch 5 units further west
# (centre -143, was -138), so the Sears Tower fits on the east bank between
# the river and the Loop's Wells St side, as in life. Still clear of Clinton
# (Green, Blue) and Grand (Blue), which stand west of the river.
_RX = -143
RIVER = [
    [(262, RIV_Y), (_RX, RIV_Y)],
    [(_RX, RIV_Y), (-150, -150), (-190, -235), (-250, -330), (-275, -450), (-290, -3000)],
    [(_RX, RIV_Y), (_RX, 170), (-178, 228), (-330, 318), (-520, 352), (-3000, 380)],
]

# ---- Line names (owner: Yellow and Orange off the water, Brown clear of
# Montrose (Blue)). (line, x, y, anchor); checked against water and labels.
_LN = {("Blue", "middle"): ("Blue", -845, -388, "middle"),   # east of O'Hare's south runways
       ("Blue", "end"): ("Blue", -757, 124.5, "end"),          # a little clear of Forest Park
       ("Pink", "end"): ("Pink", -657, 214.5, "end"),          # and of 54th/Cermak
       ("Y", "middle"): ("Y", -290, -511, "end"),              # above Dempster-Skokie, east of the river
       ("Org", "middle"): ("Org", -420, 372, "middle"),         # south of Midway, across the river
       ("Brn", "end"): ("Brn", -390, -404, "end")}
LINE_NAMES = [_LN.get((ln[0], ln[3]), ln) for ln in LINE_NAMES]

# ---- Landmark style (every landmark shares it) --------------------------------
LM_INK = "#6E6A62"           # a touch darker than v5.0's #77736B, still well under station names (#454545)
LM_STROKE_W = 1.3            # icon outlines (v4: ~0.8-1.1)
LM_FILL_OPACITY = 0.35
LM_LABEL = "#67635B"
LM_LABEL_FS = 10             # station names are 9.5 px, weight 500, #454545: these stay lighter (400, grey)
LM_LABEL_WEIGHT = "400"
LM_LABEL_SPACING = 0.3
LM_LABEL_GAP = 2.5
LM_WITHIN = 120              # default: a landmark at most this far from its anchor station
LM_ON_WATER = "#4F5D69"      # labels on the lake (Navy Pier): darker, readable on blue

# Landmark icons may sit on the faint neighbourhood wash (the two catalogs
# were made in parallel); runways, the pier, labels and lanes may not.
HOOD_CHECK_LANDMARKS = False

# Placement fixes on top of tools/landmarks_v5.py (slug -> changed keys),
# and the ones left out where the map is crowded (priority 2/3 first).
LM_SIZE_SCALE = 1.6          # owner (2026-12-22): icons bigger and more prominent
# Owner: fewer, bigger landmarks; the lesser-known ones go, every stadium stays.
LM_DROP = {"north-park-univ", "buckingham-fountain", "montrose-beach",
           "logan-square", "garfield-conservatory", "wright-home", "douglass-park",
           "mexican-art", "iit"}
LM_ADJUST = {
    "adler-planetarium": dict(dx=240, dy=11, within=250, label_side="right", label_gap=8,
                              label="Adler\nPlanetarium"),  # on the causeway's round point (Northerly Island)
    "hancock": dict(dx=94, dy=-8, label_side="below"),  # clear of the Clark/Division label
    "soldier-field": dict(dx=129, dy=56, within=150, label_side="below", label="Soldier\nField"),  # mainland, south of the causeway, by Burnham Harbor
    "wrigley-field": dict(dx=60, dy=3, label="Wrigley\nField"),
    "uptown-theatres": dict(dy=-40, label="Uptown\nTheatres"),
    "holocaust-museum": dict(dx=-30, dy=30, label_side="left", label="Holocaust\nMuseum"),  # west of the North Branch, as in life
    "uchicago": dict(label_side="right"),              # its label clear of the museum's
    "msi": dict(dy=-54, label_side="left", label="Sci. & Industry\nMuseum"),  # label on land, clear of the shore
    "field-museum": dict(dx=84, dy=18, label="Field\nMuseum"),         # two rows: clear of the Green Line
    "united-center": dict(dx=5),                        # clear of the Pink Line
    "chinatown": dict(dx=-34, dy=30, within=60, label_side="below"),  # south-west of Cermak-Chinatown, under the Halsted (Orange) label
    "rate-field": dict(dx=-18, dy=40, label_side="left"),  # west of the Dan Ryan, south of Chinatown
}

# ---- Lakefront land: Navy Pier and the Museum Campus -----------------------------
# Owner (2026-12-22): Navy Pier at the size of the owner's sketch (from the
# shore east of Hancock far out into the lake, along the river's north bank),
# shaped like the real thing; and Burnham Harbor / Northerly Island by Soldier
# Field the same way. Owner (round 2): one connected landmass, no nubs; every
# shape in the plain land colour (no park green, no sand), no lagoon.
# Drawn by mapdeco_v5 over the water as overlapping pieces whose union is the
# land: outlines go under the fills, so only the outer edge shows; outlines
# are clipped to the lake so each shape grows out of the shore. Every piece's
# land end starts LAKEFRONT_LAND inside the shore.
LAKEFRONT_EDGE = 0.8         # faint outline on the water side (LM_INK, 0.5 opacity)
LAKEFRONT_LAND = 4

# Navy Pier (Grand / Illinois): a long straight pier with a wider, rounded
# head, growing out of a broad base at the shore (the pier root and Polk Bros
# Park, a little wider than the pier, reaching south toward the river).
# Milton Lee Olive Park is a trapezoid north of it: its west edge runs from
# the shore (Ohio Street Beach, south-west) diagonally up to the north-east,
# flat north edge, straight east edge; between it and the pier a rectangular
# slip, closed at its west end by the base.
NAVY_PIER_Y = -132.5         # pier centre line; body y -143..-122 (river's north bank -117.5)
PIER_W = 21
PIER_X1 = 425                # east tip
PIER_HEAD = (26, 32)         # wider east end: length, width
PIER_R = 3                   # corner rounding (the head's east end is round)
PIER_BASE = (242, -155, -119.3)  # pier root + Polk Bros Park: east x (the slip's west end), north y, south y
OLIVE_PARK = dict(sw_y=-160, nw=(226, -196), ne_x=300, s_y=-153)   # slip: y -153..-143, x 242..300
# Owner: the wheel stands out on the pier, by its name; it may overhang the
# water a little (the pier is thinner than the wheel), drawn darker to read on blue.
FERRIS = dict(x=332, y=-134, size=26, ink="#5A564F")   # wheel box centred here
PIER_LABEL_X = 377           # "Navy Pier" centred here, on the pier east of the wheel

# Museum Campus: Shedd stays on the mainland; a causeway (Solidarity Dr) runs
# east to the Adler Planetarium's round point; Northerly Island, one stretch
# of land, runs south from it; Burnham Harbor is the water between the island
# and the mainland, open to the lake at its south end.
CAUSEWAY = (128, 140, 352)   # y north, y south, east x (joins the round point); owner: 1.5x thicker
ADLER_POINT = (362, 133, 13) # round point: centre x, y, radius (room for the Adler icon)
NORTHERLY_ISLAND = [(334, 130), (366, 130), (378, 160), (382, 222), (372, 234),
                    (356, 232), (346, 206), (331, 162)]
ISLAND_R = 8
# Landmarks whose icon may sit on the lakefront land (the rest must keep off
# it). Adler goes on the round point: near="Roosevelt|G", dx=240, dy=11, within=250.
LAKEFRONT_LANDMARKS = {"adler-planetarium"}
BURNHAM_HARBOR = dict(text=["BURNHAM", "HARBOR"], x=303, y=186, fs=7.5, spacing=1.6,
                      fill="#3B6A91", opacity=0.8)   # water-label style, quieter than LAKE MICHIGAN

# ---- Airports: runway diagrams, one scale for both (map units per 1000 ft) -----
RWY_SCALE = 5.0
RWY_W = 1.7
RWY_INK = "#6B675F"
# Owner (2026-12-22): a lighter grey squircle behind each runway diagram
# (mapdeco_v5.squircle: superellipse corners, exponent APRON_N; corner radius
# APRON_R x half the short side; APRON_PAD clear of the runway ends).
APRON_FILL = "#E3E0D9"
APRON_PAD = 5.0
APRON_N = 5.0
APRON_R = 1.0
# Runways as (name, centre x, centre y, heading in degrees true, length),
# kft from the airfield's centre; x east, y south. Simplified from the FAA
# airport diagrams: right count, rough relative position and length.
# O'Hare: three east-west runways north of the terminal, three south of it,
# the two NE-SW runways either side of the terminal core.
OHARE_RWYS = [
    ("9L-27R", 0.6, -7.6, 90, 7.5),
    ("9C-27C", -0.6, -6.1, 90, 11.2),
    ("9R-27L", -0.2, -4.6, 90, 8.0),
    ("10L-28R", 0.0, 2.2, 90, 13.0),
    ("10C-28C", 0.6, 3.9, 90, 10.8),
    ("10R-28L", -0.6, 5.6, 90, 7.5),
    ("4L-22R", 0.3, -1.2, 45, 7.5),
    ("4R-22L", -4.9, -1.2, 45, 8.1),
]
# Midway: a one-mile square; 13C and 4R run corner to corner, each with a
# parallel (13L north-east of 13C, 13R short to the south-west; 4L north-west of 4R).
MIDWAY_RWYS = [
    ("4L-22R", -0.75, -0.75, 45, 5.5),
    ("4R-22L", 0.2, 0.2, 45, 6.4),
    ("13C-31C", 0.0, 0.0, 135, 6.5),
    ("13L-31R", 0.85, -0.85, 135, 5.1),
    ("13R-31L", -0.9, 0.9, 135, 3.9),
]
# Placed from the terminal stations. O'Hare: the Blue Line ends between the
# north and south runways, at the terminal core, as in life. Midway: the
# airfield is west of the station.
AIRPORTS = [
    dict(slug="ohare", name="O'Hare", near="O'Hare|Blue", dx=-20, dy=5.4, runways=OHARE_RWYS),
    dict(slug="midway", name="Midway", near="Midway|Org", dx=-36, dy=-2, runways=MIDWAY_RWYS),  # dy -6 -> -2: apron clear of Little Village
]

# ---- Compass (top right, on the lake) ------------------------------------------
COMPASS = (486, -508, 34)    # centre x, y; needle length
COMPASS_INK = LEGEND_TEXT

# ---- Station label sides --------------------------------------------------------
# "Name|Line" -> hint (r l t b u d). Overrides the layout's own side; the
# label keeps its id and group, only its position changes. mapdeco_v5 also
# flips a label to the other side by itself when a landmark needs the room.
LABEL_SIDE = {}
FLIP = {"r": "l", "l": "r", "t": "b", "b": "t", "u": "d", "d": "u"}

# ---- Catalogs from the parallel agents (stubs until they land) ------------------
try:
    from landmarks_v5 import LANDMARKS as LANDMARKS_V5
except ImportError:
    LANDMARKS_V5 = [
        dict(slug="wrigley-field", label="Wrigley\nField", kind="diamond", near="Addison|Red",
             dx=56, dy=3, size=14, label_side="right"),
        dict(slug="rate-field", label="Rate Field", kind="diamond", near="Sox-35th|Red",
             dx=-38, dy=4, size=14, label_side="below"),
        dict(slug="soldier-field", label="Soldier Field", kind="field", near="Roosevelt|G",
             dx=110, dy=16, size=26, label_side="left"),
        dict(slug="united-center", label="United\nCenter", kind="arena", near="Damen|G",
             dx=5, dy=84, size=17, label_side="left"),
    ]

try:
    from neighborhoods_v5 import (NEIGHBORHOODS, HOOD_FONT_SIZE, HOOD_FILL,  # noqa: F401
                                  HOOD_OPACITY, HOOD_LETTER_SPACING)
except ImportError:
    NEIGHBORHOODS = [
        dict(name="HUMBOLDT PARK", near="Division|Blue", dx=-240, dy=0, angle=0),
    ]
    HOOD_FONT_SIZE = 22
    HOOD_FILL = "#8A857B"
    HOOD_OPACITY = 0.16
    HOOD_LETTER_SPACING = 4
