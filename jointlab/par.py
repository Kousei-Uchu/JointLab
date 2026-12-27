"""Run the slow, independent parts of joint detection on every CPU core: one job per part, then one per joint."""
import os, sys, logging, multiprocessing as mp, numpy as np
from . import connect_joints as cj, solve_joints as S, runlog

def pmap(fn, jobs):
    """Results in order, as they finish. JOINTLAB_WORKERS=1 runs everything in this process."""
    n = min(len(jobs), int(os.environ.get('JOINTLAB_WORKERS') or 0) or min(os.cpu_count() or 1, 12))
    if n < 2:
        yield from map(fn, jobs); return
    main = sys.modules['__main__']; script = main.__dict__.pop('__file__', None)   # or each worker would re-run the main script
    spec = main.__dict__.get('__spec__'); main.__spec__ = None                     # same, when it was started with -m
    os.environ.setdefault('OPENBLAS_NUM_THREADS', '1')
    try: pool = mp.get_context('spawn').Pool(n, _start, (logging.getLogger().isEnabledFor(logging.DEBUG),))
    finally:
        if script: main.__file__ = script
        main.__spec__ = spec
    with pool: yield from pool.imap(fn, jobs)

_records, _worker = [], False
class _Keep(logging.Handler):
    def emit(self, r): _records.append((r.levelno, r.getMessage() + (('\n' + logging.Formatter().formatException(r.exc_info)) if r.exc_info else '')))

def _start(logged):
    """A worker keeps its log lines and hands them back, so solver.log stays in joint order."""
    global _worker
    _worker = True
    if logged:
        root = logging.getLogger(); root.addHandler(_Keep()); root.setLevel(logging.DEBUG)
        for n in ('trimesh', 'shapely'): logging.getLogger(n).setLevel(logging.WARNING)
        runlog.trace_solver(S)

def detect(mesh):
    try: return cj.detect_joints(mesh, min_radius=1.5)
    except Exception: return []

def _joint(a,b,A,B,seat,chainmail):
    warn=[]
    P=S.Pair(A,B)
    if seat:
        f=seat; c=np.asarray(f['center'])
        core=S.mf.Manifold.sphere(float(f['radius'])+.8,48).translate(tuple(c))
        if P.exact:
            P.A,P.B=P.A-core,P.B-core; P.rest=(P.A^P.B).volume()
            logging.info('seated pair %d-%d: overlap outside the joint %.2f mm3',a,b,P.rest)
            if P.rest>5: warn.append(f'parts {a} and {b} overlap after assembly ({P.rest:.0f} mm3): check the fit')
        r=dict(pivot=c.tolist(),type='ball')
        if f.get('plane'):   # measure the neck about its own axis, or twisting reads as tipping the flat faces into each other
            z=np.asarray(f['plane']['n'],float); x=np.cross([0,1.,0],z)
            if np.linalg.norm(x)<.3: x=np.cross([1.,0,0],z)
            x/=np.linalg.norm(x); r['frame']=dict(x=x,y=np.cross(z,x),z=z)
    elif chainmail:
        r=dict(pivot=((A.bounds.mean(0)+B.bounds.mean(0))/2).tolist(),type='link')
    else:
        try: r=S.solve(P)
        except Exception as ex:   # one bad pair must not lose the whole model
            logging.exception('joint %d-%d failed',a,b); warn.append(f'joint {a}-{b} could not be solved ({type(ex).__name__}): held rigid')
            r=dict(type='fixed_or_play',pivot=P.centre.tolist(),axis=[0,0,1],limits_deg=[0,0])
    c=np.array(r['pivot']); e=dict(a=a,b=b,p=np.round(c,3).tolist())
    if r['type']=='fixed_or_play' and r['limits_deg']!=[0,0]:
        warn.append(f"joint {a}-{b} barely moves ({r['limits_deg'][1]-r['limits_deg'][0]} degrees)")
    if r['type'] in ('hinge','fixed_or_play'): e.update(ax=r['axis'],lim=np.radians(r['limits_deg']).round(3).tolist())
    else:
        F=list(np.eye(3)) if 'frame' not in r else [np.array(r['frame'][k]) for k in 'xyz']
        rot=[r['limits_deg'][k] for k in 'xyz'] if 'limits_deg' in r else [[-P.free(c,v,-1),P.free(c,v,1)] for v in F]
        def travel(d):
            t=0
            while P.exact and t<4 and (P.A^P.B.translate(tuple(d*(t+.2)))).volume()-P.rest<=.05: t+=.2
            return round(t,2)
        slide=[[0,0]]*3 if seat else [[-travel(-v),travel(v)] for v in np.eye(3)]
        e.update(frame=[np.round(v,4).tolist() for v in F],rot=np.radians(rot).round(3).tolist(),slide=slide)
    if 'rot' in e and not seat and all(h-l>6 for l,h in e['rot']): warn.append(f'SUSPECT joint {a}-{b}: spins freely on every axis')
    return e,warn

def joint(job):
    """One connected pair -> (rig entry, warnings, log lines). a is the larger part unless `seat` says otherwise."""
    n, a, b, A, B, seat, chainmail = job
    del _records[:]
    e, warn = _joint(a, b, A, B, seat, chainmail)
    return e, warn, list(_records) if _worker else []
