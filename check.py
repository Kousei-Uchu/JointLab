"""Reference checks: python check.py [folder ...]   (default: demo_3mfs and reference_3mfs)
references.json ships with the code. python check.py --update records the current counts of any other
model into references.local.json, so your own files are checked from then on."""
import os,sys,re,json,glob,subprocess,tempfile,time
HERE=os.path.dirname(os.path.abspath(__file__))
norm=lambda n:re.sub(r'[\s_]+','',n.lower())
def read(n):
    p=os.path.join(HERE,n); return json.load(open(p)) if os.path.exists(p) else {}
def solve(path,choice):
    with tempfile.TemporaryDirectory() as out:
        r=subprocess.run([sys.executable,os.path.join(HERE,'analyze.py'),path,out,choice],capture_output=True,text=True,errors='replace')
        if r.returncode: return dict(error=(r.stderr.strip().splitlines() or ['failed'])[-1][:200])
        g=json.load(open(f'{out}/rig.json'))
        return dict(parts=len(g['parts']),joints=len(g['C']),hinges=sum('ax' in k for k in g['C']))
def main():
    update='--update' in sys.argv; folders=[a for a in sys.argv[1:] if a!='--update'] or [f'{HERE}/demo_3mfs',f'{HERE}/reference_3mfs']
    files={norm(os.path.basename(p)):p for d in folders for p in glob.glob(os.path.join(d,'*.3mf'))}
    shipped,local=read('references.json'),read('references.local.json'); known={**local,**shipped}
    cases=[(k,k.split('|')[0],k.split('|')[1] if '|' in k else '') for k in known]
    cases+=[(os.path.basename(p),os.path.basename(p),'') for n,p in files.items() if not any(norm(c[1])==n for c in cases)]
    bad=missing=0
    for key,name,choice in cases:
        path=files.get(norm(name))
        if not path: missing+=1; print(f'MISSING  {key}'); continue
        t=time.time(); got=solve(path,choice); want=known.get(key)
        if want is None:
            if update and 'error' not in got: local[key]=got; print(f'RECORDED {key} {got}')
            else: bad+='error' in got; print(f"{'FAIL' if 'error' in got else 'NEW '}     {key} {got}")
        elif got==want: print(f'ok       {key} ({time.time()-t:.0f}s)')
        else: bad+=1; print(f'FAIL     {key}\n         expected {want}\n         got      {got}')
    if update: json.dump(local,open(os.path.join(HERE,'references.local.json'),'w'),indent=1)
    print(f'{len(cases)-bad-missing} passed or listed, {bad} failed, {missing} not found'); sys.exit(1 if bad else 0)
if __name__=='__main__': main()
