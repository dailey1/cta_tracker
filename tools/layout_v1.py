"""Map v1 layout: strict schematic (0/45/90 degree runs), portrait.

Kept so the first draft can be regenerated with `--version 1`.
"""
from maplayout import B, J, S, path

CHECK_ANGLES = True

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
ST_STROKE_W = 1.05
LABEL_FS = 8
LNAME_FS = 9.5
LNAME_OPACITY = ".75"
RIVER_W = 5
LAKE_R = 40
HATCH = "#B5B5B5"
TITLE = (40, 64, 30)          # x, y offset from viewBox corner; font size
LAKE_TEXT = (1300, 760, 15, "#B9BEC4")
VIEW_PAD = (120, 230, 110, 70)  # left, right, top, bottom
VIEW_ASPECT = None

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

LAKE = [(1075, -3000), (1075, 470), (1195, 590), (1195, 1180), (1335, 1320),
        (1335, 5000), (6000, 5000), (6000, -3000)]
RIVER = [
    [(1240, 725), (880, 725), (820, 665), (820, 500), (770, 450), (770, 200), (720, 150), (720, -3000)],
    [(880, 725), (880, 1060), (840, 1100), (840, 1160), (700, 1300), (-3000, 1300)],
]
