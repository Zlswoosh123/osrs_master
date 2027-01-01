"""Show log: a pretend script prints, a real dashboard server gets it.
    python3 sim_log.py [keep]     keep = leave the server running (port 8767)"""
import json, os, shutil, subprocess, sys, time, urllib.request, urllib.error
from setup_paths import REPO as R, TEMP
T=TEMP+'/log'; PY=sys.executable; PORT=8767
shutil.rmtree(T,ignore_errors=True); os.makedirs(T+'/pc'); os.makedirs(T+'/vm')
for f in ('dashboard.py','dashboard.html','run_report.py','blackout.py'): shutil.copy(f'{R}/{f}',T+'/pc')
shutil.copy(R+'/run_report.py',T+'/vm')
json.dump({'port':PORT,'key':'k'*32},open(T+'/pc/dashboard.json','w'))
json.dump({'addresses':[f'127.0.0.1:{PORT}'],'key':'k'*32,'vm':'VM1'},open(T+'/vm/run_report.json','w'))
open(T+'/vm/script.py','w').write('''
import os, sys, time, run_report
run_report.EVERY_SECONDS=1; run_report.Console.EVERY=.6; run_report.Console.WATCHED_EVERY=.2
print("before the log")
r=run_report.start(sys.argv[1],"pretend",lambda:"fox",lambda:True,lambda:None,lambda:None)
print("half a ",end=""); print("line <b>"); print("caf\\u00e9")
n=0
while not os.path.exists("end"):
    n+=1; print("tick",n); time.sleep(.05)
if "crash" in sys.argv: raise ValueError("it broke")
if "many" in sys.argv:
    for i in range(900): print("many",i)
print("last words")
''')
def http(p):
    try: return json.loads(urllib.request.urlopen(f'http://127.0.0.1:{PORT}{p}').read())
    except urllib.error.HTTPError as e: return e.code
def server():
    p=subprocess.Popen([PY,T+'/pc/dashboard.py','--no-browser'],stdout=subprocess.DEVNULL); time.sleep(1); return p
def script(*a): return subprocess.Popen([PY,'script.py',*a],cwd=T+'/vm',stdout=open(T+'/vm/out.txt','w'),stderr=subprocess.STDOUT,env=dict(os.environ,PYTHONIOENCODING='utf-8'))
def log(run): return http('/api/log?run=VM1/'+run)['lines']
def out(): return open(T+'/vm/out.txt',encoding='utf-8').read()
def end(p):
    open(T+'/vm/end','w').close(); t=time.time(); p.wait(); os.remove(T+'/vm/end'); return time.time()-t
def ticks(lines): return [int(l[5:]) for l in lines if l.startswith('tick')]
k=0
def ok(what,cond,wait=8):
    global k; k+=1; t=time.time()
    while True:
        try: good=cond()
        except Exception: good=False
        if good or time.time()-t>wait: break
        time.sleep(.05)
    print('ok  ' if good else 'FAIL',what,flush=True)
    if not good: print(out()[-800:]); S.kill(); P.kill(); os._exit(1)
S=server(); P=script('one')
ok('the log arrives, and the run is on the page',lambda:log('one')[:2]==['half a line <b>','caf\u00e9'] and 'VM1/one' in http('/api/data')['logs'] and any(r['id']=='VM1/one' for r in http('/api/data')['runs']))
ok('printed there as well, line by line',lambda:'caf\u00e9' in out() and 'tick 5' in out(),1)
time.sleep(1); a=ticks(log('one'))[-1]; time.sleep(.6); ok('live while it is open',lambda:ticks(log('one'))[-1]>=a+8,.1)
S.kill(); S.wait(); time.sleep(1); S=server(); ok('dashboard restarted: nothing missing, nothing twice',lambda:ticks(log('one'))==list(range(1,len(ticks(log('one')))+1)) and len(ticks(log('one')))>20 and log('one')[0]=='half a line <b>')
end(P); ok('the last words, then it stays to read',lambda:log('one')[-1]=='last words')
P=script('two','crash'); ok('second run',lambda:log('two')); end(P); ok('a crash is in the log',lambda:log('two')[-1]=='ValueError: it broke' and 'ValueError: it broke' in out())
P=script('two','many'); ok('same name, started again: a new log',lambda:not any('broke' in l for l in log('two'))); end(P); ok('a flood keeps the newest 500',lambda:len(log('two'))==500 and log('two')[-2:]==['many 899','last words'])
ok('unknown log',lambda:http('/api/log?run=nope')==404)
S.kill(); S.wait(); P=script('three'); time.sleep(1); t=end(P); ok('main PC off: the script does not care',lambda:'last words' in out() and 'Traceback' not in out() and t<4)
d=open(T+'/pc/dashboard.py').read(); open(T+'/pc/dashboard.py','w').write(d.replace("'/api/console'","'/api/other'")); S=server()
P=script('four'); ok('an older dashboard',lambda:any(r['id']=='VM1/four' for r in http('/api/data')['runs'])); end(P); ok('...does not bother it either',lambda:'last words' in out() and 'Traceback' not in out())
open(T+'/pc/dashboard.py','w').write(d); print(k,'checks passed')
if 'keep' in sys.argv: S.kill(); S.wait(); print('pid',server().pid); os._exit(0)
S.kill()
