"""Bought parts that printed models are designed around. So far: the 608 ball bearing (8 bore x 22 x 7 mm)."""
import numpy as np,trimesh

BORE,OUTER,WIDTH=8.0,22.0,7.0

def _loops(m,z):
    s=m.section(plane_origin=[0,0,z],plane_normal=[0,0,1])
    out=[]
    for p in ([] if s is None else s.discrete):
        lo,hi=p.min(0)[:2],p.max(0)[:2]; c=(lo+hi)/2; r=np.linalg.norm(p[:,:2]-c,axis=1)
        out.append(dict(lo=lo,hi=hi,c=c,d=float((hi-lo).max()),round=float(r.std()/max(r.mean(),1e-9))))
    return out

def pot_seat(m,step=.25):
    """A pot's bearing seat: its second-widest round hole is 22.5 +- 0.5. -> (x, y, seat floor z) or None."""
    lo,hi=m.bounds
    if min(hi[:2]-lo[:2])<23 or hi[2]-lo[2]<8: return None
    holes=[]                                              # [diameter, [z...], [centre...]]
    for z in np.arange(lo[2]+step/2,hi[2],step):
        L=_loops(m,z)
        for a in L:
            if a['round']>.02 or not any(b is not a and (b['lo']<a['lo']-.2).all() and (b['hi']>a['hi']+.2).all() for b in L): continue
            h=next((h for h in holes if abs(h[0]-a['d'])<.15),None)
            if not h: holes.append(h:=[a['d'],[],[]])
            h[1].append(z); h[2].append(a['c'])
    holes=sorted((h for h in holes if len(h[1])*step>=1.5),key=lambda h:-h[0])
    if len(holes)<2: return None
    d,zs,cs=holes[1]
    if abs(d-22.5)>.5 or len(zs)*step<WIDTH-1: return None
    c=np.mean(cs,0); return float(c[0]),float(c[1]),float(min(zs)-step/2)

def peg(m,step=.2):
    """A peg for the bearing bore on the underside: about 8.3 across, then a shoulder. -> (x, y, bottom z, length) or None."""
    lo,hi=m.bounds; first=None
    for z in np.arange(lo[2]+.15,min(lo[2]+10,hi[2]),step):
        L=_loops(m,z)
        if not L: return None
        a=max(L,key=lambda a:a['d'])
        if first is None:
            if len(L)!=1 or abs(a['d']-8.3)>.4: return None
            first=a
        elif a['d']>first['d']*1.12:
            length=float(z-step/2-lo[2])
            return (float(first['c'][0]),float(first['c'][1]),float(lo[2]),length) if 3<=length<=WIDTH+2 else None
    return None

def bearing(x,y,floor):
    """Outer ring, and inner ring with its balls, seated with their underside at `floor`."""
    ring=lambda a,b:trimesh.creation.annulus(r_min=a,r_max=b,height=WIDTH,sections=64)
    outer=ring(9.5,OUTER/2); balls=[ring(BORE/2,6.0)]
    for t in np.linspace(0,2*np.pi,7,endpoint=False):
        s=trimesh.creation.icosphere(subdivisions=2,radius=1.75); s.apply_translation([7.75*np.cos(t),7.75*np.sin(t),0]); balls.append(s)
    inner=trimesh.util.concatenate(balls)
    for part in (outer,inner): part.apply_translation([x,y,floor+WIDTH/2])
    return outer,inner

def fit_bearings(ms,solid):
    """ms: printed parts in plate coordinates. Returns None if nothing takes a bearing, else
    (moves {part: 4x4}, seats [{pot, plant or None, outer, inner, pivot}], warnings)."""
    pots=[(k,s) for k,s in ((k,pot_seat(m)) for k,m in enumerate(ms)) if s]
    plants=[(k,p) for k,p in ((k,peg(m)) for k,m in enumerate(ms) if k not in {k for k,_ in pots}) if p]
    if not pots:
        return None if not plants else ({},[],[f'{len(plants)} part(s) have a bearing peg: choose "All parts together" to fit them to their pots'])
    pots.sort(key=lambda kp:(kp[1][0],kp[1][1])); plants.sort(key=lambda kp:(kp[1][0],kp[1][1]))
    moves={}; seats=[]; warn=[]
    # stand the pots far enough apart that their plants do not start inside each other
    wide=max([np.ptp(ms[k].bounds[:,:2],axis=0).max() for k,_ in plants]+[np.ptp(ms[pots[0][0]].bounds[:,0])])+4
    x0,y0=pots[0][1][0],pots[0][1][1]
    for n,(k,(x,y,floor)) in enumerate(pots):
        M=np.eye(4)
        if len(pots)>1: M[:2,3]=x0+n*wide-x,y0-y
        moves[k]=M; x,y=x+M[0,3],y+M[1,3]; pot=ms[k].copy(); pot.apply_transform(M)
        outer,inner=bearing(x,y,floor); seat=dict(pot=k,plant=None,outer=outer,inner=inner,pivot=[x,y,floor+WIDTH/2])
        if n<len(plants):
            j,(px,py,pz,length)=plants[n]; T=np.eye(4); T[:3,3]=x-px,y-py,floor+WIDTH-(pz+length)
            P=solid(pot)
            for lift in np.arange(0,2.01,.2):              # outer leaves must clear the rim
                L=T.copy(); L[2,3]+=lift; q=ms[j].copy(); q.apply_transform(L)
                if (solid(q)^P).volume()<.5: break
            moves[j]=L; seat['plant']=j
        seats.append(seat)
    if len(pots)>len(plants): warn.append(f'{len(pots)-len(plants)} bearing(s) have no plant: choose "All parts together"')
    if len(plants)>len(pots): warn.append(f'{len(plants)-len(pots)} plant(s) have no pot')
    return moves,seats,warn
