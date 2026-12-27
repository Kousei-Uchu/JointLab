"""logs/<version>/<timestamp>_<3mf>/ with six logs; zipped and removed when the run is finished."""
import os,re,shutil,threading,time,json,logging
from . import paths
VERSION=open(f'{paths.PKG}/VERSION').read().strip()
def root(): return f'{paths.home()}/logs/{VERSION}'
STREAMS=('input','solver','pose','viewer','client','server'); LOCK=threading.RLock()
def create(name):
    base=f"{root()}/{time.strftime('%Y-%m-%d_%H-%M-%S')}_{re.sub(r'[^A-Za-z0-9._-]','_',os.path.splitext(name)[0])}"; d=base; n=1
    while os.path.exists(d) or os.path.exists(d+'.zip'): n+=1; d=f'{base}_{n}'
    os.makedirs(d)
    for s in STREAMS: write(d,s,f'{s} log opened (version {VERSION})')
    return d
def write(d,stream,msg):
    if not d or stream not in STREAMS or not os.path.isdir(d): return
    t=time.time(); stamp=time.strftime('%H:%M:%S',time.localtime(t))+f'.{int(t*1000)%1000:03d}'
    with LOCK, open(f'{d}/{stream}.log','a',encoding='utf-8') as f: f.write(f'{stamp} {msg}\n')
def finish(d):
    with LOCK:
        if not d or not os.path.isdir(d): return
        write(d,'server','run finished; compressing')
        shutil.make_archive(d,'zip',d)     # raises before the folder is removed if it fails
        shutil.rmtree(d)
def sweep():
    """Compress folders left behind by a crash."""
    ROOT=root()
    if os.path.isdir(ROOT):
        for n in os.listdir(ROOT):
            if os.path.isdir(f'{ROOT}/{n}'): finish(f'{ROOT}/{n}')
def trace_solver(S):
    """Log every step of the joint search (imported by analyze.py)."""
    L=logging.getLogger('solver'); fmt=lambda v:[round(float(x),3) for x in v]
    init,free,pen,refine,extend,solve=S.Pair.__init__,S.Pair.free,S.Pair.pen,S.refine,S.extend,S.solve
    def i2(s,a,b):
        init(s,a,b); L.info('pair faces=%d/%d gap=%.3f exact=%s centre=%s size=%.2f contact_pts=%d rest_overlap=%.3f',len(a.faces),len(b.faces),s.gap,s.exact,fmt(s.centre),s.size,len(s.contact),getattr(s,'rest',-1))
    def p2(s,c,a,th):
        v=pen(s,c,a,th); L.debug('eval pivot=%s axis=%s deg=%.1f penetration=%.4f',fmt(c),fmt(a),th*57.2958,v); return v
    def f2(s,c,a,sign):
        v=free(s,c,a,sign); L.info('free range pivot=%s axis=%s dir=%+d -> %d deg',fmt(c),fmt(a),sign,v); return v
    def r2(P,c,a):
        L.info('refine start pivot=%s axis=%s',fmt(c),fmt(a)); r=refine(P,c,a); L.info('refine done pivot=%s axis=%s cost=%.4f',fmt(r[0]),fmt(r[1]),r[2]); return r
    def e2(P,c,a):
        r=extend(P,c,a); L.info('extend done pivot=%s axis=%s lo=%d hi=%d',fmt(r[0]),fmt(r[1]),r[2],r[3]); return r
    def s2(P):
        r=solve(P); L.info('result %s',json.dumps(r)); return r
    S.Pair.__init__,S.Pair.free,S.Pair.pen,S.refine,S.extend,S.solve=i2,f2,p2,r2,e2,s2
