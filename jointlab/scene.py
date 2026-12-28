"""The scene file: one posed model with its lights and camera. See docs/scene-format.md."""
import hashlib, json, os, shutil, time
import numpy as np, trimesh
from . import connect_joints as cj, paint


def painted_glb(source_3mf, glb_path, out_path):
    """Write the model with filament and paint colours as vertex colours. False when the file names no filaments."""
    painted = paint.load(cj.read_package(source_3mf), painted_only=False)
    if not painted:
        return False
    rgb = np.array([[int(c[i:i + 2], 16) for i in (1, 3, 5)] for c in painted.palette]) / 255
    linear = np.where(rgb <= .04045, rgb / 12.92, ((rgb + .055) / 1.055) ** 2.4)   # glTF colours are linear
    rgba = np.c_[np.round(linear * 255), np.full(len(rgb), 255)].astype(np.uint8)
    model, out = trimesh.load(glb_path), trimesh.Scene()
    for node in model.graph.nodes_geometry:
        transform, name = model.graph[node]
        mesh = model.geometry[name]
        try:
            tris, colour = paint.apply(painted, mesh.triangles)
        except Exception:
            out.add_geometry(mesh, node_name=node, geom_name=node, transform=transform)
            continue
        soup = trimesh.Trimesh(tris.reshape(-1, 3), np.arange(len(tris) * 3).reshape(-1, 3), process=False)
        soup.visual.vertex_colors = np.repeat(rgba[colour], 3, axis=0)
        out.add_geometry(soup, node_name=node, geom_name=node, transform=transform)
    out.export(out_path)
    return True

FORMAT, VERSION = 'jointlab-scene', 1


def write(folder, model_name, glb_path, posed, studio, source_3mf=None):
    """Write <folder>/<name>_<time>/{scene.json, model.glb} and return that folder's name.

    posed is the server's saved-pose dict: parts, and slots and magnets when there are any.
    """
    stem = f"{os.path.splitext(model_name)[0]}_{time.strftime('%Y-%m-%d_%H-%M-%S')}"
    name, n = stem, 1
    while os.path.exists(os.path.join(folder, name)):
        n += 1
        name = f'{stem}_{n}'
    out = os.path.join(folder, name)
    os.makedirs(out)
    model = os.path.join(out, 'model.glb')
    if not (source_3mf and painted_glb(source_3mf, glb_path, model)):
        shutil.copyfile(glb_path, model)
    with open(model, 'rb') as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    confirmed = {s['id'] for s in posed.get('slots', []) if s['status'] == 'confirmed'}
    doc = dict(format=FORMAT, version=VERSION, units='mm', up='Z',
               model=dict(source=model_name, file='model.glb', sha256=digest),
               parts=[dict(node=k, matrix=v) for k, v in posed['parts'].items()],
               hardware=dict(slots=[s for s in posed.get('slots', []) if s['id'] in confirmed],
                             magnets=[m for m in posed.get('magnets', []) if f"magnet-{m['size']}" in confirmed]),
               **studio)
    with open(os.path.join(out, 'scene.json'), 'w', encoding='utf-8') as f:
        json.dump(doc, f, indent=1)
    return name
