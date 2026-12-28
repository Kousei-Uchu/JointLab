"""Painted colours of a Bambu/Orca 3MF, for drawing only (the solver and physics never see them).

A painted triangle's `paint_color` is a split tree; decoding it gives the real sub-triangles, so colour edges follow
the brush strokes. The decoder is Forge's (geometry.paint_subtriangles). It runs on the file's own corner order and the
result is transformed afterwards, so mirrored parts come out right too.
"""
import json, numpy as np, xml.etree.ElementTree as ET
from scipy.spatial import cKDTree
from . import connect_joints as cj
from functools import cached_property
from rtree import index as rindex
TOL = 0.005   # mm: the same triangle after a trip through float32 and model.glb

def _children(tri, sides, special):
    v0, v1, v2 = (tri[(special + k) % 3] for k in range(3))
    if sides == 1:
        m12 = (v1 + v2) / 2
        return [np.array([v0, v1, m12]), np.array([m12, v2, v0])]
    if sides == 2:
        m01, m02 = (v0 + v1) / 2, (v0 + v2) / 2
        return [np.array([v0, m01, m02]), np.array([m01, v1, m02]), np.array([v1, v2, m02])]
    m01, m12, m20 = (v0 + v1) / 2, (v1 + v2) / 2, (v2 + v0) / 2
    return [np.array([v0, m01, m20]), np.array([m01, v1, m12]), np.array([m12, v2, m20]), np.array([m01, m12, m20])]

def subtriangles(code, tri):
    """[(3x3 sub-triangle, filament)]; filament 0 = unpainted."""
    try: nib = [int(c, 16) for c in reversed(code)]
    except ValueError: return [(tri, 0)]
    pos, out, stack = 0, [], [tri]
    while stack:
        t = stack.pop()
        if pos >= len(nib): out.append((t, 0)); continue
        n = nib[pos]; pos += 1
        if n & 3: stack.extend(_children(t, n & 3, n >> 2)); continue   # children are stored last first
        state = n >> 2
        if state == 3 and pos < len(nib):
            g = nib[pos]; pos += 1
            while g == 0xF and pos < len(nib):
                state += 15; g = nib[pos]; pos += 1
            state += g
        out.append((t, state))
    return out

def _extruders(files):
    """{(object id, part id or None): filament}"""
    out = {}
    if cj.CONFIG_PATH in files:
        for o in ET.fromstring(files[cj.CONFIG_PATH]).findall('object'):
            for key, el in [(None, o)] + [(p.get('id'), p) for p in o.findall('part')]:
                for m in el.findall('metadata'):
                    if m.get('key') == 'extruder' and int(m.get('value') or 0) > 0: out[o.get('id'), key] = int(m.get('value'))
    return out

class Source:
    """Every printed triangle of the file, in plate coordinates, with what to draw on it."""
    def __init__(self, palette, tris, default, split):
        self.palette, self.tris, self.default, self.split = palette, tris, default, split   # split: {tri index: (sub (n,3,3), colour (n,))}
        self.colour = default.copy()
        self.tree = cKDTree(tris.mean(1))
        n = np.cross(tris[:, 1] - tris[:, 0], tris[:, 2] - tris[:, 0]); l = np.linalg.norm(n, axis=1)
        self.normal = n / np.maximum(l, 1e-12)[:, None]

    @cached_property
    def boxes(self):   # only needed for faces the engine cut or merged
        p = rindex.Property(); p.dimension = 3
        lo, hi = self.tris.min(1) - TOL, self.tris.max(1) + TOL
        return rindex.Index(((i, (*lo[i], *hi[i]), None) for i in range(len(lo))), properties=p)

def load(files, painted_only=True):
    """Source, or None when the file has no filament colours, or (unless painted_only is False) no paint."""
    if painted_only and not any(n.endswith('.model') and b'paint_color' in b for n, b in files.items()): return None
    try: palette = [c[:7] for c in json.loads(files['Metadata/project_settings.config'])['filament_colour']]
    except (KeyError, ValueError, TypeError): return None
    if not palette: return None
    cache = {}
    def mesh(path, oid):
        name = path.lstrip('/') if path else cj.MODEL_PATH
        if name not in cache:
            cache[name] = {}
            for o in ET.fromstring(files[name]).iter(cj._core('object')):
                m = o.find(cj._core('mesh'))
                if m is None: continue
                v = np.array([[float(x.get(a)) for a in 'xyz'] for x in m.iter(cj._core('vertex'))])
                t = list(m.iter(cj._core('triangle')))
                f = np.array([[int(x.get(a)) for a in ('v1', 'v2', 'v3')] for x in t])
                cache[name][o.get('id')] = (v[f], [x.get('paint_color') for x in t])
        return cache[name][oid]
    root = ET.fromstring(files[cj.MODEL_PATH]); objects = {o.get('id'): o for o in root.iter(cj._core('object'))}
    kinds, ext = cj.get_part_kinds(files), _extruders(files)
    tris, default, split, count = [], [], {}, 0
    index = lambda n: n - 1 if 1 <= n <= len(palette) else 0
    for item in root.iter(cj._core('item')):
        oid = item.get('objectid'); T = cj.parse_3mf_transform(item.get('transform'))
        comps = list(objects[oid].iter(cj._core('component')))
        for c in comps or [None]:
            pid = None if c is None else c.get('objectid')
            if kinds.get((oid, pid), 'normal_part') != 'normal_part': continue
            local, codes = mesh(None, oid) if c is None else mesh(c.get(f'{{{cj.PROD_NS}}}path'), pid)
            M = T if c is None else T @ cj.parse_3mf_transform(c.get('transform'))
            flip = -1 if np.linalg.det(M[:3, :3]) < 0 else 1   # a mirror turns faces inside out; the engine's mesh is rewound, so rewind too
            place = lambda a: (a @ M[:3, :3].T + M[:3, 3])[:, ::flip]
            own = ext.get((oid, pid), ext.get((oid, None), 1))
            for i, code in enumerate(codes):
                if not code: continue
                subs = subtriangles(code, local[i])
                split[count + i] = (place(np.array([s for s, _ in subs])), np.array([index(n or own) for _, n in subs], np.uint8))
            tris.append(place(local)); default.append(np.full(len(local), index(own), np.uint8)); count += len(local)
    src = Source(palette, np.concatenate(tris), np.concatenate(default), split)
    for i, (sub, col) in split.items():
        if len(col) == 1: src.colour[i] = col[0]   # one colour over the whole triangle: no need to split it
    src.split = {i: s for i, s in split.items() if len(s[1]) > 1}
    return src

def _clip(subject, tri, normal):
    """The part of polygon `subject` inside `tri`; both lie in the plane with this normal."""
    if np.dot(np.cross(tri[1] - tri[0], tri[2] - tri[0]), normal) < 0: tri = tri[::-1]
    poly = list(subject)
    for k in range(3):
        a = tri[k]; inward = np.cross(normal, tri[(k + 1) % 3] - a); inward /= max(np.linalg.norm(inward), 1e-12)
        d = [np.dot(p - a, inward) for p in poly]; out = []
        for j, p in enumerate(poly):
            q, dp, dq = poly[(j + 1) % len(poly)], d[j], d[(j + 1) % len(poly)]
            if dp >= -1e-6: out.append(p)
            if (dp > 1e-6 and dq < -1e-6) or (dp < -1e-6 and dq > 1e-6): out.append(p + (q - p) * dp / (dp - dq))
        poly = out
        if len(poly) < 3: break
    return poly

def _cut_face(src, face, normal):
    """A face the engine made itself (a union or a cut): carry over the paint of whatever source surface it lies on."""
    near = np.fromiter(src.boxes.intersection((*face.min(0), *face.max(0))), int)
    near = near[src.normal[near] @ normal > .999]
    near = near[np.abs(np.einsum('ij,ij->i', face.mean(0) - src.tris[near, 0], src.normal[near])) < TOL]
    pieces, covered = [], 0.0
    for i in near:
        sub, col = src.split.get(int(i), (src.tris[i:i + 1], src.colour[i:i + 1]))
        for s, c in zip(sub, col):
            p = _clip(face, s, normal)
            for k in range(1, len(p) - 1):
                t = np.array([p[0], p[k], p[k + 1]]); a = np.linalg.norm(np.cross(t[1] - t[0], t[2] - t[0])) / 2
                if a > 1e-8: pieces.append((t, c)); covered += a
    area = np.linalg.norm(np.cross(face[1] - face[0], face[2] - face[0])) / 2
    if pieces and abs(covered - area) <= max(1e-4, area * .01): return pieces
    if pieces: return [(face, max(pieces, key=lambda x: np.linalg.norm(np.cross(x[0][1] - x[0][0], x[0][2] - x[0][0])))[1])]
    return [(face, src.default[src.tree.query(face.mean(0))[1]])]   # a new surface (hole wall, cut): the part's own filament

def apply(src, faces):
    """faces (F,3,3) of one part, where the file put them -> (triangles to draw (N,3,3), palette index per triangle (N,))."""
    n = np.cross(faces[:, 1] - faces[:, 0], faces[:, 2] - faces[:, 0])
    n /= np.maximum(np.linalg.norm(n, axis=1), 1e-12)[:, None]
    _, near = src.tree.query(faces.mean(1), k=min(4, len(src.tris)))
    near = near.reshape(len(faces), -1); match = np.full(len(faces), -1)
    for col in near.T:
        d = np.linalg.norm(faces[:, :, None] - src.tris[col][:, None, :], axis=3)
        ok = (d.min(2) < TOL).all(1) & (d.min(1) < TOL).all(1) & (np.einsum('ij,ij->i', n, src.normal[col]) > 0)
        match = np.where((match < 0) & ok, col, match)
    split = np.isin(match, np.fromiter(src.split, int, len(src.split)))
    plain = (match >= 0) & ~split
    out, col = [faces[plain]], [src.colour[match[plain]]]
    for k in np.flatnonzero(split): sub, c = src.split[int(match[k])]; out.append(sub); col.append(c)
    for k in np.flatnonzero(match < 0):
        p = _cut_face(src, faces[k], n[k])
        out.append(np.array([t for t, _ in p])); col.append(np.array([c for _, c in p], np.uint8))
    return np.concatenate(out), np.concatenate(col).astype(np.uint8)
