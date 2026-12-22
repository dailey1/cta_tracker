"""Layout node helpers shared by the map layouts (layout_v1.py, layout_v2.py).

A path is a list of nodes:
  S(name, x, y, lab)  station (name resolved against open data for the line)
  B(x, y)             bend
  J(id, x, y)         junction shared between paths of one line (Loop corner)
Label hints: r l t b  u (rotated -45 up-right)  d (rotated -45, below-left)
A name may be "Name|N" / "Name|S" to pick the northern/southern duplicate.
"""


def S(name, x, y, lab=None, size=None):
    return {"k": "s", "name": name, "x": x, "y": y, "lab": lab, "size": size}


def B(x, y):
    return {"k": "b", "x": x, "y": y}


def J(jid, x, y):
    return {"k": "j", "id": jid, "x": x, "y": y}


def path(*nodes, closed=False):
    return {"closed": closed, "nodes": list(nodes)}
