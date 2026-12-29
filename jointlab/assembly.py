"""Where Bambu Studio and Orca Slicer put each part in Assembly View.
Metadata/model_settings.config holds <assemble><assemble_item object_id instance_id transform/> for a whole object, and
object_id + volume_id (the part's position among the object's parts) for one part inside it."""
import io, xml.etree.ElementTree as ET, numpy as np
from . import connect_joints as cj


def read(files):
    """({(object id, copy number): matrix}, {(object id, part number): matrix})"""
    whole, parts = {}, {}
    if cj.CONFIG_PATH in files:
        for a in ET.fromstring(files[cj.CONFIG_PATH]).findall('assemble/assemble_item'):
            if len((a.get('transform') or '').split()) != 12: continue
            T = cj.parse_3mf_transform(a.get('transform')); oid = a.get('object_id')
            if a.get('volume_id') is None: whole[oid, int(a.get('instance_id', 0))] = T
            else: parts[oid, int(a.get('volume_id'))] = T
    return whole, parts


def _walk(root):
    """(build item, object id, copy number, components) for every build item, in file order."""
    objects = {o.get('id'): o for o in root.iter(cj._core('object'))}; count = {}
    for item in root.iter(cj._core('item')):
        oid = item.get('objectid'); n = count.get(oid, 0); count[oid] = n + 1
        yield item, oid, n, list(objects[oid].iter(cj._core('component')))


def arranged(files):
    """Ids of the objects Assembly View places, but only when it arranges them differently from the plates.
    A slicer writes the plate positions there until the parts are actually moved."""
    whole, parts = read(files); moves = []; ids = []
    if not whole: return []
    for item, oid, n, comps in _walk(ET.fromstring(files[cj.MODEL_PATH])):
        if (oid, n) not in whole: continue
        ids.append(oid); plate = cj.parse_3mf_transform(item.get('transform'))
        for k, c in enumerate(comps or [None]):
            local = np.eye(4) if c is None else cj.parse_3mf_transform(c.get('transform'))
            moves.append(whole[oid, n] @ parts.get((oid, k), local) @ np.linalg.inv(plate @ local))
    moved = any(not np.allclose(m, moves[0], atol=1e-2) for m in moves[1:])
    return list(dict.fromkeys(ids)) if moved else []


def place(files):
    """A copy of the package with every build item and part moved to its Assembly View position."""
    whole, parts = read(files)
    for _, (prefix, uri) in ET.iterparse(io.BytesIO(files[cj.MODEL_PATH]), events=['start-ns']): ET.register_namespace(prefix, uri)
    root = ET.fromstring(files[cj.MODEL_PATH]); done = set()
    for item, oid, n, comps in _walk(root):
        if (oid, n) in whole: item.set('transform', cj.format_3mf_transform(whole[oid, n]))
        if oid in done: continue
        done.add(oid)
        for k, c in enumerate(comps):
            if (oid, k) in parts: c.set('transform', cj.format_3mf_transform(parts[oid, k]))
    return dict(files, **{cj.MODEL_PATH: ET.tostring(root, encoding='utf-8', xml_declaration=True)})
