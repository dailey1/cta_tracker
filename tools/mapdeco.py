"""Map v4+ decoration: quiet streets, expressways and grey landmark icons.

Decorative only: everything here is drawn with pointer-events none and never
carries a class or a page hook id. Positions come from the layout (which
derives them from station nodes); this module draws them, places street
names where they collide with nothing, and checks that decoration still
follows the stations (`Deco.check`), so the build fails instead of drifting.

Called from build_map.py; uses its helpers by module reference (`BM.x`), so
the two modules can import each other. Standard library only.
"""
import math
import sys

import build_map as BM
import mapgeom as G

THROUGH_TOL_EXTRA = 2.0     # a street may miss a `through` station by ST_R + this
LM_WITHIN = 60              # default: landmark at most this far from its anchor station
LM_GAP = 1.5                # landmark icon/label clearance from stations, labels, lanes


# --------------------------------------------------------------------------
# Geometry shared with the drawing
# --------------------------------------------------------------------------
def rounded_pts(pts, r, steps=8):
    """The polyline build_map.rounded() draws (bends sampled), for checks."""
    n = len(pts)
    if n < 3:
        return list(pts)
    out = [pts[0]]
    for i in range(1, n - 1):
        p, v, q = pts[i - 1], pts[i], pts[i + 1]
        d1, d2 = math.dist(p, v), math.dist(v, q)
        ux, uy = (p[0] - v[0]) / d1, (p[1] - v[1]) / d1
        wx, wy = (q[0] - v[0]) / d2, (q[1] - v[1]) / d2
        if abs(ux * wy - uy * wx) < 1e-6:
            out.append(v)
            continue
        rr = min(r, d1 / 2, d2 / 2)
        a, b = (v[0] + ux * rr, v[1] + uy * rr), (v[0] + wx * rr, v[1] + wy * rr)
        for k in range(steps + 1):
            t = k / steps
            out.append(((1 - t) ** 2 * a[0] + 2 * (1 - t) * t * v[0] + t * t * b[0],
                        (1 - t) ** 2 * a[1] + 2 * (1 - t) * t * v[1] + t * t * b[1]))
    out.append(pts[-1])
    return out


def point_polyline(p, pts):
    return min(G.point_seg(p, a, b) for a, b in zip(pts, pts[1:]))


def station_label_polys(L, used, line_pts, labels, pad=0.0):
    short = dict(BM.SHORT, **getattr(L, "SHORT", {}))
    nudges = getattr(L, "LABEL_NUDGE", {})
    out = []
    for m in sorted(used):
        hint, size = labels[m]
        x, y, anchor, angle = BM.label_pos(L, hint, BM.station_box(L, line_pts[m]), nudges.get(m, (0, 0)))
        out.append(G.text_poly(x, y, short.get(used[m]["name"], used[m]["name"]),
                               size or L.LABEL_FS, anchor, angle, pad, spacing=0.15))
    return out


def fixed_text_polys(L, vb, pad=0.0):
    """Line names, title, subtitle, lake name and legend."""
    minx, miny = vb[0], vb[1]
    out = [G.text_poly(x, y, BM.LINE_BY_ID[lid][1] + " Line", L.LNAME_FS, anchor, 0, pad, 0.4)
           for lid, x, y, anchor in L.LINE_NAMES]
    tx, ty, tfs = L.TITLE
    out.append(G.text_poly(minx + tx, miny + ty, "Chicago 'L'", tfs, pad=pad, spacing=1))
    sub = getattr(L, "SUBTITLE", (tx + 2, ty + 20, 10))
    out.append(G.text_poly(minx + sub[0], miny + sub[1], "LIVE TRAIN MAP", sub[2], pad=pad, spacing=2.4))
    lx, ly, lfs, _ = L.LAKE_TEXT
    out.append(G.text_poly(lx, ly, "LAKE MICHIGAN", lfs, pad=pad, spacing=3))
    if getattr(L, "LEGEND", None):
        out.append(G.box_poly(*BM.legend_box(L), pad=pad))
    return out


# --------------------------------------------------------------------------
# Landmark icons
# --------------------------------------------------------------------------
# Plane seen from above, nose up, in a 20 x 21 box centred on (0, 0).
PLANE = ("M0 -10.5C1.1 -10.5 1.6 -9.4 1.6 -8.2L1.6 -3.2L10 1.8L10 4.2L1.6 1.7L1.6 6.4L4.2 8.4"
         "L4.2 10.3L0 9.2L-4.2 10.3L-4.2 8.4L-1.6 6.4L-1.6 1.7L-10 4.2L-10 1.8L-1.6 -3.2L-1.6 -8.2"
         "C-1.6 -9.4 -1.1 -10.5 0 -10.5Z")


def landmark(L, lm):
    """(svg, polygons) for one landmark: icon box first, then its label rows."""
    f, esc = BM.f, BM.esc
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
            "l": (x - w / 2 - gap, y + fs * 0.35 - lead * (len(rows) - 1) / 2, "end"),
            "r": (x + w / 2 + gap, y + fs * 0.35 - lead * (len(rows) - 1) / 2, "start"),
        }[hint]
        fill = lm.get("label_color", L.LANDMARK_LABEL)
        spans = "".join(f'<tspan x="{f(lx)}" dy="{f(lead)}">{esc(r)}</tspan>' if i else esc(r)
                        for i, r in enumerate(rows))
        o.append(f'<text x="{f(lx)}" y="{f(ly)}" text-anchor="{anchor}" font-size="{f(fs)}" '
                 f'fill="{fill}" letter-spacing=".3">{spans}</text>')
        polys.extend(G.text_poly(lx, ly + i * lead, r, fs, anchor, spacing=0.3) for i, r in enumerate(rows))
    o.append("</g>")
    return "\n".join(o), polys


# --------------------------------------------------------------------------
# Streets, their names, and the checks
# --------------------------------------------------------------------------
LABEL_GAPS = dict(labels=2.5, markers=3, fixed=3, landmarks=3, lanes=2.5, river=1.5,
                  streets=1.2, lake=2, placed=6, landfill=2)


class Deco:
    """Streets, expressways and landmarks for one map build. Street names
    are placed once here and reused for the served map and the preview."""

    def __init__(self, L, vb, used, line_pts, labels, art):
        self.L, self.vb, self.used, self.line_pts, self.labels, self.art = L, vb, used, line_pts, labels, art
        # "radius": a road's own bend radius, where the default would round
        # a bend into a nearby crossing.
        self.roads = ([dict(d, w=L.STREET_W, r=d.get("radius", L.STREET_R), kind="street") for d in L.STREETS] +
                      [dict(d, w=L.EXPY_W, r=d.get("radius", L.EXPY_R), kind="expy")
                       for d in getattr(L, "EXPRESSWAYS", [])])
        self.obs = self.obstacles()
        self.problems = []
        self.names = self.place_street_labels()

    def obstacles(self):
        """Everything a street label or landmark must stay clear of."""
        L = self.L
        lanes = []
        half = L.LANE + L.LANE_W / 2
        for lid in self.art:
            for pts, closed, _ in self.art[lid]:
                lanes.append((pts + pts[:1] if closed else pts, half))
        return {
            "labels": station_label_polys(L, self.used, self.line_pts, self.labels),
            "markers": [G.box_poly(*BM.station_box(L, self.line_pts[m])) for m in self.used],
            "lanes": lanes,
            "river": [(r, L.RIVER_W / 2) for r in L.RIVER],
            "fixed": fixed_text_polys(L, self.vb),
            "landmarks": [p for lm in getattr(L, "LANDMARKS", []) for p in landmark(L, lm)[1]],
            "landfill": [list(p) for p in getattr(L, "LANDFILL", [])],
        }

    def clear_of(self, poly, bands, placed):
        obs, gaps, lake = self.obs, LABEL_GAPS, self.L.LAKE
        for key in ("labels", "markers", "fixed", "landmarks"):
            if any(G.poly_poly(poly, q) < gaps[key] for q in obs[key]):
                return False
        for key in ("lanes", "river"):
            if any(G.poly_polyline(poly, pts) < hw + gaps[key] for pts, hw in obs[key]):
                return False
        if any(G.poly_polyline(poly, pts) < hw + gaps["streets"] for pts, hw in bands):
            return False
        # Landfill (Museum Campus) is drawn over the streets: names keep off it.
        for fill in obs["landfill"]:
            if any(G.inside(p, fill) for p in poly) or G.poly_polyline(poly, fill + fill[:1]) < gaps["landfill"]:
                return False
        if any(G.inside(p, lake) for p in poly) or any(
                G.seg_seg(a, b, c, d) < gaps["lake"] for a, b in G.edges(poly) for c, d in G.edges(lake)):
            return False
        return all(G.poly_poly(poly, q) >= gaps["placed"] for q in placed)

    def place_street_labels(self):
        """One label per `label_at` point, beside the road on its nearest straight
        stretch that fits and collides with nothing. Returns [(slug, text, x, y, angle, poly)]."""
        L = self.L
        fs = L.STREET_LABEL_FS
        minx, miny, w, h = self.vb
        inner = (minx + 14, miny + 14, minx + w - 14, miny + h - 14)
        bands = [(r["pts"], r["w"] / 2) for r in self.roads]
        placed, out = [], []
        for road in self.roads:
            text = road["name"]
            tw = len(text) * (fs * G.CHAR_W + 0.3)
            for near in road.get("label_at", []):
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
                            if self.clear_of(poly, bands, placed):
                                best = (math.dist((cx, cy), near), (road["slug"], text, x, y, ang, poly))
                                break
                        if best and best[0] == math.dist((cx, cy), near):
                            break
                if best is None:
                    self.problems.append(f"street {road['slug']}: no room for a {text!r} label near {near}")
                    continue
                placed.append(best[1][5])
                out.append(best[1])
        return out

    # ---- drawing ---------------------------------------------------------
    def streets_svg(self):
        """#streets: thin grey streets and slightly darker, wider expressways
        under the water, lines and stations, knocked out under every label."""
        L, f = self.L, BM.f
        # Mask: streets disappear under station labels, line names, landmark
        # labels and street names (the way printed maps knock roads out behind text).
        holes = (station_label_polys(L, self.used, self.line_pts, self.labels, pad=1.4) +
                 fixed_text_polys(L, self.vb, pad=2) +
                 [G.box_poly(*G.bbox(p), pad=2) for lm in getattr(L, "LANDMARKS", []) for p in landmark(L, lm)[1][1:]] +
                 [G.text_poly(x, y, t, L.STREET_LABEL_FS, "middle", a, pad=1.2, spacing=0.3)
                  for _, t, x, y, a, _ in self.names])
        far = L.FAR + 500
        o = ['<g id="streets" pointer-events="none">',
             f'<defs><mask id="streetmask" maskUnits="userSpaceOnUse" x="{-far}" y="{-far}" '
             f'width="{2 * far}" height="{2 * far}">'
             f'<rect x="{-far}" y="{-far}" width="{2 * far}" height="{2 * far}" fill="#fff"/>',
             "<path fill=\"#000\" d=\"" + "".join(
                 "M" + "L".join(f"{f(px)} {f(py)}" for px, py in p) + "Z" for p in holes) + "\"/>",
             "</mask></defs>",
             '<g mask="url(#streetmask)" fill="none" stroke-linecap="round" stroke-linejoin="round">']
        for r in self.roads:
            color = L.STREET_COLOR if r["kind"] == "street" else L.EXPY_COLOR
            o.append(f'<path id="{r["kind"]}-{r["slug"]}" d="{BM.rounded(r["pts"], r["r"])}" '
                     f'stroke="{color}" stroke-width="{f(r["w"])}"/>')
        o.append("</g>")
        o.append("</g>")
        return "\n".join(o)

    def streetnames_svg(self):
        """#streetnames: drawn after the water (so the landfill and river
        never cover a name), still under the lines, and inert."""
        L, f = self.L, BM.f
        o = [f'<g id="streetnames" pointer-events="none" font-size="{f(L.STREET_LABEL_FS)}" fill="{L.STREET_LABEL}" '
             f'letter-spacing=".3" text-anchor="middle">']
        for slug, text, x, y, ang, _ in self.names:
            rot = f' transform="rotate({f(ang)} {f(x)} {f(y)})"' if abs(ang) > 0.01 else ""
            o.append(f'<text x="{f(x)}" y="{f(y)}"{rot}>{BM.esc(text)}</text>')
        o.append("</g>")
        return "\n".join(o)

    # ---- checks ----------------------------------------------------------
    def station_point(self, stations, ref):
        """Built position of a station reference: a map id, or "Name|Line"
        as the layout writes it (see layout_v4.node)."""
        if isinstance(ref, int):
            pts = self.line_pts.get(ref)
            return list(pts.values()) if pts else None
        line, name = self.L.node(ref)
        m = BM.resolve(stations, line, name)["map_id"]
        return [self.line_pts[m][line]]

    def check(self, stations):
        """Problems that make the served build fail (see --lenient)."""
        L = self.L
        out = list(self.problems)
        tol = L.ST_R + THROUGH_TOL_EXTRA
        for road in self.roads:
            drawn = rounded_pts(road["pts"], road["r"])
            for ref in road.get("through", []):
                # "ref": passes the station; (ref, d): runs beside it at distance d
                ref, want = ref if isinstance(ref, tuple) else (ref, 0)
                pts = self.station_point(stations, ref)
                if not pts:
                    out.append(f"street {road['slug']}: unknown station {ref!r}")
                    continue
                d = min(point_polyline(p, drawn) for p in pts)
                if want == 0 and d > tol:
                    out.append(f"street {road['slug']}: misses {ref} by {d:.1f} (limit {tol:.1f})")
                elif want and abs(d - want) > THROUGH_TOL_EXTRA:
                    out.append(f"street {road['slug']}: {d:.1f} from {ref}, meant to run {want} beside it")
        for lm in getattr(L, "LANDMARKS", []):
            out += self.check_landmark(stations, lm)
        return out

    def check_landmark(self, stations, lm):
        L, obs, out = self.L, self.obs, []
        slug = lm["slug"]
        near = lm.get("near")
        if near is None:
            out.append(f"landmark {slug}: no anchor (near=)")
        elif near == "landfill":
            # on the Museum Campus landfill, inside it
            box = landmark(L, lm)[1][0]
            if not any(all(G.inside(p, fill) for p in box) for fill in obs["landfill"]):
                out.append(f"landmark {slug}: not on the landfill")
        elif near == "shore":
            # a pier: its land end within a few units inside the shore
            end = (lm["x"] - lm["size"] / 2, lm["y"])
            shore = [p for p in L.LAKE if abs(p[0]) < 1000 and abs(p[1]) < 1000]
            d = point_polyline(end, shore)
            if not G.inside(end, L.LAKE) and d > 12 or G.inside(end, L.LAKE):
                out.append(f"landmark {slug}: land end {end} is not just inside the shore ({d:.1f})")
        else:
            pts = self.station_point(stations, near)
            ax, ay = pts[0]
            dx, dy = lm.get("dx", 0), lm.get("dy", 0)
            if abs(ax + dx - lm["x"]) > 0.01 or abs(ay + dy - lm["y"]) > 0.01:
                out.append(f"landmark {slug}: not placed from its anchor {near} (layout copied a number?)")
            d = math.hypot(lm["x"] - ax, lm["y"] - ay)
            lim = lm.get("within", LM_WITHIN)
            if d > lim:
                out.append(f"landmark {slug}: {d:.0f} from {near} (limit {lim})")
        polys = landmark(L, lm)[1]
        others = [p for o in L.LANDMARKS if o is not lm for p in landmark(L, o)[1]]
        for poly in polys:
            bad = [k for k in ("labels", "markers", "fixed") if any(G.poly_poly(poly, q) < LM_GAP for q in obs[k])]
            bad += [k for k in ("lanes",) if any(G.poly_polyline(poly, p) < hw + LM_GAP for p, hw in obs[k])]
            if any(G.poly_poly(poly, q) < LM_GAP for q in others):
                bad.append("another landmark")
            if bad:
                out.append(f"landmark {slug} overlaps {sorted(set(bad))}")
                break
        return out
