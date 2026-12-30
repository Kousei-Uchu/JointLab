"""Pose sets: named lists of saved poses, shared by every model. The viewer makes and reads the entries."""
import json, os, threading, uuid

_lock = threading.Lock()


def read(path):
    try:
        with open(path, encoding='utf-8') as f:
            return json.load(f)
    except FileNotFoundError:
        return {'sets': {}}


def change(path, ask):
    """{'set': name, 'entry': {...}} adds a pose, replacing one of the same name; {'delete': id} removes one."""
    with _lock:
        doc = read(path)     # a damaged file raises here, so it is never written over
        sets = doc['sets']
        if 'delete' in ask:
            for name in list(sets):
                sets[name] = [e for e in sets[name] if e['id'] != ask['delete']]
                if not sets[name]:
                    del sets[name]
        else:
            entry = dict(ask['entry'], id=uuid.uuid4().hex)
            if not isinstance(entry.get('label'), str) or not isinstance(entry.get('trees'), list):
                raise ValueError('not a pose')
            kept = [e for e in sets.get(str(ask['set']), []) if e['label'] != entry['label']]
            sets[str(ask['set'])] = kept + [entry]
        with open(path + '.tmp', 'w', encoding='utf-8') as f:
            json.dump(doc, f)
        os.replace(path + '.tmp', path)
    return doc
