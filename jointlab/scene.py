"""The scene file: one posed model with its lights and camera. See docs/scene-format.md."""
import hashlib, json, os, shutil, time

FORMAT, VERSION = 'jointlab-scene', 1


def write(folder, model_name, glb_path, posed, studio):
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
    shutil.copyfile(glb_path, os.path.join(out, 'model.glb'))
    with open(glb_path, 'rb') as f:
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
