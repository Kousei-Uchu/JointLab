import json,glob,numpy as np,trimesh
import os
R=os.path.join(os.path.dirname(os.path.abspath(__file__)),'renders')
def load(model,truth):
    T=json.load(open(truth)); s=trimesh.load(f'{R}/{model}/model.glb')
    ms={}
    for n in s.graph.nodes_geometry:
        M,g=s.graph[n]; m=s.geometry[g].copy(); m.apply_transform(M); ms[n]=m
    ms=[ms[k] for k in sorted(ms,key=lambda k:int(k[1:]))]
    return T,ms
def match(T,ms):
    C=np.array([m.centroid for m in ms]); out={}
    for seg in T['segments']:
        d=np.linalg.norm(C-seg['center'],axis=1); out[seg['idx']]=(int(d.argmin()),round(float(d.min()),2))
    return out
