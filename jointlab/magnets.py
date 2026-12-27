"""Pockets that printed models leave for round magnets: 5x3 and 6x2 (diameter x thickness, mm).

A pocket is a flat round floor with a round wall rising from it. Open pockets and sealed ones
(for magnets dropped in during a paused print) are both found. Hex pockets and through holes are not.
"""
import numpy as np

SIZES = {'5x3': (5.0, 3.0), '6x2': (6.0, 2.0)}
# How far a printed pocket may be from the magnet: (under, over)
DIAMETER = (.15, .55)
DEPTH = (.15, .65)
FILL = .72   # share of the floor disc that must be solid: allows a small push-out hole, not a screw counterbore


def _size(diameter, depth):
    for name, (d, h) in SIZES.items():
        if d - DIAMETER[0] <= diameter <= d + DIAMETER[1] and h - DEPTH[0] <= depth <= h + DEPTH[1]:
            return name
    return None


def _floors(mesh):
    """Flat groups of triangles that are round, as (faces, centre, normal, radius)."""
    for faces, normal in zip(mesh.facets, mesh.facets_normal):
        area = mesh.area_faces[faces].sum()
        if not 8 <= area <= 36:           # discs of 5 to 6.5 mm are 19.6 to 33 mm2
            continue
        edges = np.sort(mesh.faces[faces][:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
        edges, count = np.unique(edges, axis=0, return_counts=True)
        rim = mesh.vertices[np.unique(edges[count == 1])]
        if len(rim) < 8:
            continue
        u = np.cross(normal, [1, 0, 0] if abs(normal[0]) < .9 else [0, 1, 0])
        u /= np.linalg.norm(u)
        v = np.cross(normal, u)
        xy = np.c_[rim @ u, rim @ v]
        lo, hi = xy.min(0), xy.max(0)
        mid = (lo + hi) / 2
        dist = np.linalg.norm(xy - mid, axis=1)
        radius = dist.max()
        outer = dist > radius - .2        # an inner ring is a push-out hole
        if outer.sum() < 8 or area < FILL * np.pi * radius ** 2:
            continue
        along = (rim @ normal).mean()
        centre = u * mid[0] + v * mid[1] + normal * along
        yield faces, centre, np.asarray(normal, float), float(radius)


def _wall_height(mesh, floor, centre, normal, radius):
    """Height of the round wall that rises from the floor, facing inwards. 0 if there is none."""
    rel = mesh.vertices - centre
    height = rel @ normal
    across = np.linalg.norm(rel - np.outer(height, normal), axis=1)
    on_wall = np.abs(across - radius) < .12
    facing = mesh.face_normals
    mid = mesh.triangles_center - centre
    out = mid - np.outer(mid @ normal, normal)
    inward = np.einsum('ij,ij->i', facing, out) < -.5 * np.linalg.norm(out, axis=1)
    wall = on_wall[mesh.faces].all(1) & (np.abs(facing @ normal) < .2) & inward
    picked = np.flatnonzero(wall)
    if len(picked) < 8:
        return 0.0
    # only the part of the wall that starts at the floor and rises without a break
    levels = height[mesh.faces[picked]]
    low, high = levels.min(1), levels.max(1)
    top, used = 0.0, np.zeros(len(picked), bool)
    while True:
        more = ~used & (low > -.08) & (low < top + .08) & (high > top + 1e-6)
        if not more.any():
            break
        used |= more
        top = float(high[more].max())
    if not used.any():
        return 0.0
    # it has to go most of the way round
    u = np.cross(normal, [1, 0, 0] if abs(normal[0]) < .9 else [0, 1, 0])
    u /= np.linalg.norm(u)
    v = np.cross(normal, u)
    around = rel[np.unique(mesh.faces[picked[used]])]
    angles = np.sort(np.arctan2(around @ v, around @ u))
    gaps = np.diff(np.r_[angles, angles[0] + 2 * np.pi])
    return top if gaps.max() < np.pi / 3 else 0.0


def find(mesh):
    """Magnet pockets in a mesh, in the mesh's own coordinates.

    -> [{size, pos (centre of the seated magnet), axis (out of the pocket), enclosed}]
    """
    mesh = mesh.copy()
    mesh.merge_vertices()
    found = []
    for faces, centre, normal, radius in _floors(mesh):
        depth = _wall_height(mesh, faces, centre, normal, radius)
        size = _size(radius * 2, depth)
        if not size:
            continue
        height = SIZES[size][1]
        pos = centre + normal * (height / 2)
        # a sealed pocket has a floor at both ends: keep one
        twin = next((m for m in found if m['size'] == size and np.linalg.norm(m['floor'] - (centre + normal * depth)) < .3
                     and np.dot(m['axis'], normal) < -.9), None)
        if twin:
            twin['enclosed'] = True
            continue
        found.append(dict(size=size, pos=pos, axis=normal, floor=centre, enclosed=False))
    found.sort(key=lambda m: tuple(np.round(m['pos'], 2)))
    return [dict(size=m['size'], pos=np.round(m['pos'], 3).tolist(), axis=np.round(m['axis'], 4).tolist(),
                 enclosed=m['enclosed']) for m in found]
