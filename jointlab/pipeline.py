"""analyze.py model.3mf outdir [choice]  ->  outdir/rig.json  (parts, joints, assembly moves, warnings)

This module is also importable:
    from jointlab import analyze
    result = analyze("model.3mf", "outdir", choice="")
"""
import sys, os, json, base64, subprocess, hashlib, zipfile, logging
import numpy as np, trimesh
from scipy import ndimage

from . import solve_joints as S, connect_joints as cj, hardware, nest, mxswitch, paint, par
from . import magnets, paths, runlog
from . import assembly as assembly_view
from . import pick
from .errors import AnalysisError


def analyze(model_path, out_dir, choice='', run_log=None, keep_copies=False):
    """Analyze a 3MF model and write rig.json/model.glb/joints.json to out_dir.

    Returns the rig dict. This is the importable API; CLI behavior is unchanged.
    """
    src, out = model_path, out_dir
    os.makedirs(out, exist_ok=True)
    if run_log:
        logging.basicConfig(filename=f'{run_log}/solver.log', level=logging.DEBUG,
                            format='%(asctime)s %(levelname)s %(message)s', encoding='utf-8')
        for n in ('trimesh', 'shapely'):
            logging.getLogger(n).setLevel(logging.WARNING)
        runlog.trace_solver(S)
        runlog.write(run_log, 'input', f'file={src} bytes={os.path.getsize(src)} sha256={hashlib.sha256(open(src,"rb").read()).hexdigest()} python={sys.version.split()[0]} trimesh={trimesh.__version__} numpy={np.__version__}')
        for z in zipfile.ZipFile(src).infolist():
            runlog.write(run_log, 'input', f'3mf entry {z.filename} {z.file_size}')
    print('splitting parts', flush=True)
    r = subprocess.run([sys.executable, '-u', '-m', 'jointlab.analyze_to_glb', src, out, choice] + (['--keep-copies'] if keep_copies else []),
                       capture_output=True, text=True, errors='replace', env=paths.child_env())
    logging.info('analyze_to_glb exit=%d\n%s\n%s', r.returncode, r.stdout, r.stderr)
    if r.returncode:
        raise AnalysisError('splitting parts', r.returncode, r.stderr)
    info = json.load(open(f'{out}/joints.json'))
    scene = trimesh.load(f'{out}/model.glb')
    named = {}
    for n in scene.graph.nodes_geometry:
        T, g = scene.graph[n]; m = scene.geometry[g].copy(); m.apply_transform(T); named[int(n[1:])] = m
    ids = sorted(named); ms = [named[i] for i in ids]; at = {p: k for k, p in enumerate(ids)}; warn = []
    for k, m in enumerate(ms):
        if not m.is_watertight:
            r2 = m.copy(); r2.merge_vertices(); trimesh.repair.fill_holes(r2)
            if r2.is_watertight: ms[k] = r2
            else: warn.append(f'part {k} is not watertight: its limits are less reliable')
    for k, m in enumerate(ms): logging.info('part %d faces=%d watertight=%s bounds=%s volume=%.2f', k, len(m.faces), m.is_watertight, np.round(m.bounds, 3).tolist(), m.volume)
    for j in info['joints']: logging.info('pipeline connection %s', json.dumps(j))
    assembly = {k: np.eye(4) for k in range(len(ms))}; loose = {}
    fitted = hardware.fit_bearings(ms, S.solid); seats = []; printed = len(ms)
    if fitted:
        moves, seats, notes = fitted; warn += notes
        for k, M in moves.items(): ms[k] = ms[k].copy(); ms[k].apply_transform(M); assembly[k] = M @ assembly[k]
        held = {s[x] for s in seats for x in ('pot', 'plant') if s[x] is not None}
        info['joints'] = [j for j in info['joints'] if not (at[j['piece']] in held or at[j['piece_b']] in held)]
        for s in seats: logging.info('bearing: pot %d plant %s pivot %s', s['pot'], s['plant'], np.round(s['pivot'], 2).tolist())

    def gap(a, b):   # closest distance between two parts; attached parts sit within print clearance
        pa, _ = trimesh.sample.sample_surface(ms[a], 20000, seed=0); pb, _ = trimesh.sample.sample_surface(ms[b], 20000, seed=1)
        return S.cKDTree(pa).query(pb)[0].min()

    pinned = {at[j[k]] for j in info['joints'] if j['kind'] == 'pinned_hinge' for k in ('piece', 'piece_b')}
    mx = mxswitch.fit(ms, S.solid); sw = None
    if mx:
        moves, sw, notes = mx; warn += notes
        for k, M in moves.items(): ms[k] = ms[k].copy(); ms[k].apply_transform(M); assembly[k] = M @ assembly[k]
        if sw:
            held = {sw['base'], sw['cap'], *sw['follow'], *sw['ride']}
            info['joints'] = [j for j in info['joints'] if not (at[j['piece']] in held or at[j['piece_b']] in held)]
            logging.info('switch: %s', json.dumps(sw))
    chains = [c for c in nest.find(ms) if not pinned & set(c['parts'])]; ringed = {k: n for n, c in enumerate(chains) for k in c['parts']}; N = []
    info['joints'] = [j for j in info['joints'] if not (at[j['piece']] in ringed and ringed.get(at[j['piece_b']]) == ringed[at[j['piece']]])]
    for c in chains:
        moves = []; loose_rings = 0
        for o_, i_ in zip(c['parts'], c['parts'][1:]):
            up, down = nest.travel(c, o_, i_, 1), nest.travel(c, o_, i_, -1); N.append(dict(o=o_, i=i_, up=up, down=down))
            if up is None or down is None: loose_rings += 1
            else: moves += [up, down]
            logging.info('nested pair %d holds %d: up %s down %s', o_, i_, up, down)
        warn.append(f"{len(c['parts'])} nested rings, no joints" + (f": each slides {min(moves):g} to {max(moves):g} mm before its wall catches" if moves else '') + (f'; {loose_rings} can be lifted out' if loose_rings else ''))
    links = [(at[j['piece']], at[j['piece_b']]) for j in info['joints']]

    def side(start, other):   # every part still connected to start once its joint to other is cut
        seen, todo = {start}, [start]
        while todo:
            x = todo.pop()
            for u, v in links:
                if {u, v} == {start, other} or x not in (u, v): continue
                y = v if x == u else u
                if y not in seen: seen.add(y); todo.append(y)
        return seen

    shallow = []
    # A ball that is not sitting in its socket is only a guess. It has to be more than half a sphere to stay in one
    # (a hemisphere has coverage 0.08), so that a dimpled surface does not get parts joined up.
    for j in info['joints']:
        if j.get('kind') != 'ball_socket' or 'center_b' not in j or np.linalg.norm(np.subtract(j['center'], j['center_b'])) <= 2: continue
        if j.get('ball_coverage', 1) < .12: shallow.append(j)
    info['joints'] = [j for j in info['joints'] if j not in shallow]
    links = [(at[j['piece']], at[j['piece_b']]) for j in info['joints']]
    for j in info['joints']:     # unassembled ball/socket: features far apart -> seat the outer side (fewer parts beyond the joint) with everything on it
        if j.get('kind') == 'ball_socket' and 'center_b' in j and gap(at[j['piece']], at[j['piece_b']]) > 2:
            a, b = at[j['piece']], at[j['piece_b']]; fa, fb = j['kind_a'], j['kind_b']
            outer = lambda x, y: (len(side(x, y)), sum(ms[k].area for k in side(x, y)))   # part count, then area as the tie-break
            if outer(a, b) < outer(b, a): a, b, fa, fb = b, a, fb, fa
            group = side(b, a)
            if a in group: group = {b}; warn.append(f'parts {a} and {b} are also linked another way: moved part {b} alone')
            find = lambda k, kind: min((f for f in cj.detect_joints(ms[k].copy(), min_radius=1.5) if f['type'] == kind and abs(f['radius'] - j['radius']) < .8), key=lambda f: f['rmse'], default=None)
            big, small = find(a, fa), find(b, fb)
            if not big or not small: warn.append(f'could not assemble parts {a} and {b}'); continue
            big['plane'] = cj.find_mating_plane(ms[a], big); small['plane'] = cj.find_mating_plane(ms[b], small)
            if big['plane'] and small['plane']:
                M = cj.seat_transform(small, big)
                spin, _ = cj.facing_spin(M, small, big, cj.facing_vector(ms[b], small), cj.facing_vector(ms[a], big)); M = spin @ M
                n = np.asarray(big['plane']['n']); T = np.eye(4); T[:3, 3] = n * .3; M = T @ M
            else: M = np.eye(4); M[:3, 3] = np.subtract(big['center'], small['center'])
            for k in group: ms[k] = ms[k].copy(); ms[k].apply_transform(M); assembly[k] = M @ assembly[k]
            for u, v, f in loose.values():   # joints seated earlier travel with the group
                if u in group and v in group: f['center'] = (M @ np.append(f['center'], 1))[:3]
            loose[frozenset((a, b))] = (a, b, big)
            logging.info('seating: moved parts %s (joint on part %d) onto part %d', sorted(group), b, a)
            warn.append(f'assembled part {b} onto part {a}' + (f' with parts {sorted(group - {b})}' if len(group) > 1 else '') + ': check which way it faces')
    if shallow: warn.append(f'{len(shallow)} rounded bumps looked like ball joints but are too shallow to hold: left out')
    pairs = {frozenset((at[j['piece']], at[j['piece_b']])) for j in info['joints']}
    exact = {frozenset((at[j['piece']], at[j['piece_b']])): j for j in info['joints'] if j['kind'] == 'pinned_hinge'}
    C = []; jobs = []
    for n, pr in enumerate(sorted(pairs, key=sorted)):
        a, b = sorted(pr, key=lambda k: -ms[k].area); seat = None
        if pr in exact:   # axis through the two pins: nothing to search for
            j = exact[pr]; jobs.append((n, dict(a=a, b=b, p=np.round(j['pivot'], 3).tolist(), ax=np.round(j['axis'], 4).tolist(), lim=np.radians(j['lim']).round(3).tolist()))); continue
        if pr in loose: a, b, seat = loose[pr]
        jobs.append((n, (n, a, b, ms[a], ms[b], seat, info['is_chainmail'])))
    solved = par.pmap(par.joint, [j for _, j in jobs if isinstance(j, tuple)])
    for n, j in jobs:
        print(f'joint {n + 1}/{len(pairs)}', flush=True)
        if isinstance(j, dict): C.append(j); continue
        e, w, records = next(solved); C.append(e); warn += w
        for level, msg in records: logging.log(level, '%s', msg)
    joined = {k for c in C for k in (c['a'], c['b'])}
    if len(ms) > 1: warn += [f'part {k} is not joined to anything' for k in range(len(ms)) if k not in joined and k not in ringed and not seats and not sw]
    warn += [f"part {at[u['piece']]} has a {u['kind']} (radius {u['radius']}) with no partner" for u in info.get('unmatched', []) if u['piece'] in at and at[u['piece']] not in ringed and not seats and not sw]
    # The bearing's rings become part of the pot and the plant (or a part of their own when there is no plant).
    hw = {}; extra = []; glb_hw = []
    for n, s in enumerate(seats):
        a = s['pot']; b = s['plant']
        if b is None: b = len(ms); ms.append(s['inner']); assembly[b] = np.eye(4)
        for k, piece, name in ((a, s['outer'], f'bearing{n}_outer'), (b, s['inner'], f'bearing{n}_inner')):
            hw[k] = piece; glb_hw.append((name, piece)); extra.append([name, k])
        C.append(dict(a=a, b=b, p=np.round(s['pivot'], 3).tolist(), ax=[0, 0, 1], lim=[-3.142, 3.142], spin=1))
    if glb_hw:
        full = trimesh.load(f'{out}/model.glb')
        for name, piece in glb_hw: full.add_geometry(piece, node_name=name, geom_name=name)
        full.export(f'{out}/model.glb')
    SW = None
    if sw:
        T = np.eye(4); T[:3, 3] = sw['origin']; full = trimesh.load(f'{out}/model.glb'); pieces_ = []
        for name, m in mxswitch.meshes().items():
            m.apply_transform(T); part = sw['cap'] if name in ('stem', 'wall') and sw['cap'] is not None else sw['base']
            full.add_geometry(m, node_name=f'switch_{name}', geom_name=f'switch_{name}'); extra.append([f'switch_{name}', part]); pieces_.append((name, part, m))
        full.export(f'{out}/model.glb'); SW = dict(sw, pieces=pieces_)
    logging.info('joints: %s', json.dumps(C)); logging.info('warnings: %s', warn); print('packaging', flush=True)

    def field(x):
        lo, hi = x.bounds; h = max(.4, float((hi - lo).max()) / 60); lo = lo - 2 * h
        n = np.ceil((hi - lo) / h).astype(int) + 2; g = np.zeros(n, bool)
        p, _ = trimesh.sample.sample_surface(x, int(x.area / h ** 2 * 12), seed=1)
        g[tuple(((np.vstack([p, x.vertices]) - lo) / h).astype(int).T)] = True
        return lo, h, n, np.packbits(ndimage.binary_erosion(ndimage.binary_fill_holes(g)).ravel())

    b64 = lambda a: base64.b64encode(a.tobytes()).decode()

    def arrays(m): return np.asarray(m.vertices, np.float32), np.asarray(m.faces, np.int32)   # full resolution: the GPU draws every triangle

    o = np.mean([m.bounds.mean(0) for m in ms], 0); parts = []
    def package():   # the file as it was solved: paint is matched by position
        files = cj.read_package(src)
        found = pick.scan(files)   # only what was chosen: reading the paint of every plate can run out of memory
        files = pick.keep(files, found, pick.resolve(found, choice))
        return assembly_view.place(files) if choice == 'asm' else files

    try: painted = paint.load(package())
    except Exception:   # colours are decoration: never lose a solved model over them
        logging.exception('painted colours could not be read'); painted = None; warn.append('the painted colours could not be read')
    try: fils = None if painted else paint.load(package(), painted_only=False)
    except Exception: logging.exception('filament colours could not be read'); fils = None

    def drawn(k):   # part k as drawn: subdivided along the paint, a palette index per triangle
        back = np.linalg.inv(assembly[k]); T, c = paint.apply(painted, ms[k].triangles @ back[:3, :3].T + back[:3, 3]); T = T @ assembly[k][:3, :3].T + assembly[k][:3, 3]
        V, F = np.unique(T.reshape(-1, 3).astype(np.float32), axis=0, return_inverse=True); return V, F.reshape(-1, 3).astype(np.int32), c

    for k, m in enumerate(ms):
        V, F = arrays(m); tag = {}; pc = None
        if painted and k < printed:
            try: V, F, pc = drawn(k)
            except Exception: logging.exception('paint on part %d', k); warn.append(f'part {k}: painted colours could not be drawn')
        if fils and k < printed:   # the studio preview shows the filament; the ordinary view keeps its own tints
            try:
                back = np.linalg.inv(assembly[k]); c = paint.apply(fils, ms[k].triangles @ back[:3, :3].T + back[:3, 3])[1]
                tag['fil'] = fils.palette[int(np.bincount(c).argmax())]
            except Exception: logging.exception('filament colour of part %d', k)
        if k in ringed:
            c = chains[ringed[k]]; pi, po = c['prof'][k]; u = lambda a: b64(np.round(np.nan_to_num(a) * 100).astype(np.uint16))
            tag.update(ring=dict(c=[round(c['axis'][0], 3), round(c['axis'][1], 3), round(c['z0'], 3)], h=round(c['h'], 3), nz=len(pi), chain=ringed[k], inner=u(pi), outer=u(po)))
        if k >= printed: tag = dict(hw=0)                  # a bearing ring on its own
        elif k in hw:                                  # printed part first, then its bearing ring, which the viewer paints grey
            v2, f2 = np.asarray(hw[k].vertices, np.float32), np.asarray(hw[k].faces, np.int32); tag['hw'] = len(F)
            V, F = np.vstack([V, v2]), np.vstack([F, f2 + len(V)]); m = trimesh.util.concatenate([m, hw[k]])
        if pc is not None: tag['paint'] = b64(pc)
        lo, h, n, x = field(m); sp, _ = trimesh.sample.sample_surface(m, 300, seed=2); q = lambda v: b64(np.round((v - o) * 100).astype(np.int16))
        if sw:
            col = {sw['base']: '#c8d878', sw['cap']: '#8a5a32', **{f: '#3f5226' for f in sw['follow']}}.get(k)
            if col and sw['plugged']: col = '#7a4a2a' if k == sw['base'] else '#d99a4e'
            if col: tag['col'] = col
        parts.append(dict(tag, v=q(V), f=b64(F.astype(np.uint32)), s=q(sp), vo=lo.round(3).tolist(), h=h, n=n.tolist(), x=b64(x)))
    if SW:
        q = lambda v: b64(np.round((v - o) * 100).astype(np.int16))
        SW['pieces'] = [dict(name=n, part=p, v=q(np.float32(m.vertices)), f=b64(np.asarray(m.faces, np.uint32)), c=mxswitch.COLOURS[n]) for n, p, m in SW['pieces']]
        SW['springBase'] = float(SW['origin'][2] - 4.72 - o[2])
    result = dict(SW=SW, palette=painted.palette if painted else [], name=os.path.basename(src), note=' · '.join(warn), o=np.round(o, 3).tolist(), parts=parts, C=C, leaves=[0],
                  pieces=[f'p{i}' for i in ids] + [f'hwpart{n}' for n in range(len(ms) - printed)], extra=extra, N=N, assembly=[assembly[k].tolist() for k in range(len(ms))])
    # Bought parts the print needs. Only added to the rig when there are some.
    found = []; plugs = {sw['base'], *sw['follow']} if sw and sw['plugged'] else set()   # peg holes there are not magnet pockets
    for k in range(printed):
        if k in plugs: continue
        try: found += [dict(m, part=k) for m in magnets.find(ms[k])]
        except Exception: logging.exception('magnet pockets on part %d', k); warn.append(f'part {k}: could not be checked for magnet pockets')
    slots = [dict(id='switch', name='MX style key switch', quantity=1)] if sw else []
    for size in magnets.SIZES:
        n = sum(m['size'] == size for m in found)
        if n: slots.append(dict(id=f'magnet-{size}', name=f'{size} magnet', quantity=n))
    n = sum(bool(c.get('spin')) for c in C)
    if n: slots.append(dict(id='bearing-608', name='608 ball bearing', quantity=n))
    if found:
        result['magnets'] = [dict(m, id=i) for i, m in enumerate(found)]
        for m in found: logging.info('magnet pocket: %s', json.dumps(m))
    if slots: result['slots'] = slots
    result['note'] = ' · '.join(warn)
    json.dump(result, open(f'{out}/rig.json', 'w'))
    print('done')
    return result


def main(argv=None):
    argv = list(sys.argv[1:] if argv is None else argv)
    keep = '--keep-copies' in argv; argv = [a for a in argv if a != '--keep-copies']
    if len(argv) < 2:
        print('usage: python analyze.py model.3mf outdir [choice] [--keep-copies]', file=sys.stderr)
        raise SystemExit(2)
    src, out = argv[0], argv[1]
    choice = argv[2] if len(argv) > 2 else ''
    run_log = os.environ.get('JOINTLAB_RUN')
    return analyze(src, out, choice, run_log=run_log, keep_copies=keep)


if __name__ == '__main__':
    main()
