import sys, os, json, numpy as np
from . import connect_joints as cj, barrel
import trimesh
from . import fuse
from . import classify
from . import nest
from . import hardware
import manifold3d
from . import pick as picker
from . import par
from . import assembly
from scipy.spatial import cKDTree

path = sys.argv[1]
outdir = sys.argv[2]
choice = sys.argv[3] if len(sys.argv) > 3 else ''
os.makedirs(outdir, exist_ok=True)
files = cj.read_package(path)
found = picker.scan(files)
chosen = picker.resolve(found, choice)
files = picker.keep(files, found, chosen)
assembled = choice == 'asm'
if assembled:
    files = assembly.place(files)
loaded = cj.load_plate_objects(files)
keep_copies = assembled or '--keep-copies' in sys.argv   # an assembly needs every copy it uses
objs = loaded if keep_copies else cj.dedupe_plate_objects(files, loaded)
# Copies are normally one model, but three different plants need three pots.
pots = [] if keep_copies else [o for o in objs if hardware.pot_seat(o['world'])]
if pots:
    pegs = sum(1 for o in objs if not any(o is p for p in pots) and hardware.peg(o['world']))
    for p in pots:
        copies = [o for o in loaded if o['fingerprint'] == p['fingerprint'] and o['object_id'] != p['object_id']]
        extra = max(0, min(pegs - len(pots), len(copies)))
        objs += copies[:extra]
        pots += copies[:extra]
all_entries = cj._auto_entries(objs)

def real(x):
    """A part rather than a stray shell: detailed enough, or a closed solid of printable size."""
    return len(x.faces) >= 50 or bool(x.is_watertight and min(x.extents) >= 1 and abs(x.volume) >= 20)


meshes = []
all_pieces = []
piece_index = 0
loose = []    # meshes that are rings of a nested set: no joints to look for
pinned = []   # hinges known exactly from their pins: (mesh a, mesh b, hinge)
# Lettering is its own part in the file. Each letter would count as a moving piece, so it is set aside here and added
# to the piece it sits on once the joints are found. An object made only of lettering is solved like any other.
text = cj.get_lettering(files)
def is_text(e):
    o = objs[e['obj_idx']]
    return e['part_idx'] is not None and (o['object_id'], o['part_ids'][e['part_idx']]) in text
bodies = {e['obj_idx'] for e in all_entries if not is_text(e)}
lettering = [e for e in all_entries if is_text(e) and e['obj_idx'] in bodies]
for e in [x for x in all_entries if not any(x is t for t in lettering)]:
    hinges = []
    try:
        pieces = list(e["world"].split(only_watertight=False))
        # shells touching face to face print as one part (e.g. the Infinity Cube links)
        pieces = [x for x in pieces if real(x)]
        pieces = classify.fold_voids(pieces)
        pieces, hinges = classify.pinned_rings(pieces)
        nested = set() if hinges else {k for c in nest.find(pieces) for k in c['parts']}   # pinned rings are not loose
        loose += [pieces[k] for k in sorted(nested)]
        pieces = [trimesh.boolean.union([pieces[i] for i in g], engine="manifold") if len(g) > 1 else pieces[g[0]] for g in fuse.groups(pieces, apart=nested)]
    except Exception:
        pieces, hinges = [e["world"]], []
    for h in hinges:
        pinned.append((pieces[h['a']], pieces[h['b']], h))
    biggest = max((abs(x.volume) for x in pieces), default=0)
    for pi, piece in enumerate(pieces):
        if not real(piece) or abs(piece.volume) < 2 and biggest > 1000 * max(abs(piece.volume), 1):   # a speck beside a large part
            continue
        name = f"p{piece_index}"
        bb0, bb1 = piece.bounds
        meshes.append((name, piece.copy()))
        all_pieces.append({'idx': piece_index, 'entry': e['id'], 'obj': e['obj_idx'], 'mesh': piece, 'bb0': bb0, 'bb1': bb1, 'name': name})
        piece_index += 1


def min_surface_dist(pa, pb, n=1500):
    try:
        sa, _ = trimesh.sample.sample_surface(pa, n, seed=0)   # seeded: the same file must always give the same answer
        sb, _ = trimesh.sample.sample_surface(pb, n, seed=1)
        va = pa.vertices
        vb = pb.vertices
        if len(va) > 2000:
            idx = np.linspace(0, len(va) - 1, 2000, dtype=int)
            va = va[idx]
        if len(vb) > 2000:
            idx = np.linspace(0, len(vb) - 1, 2000, dtype=int)
            vb = vb[idx]
        sa = np.vstack([sa, va])
        sb = np.vstack([sb, vb])
        tb = cKDTree(sb)
        da, _ = tb.query(sa)
        ta = cKDTree(sa)
        db, _ = ta.query(sb)
        return float(min(np.min(da), np.min(db)))
    except Exception:
        return None


def is_interlocked(pa, pb, md, n=1200):
    """Encirclement/interlock test: one part wraps around/passes through the other.
    Math: ray-cast from contact center along +/- axes; if the other mesh is hit on
    both sides for >=2 axes, it encircles (through-hole/ring/socket)."""
    try:
        sa, _ = trimesh.sample.sample_surface(pa, n)
        sb, _ = trimesh.sample.sample_surface(pb, n)
        tb = cKDTree(sb)
        da, _ = tb.query(sa)
        ta = cKDTree(sa)
        db, _ = ta.query(sb)
        thresh = max(md * 3.0, 1.5)
        ca = sa[da < thresh]
        cb = sb[db < thresh]
        if len(ca) < 20 or len(cb) < 20:
            return False
        center = np.mean(np.vstack([ca, cb]), axis=0)

        def ray_encircled(center_pt, mesh):
            # cast rays from center in + and - directions along 3 axes
            # if mesh is hit in both directions on >=2 axes, it encircles
            axes_hit = 0
            for ax in range(3):
                hit_pos = False
                hit_neg = False
                for sign, flag_name in ((1,'pos'), (-1,'neg')):
                    direction = np.zeros((1,3), dtype=float)
                    direction[0, ax] = sign
                    origins = center_pt.reshape(1,3)
                    try:
                        locs, index_ray, index_tri = mesh.ray.intersects_location(origins, direction)
                    except Exception:
                        locs = []
                    if len(locs) > 0:
                        if sign == 1: hit_pos = True
                        else: hit_neg = True
                if hit_pos and hit_neg:
                    axes_hit += 1
            return axes_hit

        # try ray cast (true encirclement)
        try:
            ca_center = np.mean(ca, axis=0)
            cb_center = np.mean(cb, axis=0)
            # pick points slightly inside each mesh (toward mesh centroid) near the contact
            a_centroid = np.asarray(pa.centroid)
            b_centroid = np.asarray(pb.centroid)
            a_inside = ca_center + (a_centroid - ca_center) * 0.15
            b_inside = cb_center + (b_centroid - cb_center) * 0.15
            # does B encircle a point inside A? / does A encircle a point inside B?
            b_around_a = ray_encircled(a_inside, pb)
            a_around_b = ray_encircled(b_inside, pa)
            b_around_a2 = ray_encircled(ca_center, pb)
            a_around_b2 = ray_encircled(cb_center, pa)
            max_hits = max(b_around_a, a_around_b, b_around_a2, a_around_b2)
            if max_hits >= 2:
                return True
            ray_ran = True
        except Exception:
            ray_ran = False
            max_hits = -1

        def normal_coverage(points, center_pt):
            v = points - center_pt
            norms = np.linalg.norm(v, axis=1)
            v = v[norms > 1e-6]
            if len(v) < 10:
                return 0, 0.0
            v = v / np.linalg.norm(v, axis=1, keepdims=True)
            axes_covered = 0
            for ax in range(3):
                if np.any(v[:, ax] > 0.5) and np.any(v[:, ax] < -0.5):
                    axes_covered += 1
            mean_vec = np.mean(v, axis=0)
            spread = 1.0 - float(np.linalg.norm(mean_vec))
            return axes_covered, spread

        a_axes, a_spread = normal_coverage(ca, center)
        b_axes, b_spread = normal_coverage(cb, center)
        if (a_axes >= 2 and a_spread > 0.25) or (b_axes >= 2 and b_spread > 0.25):
            return True
        combined = np.vstack([ca, cb])
        c_axes, c_spread = normal_coverage(combined, center)
        if c_axes >= 3 and c_spread > 0.3:
            return True
        max_spread = max(a_spread, b_spread, c_spread)
        max_axes = max(a_axes, b_axes, c_axes)
        # if ray cast ran and found no encirclement, reject unless spread is strong
        if ray_ran and max_hits == 0:
            if max_spread < 0.35 and max_axes < 3:
                return False
        if max_axes < 2 or max_spread < 0.12:
            return False
        return True
    except Exception:
        return True


# Merge physically intersecting/fused meshes into one part.
# Embedded intersection (overlap + near-zero clearance) => fused; do not merge clearance joints.
def _fused(a, b, md):
    """Shells print as one only if they share real volume. Touching at a point (the fox's legs on its chest) is still a joint."""
    try:
        if a.is_watertight and b.is_watertight:
            return (_solid(a) ^ _solid(b)).volume() > 0.5
    except Exception:
        pass
    return md < 0.1


def _solid(m):
    return manifold3d.Manifold(manifold3d.Mesh(np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.uint32)))


def _merge_intersecting(pieces_list):
    if len(pieces_list) < 2:
        return pieces_list
    merged = True
    while merged:
        merged = False
        n = len(pieces_list)
        parent = list(range(n))

        def find(x):
            while parent[x] != x:
                parent[x] = parent[parent[x]]
                x = parent[x]
            return x

        def union(a, b):
            a, b = find(a), find(b)
            if a != b:
                parent[b] = a

        for i in range(n):
            for j in range(i + 1, n):
                if find(i) == find(j):
                    continue
                # assembled parts overlap where they plug together; they are still separate parts
                if assembled and pieces_list[i]['entry'].split('/')[0] != pieces_list[j]['entry'].split('/')[0]:
                    continue
                pa, pb = pieces_list[i], pieces_list[j]
                if np.any(pa['bb0'] > pb['bb1'] + 0.2) or np.any(pb['bb0'] > pa['bb1'] + 0.2):
                    continue
                md = min_surface_dist(pa['mesh'], pb['mesh'], n=600)
                if md is None:
                    continue
                lo = np.maximum(pa['bb0'], pb['bb0'])
                hi = np.minimum(pa['bb1'], pb['bb1'])
                inter = np.maximum(0.0, hi - lo)
                inter_vol = float(inter[0] * inter[1] * inter[2])
                vol_a = float(np.prod(np.maximum(pa['bb1'] - pa['bb0'], 0.001)))
                vol_b = float(np.prod(np.maximum(pb['bb1'] - pb['bb0'], 0.001)))
                smaller = min(vol_a, vol_b)
                ratio = inter_vol / smaller if smaller > 0 else 0.0
                if ratio > 0.05 and _fused(pa['mesh'], pb['mesh'], md):
                    union(i, j)
        groups = {}
        for i in range(n):
            groups.setdefault(find(i), []).append(i)
        if len(groups) == n:
            break
        new_list = []
        for root, idxs in groups.items():
            if len(idxs) == 1:
                new_list.append(pieces_list[idxs[0]])
                continue
            m = trimesh.util.concatenate([pieces_list[k]['mesh'] for k in idxs])
            bb0, bb1 = m.bounds
            new_list.append({'idx': 0, 'entry': pieces_list[idxs[0]]['entry'], 'obj': pieces_list[idxs[0]]['obj'], 'mesh': m, 'bb0': bb0, 'bb1': bb1, 'name': pieces_list[idxs[0]]['name']})
            merged = True
        for k, p in enumerate(new_list):
            p['idx'] = k
            p['name'] = f"p{k}"
        pieces_list = new_list
    return pieces_list


all_pieces = _merge_intersecting(all_pieces)
meshes = [(p['name'], p['mesh'].copy()) for p in all_pieces]

# chainmail heuristic
is_chainmail = False
if len(all_pieces) >= 8:
    vols = []
    for p in all_pieces:
        try:
            vols.append(abs(p['mesh'].volume))
        except Exception:
            vols.append(0)
    med = np.median(vols) if vols else 0
    if med > 0:
        similar = sum(1 for v in vols if abs(v - med) / med < 0.35)
        if similar >= 8:
            ring = 0
            for p in all_pieces:
                ext = np.sort(p['bb1'] - p['bb0'])
                if ext[2] < 30 and ext[0] < ext[1] * 0.6 and abs(ext[1] - ext[2]) / max(ext[2], 1) < 0.35:
                    ring += 1
            if ring >= 8:
                is_chainmail = True

# detect ball/socket using Forge's real detector
features = []
piece_features = {p['idx']: [] for p in all_pieces}
if not all_pieces:
    sys.exit('no printable parts found: every shape is under 1 mm or is an open fragment')
ringed = {p['idx'] for p in all_pieces if any(p['mesh'] is m for m in loose)}
# the hub may have gained a handle when fused, which makes it a new mesh: look again at what is left
ringed |= {all_pieces[k]['idx'] for c in (nest.find([p['mesh'] for p in all_pieces]) if loose else []) for k in c['parts']}
ringed -= {p['idx'] for p in all_pieces if any(p['mesh'] is m for ma, mb, _ in pinned for m in (ma, mb))}
search = [p for p in all_pieces if p['idx'] not in ringed]
for p, det in zip(search, par.pmap(par.detect, [p['mesh'] for p in search])):
    piece = p['mesh']
    if len(piece.faces) >= 200:
        piece.fix_normals()   # detect_joints does this to the part it searches, which was a worker's copy
    for j in det:
        feat = {
            'idx': len(features),
            'piece': p['idx'],
            'kind': j['type'],  # ball / socket
            'center': np.asarray(j['center'], dtype=float).round(4).tolist(),
            'radius': float(j['radius']),
            'rmse': float(j.get('rmse', 0)),
            'coverage': float(j.get('coverage', 0)),
            'num_pts': int(j.get('num_pts', 0)),
        }
        features.append(feat)
        piece_features[p['idx']].append(feat)

connections = []
connected_pairs = set()


def add_conn(a, b, kind, feat_a, feat_b, dist, via='feature'):
    key = tuple(sorted((a, b)))
    for con in connections:
        if tuple(sorted((con['a_piece'], con['b_piece']))) == key:
            if con.get('via') == 'feature' and via != 'feature':
                return
            if dist < con.get('dist', 1e9):
                con.update({'a_piece': a, 'b_piece': b, 'kind': kind, 'a_feat': feat_a, 'b_feat': feat_b, 'dist': dist, 'via': via})
            return
    connections.append({'a_piece': a, 'b_piece': b, 'kind': kind, 'a_feat': feat_a, 'b_feat': feat_b, 'dist': dist, 'via': via})
    connected_pairs.add(key)


# Pair ball-socket features (Forge scoring). No print-layout distance requirement.
used_features = set()
cand = []
for fa in features:
    for fb in features:
        if fa['idx'] >= fb['idx']:
            continue
        if fa['piece'] == fb['piece']:
            continue
        if fa['kind'] == fb['kind']:
            continue
        ball = fa if fa['kind'] == 'ball' else fb
        socket = fb if fa['kind'] == 'ball' else fa
        rad_diff = abs(socket['radius'] - ball['radius'])
        if rad_diff > 0.8:
            continue
        score = ball['rmse'] + socket['rmse'] + rad_diff * 0.2
        cand.append((score, ball['idx'], socket['idx'], ball['piece'], socket['piece']))
# Identical parts fit equally well, to within rounding noise: between equals, the nearest pair wins.
apart = lambda i, j: float(np.linalg.norm(np.subtract(features[i]['center'], features[j]['center'])))
cand.sort(key=lambda x: (round(x[0], 3), apart(x[1], x[2])))
for score, ball_idx, sock_idx, pa, pb in cand:
    if ball_idx in used_features or sock_idx in used_features:
        continue
    add_conn(pa, pb, 'ball_socket', ball_idx, sock_idx, 0.0, 'feature')
    used_features.add(ball_idx)
    used_features.add(sock_idx)

centroids = {p['idx']: np.asarray(p['mesh'].centroid) for p in all_pieces}

# Chainmail: interlocking neighbors only (bbox overlap)
if is_chainmail:
    by_idx = {p['idx']: p for p in all_pieces}
    cents = [(p['idx'], centroids[p['idx']]) for p in all_pieces]
    for i, (ai, ca) in enumerate(cents):
        for j, (bi, cb) in enumerate(cents):
            if i >= j:
                continue
            pa, pb = by_idx[ai], by_idx[bi]
            overlap = np.all(pa['bb1'] >= pb['bb0'] - 1.0) and np.all(pb['bb1'] >= pa['bb0'] - 1.0)
            d = float(np.linalg.norm(ca - cb))
            if overlap and d < 13.0:
                add_conn(ai, bi, 'chainmail_link', None, None, d, 'chainmail')

# Captive print-in-place joints (non-chainmail): bbox overlap/touch + clearance + encirclement.
if not is_chainmail:
    by_idx = {p['idx']: p for p in all_pieces}
    vols_list = []
    for p in all_pieces:
        try:
            vols_list.append(abs(p['mesh'].volume))
        except Exception:
            vols_list.append(0)
    med_vol = float(np.median(vols_list)) if vols_list else 0.0
    for i, pa in enumerate(all_pieces):
        for pb in all_pieces[i + 1:]:
            a, b = pa['idx'], pb['idx']
            key = tuple(sorted((a, b)))
            if key in connected_pairs or (a in ringed and b in ringed):
                continue
            lo = np.maximum(pa['bb0'], pb['bb0'])
            hi = np.minimum(pa['bb1'], pb['bb1'])
            inter = np.maximum(0.0, hi - lo)
            inter_vol = float(inter[0] * inter[1] * inter[2])
            vol_a = float(np.prod(np.maximum(pa['bb1'] - pa['bb0'], 0.001)))
            vol_b = float(np.prod(np.maximum(pb['bb1'] - pb['bb0'], 0.001)))
            smaller = min(vol_a, vol_b)
            ratio = inter_vol / smaller if smaller > 0 else 0.0
            gap = np.maximum(0, np.maximum(pa['bb0'] - pb['bb1'], pb['bb0'] - pa['bb1']))
            gap_d = float(np.linalg.norm(gap))

            is_candidate = False
            if ratio > 0.12:
                is_candidate = True
            elif gap_d < 0.5 and inter_vol == 0.0:
                touch_axes = []
                for ax in range(3):
                    if abs(pa['bb1'][ax] - pb['bb0'][ax]) < 0.5 or abs(pb['bb1'][ax] - pa['bb0'][ax]) < 0.5:
                        touch_axes.append(ax)
                if touch_axes:
                    axes2 = [ax for ax in range(3) if ax not in touch_axes[:1]]
                    ov2 = 1.0
                    for ax in axes2:
                        ov2 *= max(0.0, min(pa['bb1'][ax], pb['bb1'][ax]) - max(pa['bb0'][ax], pb['bb0'][ax]))
                    ca, cb = centroids[a], centroids[b]
                    d = float(np.linalg.norm(ca - cb))
                    size_a = float(np.linalg.norm(pa['bb1'] - pa['bb0']))
                    size_b = float(np.linalg.norm(pb['bb1'] - pb['bb0']))
                    if ov2 > 5.0 and d < (size_a + size_b) * 0.35:
                        is_candidate = True
            if not is_candidate:
                continue

            va = abs(pa['mesh'].volume) if hasattr(pa['mesh'], 'volume') else vol_a
            vb = abs(pb['mesh'].volume) if hasattr(pb['mesh'], 'volume') else vol_b
            both_big = med_vol > 0 and va > med_vol * 2.5 and vb > med_vol * 2.5

            md = min_surface_dist(pa['mesh'], pb['mesh'], n=1200)
            if md is None:
                if ratio > 0.3 and not both_big:
                    add_conn(a, b, 'captive_hinge', None, None, 0.0, 'overlap')
                continue

            if ratio > 0.12:
                if md <= 1.8:
                    add_conn(a, b, 'ball_socket' if ratio < 0.85 else 'captive_hinge', None, None, md, 'overlap')
                    connections[-1]['ratio'] = ratio
                    connections[-1]['cdist'] = float(np.linalg.norm(centroids[a]-centroids[b]))
            else:
                if both_big and md > 0.35:
                    continue
                if md <= 0.35:
                    add_conn(a, b, 'captive_hinge', None, None, md, 'touch')

# Prune implausible feature matches (far apart with no contact/proximity)
by_idx = {p['idx']: p for p in all_pieces}
pruned = []
for con in connections:
    if con.get('via') == 'feature':
        a, b = con['a_piece'], con['b_piece']
        pa = by_idx[a]
        pb = by_idx[b]
        gap = np.maximum(0, np.maximum(pa['bb0'] - pb['bb1'], pb['bb0'] - pa['bb1']))
        gap_d = float(np.linalg.norm(gap))
        md = None
        if gap_d > 8.0:
            md = min_surface_dist(pa['mesh'], pb['mesh'], n=600)
            if md is None or md > 8.0:
                continue
        # reject feature matches where bboxes overlap a lot but surfaces are far apart (not actually engaged)
        lo = np.maximum(pa['bb0'], pb['bb0'])
        hi = np.minimum(pa['bb1'], pb['bb1'])
        inter = np.maximum(0.0, hi - lo)
        inter_vol = float(inter[0] * inter[1] * inter[2])
        vol_a = float(np.prod(np.maximum(pa['bb1'] - pa['bb0'], 0.001)))
        vol_b = float(np.prod(np.maximum(pb['bb1'] - pb['bb0'], 0.001)))
        smaller = min(vol_a, vol_b)
        ratio = inter_vol / smaller if smaller > 0 else 0.0
        if ratio > 0.12:
            if md is None:
                md = min_surface_dist(pa['mesh'], pb['mesh'], n=600)
            if md is not None and md > 3.0:
                continue
        # reject weak layout-separated false feature matches (but keep real heads which are far apart)
        if ratio < 0.12:
            if md is None:
                md = min_surface_dist(pa['mesh'], pb['mesh'], n=600)
            if md is not None:
                if gap_d > 0.5 and 2.0 < md < 5.0:
                    continue

    pruned.append(con)
connections = pruned
connected_pairs = set(tuple(sorted((c['a_piece'], c['b_piece']))) for c in connections)


# A piece printed apart from its model (a snap-on head) is far from its partner, so the distance pruning above
# throws its match away. Pair pieces that ended up with no joint again, on fit alone, and only for clean features.
def _clean(f):
    return f['rmse'] <= 0.06 and f['coverage'] >= 0.1
joined = {p for c in connections for p in (c['a_piece'], c['b_piece'])}
taken = {i for c in connections for i in (c['a_feat'], c['b_feat']) if i is not None}
free = [f for f in features if f['idx'] not in taken and _clean(f)]
snaps = sorted(((b['rmse'] + s['rmse'] + abs(s['radius'] - b['radius']) * 0.2, b['idx'], s['idx'], b['piece'], s['piece'])
               for b in free if b['kind'] == 'ball' for s in free if s['kind'] == 'socket'
               if b['piece'] != s['piece'] and abs(s['radius'] - b['radius']) <= 0.6 and not (b['piece'] in joined and s['piece'] in joined)),
               key=lambda x: (round(x[0], 3), apart(x[1], x[2])))
for score, bi, si, pa, pb in snaps:
    if bi in taken or si in taken or (pa in joined and pb in joined):
        continue
    add_conn(pa, pb, 'ball_socket', bi, si, 0.0, 'feature')
    print('snap fit: ball on piece', pa, 'r', round(features[bi]['radius'], 2), '-> socket on piece', pb, 'r', round(features[si]['radius'], 2), 'score', round(score, 3))
    taken |= {bi, si}
    joined |= {pa, pb}
connected_pairs = set(tuple(sorted((c['a_piece'], c['b_piece']))) for c in connections)

# Rings held by pins: the pins say exactly how they turn, so these replace anything guessed for the same pieces.
exact = {}
for ma, mb, h in pinned:
    ia = next((p['idx'] for p in all_pieces if p['mesh'] is ma), None)
    ib = next((p['idx'] for p in all_pieces if p['mesh'] is mb), None)
    if ia is None or ib is None:
        continue
    exact[tuple(sorted((ia, ib)))] = dict(h, a=ia, b=ib, lim=classify.hinge_travel(ma, mb, h['pivot'], h['axis']))
    print('pinned ring: hinge', ia, ib, 'travel', exact[tuple(sorted((ia, ib)))]['lim'])
rings = {i for k in exact for i in k}
connections = [c for c in connections if not (c['a_piece'] in rings and c['b_piece'] in rings)]
# Long print-in-place hinges: one cylinder shared along the seam says exactly how the two parts turn.
for i, k, h in barrel.find([p['mesh'] for p in all_pieces]) if not is_chainmail else []:
    key = tuple(sorted((all_pieces[i]['idx'], all_pieces[k]['idx'])))
    if key in exact: continue
    exact[key] = dict(h, a=key[0], b=key[1], lim=classify.hinge_travel(all_pieces[key[0]]['mesh'], all_pieces[key[1]]['mesh'], h['pivot'], h['axis']))
    print('long hinge', *key, 'length', h['length'], 'travel', exact[key]['lim'])
    connections = [c for c in connections if tuple(sorted((c['a_piece'], c['b_piece']))) != key]
if exact:
    connections += [{'a_piece': h['a'], 'b_piece': h['b'], 'kind': 'pinned_hinge', 'a_feat': None, 'b_feat': None, 'dist': 0.0, 'via': 'feature'} for h in exact.values()]
    connected_pairs = set(tuple(sorted((c['a_piece'], c['b_piece']))) for c in connections)

# For articulated (non-chainmail) models, prefer a tree skeleton (no spurious cycles).
if not is_chainmail and len(connections) > 0:
    # enrich missing ratio/cdist/md and normalize via
    by_idx = {p['idx']: p for p in all_pieces}
    for c in connections:
        if 'via' not in c:
            c['via'] = 'feature'
        a,b=c['a_piece'],c['b_piece']
        pa,pb=by_idx[a],by_idx[b]
        if 'ratio' not in c:
            lo = np.maximum(pa['bb0'], pb['bb0'])
            hi = np.minimum(pa['bb1'], pb['bb1'])
            inter = np.maximum(0.0, hi - lo)
            inter_vol = float(inter[0]*inter[1]*inter[2])
            vol_a = float(np.prod(np.maximum(pa['bb1']-pa['bb0'], 0.001)))
            vol_b = float(np.prod(np.maximum(pb['bb1']-pb['bb0'], 0.001)))
            smaller=min(vol_a,vol_b)
            c['ratio']=inter_vol/smaller if smaller>0 else 0.0
        if 'cdist' not in c:
            c['cdist']=float(np.linalg.norm(centroids[a]-centroids[b]))
        if 'md' not in c:
            mdv = min_surface_dist(pa['mesh'], pb['mesh'], n=400)
            c['md'] = mdv if mdv is not None else 999.0

    def _score(c):
        # prefer strong geometric engagement; feature-match fit is secondary
        ratio = float(c.get('ratio',0.0))
        mdv = float(c.get('md', c.get('dist', 0.0)))
        cdist = float(c.get('cdist',0.0))
        via = 0 if c.get('via') == 'feature' else 1
        # good contact: high ratio and small md
        return (-ratio, mdv, cdist, via)
    conns_sorted = sorted(connections, key=_score)
    parent = {p['idx']: p['idx'] for p in all_pieces}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a, b):
        a, b = find(a), find(b)
        if a == b:
            return False
        parent[b] = a
        return True
    tree = []
    extra = []
    for c in conns_sorted:
        a, b = c['a_piece'], c['b_piece']
        if union(a, b):
            tree.append(c)
        else:
            extra.append(c)
    connections = tree
    # keep a single closing loop edge only (e.g. infinity cube ring)
    if len(extra) == 1 and len(tree) == len(all_pieces) - 1:
        test = tree + extra
        deg = {}
        for c in test:
            deg[c['a_piece']] = deg.get(c['a_piece'], 0) + 1
            deg[c['b_piece']] = deg.get(c['b_piece'], 0) + 1
        if len(deg) == len(all_pieces) and all(v == 2 for v in deg.values()):
            connections = test
    connected_pairs = set(tuple(sorted((c['a_piece'], c['b_piece']))) for c in connections)

# For articulated (non-chainmail) models, prefer a tree skeleton (no spurious cycles).
if not is_chainmail and len(connections) > 0:
    def _score(c):
        via = 0 if c.get('via') == 'feature' else 1
        return (via, float(c.get('dist', 0)))
    conns_sorted = sorted(connections, key=_score)
    parent = {p['idx']: p['idx'] for p in all_pieces}
    def find(x):
        while parent[x] != x:
            parent[x] = parent[parent[x]]
            x = parent[x]
        return x
    def union(a, b):
        a, b = find(a), find(b)
        if a == b:
            return False
        parent[b] = a
        return True
    tree = []
    extra = []
    for c in conns_sorted:
        a, b = c['a_piece'], c['b_piece']
        if union(a, b):
            tree.append(c)
        else:
            extra.append(c)
    connections = tree
    # keep a single closing loop edge only (e.g. infinity cube ring)
    if len(extra) == 1 and len(tree) == len(all_pieces) - 1:
        test = tree + extra
        deg = {}
        for c in test:
            deg[c['a_piece']] = deg.get(c['a_piece'], 0) + 1
            deg[c['b_piece']] = deg.get(c['b_piece'], 0) + 1
        if len(deg) == len(all_pieces) and all(v == 2 for v in deg.values()):
            connections = test
    connected_pairs = set(tuple(sorted((c['a_piece'], c['b_piece']))) for c in connections)

segments = []
for p in all_pieces:
    c = centroids[p['idx']]
    segments.append({'idx': p['idx'], 'name': p['name'], 'center': c.round(4).tolist(), 'bounds': [p['bb0'].round(4).tolist(), p['bb1'].round(4).tolist()]})

by_idx = {p['idx']: p for p in all_pieces}

def _contact_info(pa_mesh, pb_mesh, n=1500):
    try:
        sa, _ = trimesh.sample.sample_surface(pa_mesh, n, seed=0)
        sb, _ = trimesh.sample.sample_surface(pb_mesh, n, seed=1)
        tb = cKDTree(sb); da, _ = tb.query(sa)
        ta = cKDTree(sa); db, _ = ta.query(sb)
        md = float(min(np.min(da), np.min(db)))
        thresh = max(md * 3.0, 1.5)
        ca = sa[da < thresh]
        cb = sb[db < thresh]
        if len(ca) < 10 or len(cb) < 10:
            return None
        pts = np.vstack([ca, cb])
        center = np.mean(pts, axis=0)
        # axis via PCA: smallest variance direction = hinge axis for ring-like contact
        centered = pts - center
        cov = np.cov(centered.T)
        vals, vecs = np.linalg.eigh(cov)
        order = np.argsort(vals)  # smallest first
        axis = vecs[:, order[0]]
        axis = axis / (np.linalg.norm(axis) or 1.0)
        spread = float(vals[order[2]] / (vals[order[0]] + 1e-9))
        return {'center': center, 'axis': axis, 'md': md, 'spread': spread, 'n': len(pts)}
    except Exception:
        return None

joints_out = []
for con in connections:
    a, b = con['a_piece'], con['b_piece']
    fa = next((f for f in features if f['idx'] == con['a_feat']), None) if con['a_feat'] is not None else None
    fb = next((f for f in features if f['idx'] == con['b_feat']), None) if con['b_feat'] is not None else None
    contact = _contact_info(by_idx[a]['mesh'], by_idx[b]['mesh'], n=1200)

    pivot = None
    axis = None
    motion = 'unknown'
    kind = con['kind']

    if fa and fb:
        # ball/socket feature match
        ball = fa if fa['kind'] == 'ball' else fb
        socket = fb if fa['kind'] == 'ball' else fa
        pivot = (np.asarray(ball['center']) + np.asarray(socket['center'])) / 2.0
        radius = float((fa.get('radius', 1) + fb.get('radius', 1)) / 2)
        center = fa['center']
        center_b = fb['center']
        kind = 'ball_socket'
        motion = 'ball_3dof'  # rotates freely around pivot (limited by socket)
        if contact is not None:
            axis = contact['axis']
    elif fa or fb:
        f = fa or fb
        pivot = np.asarray(f['center'])
        center = f['center']
        center_b = None
        radius = float(f.get('radius', 1))
        if kind == 'ball_socket':
            motion = 'ball_3dof'
        else:
            motion = 'hinge_1dof'
        if contact is not None:
            axis = contact['axis']
    else:
        center = ((centroids[a] + centroids[b]) / 2).round(4).tolist()
        center_b = None
        radius = 1.0
        if contact is not None:
            pivot = contact['center']
            axis = contact['axis']
        else:
            pivot = (centroids[a] + centroids[b]) / 2.0
        # classify by geometry
        if kind == 'chainmail_link':
            motion = 'tangle_limited'
        elif kind == 'captive_hinge':
            motion = 'hinge_1dof'
        else:
            if contact is not None and contact['spread'] > 8.0:
                kind = 'captive_hinge'
                motion = 'hinge_1dof'
            else:
                motion = 'captive_unknown'

    if pivot is None:
        pivot = np.asarray(center, dtype=float)

    jrec = {
        'kind': kind,
        'piece': a,
        'piece_b': b,
        'center': (np.asarray(center, dtype=float).round(4).tolist() if not isinstance(center, list) else center),
        'pivot': np.asarray(pivot, dtype=float).round(4).tolist(),
        'radius': radius,
        'dist': float(con.get('dist', 0)),
        'motion': motion,
    }
    if axis is not None and motion not in ('ball_3dof', 'tangle_limited'):
        jrec['axis'] = np.asarray(axis, dtype=float).round(6).tolist()
        jrec['motion_axis_note'] = 'estimated primary rotation/constraint axis (PCA of contact region)'
    # ball joints rotate freely (no single axis); tangle links have no fixed axis
    if center_b is not None:
        jrec['center_b'] = (np.asarray(center_b, dtype=float).round(4).tolist() if not isinstance(center_b, list) else center_b)
    if contact is not None:
        jrec['clearance'] = round(float(contact['md']), 4)
    if fa:
        jrec['kind_a'] = fa['kind']
        jrec['radius_a'] = fa.get('radius')
    if fb:
        jrec['kind_b'] = fb['kind']
        jrec['radius_b'] = fb.get('radius')
    for f in (fa, fb):
        if f and f['kind'] == 'ball': jrec['ball_coverage'] = f['coverage']   # share of a sphere: a hemisphere is 0.08
    h = exact.get(tuple(sorted((a, b))))
    if h:
        jrec.update(kind='pinned_hinge', pivot=h['pivot'], axis=h['axis'], lim=h['lim'], motion='hinge_1dof')
    joints_out.append(jrec)

bones = []
for con in connections:
    a, b = con['a_piece'], con['b_piece']
    bones.append({'a_piece': a, 'b_piece': b, 'a_center': centroids[a].round(4).tolist(), 'b_center': centroids[b].round(4).tolist(), 'kind': con['kind']})

def reach(a, b):   # how two boxes meet: the gap between them, then how much they overlap
    gap = np.linalg.norm(np.maximum(0, np.maximum(a[0] - b[1], b[0] - a[1])))
    return float(gap), -float(np.prod(np.maximum(0, np.minimum(a[1], b[1]) - np.maximum(a[0], b[0]))))

worn = {}
for e in lettering:
    for letter in e['world'].split(only_watertight=False):   # a word can run across several pieces
        hosts = [p for p in all_pieces if p['obj'] == e['obj_idx']] or all_pieces
        host = min(hosts, key=lambda p: reach(letter.bounds, (p['bb0'], p['bb1'])))
        worn.setdefault(host['idx'], []).append(letter)
meshes = [(name, trimesh.util.concatenate([m, *worn[k]]) if k in worn else m) for k, (name, m) in enumerate(meshes)]

scene = trimesh.Scene()
for name, m in meshes:
    scene.add_geometry(m, node_name=name, geom_name=name)
scene.export(os.path.join(outdir, 'model.glb'))
joined = {p for c in connections for p in (c['a_piece'], c['b_piece'])}
unmatched = [{'piece': f['piece'], 'kind': f['kind'], 'radius': round(f['radius'], 1)} for f in features
             if f['piece'] not in joined and _clean(f)]
meta = {'unmatched': unmatched, 'file': os.path.basename(path), 'joints': joints_out, 'pairs': [], 'bones': bones, 'segments': segments, 'piece_count': len(meshes), 'is_chainmail': is_chainmail}
with open(os.path.join(outdir, 'joints.json'), 'w') as f:
    json.dump(meta, f)
print('ok pieces=', len(meshes), 'connections=', len(connections), 'chainmail=', is_chainmail)
