"""python server.py (API only)  |  python standalone.py (with UI)  |  jointlab serve"""
import os,sys,signal,zipfile,json,re,uuid,time,shutil,hashlib,threading,traceback,subprocess,atexit,tempfile,base64,urllib.request,numpy as np
from http.server import ThreadingHTTPServer,BaseHTTPRequestHandler
from urllib.parse import urlparse,parse_qs
from . import paths, runlog, scene, posesets
HERE=paths.PKG   # code and static files
LIVE={'seq':0,'data':None}   # the pose being worked on, for preview windows
CURRENT=dict(seq=0,id=None)   # the model Forge last asked every viewer to show
def configure(port=None):
    """(Re)read where to keep files and which port to use. Call before serving."""
    global DATA,DEMO,SAVES,SCENES,SETS,PORT,CONFIRMED,ARRANGED
    home=paths.home(); DATA=f'{home}/data'; DEMO=f'{home}/demo_3mfs'; SAVES=f'{home}/saves'; SCENES=f'{home}/scenes'; SETS=f'{home}/posesets.json'; CONFIRMED=f'{home}/confirmed'; ARRANGED=f'{home}/arrangements'
    PORT=int(port if port is not None else os.environ.get('JOINTLAB_PORT',8765))
configure()
runs={}; solving=threading.Lock(); confirming=threading.Lock()
def note(i,msg):
    r=runs.get(i); runlog.write(r and r['log'],'server',msg)
def safe(n): return re.sub(r'[^\w .()-]','_',os.path.basename(n))
def start(name,body,source,fresh=False,choice=None,ask=False,copies=False):
    i=uuid.uuid4().hex; d=f'{DATA}/{i}'; os.makedirs(d); open(f'{d}/{name}','wb').write(body)
    runs[i]=dict(status='queued',log=runlog.create(name),seen=time.time(),closing=None,name=name)
    runlog.write(runs[i]['log'],'input',f'received name={name} bytes={len(body)} source={source} re_solve={fresh} id={i}')
    try:
        runlog.write(runs[i]['log'],'input',f'sha256={hashlib.sha256(body).hexdigest()} python={sys.version.split()[0]}')
        for z in zipfile.ZipFile(f'{d}/{name}').infolist(): runlog.write(runs[i]['log'],'input',f'3mf entry {z.filename} {z.file_size}')
    except zipfile.BadZipFile: runlog.write(runs[i]['log'],'input','not a valid 3mf (zip) file')
    runs[i]['fresh']=fresh; runs[i]['copies']=copies
    runs[i]['key']=hashlib.sha256(body).hexdigest()+('_copies' if copies else '')
    if ask and choice is None:
        try:
            from . import connect_joints as cj, pick
            found=pick.choices(pick.scan(cj.read_package(f'{d}/{name}')),copies)
            if len(found)>1:
                runs[i].update(status='choose',choices=found); note(i,f'waiting for a choice out of {len(found)}'); return i
        except Exception: note(i,'could not list the plates: '+traceback.format_exc())   # the solve reports the real error
    go(i,choice or ''); return i
def go(i,choice):
    r=runs[i]; d=f'{DATA}/{i}'; r['status']='queued'; r['seen']=time.time(); r['choice']=choice
    if r['log']: runlog.write(r['log'],'input',f"choice={choice or 'default (first plate)'}")
    threading.Thread(target=solve,args=(i,d,r['name'],open(f"{d}/{r['name']}",'rb').read(),r['fresh'],choice),daemon=True).start()
def solve(i,d,name,body,fresh,choice=''):
    r=runs[i]
    try:
        cache=f'{DATA}/cache/{runlog.VERSION}_{hashlib.sha256(body).hexdigest()}_{safe(choice)}'+('_copies' if r['copies'] else '')
        with solving:
            r['status']='analyzing'; t=time.time()
            if os.path.exists(f'{cache}/rig.json') and not fresh:
                for f in ('rig.json','model.glb','joints.json'): shutil.copy(f'{cache}/{f}',d)
                runlog.write(r['log'],'solver',f'CACHE HIT {cache}: not re-solved (tick "Re-solve" for a full solver log)')
            else:
                with open(f'{d}/progress.txt','w') as out:
                    p=subprocess.run([sys.executable,'-u','-m','jointlab.pipeline',f'{d}/{name}',d,choice]+(['--keep-copies'] if r['copies'] else []),stdout=out,stderr=subprocess.STDOUT,env={**paths.child_env(),'JOINTLAB_RUN':r['log'],'PYTHONIOENCODING':'utf-8'})
                runlog.write(r['log'],'solver','process output:\n'+open(f'{d}/progress.txt',errors='replace').read())
                if p.returncode: raise RuntimeError(f'analysis exited with code {p.returncode}')
                os.makedirs(cache,exist_ok=True)
                for f in ('rig.json','model.glb','joints.json'): shutil.copy(f'{d}/{f}',cache)
        r['status']='ready'; r['seen']=time.time(); note(i,f'ready after {time.time()-t:.1f}s')
    except Exception:
        r['status']='failed'; note(i,'FAILED '+traceback.format_exc()); finish(i)
def confirmed_file(r): return f"{CONFIRMED}/{r['key']}_{safe(r['choice'])}.json"
def arrangement_file(r): return f"{ARRANGED}/{r['key']}_{safe(r['choice'])}.json"   # where the user put the parts of this file
def hardware(r,rig):
    """The rig's part slots and magnets with what the user has said about them."""
    f=confirmed_file(r); said=json.load(open(f)) if os.path.exists(f) else {}
    slots=[dict(s,status=said.get('slots',{}).get(s['id'],'unconfirmed')) for s in rig.get('slots',[])]
    found=[dict(m,out=said.get('magnets',{}).get(str(m['id']))) for m in rig.get('magnets',[])]   # out: 'N', 'S', 'off' or not set
    return dict(slots=slots,magnets=found)
def confirm(r,rig,data):
    said=dict(slots=data.get('slots',{}),magnets=data.get('magnets',{}))
    if set(said['slots'])-{s['id'] for s in rig.get('slots',[])} or set(said['slots'].values())-{'confirmed','rejected','unconfirmed'}: return False
    if set(said['magnets'])-{str(m['id']) for m in rig.get('magnets',[])} or any(v not in ('N','S','off',None) for v in said['magnets'].values()): return False
    f=confirmed_file(r); os.makedirs(os.path.dirname(f),exist_ok=True)
    old=json.load(open(f)) if os.path.exists(f) else {}
    for k in said: said[k]={**old.get(k,{}),**said[k]}
    open(f+'.tmp','w').write(json.dumps(said)); os.replace(f+'.tmp',f); return True
def exported(r,rig):
    """hardware(), with magnets placed on the parts as they appear in model.glb, for saved and posted poses."""
    h=hardware(r,rig)
    for m in h['magnets']:
        back=np.linalg.inv(np.array(rig['assembly'][m['part']]))
        m['pos']=np.round(back[:3,:3]@m['pos']+back[:3,3],3).tolist(); m['axis']=np.round(back[:3,:3]@m['axis'],4).tolist()
        m['part']=rig['pieces'][m['part']]
    return h
def forge(port,path,data=None):
    """Talk to the Forge that sent this model. Always on this PC: only its port is taken from the request."""
    ask=urllib.request.Request(f'http://127.0.0.1:{port}{path}',data=None if data is None else json.dumps(data).encode(),headers={'Content-Type':'application/json'})
    try:
        with urllib.request.build_opener(urllib.request.ProxyHandler({})).open(ask,timeout=60) as a: return a.read()
    except urllib.error.HTTPError as e:
        try: why=json.loads(e.read())['detail']
        except Exception: why=str(e)
        raise RuntimeError(why)
def finish(i):
    r=runs.get(i)
    if r and r['log']:
        log,r['log']=r['log'],None
        try: runlog.finish(log)
        except Exception: traceback.print_exc()
def reaper():
    while True:
        time.sleep(3); now=time.time()
        for i,r in list(runs.items()):
            if r['log'] and r['status'] in ('ready','choose') and ((r['closing'] and now>r['closing']) or now-r['seen']>180): finish(i)
def shutdown():
    for i in list(runs): note(i,'server shutting down'); finish(i)
class H(BaseHTTPRequestHandler):
    def send(self,code,body,kind='application/json'):
        if not isinstance(body,bytes): body=json.dumps(body).encode()
        self.send_response(code); self.send_header('Content-Type',kind); self.send_header('Content-Length',str(len(body))); self.end_headers(); self.wfile.write(body)
    def body(self): return self.rfile.read(int(self.headers.get('Content-Length',0)))
    def handle_one(self,method):
        u=urlparse(self.path); q={k:v[0] for k,v in parse_qs(u.query).items()}; i=None
        try:
            host=self.headers.get('Host','').split(':')[0]
            if host not in ('127.0.0.1','localhost'): return self.send(403,{'error':'local only'})
            if method=='GET' and u.path in ('/','/three.js'):
                return self.send(200,open(f'{HERE}/static/'+('app.html' if u.path=='/' else 'three.min.js'),'rb').read(),'text/html; charset=utf-8' if u.path=='/' else 'text/javascript')
            if method=='GET' and u.path in ('/cv.js','/aruco.js','/align.js','/hands.js','/studio.js','/size.js','/poses.js','/assemble.js','/magnets.js','/live.js','/switch.js'): return self.send(200,open(f'{HERE}/static{u.path}','rb').read(),'text/javascript')
            if method=='GET' and u.path=='/gizmo.js': return self.send(200,open(f'{HERE}/static/TransformControls.js','rb').read(),'text/javascript')
            if method=='GET' and u.path in ('/click_down.wav','/click_up.wav'): return self.send(200,open(f'{HERE}/static{u.path}','rb').read(),'audio/wav')
            if method=='GET' and u.path=='/alignment.pdf': return self.send(200,open(f'{HERE}/static/alignment_a4.pdf','rb').read(),'application/pdf')
            if method=='GET' and u.path=='/api/current': return self.send(200,CURRENT)
            if u.path=='/api/live':
                if method=='POST': LIVE.update(data=json.loads(self.body()),seq=LIVE['seq']+1); return self.send(200,{'seq':LIVE['seq']})
                return self.send(200,{'seq':LIVE['seq'],'data':LIVE['data'] if str(LIVE['seq'])!=q.get('after') else None})
            if u.path=='/api/demos': return self.send(200,sorted(f for f in (os.listdir(DEMO) if os.path.isdir(DEMO) else []) if f.lower().endswith('.3mf')))
            if u.path=='/api/posesets':   # poses kept for any model with the same skeleton
                if method=='GET': return self.send(200,posesets.read(SETS))
                return self.send(200,posesets.change(SETS,json.loads(self.body())))
            if method=='POST' and u.path=='/api/models':
                if 'demo' in q: name=safe(q['demo']); body=open(f'{DEMO}/{name}','rb').read()
                else: name=safe(q.get('name','model.3mf')); body=self.body()
                if not name.lower().endswith('.3mf'): return self.send(400,{'error':'send a .3mf'})
                i=start(name,body,'demo' if 'demo' in q else 'upload','fresh' in q,q.get('pick'),'ask' in q,'copies' in q)
                if q.get('forge','').isdigit(): runs[i]['forge']=int(q['forge'])
                if 'show' in q: CURRENT.update(id=i,seq=CURRENT['seq']+1)   # open viewers switch to it
                return self.send(202,{'id':i,'poser':f'http://127.0.0.1:{PORT}/?id={i}'})
            m=re.fullmatch(r'/api/models/([0-9a-f]{32})(?:/(\w+))?',u.path)
            if not m or m[1] not in runs: return self.send(404,{'error':'not found'})
            i,what=m[1],m[2]; r=runs[i]; d=f'{DATA}/{i}'
            if method=='GET' and not what:
                text=open(f'{d}/progress.txt',errors='replace').read() if os.path.exists(f'{d}/progress.txt') else ''
                j=re.findall(r'joint (\d+)/(\d+)',text)
                prog=1 if r['status']=='ready' else .95 if 'packaging' in text else .1+.83*int(j[-1][0])/int(j[-1][1]) if j else .05
                r['seen']=time.time(); return self.send(200,{'forge':'forge' in r,'status':r['status'],'progress':prog,'message':(text.strip().splitlines() or [r['status']])[-1][:200],**({'choices':r['choices']} if r['status']=='choose' else {})})
            if method=='GET' and what in ('rig','pose'):
                return self.send(200,open(f'{d}/{what}.json','rb').read()) if os.path.exists(f'{d}/{what}.json') else self.send(404,{'error':'not ready'})
            if method=='GET' and what=='slots':
                if not os.path.exists(f'{d}/rig.json'): return self.send(404,{'error':'not ready'})
                return self.send(200,hardware(r,json.load(open(f'{d}/rig.json'))))
            if method=='GET' and what=='saved':
                f=f"{SAVES}/{safe(q.get('file',''))}"
                if 'file' in q: note(i,f'load pose {f}'); return self.send(200,open(f,'rb').read())
                return self.send(200,sorted(n for n in os.listdir(SAVES) if n.startswith(r['name'][:-4]+'_')) if os.path.isdir(SAVES) else [])
            if method=='GET' and what=='preview' and 'forge' in r:
                rid=q.get('render','')
                if not re.fullmatch(r'[0-9a-f]{32}',rid): return self.send(404,{'error':'no such preview'})
                if 'image' in q: return self.send(200,forge(r['forge'],f'/api/jointlab/renders/{rid}/image'),'image/png')
                found=next((x for x in json.loads(forge(r['forge'],'/api/jointlab/renders')) if x['id']==rid),{})
                return self.send(200,{'state':found.get('state','failed'),'error':found.get('error')})
            if method=='GET' and what=='variants' and 'forge' in r:   # the product's variants and their filament colours, from Forge
                p=re.fullmatch(r'forge-p(\d+)(?:-a\d+-n\d+)?\.3mf',r['name'])
                if not p: return self.send(200,{'variants':[],'warnings':[]})
                return self.send(200,forge(r['forge'],f'/api/jointlab/products/{p[1]}/variant-colours'))
            if method=='GET' and what=='arrangement':
                f=arrangement_file(r); return self.send(200,open(f,'rb').read() if os.path.exists(f) else {'parts':{}})
            if method!='POST': return self.send(404,{'error':'not found'})
            raw=self.body()
            if what=='log':
                if not r['log']: r['log']=runlog.create(r['name']); note(i,'page came back after the run was compressed; new folder opened')
                r['seen']=time.time(); r['closing']=None
                for stream,line in json.loads(raw): runlog.write(r['log'],stream if stream in ('pose','viewer','client') else 'client',line)
                return self.send(200,{'ok':True})
            if what=='pick':
                if r['status']!='choose' or q.get('pick') not in {c['id'] for c in r['choices']}: return self.send(400,{'error':'no such choice'})
                go(i,q['pick']); return self.send(202,{'id':i})
            if what=='arrangement':
                parts=json.loads(raw).get('parts')
                ok=isinstance(parts,dict) and all(isinstance(v,dict) and [len(v.get(k,[])) for k in ('x','q')]==[3,4] and all(isinstance(n,(int,float)) for n in v['x']+v['q']) for v in parts.values())
                if not ok: return self.send(400,{'error':'bad arrangement'})
                f=arrangement_file(r); os.makedirs(ARRANGED,exist_ok=True)
                open(f+'.tmp','w').write(json.dumps({'parts':parts})); os.replace(f+'.tmp',f); note(i,f'arrangement saved, {len(parts)} parts'); return self.send(200,{'parts':len(parts)})
            if what=='slots':
                if not os.path.exists(f'{d}/rig.json'): return self.send(404,{'error':'not ready'})
                rig=json.load(open(f'{d}/rig.json'))
                with confirming: ok=confirm(r,rig,json.loads(raw))
                if not ok: return self.send(400,{'error':'unknown slot, magnet or value'})
                note(i,'part slots '+raw.decode(errors='replace')); return self.send(200,hardware(r,rig))
            if what=='close': r['closing']=time.time()+10; note(i,'viewer closed'); return self.send(200,{'ok':True})
            if what in ('pose','save','scene','sizescene') or what=='preview' and 'forge' in r:
                rig=json.load(open(f'{d}/rig.json')); data=json.loads(raw)
                data.update(units='mm',up='Z',model=r['name'],parts={p:(np.array(M).reshape(4,4).T@np.array(A)).tolist() for p,M,A in zip(rig['pieces'],data['matrices'],rig['assembly'])})
                data['parts'].update({n:np.array(data['matrices'][k]).reshape(4,4).T.tolist() for n,k in rig.get('extra',[])})   # bearings are already seated in model.glb
                if rig.get('slots'): data.update(exported(r,rig))
                variant=data.pop('variant',None)
                if what=='scene':
                    name=scene.write(SCENES,r['name'],f'{d}/model.glb',data,data['studio'],f"{d}/{r['name']}"); note(i,f'scene exported {name}'); return self.send(200,{'folder':name})
                if what=='sizescene':   # the model as measured, for a dimensioned render; not one of the product's poses
                    with tempfile.TemporaryDirectory() as t:
                        out=f"{t}/{scene.write(t,r['name'],f'{d}/model.glb',data,{'size':data.pop('size')},d+'/'+r['name'])}"
                        return self.send(200,dict(scene=open(f'{out}/scene.json',encoding='utf-8').read(),glb_base64=base64.b64encode(open(f'{out}/model.glb','rb').read()).decode()))
                if what=='preview':   # built like an export but never kept, so it is not one of the product's poses
                    with tempfile.TemporaryDirectory() as t:
                        out=f"{t}/{scene.write(t,r['name'],f'{d}/model.glb',data,data['studio'],d+'/'+r['name'])}"
                        body=dict(scene=open(f'{out}/scene.json',encoding='utf-8').read(),glb_base64=base64.b64encode(open(f'{out}/model.glb','rb').read()).decode(),variant=variant)
                    return self.send(202,json.loads(forge(r['forge'],'/api/jointlab/preview',body)))
                f=f'{d}/pose.json'
                if what=='save': os.makedirs(SAVES,exist_ok=True); f=f"{SAVES}/{r['name'][:-4]}_{time.strftime('%Y-%m-%d_%H-%M-%S')}.json"; note(i,f'pose saved {f}')
                open(f+'.tmp','w').write(json.dumps(data)); os.replace(f+'.tmp',f); return self.send(200,{'file':os.path.basename(f)})
            return self.send(404,{'error':'not found'})
        except Exception as e:
            note(i,f'ERROR {method} {self.path} '+traceback.format_exc()); self.send(500,{'error':str(e)})
    def do_GET(self): self.handle_one('GET')
    def do_POST(self): self.handle_one('POST')
    def log_message(self,f,*a):
        m=re.search(r'/api/models/([0-9a-f]{32})',self.path)
        if m: note(m[1],f'{self.address_string()} {f%a}')
def serve(open_browser=False):
    os.makedirs(DATA,exist_ok=True); runlog.sweep(); srv=ThreadingHTTPServer(('127.0.0.1',PORT),H)
    threading.Thread(target=reaper,daemon=True).start(); atexit.register(shutdown)
    print(f'JointLab {runlog.VERSION} on http://127.0.0.1:{PORT}  (Ctrl+C to stop)',flush=True)
    if open_browser: import webbrowser; webbrowser.open(f'http://127.0.0.1:{PORT}/')
    def stop(*_): raise KeyboardInterrupt
    for sig in (signal.SIGINT,signal.SIGTERM): signal.signal(sig,stop)
    try: srv.serve_forever()
    except KeyboardInterrupt: pass
if __name__=='__main__': serve()