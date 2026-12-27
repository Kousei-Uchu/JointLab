"""Joint solver: find pivot/axis/type/limits by virtually moving part B against part A."""
import json,sys,glob,os,numpy as np,trimesh
from scipy.spatial import cKDTree
from scipy.spatial.transform import Rotation as Rot
from scipy.optimize import minimize
from .load import load,match
import manifold3d as mf

def solid(m):
    return mf.Manifold(mf.Mesh(np.asarray(m.vertices,np.float32),np.asarray(m.faces,np.uint32)))

TOL=0.12      # mm of penetration tolerated (mesh/sampling noise)
PROBE=np.radians(12)

def samples(m,n):
    p,f=trimesh.sample.sample_surface(m,n,seed=0); return np.asarray(p),np.asarray(m.face_normals[f])

class Pair:
    def __init__(s,a,b):
        # A = larger (parent), B = smaller (moving)
        pa,na=samples(a,40000); pb,nb=samples(b,40000)
        d,_=cKDTree(pa).query(pb)
        s.gap=float(np.percentile(d,0.05))
        near=d<s.gap+1.0
        s.contact=pb[near]; s.cn=nb[near]
        s.centre=s.contact.mean(0)
        s.child=np.asarray(b.centroid)
        s.size=max(float(np.ptp(s.contact,axis=0).max()),3.0)
        # only geometry that can reach the joint matters
        r=s.size*1.6
        ka=np.linalg.norm(pa-s.centre,axis=1)<r*1.3
        kb=np.linalg.norm(pb-s.centre,axis=1)<r
        s.pa,s.na=pa[ka],na[ka]; s.tree=cKDTree(s.pa)
        q=pb[kb]; s.q=q[::max(1,len(q)//1500)]
        s.base=s.depth(s.q)            # ignore overlap already present as printed
        s.exact=a.is_watertight and b.is_watertight
        if s.exact:
            box=mf.Manifold.cube((3*s.size,)*3,True).translate(tuple(s.centre))
            s.A,s.B=(solid(a)^box).simplify(0.03),(solid(b)^box).simplify(0.03)
            s.rest=(s.A^s.B).volume()
    def depth(s,q):
        d,i=s.tree.query(q,distance_upper_bound=1.5,workers=-1)
        ok=np.isfinite(d); out=np.zeros(len(q))
        signed=np.einsum('ij,ij->i',q[ok]-s.pa[i[ok]],s.na[i[ok]])
        out[ok]=np.maximum(0,-signed)
        return out
    def pen(s,c,axis,th):
        if s.exact:   # true solid overlap; x10 so the 0.5 threshold means 0.05 mm3
            R=Rot.from_rotvec(axis*th).as_matrix()
            return 10*max(0.0,(s.A^s.B.transform(np.c_[R,c-R@c])).volume()-s.rest)
        q=Rot.from_rotvec(axis*th).apply(s.q-c)+c
        e=np.maximum(0,s.depth(q)-s.base-TOL)
        return float(np.sort(e)[-40:].sum())
    def free(s,c,axis,sign):
        th=0
        for deg in range(3,181,3):
            if s.pen(c,axis,sign*np.radians(deg))>0.5: break
            th=deg
        return th
    def normal_fit(s):
        """Point closest to all contact normal lines (sphere centre), robustly."""
        c=s.centre.copy(); w=np.ones(len(s.contact))
        P=np.eye(3)-s.cn[:,:,None]*s.cn[:,None,:]
        for _ in range(8):
            M=(w[:,None,None]*P).sum(0)+1e-3*np.eye(3)
            c=np.linalg.solve(M,(w[:,None]*np.einsum('nij,nj->ni',P,s.contact)).sum(0)+1e-3*s.centre)
            r=np.linalg.norm(np.cross(s.contact-c,s.cn),axis=1); w=1/(1+(r/0.3)**2)
        return c
    def slip_axes(s):
        """Slippage analysis: rotations that slide the contact surface along itself."""
        p=s.contact-s.centre
        J=np.hstack([np.cross(p,s.cn)/s.size,s.cn])
        _,vec=np.linalg.eigh(J.T@J)
        out=[]
        for k in range(3):
            w,v=vec[:3,k]/s.size,vec[3:,k]; n2=w@w
            if n2<1e-4/s.size**2: continue
            out.append((s.centre+np.cross(w,v)/n2, w/np.sqrt(n2)))
        return out

def refine(P,c0,a0):
    def unit(v): return v/np.linalg.norm(v)
    def cost(x):
        c=c0+x[:3]; a=unit(a0+x[3:])
        return P.pen(c,a,PROBE)+P.pen(c,a,-PROBE)+P.pen(c,a,2.5*PROBE)*.2+P.pen(c,a,-2.5*PROBE)*.2+0.05*np.linalg.norm(x[:3])
    sim=np.vstack([np.zeros(6),np.diag([1,1,1,.3,.3,.3])])
    r=minimize(cost,np.zeros(6),method='Nelder-Mead',options={'maxiter':130,'initial_simplex':sim,'xatol':.02,'fatol':.01})
    return c0+r.x[:3],unit(a0+r.x[3:]),r.fun

def extend(P,c,a):
    """Walk the range outward, re-fitting pivot/axis each time it hits something."""
    def rng(c,a): return P.free(c,a,-1),P.free(c,a,1)
    lo,hi=rng(c,a)
    for _ in range(8):
        gained=False
        for sign in (-1,1):
            cur=lo if sign<0 else hi
            if cur>=180: continue
            th=sign*np.radians(cur+9); keep=np.radians(min(cur,max(lo,hi)))
            def cost(x):
                cc=c+x[:3]; aa=a+x[3:]; aa=aa/np.linalg.norm(aa)
                return (P.pen(cc,aa,th)+P.pen(cc,aa,sign*keep)+P.pen(cc,aa,-sign*np.radians(min(12,lo if sign>0 else hi)))
                        +0.05*np.linalg.norm(x[:3]))
            sim=np.vstack([np.zeros(6),np.diag([.5,.5,.5,.05,.05,.05])])
            x=minimize(cost,np.zeros(6),method='Nelder-Mead',options={'maxiter':100,'initial_simplex':sim,'xatol':.02,'fatol':.01}).x
            cc=c+x[:3]; aa=a+x[3:]; aa/=np.linalg.norm(aa)
            l2,h2=rng(cc,aa)
            if l2+h2>lo+hi: c,a,lo,hi,gained=cc,aa,l2,h2,True
        if not gained: break
    return c,a,lo,hi

def add_slide(P,out):
    """How far the child can slide each way. Chain links have loose play; a ball joint barely moves."""
    if not P.exact: return out
    def travel(d):
        t=0
        while t<8 and (P.A^P.B.translate(tuple(d*(t+.2)))).volume()-P.rest<=.05: t+=.2
        return round(t,1)
    out['slide_mm']={k:[-travel(-e),travel(e)] for k,e in zip('xyz',np.eye(3))}
    most=max(b-a for a,b in out['slide_mm'].values())
    if out['type']=='ball':
        out['type']='unseated' if most>=8 else ('link' if most>=1.5 else 'ball')
    elif out['type']=='hinge' and 2.5<=most<8:      # too loose for a pinned hinge
        c=np.array(out['pivot']); z=P.child-c; z/=np.linalg.norm(z); x=np.cross([0,0,1.],z)
        if np.linalg.norm(x)<.3: x=np.cross([0,1.,0],z)
        x/=np.linalg.norm(x); F=dict(zip('xyz',(x,np.cross(z,x),z))); del out['axis']
        out.update(type='link',frame={k:np.round(q,4).tolist() for k,q in F.items()},
                   limits_deg={k:[-P.free(c,q,-1),P.free(c,q,1)] for k,q in F.items()})
    return out

def solve(P):
    sc=P.normal_fit()
    cands=[(c,a) for c,a in P.slip_axes() if np.linalg.norm(c-P.centre)<P.size]
    cands+=[(sc,e) for e in np.eye(3)]
    scored=sorted(cands,key=lambda ca:sum(P.pen(ca[0],ca[1],k*PROBE) for k in(-1,1)))[:2]
    best=None
    for c,a in scored:
        c,a,f=refine(P,c,a)
        lo,hi=P.free(c,a,-1),P.free(c,a,1)
        key=(lo+hi,-f)
        if best is None or key>best[0]: best=(key,c,a,lo,hi)
    _,c,a,lo,hi=best
    c,a,lo,hi=extend(P,c,a)
    if lo+hi<20:                      # suspicious: retry from more starting points
        for c0 in (sc,P.centre):
            for a0 in np.eye(3):
                c2,a2,_=refine(P,c0,a0); c2,a2,l2,h2=extend(P,c2,a2)
                if l2+h2>lo+hi: c,a,lo,hi=c2,a2,l2,h2
    # bone frame: z = pivot -> child, x/y = swing axes
    z=P.child-c; z/=np.linalg.norm(z) or 1
    # fixed to the print bed: x = level (tilt up/down), y = side to side, z = twist
    x=np.cross([0,0,1.],z)
    if np.linalg.norm(x)<.3: x=np.cross([0,1.,0],z)
    x/=np.linalg.norm(x); y=np.cross(z,x)
    rng={n:[-P.free(c,v,-1),P.free(c,v,1)] for n,v in (('x',x),('y',y),('z',z))}
    span=sorted([r[1]-r[0] for r in rng.values()]+[lo+hi],reverse=True)
    main=lo+hi
    free_axes=sum((r[1]-r[0])>=20 for r in rng.values())
    kind='fixed_or_play' if main<10 else ('ball' if free_axes>=2 else 'hinge')
    out=dict(exact_collision=bool(P.exact),type=kind,pivot=np.round(c,3).tolist(),clearance=round(P.gap,3))
    if kind=='ball':
        out.update(frame={'x':np.round(x,4).tolist(),'y':np.round(y,4).tolist(),'z':np.round(z,4).tolist()},limits_deg=rng)
    else:
        out.update(axis=np.round(a,4).tolist(),limits_deg=[-lo,hi])
    return add_slide(P,out)

def run(model,truth):
    T,ms=load(model,truth); idx=match(T,ms); out=[]
    os.makedirs('out',exist_ok=True)
    f=f'out/{model}.json'
    done=json.load(open(f)) if os.path.exists(f) else []
    out=list(done)
    for con in T['manual_connections'][len(done):]:
        i,j=idx[con['a_piece']][0],idx[con['b_piece']][0]
        if con['type']=='chainmail_link':
            out.append(dict(parent=f'p{i}',child=f'p{j}',type='link')); continue   # chainmail
        if ms[i].area<ms[j].area: i,j=j,i
        r=solve(Pair(ms[i],ms[j])); r.update(parent=f'p{i}',child=f'p{j}'); out.append(r)
        json.dump(out,open(f'out/{model}.json','w'),indent=1)
        print(i,j,r['type'],r['limits_deg'],r.get('axis',''),r['pivot'],flush=True)
    json.dump(out,open(f'out/{model}.json','w'),indent=1)
    return out

if __name__=='__main__':
    run(sys.argv[1],sys.argv[2])
