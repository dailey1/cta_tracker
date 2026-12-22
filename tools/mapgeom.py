"""Small 2-D helpers for placing map decorations (map v4+): text boxes as
polygons, distances between polygons and polylines. Standard library only.

Polygons are lists of (x, y) corners (convex: rectangles, maybe rotated).
Polylines are lists of points; a "band" is (polyline, half_width).
"""
import math

CHAR_W = 0.56     # rough Helvetica advance per character, in em
ASCENT = 0.78     # text box above the baseline, in em
DESCENT = 0.24    # and below it


def text_poly(x, y, text, fs, anchor="start", angle=0.0, pad=0.0, spacing=0.0):
    """Box of a text run as a polygon: anchor point (x, y) on the baseline,
    rotated by `angle` degrees about it (SVG: positive is clockwise)."""
    w = len(text) * (fs * CHAR_W + spacing)
    x0 = {"start": 0, "middle": -w / 2, "end": -w}[anchor] - pad
    x1 = x0 + w + 2 * pad
    y0, y1 = -fs * ASCENT - pad, fs * DESCENT + pad
    return rotate([(x0, y0), (x1, y0), (x1, y1), (x0, y1)], angle, (x, y))


def rotate(pts, angle, about):
    a = math.radians(angle)
    c, s = math.cos(a), math.sin(a)
    ox, oy = about
    return [(ox + px * c - py * s, oy + px * s + py * c) for px, py in pts]


def box_poly(x0, y0, x1, y1, pad=0.0):
    return [(x0 - pad, y0 - pad), (x1 + pad, y0 - pad), (x1 + pad, y1 + pad), (x0 - pad, y1 + pad)]


def bbox(poly):
    xs, ys = [p[0] for p in poly], [p[1] for p in poly]
    return min(xs), min(ys), max(xs), max(ys)


def point_seg(p, a, b):
    dx, dy = b[0] - a[0], b[1] - a[1]
    l2 = dx * dx + dy * dy
    t = 0 if l2 == 0 else max(0, min(1, ((p[0] - a[0]) * dx + (p[1] - a[1]) * dy) / l2))
    return math.hypot(p[0] - a[0] - t * dx, p[1] - a[1] - t * dy)


def _cross(o, a, b):
    return (a[0] - o[0]) * (b[1] - o[1]) - (a[1] - o[1]) * (b[0] - o[0])


def segs_cross(a, b, c, d):
    d1, d2 = _cross(c, d, a), _cross(c, d, b)
    d3, d4 = _cross(a, b, c), _cross(a, b, d)
    return (d1 > 0) != (d2 > 0) and (d3 > 0) != (d4 > 0)


def seg_seg(a, b, c, d):
    if segs_cross(a, b, c, d):
        return 0.0
    return min(point_seg(a, c, d), point_seg(b, c, d), point_seg(c, a, b), point_seg(d, a, b))


def inside(p, poly):
    """Point in polygon (even-odd), any simple polygon."""
    x, y = p
    n, hit = len(poly), False
    for i in range(n):
        (x1, y1), (x2, y2) = poly[i], poly[(i + 1) % n]
        if (y1 > y) != (y2 > y) and x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
            hit = not hit
    return hit


def edges(poly):
    return [(poly[i], poly[(i + 1) % len(poly)]) for i in range(len(poly))]


def poly_polyline(poly, pts):
    """Distance from a convex polygon to a polyline (0 if they touch)."""
    if any(inside(p, poly) for p in pts):
        return 0.0
    bx0, by0, bx1, by1 = bbox(poly)
    best = math.inf
    for a, b in zip(pts, pts[1:]):
        # quick reject on bounding boxes
        if (min(a[0], b[0]) > bx1 + best or max(a[0], b[0]) < bx0 - best or
                min(a[1], b[1]) > by1 + best or max(a[1], b[1]) < by0 - best):
            continue
        for c, d in edges(poly):
            best = min(best, seg_seg(a, b, c, d))
            if best == 0:
                return 0.0
    return best


def poly_poly(p, q):
    """Distance between two convex polygons (0 if they overlap)."""
    ax0, ay0, ax1, ay1 = bbox(p)
    bx0, by0, bx1, by1 = bbox(q)
    gap = max(bx0 - ax1, ax0 - bx1, by0 - ay1, ay0 - by1)
    if gap > 50:
        return gap
    if any(inside(v, q) for v in p) or any(inside(v, p) for v in q):
        return 0.0
    return min(seg_seg(a, b, c, d) for a, b in edges(p) for c, d in edges(q))


def length(pts):
    return sum(math.dist(a, b) for a, b in zip(pts, pts[1:]))
