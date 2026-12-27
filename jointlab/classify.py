"""Decide what groups of shells ARE before the joint solver sees them.
pinned_rings: tiny pins stored as separate bodies, two per pair of rings, give an exact hinge."""
import numpy as np,trimesh,manifold3d as mf
from scipy.spatial.transform import Rotation as Rot

def solid(m): return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)))

def _near(pin,m):
    return float(trimesh.proximity.closest_point(m,pin.vertices)[1].min())

def fold_voids(pieces):
    """A sealed cavity comes out as its own inside-out shell. It belongs to the shell around it."""
    out=[p for p in pieces if not (p.is_watertight and p.volume<0)]
    for v in (p for p in pieces if p.is_watertight and p.volume<0):
        holds=[i for i,p in enumerate(out) if (p.bounds[0]<=v.bounds[0]).all() and (p.bounds[1]>=v.bounds[1]).all()]
        if holds:
            i=min(holds,key=lambda i:np.prod(out[i].extents)); out[i]=trimesh.util.concatenate([out[i],v])
    return out

def pinned_rings(pieces):
    """-> (pieces with each pin merged into its ring, [{'a','b' (indices into those pieces),'pivot','axis'}])"""
    if len(pieces)<4 or not all(p.is_watertight for p in pieces): return pieces,[]
    vol=[abs(p.volume) for p in pieces]; top=max(vol)
    big=[i for i,v in enumerate(vol) if v>=.1*top]; pins=[i for i,v in enumerate(vol) if .5<v<.05*top]
    if len(big)<2 or len(pins)<2: return pieces,[]
    S={i:solid(pieces[i]) for i in big}; found={}
    for k in pins:
        p=pieces[k]; P=solid(p)
        near=[i for i in big if (pieces[i].bounds[0]<p.bounds[1]+1).all() and (p.bounds[0]<pieces[i].bounds[1]+1).all()]
        over=sorted(((float((P^S[i]).volume()),i) for i in near),reverse=True)
        if not over or over[0][0]<.15*vol[k]: continue               # not fused into anything: just a loose bit
        own=over[0][1]; other=sorted((d,i) for d,i in ((_near(p,pieces[i]),i) for i in near if i!=own) if d<1)
        if not other: continue
        found.setdefault(frozenset((own,other[0][1])),[]).append((k,own,p.bounds.mean(0)))
    good={key:v for key,v in found.items() if len(v)==2 and np.linalg.norm(v[0][2]-v[1][2])>3}
    if not good: return pieces,[]
    add={}
    for v in good.values():
        for k,own,_ in v: add.setdefault(own,[]).append(k)
    used={k for ks in add.values() for k in ks}; out=[]; at={}
    for i,p in enumerate(pieces):
        if i in used: continue
        if i in add: p=trimesh.boolean.union([p]+[pieces[k] for k in add[i]],engine='manifold')
        at[i]=len(out); out.append(p)
    hinges=[]
    for key,v in good.items():
        a,b=sorted(key,key=lambda i:-vol[i]); c0,c1=v[0][2],v[1][2]; axis=(c1-c0)/np.linalg.norm(c1-c0)
        hinges.append(dict(a=at[a],b=at[b],pivot=((c0+c1)/2).tolist(),axis=axis.tolist()))
    return out,hinges

def hinge_travel(a,b,pivot,axis,step=5):
    """Degrees b can turn about the axis inside a, each way, from true solid overlap. [-180,180] = spins freely."""
    A,B=solid(a),solid(b); rest=(A^B).volume(); allow=rest+max(.3,.2*rest); c,u=np.asarray(pivot),np.asarray(axis)
    def free(sign):
        for deg in range(step,181,step):
            R=Rot.from_rotvec(u*np.radians(sign*deg)).as_matrix()
            if (A^B.transform(np.c_[R,c-R@c])).volume()>allow: return deg-step
        return 180
    return [-free(-1),free(1)]
