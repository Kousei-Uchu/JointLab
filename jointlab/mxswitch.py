"""MX style switch (your Box Bamboo model, assets/box_bamboo.npz) and the prints designed around one.
Switch coordinates are mm, centred on the stem, z = 0 as modelled."""
import os,numpy as np,trimesh
from . import holes
HERE=os.path.dirname(os.path.abspath(__file__))
FLOOR=-5.2        # underside of the lower housing: rests on the floor of the pocket
STEM_TOP=9.6
CLICK,FULL=1.5,3.6                      # mm of travel where the bar clicks, and where the switch bottoms out
COLOURS=dict(top=(.92,.95,.97,.35),bottom=(.68,.85,.70,1),stem=(.68,.85,.70,1),wall=(.68,.85,.70,1),spring=(.88,.74,.46,1),wire=(.93,.80,.50,1))

def meshes():
    d=np.load(os.path.join(HERE,'assets','box_bamboo.npz'))
    return {k:trimesh.Trimesh(d[k+'_v'],d[k+'_f'].astype(np.int64),process=False) for k in COLOURS}

def _loops(m,z):
    s=m.section(plane_origin=[0,0,z],plane_normal=[0,0,1]); out=[]
    for p in ([] if s is None else s.discrete):
        q=p[:,:2]; lo,hi=q.min(0),q.max(0); w=hi-lo
        area=abs(np.dot(q[:-1,0],q[1:,1])-np.dot(q[1:,0],q[:-1,1]))/2
        out.append(dict(w=w,c=(lo+hi)/2,fill=area/max(w[0]*w[1],1e-9)))
    return out

def cutout(m,step=.25):
    """A 14 mm square switch pocket -> (x, y, floor z) or None."""
    lo,hi=m.bounds
    if min(hi[:2]-lo[:2])<16 or hi[2]-lo[2]<6: return None
    found=[]
    for z in np.arange(lo[2]+step/2,hi[2],step):
        a=[l for l in _loops(m,z) if 13.6<=l['w'].min()<=14.4 and l['w'].max()<=15.3 and l['fill']>.85]
        if a: found.append((z,a[0]['c']))
        elif found: break
    if len(found)*step<1.5: return None
    c=np.mean([c for _,c in found],0); return float(c[0]),float(c[1]),float(found[0][0]-step/2)

def cross(m,step=.15):
    """A keycap's cross socket on its underside -> (x, y, bottom z, depth) or None."""
    lo,hi=m.bounds; found=[]
    for z in np.arange(lo[2]+step/2,min(hi[2],lo[2]+8),step):
        a=[l for l in _loops(m,z) if np.all(np.abs(l['w']-4.15)<=.35) and l['fill']<.75]
        if a: found.append(a[0]['c'])
        elif found: break
    if len(found)*step<2: return None
    c=np.mean(found,0); return float(c[0]),float(c[1]),float(lo[2]),float(len(found)*step)

def _turn(deg,axis,about):
    M=trimesh.transformations.rotation_matrix(np.radians(deg),axis,about); return M
def _move(v):
    M=np.eye(4); M[:3,3]=v; return M

def _shell(part,skin,solid):
    """Turn a hollow skin over and close it around the part. -> (4x4, overlap mm3)."""
    best=None; P=solid(part); c=skin.bounds.mean(0); top=part.bounds[1]
    for axis in ([1,0,0],[0,1,0]):
        for deg in (0,90,180,270):
            M=_turn(deg,[0,0,1],c)@_turn(180,axis,c); q=skin.copy(); q.apply_transform(M)
            sec=q.section(plane_origin=[0,0,q.bounds[1,2]-.3],plane_normal=[0,0,1])
            if sec is None: continue
            inner=min(sec.discrete,key=lambda p:np.ptp(p[:,0])); mid=(inner.min(0)+inner.max(0))/2
            T=_move([part.bounds.mean(0)[0]-mid[0],part.bounds.mean(0)[1]-mid[1],top[2]-q.bounds[1,2]])@M
            q=skin.copy(); q.apply_transform(T); v=float((solid(q)^P).volume())
            if best is None or v<best[1]: best=(T,v)
    return best

SHOULDER=6.1      # the stem widens here, so a keycap cannot slide any further down

def well(m,step=.25):
    """A pocket that steps out to take the switch's collar, with only a thin 14 mm band -> (x, y, floor z) or None."""
    lo,hi=m.bounds
    if min(hi[:2]-lo[:2])<16 or hi[2]-lo[2]<6: return None
    run=[]
    for z in np.arange(lo[2]+step/2,hi[2],step):
        a=[l for l in _loops(m,z) if l['w'].min()>=10.5 and l['w'].max()<=16.2 and l['fill']>.82]
        if a: run.append((z,a[0]))
        elif run: break
    w=[l['w'].max() for _,l in run]
    if not any(13.6<=x<=14.4 for x in w) or sum(x>=15.4 for x in w)*step<3: return None
    c=run[-1][1]['c']; return float(c[0]),float(c[1]),float(run[0][0]-step/2)

def plug(base,part):
    """A part whose pegs fit holes in the underside of the base -> 4x4 that plugs it in, or None."""
    pins=lambda m,z:[l['c'] for l in _loops(m,z) if l['w'].min()>=4.4 and l['w'].max()<=6.5 and l['fill']>.7]
    holes=pins(base,base.bounds[0,2]+2); pegs=pins(part,part.bounds[1,2]-1.5)
    if len(holes)<2 or len(holes)!=len(pegs): return None
    shift=np.mean(holes,0)-np.mean(pegs,0)
    if any(min(np.linalg.norm(p+shift-h) for h in holes)>.8 for p in pegs): return None
    for z in np.arange(part.bounds[1,2]-1.5,part.bounds[0,2],-.2):      # down the pegs to the face they stand on
        if any(l['w'].max()>12 for l in _loops(part,z)): return _move([shift[0],shift[1],base.bounds[0,2]-(z+.1)])
    return None

def clean(m):
    """Without the specks some exports leave behind, which stop the part counting as a solid."""
    s=[p for p in m.split(only_watertight=False) if len(p.faces)>50]
    return trimesh.util.concatenate(s) if s else m

def _over(m):
    """The part turned upside down where it lies."""
    return _turn(180,[1,0,0],m.bounds.mean(0))

def _clear(part,x,y,z0,z1,r,solid):
    """Is there nothing of the part in a thin upright rod from z0 to z1?"""
    rod=trimesh.creation.cylinder(radius=r,segment=[[x,y,z0],[x,y,z1]],sections=12)
    try: return (solid(clean(part))^solid(rod)).volume()<.05
    except Exception: return True

def _facing(m,find,opens,solid):
    """(4x4, result) with the feature `find` looks for open the right way, turning the part over if needed."""
    first=None
    for M in (np.eye(4),None):
        if M is None: M=_over(m)
        q=m.copy(); q.apply_transform(M); r=find(q)
        if not r: continue
        if opens(q,r,solid): return M,r
        first=first or (M,r)
    return first

def _pocket(m): return cutout(m) or well(m)
def _pocket_open(m,r,solid): return _clear(m,r[0],r[1],r[2]+.4,m.bounds[1,2]+1,2,solid)
def _cross_open(m,r,solid): return _clear(m,r[0],r[1],m.bounds[0,2]-1,r[2]+1,.3,solid)

def fit(ms,solid):
    """None if no part takes a switch, else (moves {part:4x4}, switch or None, warnings)."""
    ms=list(ms); over={}        # parts printed with the pocket or cross facing the wrong way are turned over first
    def turned(k,found):
        M,r=found
        if not np.allclose(M,np.eye(4)): over[k]=M; ms[k]=ms[k].copy(); ms[k].apply_transform(M)
        return k,r
    bases=[turned(k,f) for k,f in ((k,_facing(m,_pocket,_pocket_open,solid)) for k,m in enumerate(ms)) if f]
    caps=[turned(k,f) for k,f in ((k,_facing(m,cross,_cross_open,solid)) for k,m in enumerate(ms) if k not in {k for k,_ in bases}) if f]
    if not bases:
        return None if not caps else ({},None,['this is a keycap: choose "All parts together" to fit it to its switch'])
    a,(x,y,floor)=bases[0]; moves={}; warn=[]; base=ms[a]
    origin=np.array([x,y,floor-FLOOR])
    follow=[]; ride=[]; capk=None; travel=FULL
    if caps:
        capk,(cx,cy,cz,depth)=caps[0]
        # the recess the cap sits in need not be centred on the switch: turn the cap (in quarters, to keep the cross aligned) to match
        sec=[l for l in _loops(base,base.bounds[1,2]-1) if 20<l['w'].max()<min(base.extents[:2])-2]
        want=(sec[0]['c']-[x,y]) if sec else np.zeros(2)
        have=ms[capk].bounds.mean(0)[:2]-[cx,cy]
        R=lambda d:np.array([[np.cos(d),-np.sin(d)],[np.sin(d),np.cos(d)]])
        quarter=min(range(4),key=lambda n:np.linalg.norm(R(n*np.pi/2)@have-want))
        seat=origin[2]+max(STEM_TOP-depth,SHOULDER)
        angle=quarter*90
        # peg holes in both say exactly how the cap sits over the base
        below=[f for f in holes.faces(base) if f['hole'] and abs(f['n'][2])>.9]
        above=[f for f in holes.faces(ms[capk]) if f['hole'] and abs(f['n'][2])>.9]
        turns=[t for t in (holes.yaw(a['p'],b['p']) for a in above for b in below) if t is not None]
        if turns: angle=np.degrees(turns[0])
        moves[capk]=_move([x-cx,y-cy,seat-cz])@_turn(angle,[0,0,1],[cx,cy,cz])
        cap=ms[capk].copy(); cap.apply_transform(moves[capk]); B=solid(clean(base)); rest=(solid(clean(cap))^B).volume()
        for d in np.arange(.1,FULL+.01,.1):     # how far can it really go before the print stops it
            q=clean(cap); q.apply_translation([0,0,-d])
            if (solid(q)^B).volume()-rest>1: travel=round(float(d-.1),1); break
        if travel<FULL: warn.append(f'the print stops the key after {travel:g} mm (the switch itself travels {FULL:g} mm)')
        if travel<CLICK: warn.append('it stops before the click point')
    else: warn.append('no keycap: choose "All parts together"')
    plugged=False
    # parts whose peg holes match a face of the base or the cap go against that face
    hosts=[(h,f) for h,M in ((a,np.eye(4)),(capk,moves.get(capk))) if h is not None
           for f in holes.faces(ms[h].copy().apply_transform(M) if h!=a else base)]
    for k,m in enumerate(ms):
        if k in (a,capk) or not hosts: continue
        best=None
        for i,(h,face) in enumerate(hosts):
            for own in holes.faces(m):
                r=holes.mate(own,face)
                if r and (best is None or r[0]<best[0]): best=(r[0],r[1],i,h)
        if best:
            _,T,i,h=best; moves[k]=T; (follow if h==a else ride).append(k); del hosts[i]
    for k,m in enumerate(ms):
        if k in moves and k!=capk: continue
        T=None if k in (a,capk) else plug(base,m)
        if T is not None: moves[k]=T; follow.append(k); plugged=True; continue
        if k in (a,capk) or min(m.extents[:2])<min(base.extents[:2]): continue
        r=_shell(base,m,solid)
        if r and r[1]<.02*abs(m.volume): moves[k]=r[0]; follow.append(k)
    low=min([base.bounds[0,2]]+[trimesh.transform_points(ms[k].vertices,moves[k])[:,2].min() for k in follow])
    if low<0 or follow:        # rest the lowest point on the build plate
        lift=_move([0,0,-low])
        for k in [a]+follow+ride+([capk] if capk is not None else []): moves[k]=lift.__matmul__(moves.get(k,np.eye(4)))
        origin[2]-=low
    for k,M in over.items(): moves[k]=moves.get(k,np.eye(4))@M
    return moves,dict(plugged=plugged,base=a,cap=capk,follow=follow,ride=ride,origin=origin.tolist(),travel=travel,click=min(CLICK,travel)),warn
