"""Shells that share a flat face print as ONE part. Find them so they can be merged."""
import numpy as np, trimesh
from scipy.spatial import cKDTree
def shared_area(a,b,tol=0.02):
    """Area of a's faces that lie flat against an opposite-facing face of b (zero gap)."""
    if (a.bounds[0]>b.bounds[1]+tol).any() or (b.bounds[0]>a.bounds[1]+tol).any(): return 0.0
    c=a.triangles_center
    near=np.all((c>=b.bounds[0]-tol)&(c<=b.bounds[1]+tol),axis=1)
    if not near.any(): return 0.0
    idx=np.flatnonzero(near)
    p,_=trimesh.sample.sample_surface(b,20000,seed=0); d0,_=cKDTree(p).query(c[idx]); idx=idx[d0<1.5]   # cheap prefilter
    if not len(idx): return 0.0
    res=[trimesh.proximity.closest_point(b,c[idx[k:k+64]]) for k in range(0,len(idx),64)]
    d=np.concatenate([r[1] for r in res]); f=np.concatenate([r[2] for r in res]); near=idx
    hit=(d<tol)&(np.einsum('ij,ij->i',a.face_normals[near],b.face_normals[f])<-0.98)
    return float(a.area_faces[near][hit].sum())
def groups(meshes,min_area=1.0,apart=()):   # apart: shells already known to be separate from each other
    root=list(range(len(meshes)))
    def find(i):
        while root[i]!=i: i=root[i]
        return i
    for i in range(len(meshes)):
        for j in range(i+1,len(meshes)):
            if not (i in apart and j in apart) and shared_area(meshes[i],meshes[j])>=min_area: root[find(j)]=find(i)
    out={}
    for i in range(len(meshes)): out.setdefault(find(i),[]).append(i)
    return list(out.values())
