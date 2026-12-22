"""Map v5 landmark icons: small, calm, single-colour line/solid pictograms.

Each kind is drawn in a unit box (about -0.5..0.5, y down) and scaled to
`size` map units around (x, y). Three styles only, all in one colour:
  S  stroke only            (outlines, spokes, poles)
  T  tint + stroke          (body of a building or object, fill-opacity .3)
  F  solid                  (small accents: roofs, bases, pads)
The stroke weight grows slowly with size (about 1.1 at size 12), so a sheet
of mixed sizes still looks like one family. Designed for a bolder grey
around #77736B on the #F6F4EF land.

    icon(kind, x, y, size, color) -> str          SVG fragment (no id/class,
                                                  pointer-events none)
    icon_box(kind, x, y, size) -> (x0, y0, x1, y1) tight bounding box
    KINDS                                         every kind, sorted

Self-test: python3 tools/icons.py --sheet out.svg  (every kind at 3 sizes).
Standard library only.
"""
import argparse
import math
import sys

TINT = 0.3


def _sw(size):
    """Stroke width in map units for an icon of this size."""
    return 0.45 + 0.055 * size


def _n(v):
    s = f"{v:.3f}".rstrip("0").rstrip(".")
    return "0" if s in ("-0", "") else s


def _wheel():
    """Ferris wheel: rim, 8 spokes, hub, A-frame legs, 8 gondola dots."""
    cx, cy, r = 0, -0.1, 0.38
    els = [("circle", dict(cx=cx, cy=cy, r=r), "S"),
           ("path", dict(d=f"M-.27 .5L0 {cy}L.27 .5M-.36 .5H.36"), "S"),
           ("circle", dict(cx=cx, cy=cy, r=0.07), "F")]
    spokes = []
    for k in range(4):
        a = math.pi * k / 4
        dx, dy = r * math.cos(a), r * math.sin(a)
        spokes.append(f"M{_n(cx - dx)} {_n(cy - dy)}L{_n(cx + dx)} {_n(cy + dy)}")
    els.append(("path", dict(d="".join(spokes), **{"stroke-width-k": 0.6}), "S"))
    for k in range(8):
        a = math.pi * k / 4 + math.pi / 8
        els.append(("circle", dict(cx=_n(cx + r * math.cos(a)), cy=_n(cy + r * math.sin(a)), r=0.055), "F"))
    return (-0.42, -0.5, 0.42, 0.5), els


def _paw():
    els = [("path", dict(d="M0 .02C.17 .02 .3 .2 .3 .32C.3 .44 .17 .46 0 .42C-.17 .46 -.3 .44 -.3 .32"
                           "C-.3 .2 -.17 .02 0 .02Z"), "F")]
    for x, y, rx, ry, rot in ((-.36, -.06, .1, .13, -20), (-.14, -.3, .1, .14, -8),
                              (.14, -.3, .1, .14, 8), (.36, -.06, .1, .13, 20)):
        els.append(("ellipse", dict(cx=x, cy=y, rx=rx, ry=ry, transform=f"rotate({rot} {x} {y})"), "F"))
    return (-0.47, -0.45, 0.47, 0.46), els


# kind -> (unit extent (x0, y0, x1, y1), [(tag, attrs, style)])
SHAPES = {
    # Ballpark: outfield fan from home plate, solid infield diamond.
    "diamond": ((-0.5, -0.3, 0.5, 0.42), [
        ("path", dict(d="M0 .4L-.495 -.095A.7 .7 0 0 1 .495 -.095Z"), "T"),
        ("path", dict(d="M0 .3L.15 .15L0 0L-.15 .15Z"), "F")]),
    # Football stadium: rounded bowl, field with halfway line, north-south.
    "field": ((-0.33, -0.5, 0.33, 0.5), [
        ("rect", dict(x=-.33, y=-.5, width=.66, height=1, rx=.2), "T"),
        ("rect", dict(x=-.17, y=-.3, width=.34, height=.6), "S"),
        ("path", dict(d="M-.17 0H.17"), "S")]),
    # Arena: oval bowl with a rectangular floor.
    "arena": ((-0.5, -0.36, 0.5, 0.36), [
        ("rect", dict(x=-.5, y=-.36, width=1, height=.72, rx=.36), "T"),
        ("rect", dict(x=-.22, y=-.13, width=.44, height=.26, rx=.03), "S")]),
    # Museum: classical pediment, four columns, solid base.
    "museum": ((-0.5, -0.46, 0.5, 0.44), [
        ("path", dict(d="M-.5 -.17L0 -.46L.5 -.17Z"), "F"),
        ("path", dict(d="M-.33 -.08V.28M-.11 -.08V.28M.11 -.08V.28M.33 -.08V.28"), "S"),
        ("rect", dict(x=-.5, y=.32, width=1, height=.12), "F")]),
    "zoo": _paw(),
    # Park: round tree crown on a trunk.
    "park": ((-0.36, -0.5, 0.36, 0.5), [
        ("path", dict(d="M0 .5V.1"), "S"),
        ("circle", dict(cx=0, cy=-.14, r=.34), "T")]),
    # University: mortarboard with tassel.
    "university": ((-0.5, -0.36, 0.5, 0.32), [
        ("path", dict(d="M-.28 -.02V.2C-.1 .32 .1 .32 .28 .2V-.02"), "T"),
        ("path", dict(d="M-.5 -.13L0 -.36L.5 -.13L0 .1Z"), "F"),
        ("path", dict(d="M0 -.13L.4 -.06V.24"), "S"),
        ("circle", dict(cx=.4, cy=.27, r=.05), "F")]),
    # Skyscraper: stepped tower with twin antennas (Willis / Hancock).
    "tower": ((-0.27, -0.5, 0.27, 0.5), [
        ("path", dict(d="M-.27 .5V-.12H-.13V-.3H.13V0H.27V.5Z"), "T"),
        ("path", dict(d="M-.06 -.3V-.5M.06 -.3V-.5M-.27 .2H.27"), "S")]),
    # Theatre: vertical blade sign over a marquee band, doors below.
    "theatre": ((-0.5, -0.5, 0.5, 0.48), [
        ("rect", dict(x=-.11, y=-.5, width=.22, height=.42), "T"),
        ("path", dict(d="M-.5 -.08H.5L.42 .14H-.42Z"), "F"),
        ("path", dict(d="M-.34 .14V.48H.34V.14M0 .26V.48"), "S")]),
    # Aquarium: fish facing right.
    "aquarium": ((-0.5, -0.27, 0.5, 0.27), [
        ("path", dict(d="M.5 0C.3 -.32 -.05 -.32 -.2 0C-.05 .32 .3 .32 .5 0Z"), "T"),
        ("path", dict(d="M-.2 0L-.5 -.24V.24Z"), "F"),
        ("circle", dict(cx=.26, cy=-.05, r=.05), "F")]),
    # Planetarium: ringed planet.
    "planetarium": ((-0.5, -0.34, 0.5, 0.34), [
        ("circle", dict(cx=0, cy=0, r=.3), "T"),
        ("ellipse", dict(cx=0, cy=0, rx=.5, ry=.13, transform="rotate(-18)"), "S")]),
    # Fountain: wide basin, pedestal, small upper bowl, jet falling both ways.
    "fountain": ((-0.5, -0.5, 0.5, 0.42), [
        ("path", dict(d="M0 -.16V-.5M0 -.42C-.2 -.46 -.32 -.3 -.36 -.06M0 -.42C.2 -.46 .32 -.3 .36 -.06"), "S"),
        ("path", dict(d="M-.2 -.16H.2L.12 -.04H-.12Z"), "F"),
        ("path", dict(d="M0 -.04V.18"), "S"),
        ("path", dict(d="M-.5 .18H.5L.38 .42H-.38Z"), "F")]),
    # Monument: obelisk / column on a stepped base.
    "monument": ((-0.3, -0.5, 0.3, 0.5), [
        ("path", dict(d="M-.11 .36L-.07 -.32L0 -.5L.07 -.32L.11 .36Z"), "T"),
        ("rect", dict(x=-.3, y=.36, width=.6, height=.14), "F")]),
    # Temple (Baha'i House of Worship): ribbed dome on a base.
    "temple": ((-0.5, -0.5, 0.5, 0.4), [
        ("path", dict(d="M-.4 .26C-.4 -.12 -.18 -.36 0 -.5C.18 -.36 .4 -.12 .4 .26Z"), "T"),
        ("path", dict(d="M0 -.5C-.12 -.3 -.2 -.05 -.2 .26M0 -.5V.26M0 -.5C.12 -.3 .2 -.05 .2 .26"), "S"),
        ("rect", dict(x=-.5, y=.26, width=1, height=.14), "F")]),
    # Conservatory: glass house with a curved roof and glazing bars.
    "conservatory": ((-0.5, -0.4, 0.5, 0.4), [
        ("path", dict(d="M-.5 .4V-.02C-.5 -.3 -.25 -.4 0 -.4C.25 -.4 .5 -.3 .5 -.02V.4Z"), "T"),
        ("path", dict(d="M-.17 -.37V.4M.17 -.37V.4M-.5 .06H.5"), "S")]),
    "ferris_wheel": _wheel(),
    # Beach: umbrella over a wave.
    "beach": ((-0.5, -0.46, 0.5, 0.44), [
        ("path", dict(d="M-.42 -.04C-.36 -.36 -.12 -.46 0 -.46C.12 -.46 .36 -.36 .42 -.04Z"), "T"),
        ("path", dict(d="M0 -.04V.24"), "S"),
        ("path", dict(d="M-.5 .38C-.38 .26 -.25 .26 -.17 .34C-.08 .42 .08 .42 .17 .34C.25 .26 .38 .26 .5 .38"), "S")]),
    # Market: striped awning over a stall.
    "market": ((-0.5, -0.42, 0.5, 0.44), [
        ("path", dict(d="M-.5 -.1L-.4 -.42H.4L.5 -.1Z"), "T"),
        ("path", dict(d="M-.17 -.42L-.2 -.1M.17 -.42L.2 -.1"), "S"),
        ("path", dict(d="M-.4 -.1V.44M.4 -.1V.44"), "S"),
        ("rect", dict(x=-.5, y=.12, width=1, height=.14), "F")]),
    # Gate (Chinatown paifang): small upper roof on a short neck, wide main
    # roof with upswept eave tips, lintel beam with a name plaque standing
    # proud of it, two pillars on plinths.
    "gate": ((-0.5, -0.42, 0.5, 0.44), [
        ("path", dict(d="M-.32 -.42C-.28 -.32 -.18 -.33 -.09 -.41H.09C.18 -.33 .28 -.32 .32 -.42"
                        "Q.31 -.3 .22 -.28H-.22Q-.31 -.3 -.32 -.42Z"), "F"),
        ("rect", dict(x=-.07, y=-.3, width=.14, height=.07), "F"),
        ("path", dict(d="M-.5 -.27C-.44 -.15 -.3 -.15 -.15 -.25H.15C.3 -.15 .44 -.15 .5 -.27"
                        "Q.48 -.12 .38 -.09H-.38Q-.48 -.12 -.5 -.27Z"), "F"),
        ("rect", dict(x=-.38, y=0, width=.76, height=.12), "T"),
        ("rect", dict(x=-.1, y=-.05, width=.2, height=.22), "F"),
        ("path", dict(d="M-.3 -.09V.38M.3 -.09V.38"), "S"),
        ("path", dict(d="M-.37 .35H-.23V.44H-.37ZM.23 .35H.37V.44H.23Z"), "F")]),
    # House (Prairie style): wide low roof over a long body.
    "house": ((-0.5, -0.3, 0.5, 0.36), [
        ("path", dict(d="M-.5 -.04L-.24 -.3H.24L.5 -.04Z"), "F"),
        ("rect", dict(x=-.38, y=-.04, width=.76, height=.4), "T"),
        ("path", dict(d="M-.06 .36V.14H.06V.36"), "S")]),
    # Cloud Gate ("the Bean"): a polished arch on two feet.
    "bean": ((-0.5, -0.3, 0.5, 0.3), [
        ("path", dict(d="M-.4 .3C-.56 .1 -.46 -.3 0 -.3C.46 -.3 .56 .1 .4 .3"
                        "C.3 .3 .26 .04 0 .04C-.26 .04 -.3 .3 -.4 .3Z"), "T")]),
}
KINDS = sorted(SHAPES)


def icon_box(kind, x, y, size):
    """Tight bounding box (x0, y0, x1, y1) of icon(kind, x, y, size, ...)."""
    if kind not in SHAPES:
        raise ValueError(f"icons: unknown kind {kind!r}")
    (u0, v0, u1, v1), _ = SHAPES[kind]
    h = _sw(size) / 2
    return (round(x + u0 * size - h, 2), round(y + v0 * size - h, 2),
            round(x + u1 * size + h, 2), round(y + v1 * size + h, 2))


def icon(kind, x, y, size, color):
    """SVG fragment for one icon centred on (x, y), `size` map units across
    its unit box. Single colour; inert (pointer-events none)."""
    if kind not in SHAPES:
        raise ValueError(f"icons: unknown kind {kind!r}")
    _, els = SHAPES[kind]
    sw = _sw(size) / size
    out = [f'<g transform="translate({_n(x)} {_n(y)}) scale({_n(size)})" fill="{color}" stroke="{color}" '
           f'stroke-width="{_n(sw)}" stroke-linecap="round" stroke-linejoin="round" pointer-events="none">']
    for tag, attrs, style in els:
        attrs = dict(attrs)
        k = attrs.pop("stroke-width-k", None)
        a = "".join(f' {key}="{_n(v) if isinstance(v, (int, float)) else v}"' for key, v in attrs.items())
        if k:
            a += f' stroke-width="{_n(sw * k)}"'
        a += {"S": ' fill="none"', "F": ' stroke="none"', "T": f' fill-opacity="{TINT}"'}[style]
        out.append(f"<{tag}{a}/>")
    out.append("</g>")
    return "".join(out)


def sheet(path, color="#77736B", sizes=(8, 12, 18)):
    """Contact sheet: one row per kind, at each size, with its box outlined."""
    cell, lab = 34, 70
    w, h = lab + cell * len(sizes) + 10, cell * len(KINDS) + 10
    o = [f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {w} {h}" width="{w * 4}" height="{h * 4}" '
         f'font-family="Helvetica, Arial, sans-serif">',
         f'<rect width="{w}" height="{h}" fill="#F6F4EF"/>']
    for i, kind in enumerate(KINDS):
        cy = 5 + cell * i + cell / 2
        o.append(f'<text x="4" y="{cy + 2.5}" font-size="7" fill="#454545">{kind}</text>')
        for j, s in enumerate(sizes):
            cx = lab + cell * j + cell / 2
            x0, y0, x1, y1 = icon_box(kind, cx, cy, s)
            o.append(f'<rect x="{x0}" y="{y0}" width="{_n(x1 - x0)}" height="{_n(y1 - y0)}" fill="none" '
                     f'stroke="#E0A0A0" stroke-width=".2"/>')
            o.append(icon(kind, cx, cy, s, color))
    o.append("</svg>")
    with open(path, "w") as fh:
        fh.write("\n".join(o) + "\n")


def main():
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("--sheet", help="write a contact sheet of every kind at 3 sizes")
    args = ap.parse_args()
    if not args.sheet:
        ap.print_help()
        return 1
    sheet(args.sheet)
    print(f"wrote {args.sheet}: {len(KINDS)} kinds")
    return 0


if __name__ == "__main__":
    sys.exit(main())
