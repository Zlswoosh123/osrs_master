"""End-to-end test of the Trades tab: a real dashboard server (port 8768), the real rotate.py on VM1 and
the real background program of run_report.py on VM2, with supply_trade.py itself faked (that one is in
sim_supply_trade.py). About half a minute.
    python3 sim_trades.py [keep]     keep = leave it all running, for looking at the page
Not at the same time as sim_rotation.py or sim_saved_rotations.py: those stop its scripts."""
import json, os, shutil, subprocess, sys, time, urllib.request, urllib.error
from setup_paths import REPO as R, TEMP
T=TEMP+'/trades'; PY=sys.executable; PORT=8768
shutil.rmtree(T,ignore_errors=True)
def w(p,t): open(f'{T}/{p}','w').write(t)
for d in ('pc','vm1/stubs','vm1/logs','vm2/logs'): os.makedirs(f'{T}/{d}')
for f in ('dashboard.py','dashboard.html','run_report.py','blackout.py'): shutil.copy(f'{R}/{f}',T+'/pc')
for vm in ('vm1','vm2'):
    for f in ('rotate.py','rotation_link.py','run_report.py','shared_presets.py','blackout.py','end_run.py'): shutil.copy(f'{R}/{f}',f'{T}/{vm}')
    w(vm+'/supply_trade.py','''
import json, os, sys, time, run_report as r
t=json.loads(os.environ['OSRS_TRADE']); c=r.load_config(); open('got.json','a').write(json.dumps([t,os.environ.get('OSRS_ROTATION'),os.environ.get('OSRS_CLIENT_HWND'),os.environ['OSRS_ACCOUNT']])+'\\n')
if t['partner']=='Crash': sys.exit(3)
while True:
    if r.trade_word(c,t['id'],'running','Waiting for '+t['partner']): r.trade_word(c,t['id'],'cancelled','cancelled from the dashboard'); break
    if os.path.exists('finish'): os.remove('finish'); r.trade_word(c,t['id'],'done','gave it all'); break
    time.sleep(.2)
''')
w('pc/dashboard.json',json.dumps({'port':PORT})); w('pc/item_names.json',json.dumps(['Coal','Coal bag','Coins','Dragon bones','Ranarr weed']))
w('vm1/blackout.json','{"exempt":["fox","owl"]}')
for n,t in {'cv2':'','numpy':'','win32con':'SW_MINIMIZE=SW_RESTORE=0','pyautogui':'def press(k):0\ndef keyUp(k):0\ndef mouseUp():0\nclass FailSafeException(Exception):0',
            'win32gui':'def IsWindow(h): return True\ndef __getattr__(n): return lambda *a:None','msvcrt':'def kbhit(): return False'}.items(): w(f'vm1/stubs/{n}.py',t)
w('vm1/go.py','''
import sys, subprocess; sys.path.insert(0,'stubs')
import rotate as r, rotation_link
rotation_link.EVERY_SECONDS=.4; r.GAP_SECONDS=(.3,.3); r.LOGOUT_WAITS=(0,.2)
r.runelite_windows=lambda:[1,2,3]
r.identify=lambda n:{'fox':1,'owl':2}
r.to_login_screen=lambda h:'login'
class F: CLIENT_HWND=None
FRONT=[0]; F.read_account_name=staticmethod(lambda where:{1:'fox',2:'owl',3:'Gu est'}[FRONT[0]]); sys.modules['functions2']=F
r.which_account=lambda n:n[0]
r.bring_to_front=lambda h,o=():FRONT.__setitem__(0,h)
try: r.run()
finally: r.doing('stopped'); r.LINK.close()
''')
w('vm1/AIO_Crafting.py','''
import os,time
f=open(f"logs/AIO_Crafting_{time.time()}.csv","w"); t=time.time()
while time.time()-t<float(open('length').read()): time.sleep(.1)
f.write("time,elapsed_min,script,trip,event,value,detail\\na,0,x,1,stop,,run time reached\\n")
''')
w('vm1/length','2'); w('vm1/presets.json',json.dumps({'presets':{'gems':{}}}))
w('vm1/rotation.json',json.dumps({'accounts':[{'name':n,'script':'AIO_Crafting.py','preset':'gems'} for n in('fox','owl')],'daily_hours':8}))
w('vm2/go.py','import run_report as r\nr.HERE_SECONDS=.4; r.HERE_PORT=18764; r.say_here()')
def http(p,d=None):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{PORT}{p}',json.dumps(d).encode() if d is not None else None,{'Content-Type':'application/json'})).read())
    except urllib.error.HTTPError as e: return e.code
procs=[]
def start(name,cwd):
    procs.append(subprocess.Popen([PY,'-u',*name],cwd=f'{T}/{cwd}',stdout=open(f'{T}/{cwd}/out.txt','a'),stderr=subprocess.STDOUT)); return procs[-1]
def stop():
    for p in procs: p.kill()
def ok(what,cond,wait=15):
    t=time.time()
    while True:
        try: good=cond()
        except Exception as e: good=False
        if good or time.time()-t>wait: break
        time.sleep(.1)
    print('ok  ' if good else 'FAIL',what,flush=True)
    if not good: print(open(T+'/vm1/out.txt').read()[-2000:],open(T+'/vm2/out.txt').read()[-1500:],http('/api/trades')); stop(); os._exit(1)
def new(account,vm='VM1',partner='Big Main',items=({'name':'Coal','amount':1000},),world=None):
    a=http('/api/trade/new',dict(vm=vm,account=account,partner=partner,items=list(items),world=world)); return a['id'] if isinstance(a,dict) else a
def tr(i): return next(t for t in http('/api/trades')['trades'] if t['id']==i)
def doing(): return http('/api/data')['rotations'][0]['doing']
def got(vm): return [json.loads(l) for l in open(f'{T}/{vm}/got.json')]
start(['dashboard.py','--no-browser'],'pc'); time.sleep(1.2); key=json.load(open(T+'/pc/dashboard.json'))['key']
for vm in ('vm1','vm2'): subprocess.run([PY,'run_report.py','setup',f'127.0.0.1:{PORT}',key,'--vm',vm.upper()],cwd=f'{T}/{vm}',check=True,stdout=subprocess.DEVNULL)
ok('a VM that never asks: the trade waits',lambda:http('/api/trades')['able']==[])
start(['go.py'],'vm1'); start(['go.py'],'vm2')
ok('both VMs can trade',lambda:http('/api/trades')['able']==['VM1','VM2'])
ok('fox plays',lambda:doing()['what']=='playing' and doing()['account']=='fox')
i=new('owl',items=[{'name':'Coal','amount':1000},{'name':'coal','amount':5},{'name':'Coins','amount':None}],world=330)
ok('the trade waits for the run',lambda:tr(i)['state']=='waiting' and doing()['what']=='playing',.1)
ok('...and comes next',lambda:tr(i)['state']=='running' and tr(i)['text']=='Waiting for Big Main' and doing()['what']=='trading' and doing()['account']=='owl')
ok('the script gets it all',lambda:got('vm1')==[[{'id':i,'account':'owl','partner':'Big Main','world':330,'items':[{'name':'Coal','amount':1005},{'name':'Coins','amount':None}]},'1','2','owl']],.1)
w('vm1/finish',''); ok('done',lambda:tr(i)['state']=='done' and tr(i)['text']=='gave it all')
w('vm1/length','4'); ok('the rotation goes on with owl',lambda:doing()['what']=='playing' and doing()['account']=='owl')
i=new('fox'); http('/api/trade/cancel',{'id':i}); ok('cancelled before it starts',lambda:tr(i)['state']=='cancelled')
j=new('fox',items=[]); ok('the next one starts',lambda:tr(j)['state']=='running'); ok('...and not the cancelled one',lambda:len(got('vm1'))==2,.1)
http('/api/trade/cancel',{'id':j}); ok('cancelled while it waits for your main',lambda:tr(j)['state']=='cancelled' and doing()['what']!='trading')
i=new('fox',partner='Crash'); ok('a crash is told',lambda:tr(i)['state']=='failed' and 'code 3' in tr(i)['text'])
i=new('cat'); ok('no window of that account',lambda:tr(i)['state']=='failed' and 'no RuneLite window of cat' in tr(i)['text'])
i=new('gu_est'); ok('an account this VM was never set up for',lambda:tr(i)['state']=='running' and got('vm1')[-1][1:3]==['1','3']); w('vm1/finish',''); ok('...done',lambda:tr(i)['state']=='done')
w('vm1/length','6'); ok('fox plays again',lambda:doing()['what']=='playing' and doing()['account']=='fox',20)
i=new('fox','VM2'); j=new('pig','VM2'); ok('fox plays on VM1: VM2 waits with fox, not with pig',lambda:tr(j)['state']=='running' and tr(i)['state']=='waiting' and doing()['account']=='fox'); w('vm2/finish','')
ok('then fox trades on VM2',lambda:tr(i)['state']=='running'); w('vm1/length','1'); ok('...and VM1 leaves fox out',lambda:'fox: trading on another VM' in open(T+'/vm1/out.txt').read())
ok('only owl plays meanwhile',lambda:doing()['account']!='fox',.1); w('vm2/finish',''); ok('fox is back',lambda:doing()['what']=='playing' and doing()['account']=='fox',20); w('vm1/length','2')
for n in('fox','owl'): http('/api/order',{'vm':'VM1','account':n,'action':'hold','value':True})
ok('hold',lambda:doing()['what']=='hold'); held=doing()['account']
i=new('owl'); ok('a trade during a hold',lambda:tr(i)['state']=='running'); w('vm1/finish',''); ok('then the hold again',lambda:tr(i)['state']=='done' and doing()['what']=='hold' and doing()['account']==held)
time.sleep(1); i=new('pig','VM2'); ok('a VM without rotation does it alone',lambda:tr(i)['state']=='running'); ok('...knowing it is alone',lambda:got('vm2')[-1][1:]==[None,None,'pig'],.1)
j=new('pig','VM2'); time.sleep(1); ok('one at a time',lambda:tr(j)['state']=='waiting' and tr(i)['state']=='running',.1)
w('vm2/finish',''); ok('then the other',lambda:tr(i)['state']=='done' and tr(j)['state']=='running')
http('/api/trade/cancel',{'id':j}); ok('cancel there',lambda:tr(j)['state']=='cancelled')
sys.path.insert(0,T+'/pc'); import run_report
cfg=json.load(open(T+'/vm2/run_report.json')); run=dict(id='VM2/x',vm='VM2',script='gem_crab',preset='',account='pig',started=time.time()-60,as_of=time.time(),ended=None,reason=None,trips=0,progress=None,stretches=[['playing',time.time()-60,time.time()]])
run_report.post(cfg,'/api/run',{'run':run}); i=new('pig','VM2'); time.sleep(1.2); ok('not while a script runs',lambda:tr(i)['state']=='waiting',.1)
run.update(ended=time.time(),reason='finished',as_of=time.time()); run_report.post(cfg,'/api/run',{'run':run}); ok('...but after it',lambda:tr(i)['state']=='running')
bad=[dict(partner='pig'),dict(partner=''),dict(items=[{'name':'Coal','amount':0}]),dict(items=[{'name':'Cöal','amount':1}]),dict(items=[{'name':f'i{n}','amount':1} for n in range(29)]),dict(world=12)]
ok('nonsense is refused',lambda:all(new('pig','VM2',**b)==400 for b in bad),.1)
ok('item names',lambda:'Ranarr weed' in http('/api/items')['names'],.1)
if 'keep' in sys.argv: print(f'http://localhost:{PORT}/#trades',[p.pid for p in procs])
else: stop()
