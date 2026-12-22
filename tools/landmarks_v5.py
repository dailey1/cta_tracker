"""Map v5 landmarks: museums, parks, venues, universities and buildings,
chosen so every line (and branch) has something recognisable by some of its
stations ("that station is by X").

Each entry is anchored to a station, never to a raw coordinate:
    slug, label (<= 20 chars), kind (an icons.py kind),
    near="Station|Line" (layout_v4.node / at() reference),
    dx, dy   suggested offset in map units from the anchor's drawn position,
    size     icon size in map units (icons.icon),
    label_side  below | above | left | right,
    priority 1 = keep, 2 = drop if crowded, 3 = drop first,
    note     the true-life relation, to guide collision resolution.
The map build (layout_v5 / build_map) owns final placement: it may move an
icon or flip a station label to make room, and checks overlaps strictly.

Not here: Navy Pier (drawn by the map; see NAVY_PIER for its wheel) and the
airports (drawn as runways by the map).

    python3 tools/landmarks_v5.py --check            every line covered, every near resolves
    python3 tools/landmarks_v5.py --preview IN OUT   overlay icons and labels on a built map SVG

Standard library only.
"""
import argparse
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import icons  # noqa: E402

SIDES = ("below", "above", "left", "right")


def _lm(slug, label, kind, near, dx, dy, size, label_side, note, priority=1):
    return dict(slug=slug, label=label, kind=kind, near=near, dx=dx, dy=dy, size=size,
                label_side=label_side, priority=priority, note=note)


LANDMARKS = [
    # ---- Loop and downtown -------------------------------------------------
    _lm("sears-tower", "Sears Tower", "tower", "Quincy/Wells|Pink", -15, -25, 13, "left",
        "Sears (Willis) Tower, Wacker & Adams: 1 block west of Quincy/Wells, east of the river, "
        "between the Loop and the river (owner: call it Sears Tower)."),
    _lm("millennium-park", "Millennium Park", "bean", "Washington/Wabash|G", 42, 22, 12, "right",
        "Cloud Gate: 1 block east of Washington/Wabash, Michigan Ave between Randolph and Monroe."),
    _lm("art-institute", "Art Institute", "museum", "Adams/Wabash|G", 40, 18, 12, "right",
        "Michigan & Adams: 1 block east of Adams/Wabash, south of Millennium Park."),
    _lm("buckingham-fountain", "Buckingham Fountain", "fountain", "Adams/Wabash|G", 58, 66, 11, "below",
        "Grant Park at Congress Pkwy, ~0.5 mi south-east of Adams/Wabash, near the lake.", priority=2),
    _lm("hancock", "Hancock Center", "tower", "Chicago|Red", 78, -12, 13, "right",
        "875 N Michigan Ave: ~3 blocks east of Chicago (Red), a little north; by the Water Tower."),
    # ---- Museum Campus and Soldier Field (mainland lakefront, south of Roosevelt)
    _lm("field-museum", "Field Museum", "museum", "Roosevelt|G", 84, 12, 12, "left",
        "~0.5 mi east of Roosevelt, on the lakefront; just north of Soldier Field."),
    _lm("shedd-aquarium", "Shedd Aquarium", "aquarium", "Roosevelt|G", 118, -2, 12, "right",
        "East of the Field Museum, at the lake's edge (Museum Campus)."),
    _lm("adler-planetarium", "Adler Planetarium", "planetarium", "Roosevelt|G", 128, 22, 11, "right",
        "Tip of the Museum Campus point, east of Shedd. Keep it on the mainland edge, not a peninsula.",
        priority=3),
    _lm("soldier-field", "Soldier Field", "field", "Roosevelt|G", 126, 58, 17, "below",
        "~1 mi south-east of Roosevelt, west of Lake Shore Dr on the MAINLAND lakefront (not a peninsula). "
        "Owner: bigger and bolder than v4."),
    # ---- North side (Red / Brown / Purple) ---------------------------------
    _lm("lincoln-park-zoo", "Lincoln Park Zoo", "zoo", "Fullerton|Red", 80, 8, 12, "right",
        "In Lincoln Park, ~1 mi east / south-east of Fullerton, toward the lake."),
    _lm("depaul", "DePaul", "university", "Fullerton|Brn", -30, 0, 12, "left",
        "Lincoln Park campus surrounds Fullerton (Red/Brown/Purple), mostly west of the tracks."),
    _lm("wrigley-field", "Wrigley Field", "diamond", "Addison|Red", 54, 0, 13, "right",
        "Clark & Addison, 1 block west of Addison (Red); east here because Purple/Brown fill the west (Q61)."),
    _lm("montrose-beach", "Montrose Beach", "beach", "Wilson|Red", 86, -6, 11, "right",
        "Montrose Harbor / beach on the lake, ~1 mi east of Wilson.", priority=2),
    _lm("uptown-theatres", "Uptown Theatres", "theatre", "Lawrence|Red", -56, -34, 11, "below",
        "Aragon Ballroom and Riviera: 1-2 blocks west of Lawrence (Red). Placed in the gap between the Brown and Purple Lines."),
    _lm("loyola", "Loyola", "university", "Loyola|Red", 80, 0, 12, "below",
        "Lake Shore campus directly east of Loyola station, on the lake."),
    _lm("north-park-univ", "North Park Univ.", "university", "Kimball|Brn", 6, 24, 11, "below",
        "Foster & Kedzie, ~0.7 mi north-east of Kimball (truly north; placed south, Brown labels sit above).",
        priority=2),
    _lm("northwestern", "Northwestern", "university", "Foster|P", 90, 0, 12, "right",
        "Evanston campus along the lake, east of Foster and Noyes."),
    _lm("bahai-temple", "Bahá'í Temple", "temple", "Linden|P", 82, -4, 13, "right",
        "Bahá'í House of Worship, Wilmette: ~0.5 mi east of Linden, at the lake."),
    _lm("holocaust-museum", "Holocaust Museum", "museum", "Dempster-Skokie|Y", -8, 24, 12, "below",
        "Illinois Holocaust Museum, Woods Dr, Skokie: ~1.5 mi west of Dempster-Skokie."),
    # ---- West side (Blue / Green / Pink) -----------------------------------
    _lm("logan-square", "Logan Sq. Monument", "monument", "Logan Square|Blue", -24, 16, 12, "left",
        "Illinois Centennial Monument in the square, a block north-west of Logan Square station."),
    _lm("uic", "UIC", "university", "UIC-Halsted|Blue", 16, -22, 12, "above",
        "Campus is just south and east of UIC-Halsted; placed north because Blue labels hang south."),
    _lm("united-center", "United Center", "arena", "Damen|G", 11, 84, 15, "left",
        "Madison St between Damen and Ashland, ~0.5 mi south of Damen (Green)."),
    _lm("garfield-conservatory", "Garfield Park", "conservatory", "Conservatory|G", 0, 24, 12, "below",
        "Garfield Park Conservatory: right by Conservatory station (north side); the park is south and west. "
        "Placed south because Green labels sit above."),
    _lm("wright-home", "F.L. Wright Home", "house", "Oak Park|G", 0, 24, 11, "below",
        "Frank Lloyd Wright Home & Studio, Chicago & Forest Aves: ~0.7 mi north of Oak Park (Green); "
        "placed south because Green labels sit above.", priority=2),
    _lm("douglass-park", "Douglass Park", "park", "California|Pink", 0, -22, 12, "left",
        "Just north of California (Pink), between California and Kedzie."),
    _lm("mexican-art", "Mexican Art Museum", "museum", "18th|Pink", 24, 6, 11, "right",
        "National Museum of Mexican Art, 19th & Wood: ~2 blocks south-west of 18th (Pink); "
        "east side here because the Pink Line bends west."),
    # ---- South side (Red / Green / Orange) ---------------------------------
    _lm("chinatown", "Chinatown", "gate", "Cermak-Chinatown|Red", -16, -14, 10, "left",
        "Chinatown Gate on Wentworth, just west of Cermak-Chinatown; north of the Orange Line here."),
    _lm("rate-field", "Rate Field", "diamond", "Sox-35th|Red", -34, 0, 13, "below",
        "White Sox ballpark, directly west of Sox-35th across the Dan Ryan."),
    _lm("iit", "IIT", "university", "35th-Bronzeville-IIT|G", -28, 6, 10, "left",
        "Illinois Tech main campus: west of 35th-Bronzeville-IIT, between the Green and Red Lines."),
    _lm("uchicago", "UChicago", "university", "Cottage Grove|G", -20, -26, 12, "above",
        "Hyde Park campus, 55th-61st St: north-east of Cottage Grove (Green)."),
    _lm("msi", "Sci. & Industry Mus.", "museum", "Cottage Grove|G", 34, -50, 12, "above",
        "Museum of Science and Industry, 57th & Lake Shore Dr: east of UChicago, at the lake.", priority=2),
]

# Navy Pier is drawn by the map agent; its Ferris wheel uses this icon kind.
NAVY_PIER = dict(wheel_kind="ferris_wheel", wheel_size=12,
                 note="Centennial Wheel stands about a third of the way out from the pier's land end, "
                      "on the pier's centreline.")

# Line (and branch) -> landmarks that orient it. Checked: every key has at
# least one, and each landmark is within COVER_DIST of a station of that line.
COVERAGE = {
    "Red": ["loyola", "uptown-theatres", "wrigley-field", "montrose-beach", "lincoln-park-zoo", "hancock", "chinatown",
            "rate-field"],
    "Blue (O'Hare)": ["logan-square"],
    "Blue (Forest Park)": ["uic", "sears-tower"],
    "Brn": ["north-park-univ", "depaul", "sears-tower"],
    "G (Lake St)": ["wright-home", "garfield-conservatory", "united-center", "millennium-park"],
    "G (south)": ["buckingham-fountain", "field-museum", "shedd-aquarium", "adler-planetarium", "soldier-field", "iit", "uchicago", "msi"],
    "Org": ["field-museum", "art-institute", "sears-tower"],
    "Pink": ["douglass-park", "mexican-art", "united-center"],
    "P (Evanston)": ["bahai-temple", "northwestern"],
    "P": ["depaul", "bahai-temple", "northwestern"],
    "Y": ["holocaust-museum"],
}
# Coverage key -> (layout line, station names that define the branch, or None = all)
BRANCH = {
    "Red": ("Red", None),
    "Blue (O'Hare)": ("Blue", ["O'Hare", "Rosemont", "Cumberland", "Harlem|N", "Jefferson Park", "Montrose|Blue",
                               "Irving Park|Blue", "Addison|Blue", "Belmont|Blue", "Logan Square",
                               "California|Blue", "Western|N", "Damen|Blue", "Division", "Chicago|Blue",
                               "Grand|Blue"]),
    "Blue (Forest Park)": ("Blue", ["LaSalle", "Clinton|Blue", "UIC-Halsted", "Racine", "Illinois Medical District",
                                    "Western|S", "Kedzie-Homan", "Pulaski|Blue", "Cicero|Blue", "Austin|Blue",
                                    "Oak Park|Blue", "Harlem|S", "Forest Park"]),
    "Brn": ("Brn", None),
    "G (Lake St)": ("G", ["Harlem/Lake", "Oak Park|G", "Ridgeland", "Austin|G", "Central|G", "Laramie", "Cicero|G",
                          "Pulaski|G", "Conservatory", "Kedzie|G", "California|G", "Damen|G", "Ashland|G",
                          "Morgan", "Clinton|G", "Clark/Lake", "State/Lake", "Washington/Wabash",
                          "Adams/Wabash"]),
    "G (south)": ("G", ["Roosevelt", "Cermak-McCormick Place", "35th-Bronzeville-IIT", "Indiana", "43rd", "47th|G",
                        "51st", "Garfield|G", "Halsted|G", "Ashland/63rd", "King Drive", "Cottage Grove"]),
    "Org": ("Org", None),
    "Pink": ("Pink", None),
    "P (Evanston)": ("P", ["Linden", "Central|P", "Noyes", "Foster", "Davis", "Dempster", "Main",
                           "South Boulevard"]),
    "P": ("P", None),
    "Y": ("Y", None),
}
COVER_DIST = 140      # map units: "near some station of the line" (the Loop is ~245 across)
# Lines oriented by an airport's runway diagram (drawn by the map, not in
# this catalogue): they need no catalogue landmark once the map drops the
# minor ones (owner, 2026-12-22: Logan Sq. Monument dropped, O'Hare remains).
AIRPORT_COVER = {"Blue (O'Hare)": "ohare"}


def _layout():
    import layout_v4
    return layout_v4


def position(lm, L=None):
    """(x, y) of a landmark's icon from its anchor station in layout L (v4 by default)."""
    L = L or _layout()
    return L.at(lm["near"], lm["dx"], lm["dy"])


def _stations(L, line, names):
    pts = {}
    for pth in L.LAYOUT[line]:
        for n in pth["nodes"]:
            if n["k"] == "s" and (names is None or n["name"] in names):
                pts[n["name"]] = (n["x"], n["y"])
    return pts


def check(L=None):
    L = L or _layout()
    out = []
    slugs = [lm["slug"] for lm in LANDMARKS]
    if len(set(slugs)) != len(slugs):
        out.append("duplicate slugs")
    by = {lm["slug"]: lm for lm in LANDMARKS}
    for lm in LANDMARKS:
        s = lm["slug"]
        if lm["kind"] not in icons.SHAPES:
            out.append(f"{s}: unknown icon kind {lm['kind']!r}")
        if lm["label_side"] not in SIDES:
            out.append(f"{s}: label_side {lm['label_side']!r}")
        if not 0 < len(lm["label"]) <= 20:
            out.append(f"{s}: label {lm['label']!r} is {len(lm['label'])} chars (max 20)")
        if not 8 <= lm["size"] <= 18:
            out.append(f"{s}: size {lm['size']} outside 8-18")
        if lm["priority"] not in (1, 2, 3) or not lm.get("note"):
            out.append(f"{s}: priority/note")
        try:
            position(lm, L)
        except (ValueError, StopIteration) as e:
            out.append(f"{s}: near {lm['near']!r} does not resolve: {e}")
    for key, (line, names) in BRANCH.items():
        st = _stations(L, line, names)
        if names and len(st) != len(names):
            out.append(f"coverage {key}: branch stations missing {sorted(set(names) - set(st))}")
        got = COVERAGE.get(key, [])
        if not got:
            out.append(f"coverage {key}: no landmark")
        for s in got:
            if s not in by:
                out.append(f"coverage {key}: unknown landmark {s!r}")
                continue
            try:
                p = position(by[s], L)
            except (ValueError, StopIteration):
                continue
            d, nm = min((math.dist(p, q), n) for n, q in st.items())
            if d > COVER_DIST:
                out.append(f"coverage {key}: {s} is {d:.0f} from the nearest station ({nm}), limit {COVER_DIST}")
    if set(COVERAGE) != set(BRANCH):
        out.append(f"coverage keys {sorted(set(COVERAGE) ^ set(BRANCH))} not in both COVERAGE and BRANCH")
    unused = set(slugs) - {s for v in COVERAGE.values() for s in v}
    if unused:
        out.append(f"landmarks not in any COVERAGE list: {sorted(unused)}")
    return out


def check_drawn(drop):
    """Every line still has a landmark the map draws (catalogue minus the
    layout's LM_DROP), or an airport (AIRPORT_COVER)."""
    out = []
    for key, got in COVERAGE.items():
        if not [s for s in got if s not in drop] and key not in AIRPORT_COVER:
            out.append(f"coverage {key}: every landmark is dropped by the layout ({sorted(got)})")
    return out


def overlay(L=None, color="#77736B", fs=8.5):
    """SVG fragment of every landmark (icon + label) at its suggested place;
    for previews only (the map build does its own placement)."""
    L = L or _layout()
    o = [f'<g pointer-events="none" font-size="{fs}" fill="{color}" font-weight="500">']
    for lm in LANDMARKS:
        x, y = position(lm, L)
        o.append(icons.icon(lm["kind"], x, y, lm["size"], color))
        x0, y0, x1, y1 = icons.icon_box(lm["kind"], x, y, lm["size"])
        g = 2.5
        lx, ly, a = {"below": (x, y1 + g + fs * 0.75, "middle"), "above": (x, y0 - g - fs * 0.2, "middle"),
                     "left": (x0 - g, y + fs * 0.35, "end"), "right": (x1 + g, y + fs * 0.35, "start")}[lm["label_side"]]
        label = lm["label"].replace("&", "&amp;").replace("'", "&#39;")
        o.append(f'<text x="{lx:.1f}" y="{ly:.1f}" text-anchor="{a}" stroke="none">{label}</text>')
    o.append("</g>")
    return "\n".join(o)


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--check", action="store_true", help="coverage and anchor check against the v4 layout")
    ap.add_argument("--preview", nargs=2, metavar=("IN_SVG", "OUT_SVG"),
                    help="copy a built map SVG with every landmark overlaid")
    args = ap.parse_args()
    if args.check:
        probs = check()
        try:
            import layout_v5
            probs += check_drawn(layout_v5.LM_DROP)
        except ImportError:
            pass
        for p in probs:
            print("landmarks_v5:", p)
        n = len(LANDMARKS)
        print(f"landmarks_v5: {n} landmarks, {len(COVERAGE)} lines/branches, "
              f"{'FAIL' if probs else 'ok'}")
        return 1 if probs else 0
    if args.preview:
        src, dst = args.preview
        with open(src) as fh:
            svg = fh.read()
        i = svg.rindex("</svg>")
        with open(dst, "w") as fh:
            fh.write(svg[:i] + overlay() + "\n" + svg[i:])
        print(f"wrote {dst}")
        return 0
    ap.print_help()
    return 1


if __name__ == "__main__":
    sys.exit(main())
