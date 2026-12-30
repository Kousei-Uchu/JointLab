"""Pockets that printed models leave for round magnets: 5x3 and 6x2 (diameter x thickness, mm).

A pocket is a flat round floor with a round wall rising from it. Open pockets and sealed ones
(for magnets dropped in during a paused print) are both found. Hex pockets and through holes are not.
"""
import numpy as np
import trimesh
from scipy.spatial import cKDTree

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


def _arrays(mesh):
    """The mesh as plain arrays. Reading them from the trimesh object in a loop re-checks its cache every time,
    which takes many minutes on a detailed print."""
    V, F = np.asarray(mesh.vertices), np.asarray(mesh.faces)
    return dict(V=V, F=F, normals=np.asarray(mesh.face_normals), middles=np.asarray(mesh.triangles_center),
                areas=np.asarray(mesh.area_faces), tree=cKDTree(V))


def _floors(mesh, a):
    """Flat groups of triangles that are round, as (faces, centre, normal, radius)."""
    # grouped here by distance to the plane: trimesh's facets break a floor of long thin triangles into slivers,
    # whose normals are too noisy to compare
    pairs = mesh.face_adjacency.copy()
    small = a['areas'][pairs[:, 0]] < a['areas'][pairs[:, 1]]
    pairs[small] = pairs[small][:, ::-1]                      # the bigger triangle of each pair first: its plane counts
    big, other = pairs.T
    off = np.abs(np.einsum('ijk,ik->ij', a['V'][a['F'][other]] - a['middles'][big][:, None], a['normals'][big])).max(1)
    flat = pairs[(off < .03) & (np.einsum('ij,ij->i', a['normals'][big], a['normals'][other]) > .9)]
    for faces in trimesh.graph.connected_components(flat, nodes=np.arange(len(a['F'])), min_len=4):
        area = a['areas'][faces].sum()
        if not 8 <= area <= 36:           # discs of 5 to 6.5 mm are 19.6 to 33 mm2
            continue
        normal = (a['normals'][faces] * a['areas'][faces, None]).sum(0)
        normal /= np.linalg.norm(normal)
        height = a['V'][np.unique(a['F'][faces])] @ normal
        if np.ptp(height) > .08:
            continue
        edges = np.sort(a['F'][faces][:, [[0, 1], [1, 2], [2, 0]]].reshape(-1, 2), axis=1)
        edges, count = np.unique(edges, axis=0, return_counts=True)
        rim = a['V'][np.unique(edges[count == 1])]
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


def _wall_height(a, centre, normal, radius):
    """Height of the round wall that rises from the floor, facing inwards. 0 if there is none."""
    reach = np.hypot(radius + .12, max(d for _, d in SIZES.values()) + DEPTH[1] + 1)   # no wanted wall goes further
    near = a['tree'].query_ball_point(centre, reach)
    rel = a['V'][near] - centre
    height = rel @ normal
    across = np.linalg.norm(rel - np.outer(height, normal), axis=1)
    on_wall = np.zeros(len(a['V']), bool)
    on_wall[np.asarray(near)[np.abs(across - radius) < .12]] = True
    faces = np.flatnonzero(on_wall[a['F']].all(1))
    facing = a['normals'][faces]
    mid = a['middles'][faces] - centre
    out = mid - np.outer(mid @ normal, normal)
    inward = np.einsum('ij,ij->i', facing, out) < -.5 * np.linalg.norm(out, axis=1)
    picked = faces[(np.abs(facing @ normal) < .2) & inward]
    if len(picked) < 8:
        return 0.0
    # only the part of the wall that starts at the floor and rises without a break
    levels = (a['V'][a['F'][picked]] - centre) @ normal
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
    around = a['V'][np.unique(a['F'][picked[used]])] - centre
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
    a = _arrays(mesh)
    for faces, centre, normal, radius in _floors(mesh, a):
        if _size(radius * 2, SIZES['5x3'][1]) is None and _size(radius * 2, SIZES['6x2'][1]) is None:
            continue   # wrong diameter for any magnet: no need to look for a wall
        depth = _wall_height(a, centre, normal, radius)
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
