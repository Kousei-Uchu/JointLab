"""Long print-in-place hinges (fold-up boards, boxes): one part's rounded knuckle running inside the other's socket.

The ball and ring searches see such a seam as nothing, or as a few small joints in the wrong places. Here the two
parts' surfaces near each other are searched for one shared cylinder that is long compared with its radius."""
import numpy as np
from scipy.spatial import cKDTree

GAP = .9             # mm between the two surfaces of a printed hinge
RADIUS = (1.5, 8.0)
TOL = .2
MIN_LENGTH = 25.0    # shorter pivots are left to the other searches


def sample(mesh, n=60000):
    """Points and normals spread evenly over the surface, the same ones every run."""
    r = np.random.default_rng(0); area = mesh.area_faces
    f = r.choice(len(area), n, p=area / area.sum()); a, b = r.random((2, n)); over = a + b > 1; a[over], b[over] = 1 - a[over], 1 - b[over]
    t = mesh.triangles[f]
    return t[:, 0] + a[:, None] * (t[:, 1] - t[:, 0]) + b[:, None] * (t[:, 2] - t[:, 0]), mesh.face_normals[f]


def cylinder(P, N, tries=600):
    """The best (inliers, point, axis, radius) through surface points with normals, or None."""
    r = np.random.default_rng(1); best = None
    for _ in range(tries):
        i = r.integers(len(P))
        near = np.flatnonzero(np.linalg.norm(P - P[i], axis=1) < 2 * RADIUS[1])
        j = r.choice(near)
        u = np.cross(N[i], N[j]); s = np.linalg.norm(u)
        if s < .3: continue
        u /= s
        ni, d = N[i], P[j] - P[i]; d -= u * (d @ u); nj = N[j]
        A = np.c_[ni, -nj]; t = np.linalg.lstsq(A, d, rcond=None)[0]   # where the two normal lines meet
        radius = abs(t[0])
        if not RADIUS[0] <= radius <= RADIUS[1] or abs(abs(t[1]) - radius) > TOL: continue
        c = P[i] + ni * t[0]; rel = P - c; rel -= np.outer(rel @ u, u); dist = np.linalg.norm(rel, axis=1)
        ok = (np.abs(dist - radius) < TOL) & (np.abs(np.einsum('ij,ij->i', rel, N)) > .95 * dist)
        if best is None or ok.sum() > best[0].sum(): best = ok, c, u, radius
    return best


def between(sa, sb):
    """The hinge joining two sampled parts: dict(pivot, axis, radius, length), or None."""
    (Pa, Na), (Pb, Nb) = sa, sb
    ia = cKDTree(Pb).query(Pa, distance_upper_bound=GAP)[0] < GAP
    ib = cKDTree(Pa).query(Pb, distance_upper_bound=GAP)[0] < GAP
    if ia.sum() < 200 or ib.sum() < 200: return None
    P = np.r_[Pa[ia], Pb[ib]]; N = np.r_[Na[ia], Nb[ib]]; owner = np.r_[np.zeros(ia.sum()), np.ones(ib.sum())]
    found = cylinder(P, N)
    if found is None: return None
    ok, c, u, radius = found
    if ok.sum() < 150 or min((owner[ok] == 0).sum(), (owner[ok] == 1).sum()) < 40: return None
    along = (P[ok] - c) @ u; rel = P[ok] - c - np.outer(along, u)
    e = np.cross(u, [1, 0, 0] if abs(u[0]) < .9 else [0, 1, 0]); e /= np.linalg.norm(e)
    angle = np.sort(np.arctan2(rel @ np.cross(u, e), rel @ e)); gaps = np.diff(np.r_[angle, angle[0] + 2 * np.pi])
    lo, hi = np.percentile(along, [1, 99])
    wrap = (np.histogram(angle, bins=36, range=(-np.pi, np.pi))[0] > .01 * len(angle)).sum() * 10   # degrees really covered
    if wrap < 150 or hi - lo < MIN_LENGTH: return None   # a flat or grooved face, or a stub
    if u[np.argmax(np.abs(u))] < 0: u = -u; lo, hi = -hi, -lo
    return dict(pivot=(c + u * (lo + hi) / 2).round(3).tolist(), axis=u.round(5).tolist(), radius=round(float(radius), 2), length=round(float(hi - lo), 1))


def find(meshes):
    """[(i, j, hinge)] for every pair of long parts whose boxes touch."""
    long = [k for k, m in enumerate(meshes) if max(m.extents) >= MIN_LENGTH]
    seen = {}; out = []
    for n, i in enumerate(long):
        for j in long[n + 1:]:
            a, b = meshes[i].bounds, meshes[j].bounds
            if np.any(a[0] > b[1] + GAP) or np.any(b[0] > a[1] + GAP): continue
            for k in (i, j):
                if k not in seen: seen[k] = sample(meshes[k])
            h = between(seen[i], seen[j])
            if h: out.append((i, j, h))
    return out
