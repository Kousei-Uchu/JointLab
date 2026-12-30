"""Pegs and peg holes: three or more on a flat face, spaced the same as their partners on the face they go against."""
import itertools
import numpy as np, trimesh

WIDTH = (3.0, 7.0)   # peg and hole diameters, mm
APART = 8.0          # closest two pegs sit, mm
DEPTH = 1.0          # still there this far from the face, or it is surface detail


def _circles(m, axis, at, holes):
    normal = np.zeros(3); normal[axis] = 1
    origin = normal * at
    sec = m.section(plane_origin=origin, plane_normal=normal)
    loops = []
    for p in ([] if sec is None else sec.discrete):
        q = np.delete(p, axis, 1); lo, hi = q.min(0), q.max(0); w = hi - lo
        if len(q) < 8 or w.min() <= 0: continue
        area = abs(np.dot(q[:-1, 0], q[1:, 1]) - np.dot(q[1:, 0], q[:-1, 1])) / 2
        loops.append((lo, hi, w, area / (w[0] * w[1]), p))
    found = []
    for lo, hi, w, fill, p in loops:
        inside = any(np.all(a < lo - .5) and np.all(b > hi + .5) for a, b, *_ in loops)   # a hole, not a peg
        # printed on their side these come out flattened, so allow them to be some way out of round
        if inside == holes and WIDTH[0] <= w.max() <= WIDTH[1] and w.min() / w.max() > .6 and .65 < fill < .9:
            centre = (p.min(0) + p.max(0)) / 2
            found.append((centre, float(w.max())))
    # pegs stand well apart: rings around one centre, such as a keycap's socket, are something else
    return [f for f in found if all(o is f or np.linalg.norm(o[0] - f[0]) > APART for o in found)]


def faces(m):
    """[{hole: holes or pegs, n: outward normal, p: centres on the face, d: diameters}] for the broad faces of a flat part."""
    axis = int(np.argmin(m.extents))
    out = []
    for sign in (1, -1):
        flat = m.face_normals[:, axis] * sign > .999
        if not flat.any(): continue
        height = m.triangles_center[flat, axis]
        bins = np.round(height / .05).astype(int)
        area = np.bincount(bins - bins.min(), weights=m.area_faces[flat])
        level = (int(np.argmax(area)) + bins.min()) * .05      # the face itself, under anything standing proud of it
        normal = np.zeros(3); normal[axis] = sign
        for hole in (True, False):     # holes go into the face, pegs stand out of it
            found = _circles(m, axis, level - sign * DEPTH if hole else level + sign * DEPTH, hole)
            if not 3 <= len(found) <= 6: continue
            points = np.array([c for c, _ in found]); points[:, axis] = level
            out.append(dict(hole=hole, n=normal, p=points, d=np.array([d for _, d in found])))
    return out


def _rigid(a, b):
    """The turn and move (no mirroring) that best takes points a onto points b."""
    ca, cb = a.mean(0), b.mean(0)
    u, _, vt = np.linalg.svd((a - ca).T @ (b - cb))
    fix = np.diag([1, 1, np.sign(np.linalg.det(u @ vt))])
    T = np.eye(4); T[:3, :3] = (u @ fix @ vt).T; T[:3, 3] = cb - T[:3, :3] @ ca
    return T


def mate(free, fixed, tolerance=.8):
    """(error mm, 4x4) that puts face `free` against face `fixed` with every hole lined up, or None."""
    if free['hole'] == fixed['hole'] or len(free['p']) > len(fixed['p']): return None
    a = np.vstack([free['p'], free['p'].mean(0) + 10 * free['n']])     # facing each other
    best = None
    for order in itertools.permutations(range(len(fixed['p'])), len(free['p'])):     # the other face may have more
        order = list(order)
        if np.abs(free['d'] - fixed['d'][order]).max() > .8: continue
        b = np.vstack([fixed['p'][order], fixed['p'][order].mean(0) - 10 * fixed['n']])
        T = _rigid(a, b)
        error = float(np.linalg.norm(trimesh.transform_points(a, T) - b, axis=1).max())
        if error <= tolerance and (best is None or error < best[0]): best = (error, T)
    return best


def yaw(moving, still):
    """The smallest turn about Z (radians) that roughly lines one set of holes up over another, allowing for their
    sizes to differ. Nearly equal-sided patterns fit several ways round. None if unlike."""
    if len(moving) > len(still): moving, still, way = still, moving, -1
    else: way = 1
    a = moving[:, :2] - moving[:, :2].mean(0)
    best = None
    for order in itertools.permutations(range(len(still)), len(moving)):
        c = still[list(order), :2]; c = c - c.mean(0)
        turn = np.arctan2((a[:, 0] * c[:, 1] - a[:, 1] * c[:, 0]).sum(), (a * c).sum())
        R = np.array([[np.cos(turn), -np.sin(turn)], [np.sin(turn), np.cos(turn)]])
        error = np.linalg.norm(a @ R.T - c, axis=1).max()
        if error < 3.5 and (best is None or abs(turn) < abs(best)): best = float(turn) * way
    return best
