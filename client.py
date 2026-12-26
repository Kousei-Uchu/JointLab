"""How your Python web app talks to JointLab (standard library only)."""
import json,sys,time,urllib.request as u,urllib.parse as p
BASE='http://127.0.0.1:8765'
def call(path,data=None): return json.load(u.urlopen(u.Request(BASE+path,data=data)))
def send(file_path,name,pick=None):   # pick: 'o<object id>', 'p<plate>' or 'all'; none = first plate  ->  {'id','poser'}
    return call('/api/models?name='+p.quote(name)+(f'&pick={p.quote(pick)}' if pick else ''),open(file_path,'rb').read())
def status(i): return call(f'/api/models/{i}')['status']
def pose(i): return call(f'/api/models/{i}/pose')   # {'parts':{'p0':4x4 matrix,...}}
if __name__=='__main__':
    r=send(sys.argv[1],'model.3mf'); print('open',r['poser'])
    while status(r['id']) in ('queued','analyzing'): time.sleep(2)
    print(status(r['id']))
