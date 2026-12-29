"""Which plates and objects a 3MF holds, and which of them to solve.
A choice id is 'o<object id>' (one object), 'p<plate>' (one of each on that plate) or 'all' (one of each in the file)."""
import re,xml.etree.ElementTree as ET,numpy as np
from . import connect_joints as cj
from . import assembly

def scan(files):
    """{'items':[{id,name,plate,size,key}], 'plates':{number:name}} for every build item, reading each mesh once."""
    root=ET.fromstring(files[cj.MODEL_PATH]); objects={o.get('id'):o for o in root.iter(cj._core('object'))}
    names={}; where={}; plates={}
    if cj.CONFIG_PATH in files:
        cfg=ET.fromstring(files[cj.CONFIG_PATH])
        for o in cfg.findall('object'):
            names[o.get('id')]={m.get('key'):m.get('value') for m in o.findall('metadata')}.get('name')
        for p in cfg.findall('plate'):
            meta={m.get('key'):m.get('value') for m in p.findall('metadata')}; n=int(meta.get('plater_id',len(plates)+1))
            plates[n]=meta.get('plater_name') or ''
            for inst in p.findall('model_instance'):
                for m in inst.findall('metadata'):
                    if m.get('key')=='object_id': where[m.get('value')]=n
    cache={}
    def mesh(path,oid):
        name=path.lstrip('/') if path else cj.MODEL_PATH
        if name not in cache: cache[name]=cj._read_mesh_objects(files[name])
        return cache[name][oid][0]
    items=[]; kinds=cj.get_part_kinds(files)
    for item in root.iter(cj._core('item')):
        oid=item.get('objectid'); T=cj.parse_3mf_transform(item.get('transform'))
        comps=list(objects[oid].iter(cj._core('component')))
        parts=[(kinds.get((oid,c.get('objectid')),'normal_part'),mesh(c.get(f'{{{cj.PROD_NS}}}path'),c.get('objectid')),cj.parse_3mf_transform(c.get('transform'))) for c in comps] or [('normal_part',mesh(None,oid),np.eye(4))]
        solid=[(m,t) for kind,m,t in parts if kind=='normal_part']
        if not solid: continue   # nothing printable, only holes or slicer helpers
        V=np.vstack([trimesh_points(m.vertices,T@t) for m,t in solid])   # size of the printed material only
        # a hole changes the object, so its kind and position are part of what makes two objects the same
        key=tuple((kind,len(m.vertices),len(m.faces),tuple(np.round(m.extents,2)),tuple(np.round(t,2).ravel()) if kind=='negative_part' else ()) for kind,m,t in parts)+tuple(np.round(np.linalg.norm(T[:3,:3],axis=0),3))
        name=re.sub(r'\.(stl|3mf|obj|step)(?=$|[ _(])','',names.get(oid) or f'object {oid}',flags=re.I)
        items.append(dict(id=oid,name=name,plate=where.get(oid,1),size=np.round(np.ptp(V,axis=0),1).tolist(),key=key))
    for i in items: plates.setdefault(i['plate'],'')
    return dict(items=items,plates=plates,assembled=_believable(files,items))

def _believable(files,items):
    """The Assembly View ids, unless the objects are too far apart there to be one assembly. A slicer can keep
    far-off positions for parts that were never put together. Parts joined end to end span at most their lengths added up."""
    ids=assembly.arranged(files)
    if not ids: return ids
    at=[T[:3,3] for (oid,_),T in assembly.read(files)[0].items() if oid in ids]
    reach=sum(max(i['size']) for i in items if i['id'] in ids)
    return ids if np.ptp(at,axis=0).max()<=reach else []

def trimesh_points(v,T): return np.asarray(v)@T[:3,:3].T+T[:3,3]

def _unique(items):
    out={}
    for i in items: out.setdefault(i['key'],[]).append(i)
    return list(out.values())

def choices(found,keep=False):
    """What the picker shows: every distinct object, plates holding several, and everything together."""
    items=found['items']; uniq=_unique(items); out=[]
    size=lambda s:' x '.join(f'{v:g}' for v in s)+' mm'
    for g in uniq:
        first=g[0]; on=sorted({i['plate'] for i in g})
        out.append(dict(id='o'+first['id'],label=first['name'],detail=f"{size(first['size'])} · plate {', '.join(map(str,on))}"+(f' · {len(g)} copies' if len(g)>1 else '')))
    seen=set()
    asm=[i for i in items if i['id'] in found.get('assembled',())]
    if len(asm)>1: out.insert(0,dict(id='asm',label='As assembled in Assembly View',detail=f'{len(asm)} parts, placed as in your slicer'))
    for n in sorted(found['plates']):
        g=_unique([i for i in items if i['plate']==n]); keys=frozenset(x[0]['key'] for x in g)
        if len(g)<2 or keys in seen: continue
        seen.add(keys)
        out.append(dict(id=f'p{n}',label=f"Plate {n} {found['plates'][n]}".strip()+': all together',detail=f'{len(g)} different objects'))
    if len(uniq)>1 and frozenset(g[0]['key'] for g in uniq) not in seen:
        out.append(dict(id='all',label='All parts together',detail=f'{len(uniq)} different objects, for parts that fit each other across plates'))
    if keep and len(items)>len(uniq) and not any(c['id']=='all' for c in out):
        out.append(dict(id='all',label='Every copy in the file',detail=f'{len(items)} objects'))
    return out

def resolve(found,pick=''):
    """Build items (every copy) the choice covers. No choice = the first plate that has anything, as before 0.4.0."""
    items=found['items']
    if not items: raise ValueError('this 3MF has nothing on any plate')
    if pick=='all': return items
    if pick=='asm':
        out=[i for i in items if i['id'] in found.get('assembled',())]
        if not out: raise ValueError('this 3MF has nothing arranged in Assembly View')
        return out
    if not pick: pick=f"p{min(i['plate'] for i in items)}"
    if pick[0]=='p': out=[i for i in items if str(i['plate'])==pick[1:]]
    else:
        keys={i['key'] for i in items if i['id']==pick[1:]}; out=[i for i in items if i['key'] in keys]
    if not out: raise ValueError(f'no such choice: {pick}')
    return out

def one_of_each(items): return [g[0] for g in _unique(items)]

def keep(files,found,chosen):
    """Drop every build item that was not chosen, before any geometry is loaded."""
    want={i['id'] for i in chosen}; drop=sorted({i['id'] for i in found['items']}-want,key=int)
    return cj.drop_objects(files,drop) if drop else files
