"""Loose rings nested around one centre: no joints, each limited only by its neighbours' walls.
A wall is stored as radius by height and angle, far finer than the voxel grid used for other parts."""
import numpy as np

NT=360                                   # one radius per degree

def _profile(m,cx,cy,zs):
    """(inner, outer) wall radius at every height and angle; NaN where there is no wall."""
    inner=np.full((len(zs),NT),np.nan); outer=inner.copy(); th=np.radians(np.arange(NT)+.013)
    d=np.c_[np.cos(th),np.sin(th)]
    for n,z in enumerate(zs):
        s=m.section(plane_origin=[0,0,z],plane_normal=[0,0,1])
        if s is None: continue
        A=np.vstack([p[:-1,:2] for p in s.discrete])-[cx,cy]; E=np.vstack([np.diff(p[:,:2],axis=0) for p in s.discrete])
        den=d[:,0,None]*E[None,:,1]-d[:,1,None]*E[None,:,0]
        with np.errstate(divide='ignore',invalid='ignore'):
            r=(A[:,0]*E[:,1]-A[:,1]*E[:,0])[None,:]/den                  # distance along the ray
            u=(A[None,:,0]*d[:,1,None]-A[None,:,1]*d[:,0,None])/den       # position along the edge
        r=np.where((u>=0)&(u<=1)&(r>0),r,np.nan); hit=~np.isnan(r).all(1)
        inner[n,hit]=np.nanmin(r[hit],1); outer[n,hit]=np.nanmax(r[hit],1)
    return inner,outer

def find(ms):
    """-> [chain] where chain = {'axis':(x,y),'z0','h','parts':[outermost..innermost],'prof':{part:(inner,outer)}}"""
    mid=[m.bounds.mean(0)[:2] for m in ms]; wide=[float(max(m.extents[:2])) for m in ms]
    todo=sorted(range(len(ms)),key=lambda k:-wide[k]); chains=[]
    while todo:
        a=todo[0]; group=[k for k in todo if np.linalg.norm(mid[k]-mid[a])<.5]; todo=[k for k in todo if k not in group]
        if len(group)<3: continue
        z0,z1=map(float,ms[a].bounds[:,2]); h=z1-z0; nz=int(round(h/.5))+1
        zs=np.linspace(z0,z1,nz); zs[0]+=.01; zs[-1]-=.01
        cx,cy=map(float,mid[a]); prof={}; chain=[]
        for k in group:
            if ms[k].bounds[0,2]>z0+.5 or ms[k].bounds[1,2]<z1-.5: continue
            p=_profile(ms[k],cx,cy,zs)
            if np.isnan(p[1]).mean()>.05: continue                       # not a closed wall all the way round
            if chain:
                gap=prof[chain[-1]][0]-p[1]
                if not (np.nanmin(gap)>.05 and np.nanmedian(gap)<3): continue   # fused, or too loose to be one set
            prof[k]=p; chain.append(k)
        if len(chain)>=3: chains.append(dict(axis=(cx,cy),z0=z0,h=h,parts=chain,prof=prof))
    return chains

def travel(chain,o,i,sign,step=.1):
    """How far ring i can slide up (sign 1) or down (-1) inside ring o before the walls meet. None = it comes out."""
    nz=len(chain['prof'][o][0]); zs=np.linspace(0,chain['h'],nz)
    inner,outer=chain['prof'][o][0],chain['prof'][i][1]
    for d in np.arange(step,chain['h'],step):
        at=zs+sign*d; ok=(at>=0)&(at<=chain['h'])
        R=np.array([np.interp(at[ok],zs,inner[:,t]) for t in range(NT)]).T
        if np.nanmax(outer[ok]-R)>0: return round(float(d-step),1)
    return None
