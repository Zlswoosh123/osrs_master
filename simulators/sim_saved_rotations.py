"""Saved rotations: make, edit, switch and delete them, from the command line and from a real dashboard
server, with the real rotate.py on two pretend VMs (see sim_rotation.py for how those work).
    python3 sim_saved_rotations.py [keep]     keep = leave server and VMs running
Port 8766, so it can run next to sim_rotation.py."""
import json, os, shutil, subprocess, sys, time, urllib.request, urllib.error
from setup_paths import REPO as R, TEMP
T=TEMP+'/saved_rotations'; PY=sys.executable; PORT=8766
shutil.rmtree(T,ignore_errors=True)
VMS={'VM1':('fox','owl','elk'),'VM2':('cat','dog')}
for d in ['pc']+[f'{v}/{d}' for v in VMS for d in ('stubs','logs','accounts')]: os.makedirs(f'{T}/{d}')
def w(p,t): open(f'{T}/{p}','w').write(t)
for f in ('dashboard.py','dashboard.html','run_report.py','blackout.py'): shutil.copy(f'{R}/{f}',T+'/pc')
json.dump({'port':PORT,'key':'k'*32},open(T+'/pc/dashboard.json','w'))
fake='''
import os,time
f=open(f"logs/{os.path.basename(__file__)[:-3]}_{time.time()}.csv","w"); mine="long_"+os.environ["OSRS_ACCOUNT"]; print("busy as",os.environ["OSRS_ACCOUNT"]); end=time.time()+float(open(mine if os.path.exists(mine) else "long").read())
while time.time()<end and not os.path.exists("end_run_request"): time.sleep(.05)
why=open("why").read() if os.path.exists("why") else "run time reached"
f.write("time,elapsed_min,script,trip,event,value,detail\\na,0,x,1,stop,,"+why+"\\n"); f.close()
'''
for vm,names in VMS.items():
    for f in ('rotate.py','rotation_link.py','run_report.py','shared_presets.py','blackout.py','end_run.py'): shutil.copy(f'{R}/{f}',f'{T}/{vm}')
    w(vm+'/blackout.json',json.dumps({'exempt':list(names)})); w(vm+'/long','2')
    for m,t in {'cv2':'def imwrite(p,x): open(p,"w").close()','numpy':'','win32con':'SW_MINIMIZE=SW_RESTORE=0','pyautogui':'def press(k):0\ndef keyUp(k):0\ndef mouseUp():0',
                'win32gui':'def IsWindow(h): return True\ndef __getattr__(n): return lambda *a:None','msvcrt':'def kbhit(): return False'}.items(): w(f'{vm}/stubs/{m}.py',t)
    w(vm+'/go.py',f'''
import os, subprocess, sys; sys.path.insert(0,'stubs')
import rotate as r, rotation_link
NAMES={names!r}; FRONT=[0]
rotation_link.EVERY_SECONDS=.5; r.GAP_SECONDS=(.3,.3); r.LOGOUT_WAITS=(0,.2)
r.runelite_windows=lambda:list(range(1,len(NAMES)+1))
r.identify=lambda n:{{k:i+1 for i,k in enumerate(NAMES) if k in n}}
r.to_login_screen=lambda h:'login'
r.read_name_area=lambda:0
def front(h,o=()): FRONT[0]=h
r.bring_to_front=front
r.which_account=lambda n:NAMES[FRONT[0]-1] if NAMES[FRONT[0]-1] in n else None
if len(sys.argv)>1: getattr(r,sys.argv[1])(*sys.argv[2:])
else:
    try: r.run()
    finally: r.doing('stopped'); r.LINK.close()
''')
    for n in ('AIO_Crafting','gem_crab','routine'): w(f'{vm}/{n}.py',fake)
    w(vm+'/gem_crab_presets.json',json.dumps({'presets':{'crab melee':{},'crab range':{}}})); w(vm+'/routine_presets.json',json.dumps({'presets':{'pies and bows':{}}}))
    w(vm+'/presets.json',json.dumps({'presets':{'gems':{}}}))
k=0
def ok(what,cond,wait=15):
    global k; k+=1; t=time.time()
    while True:
        try: good=cond()
        except Exception as e: good=False
        if good or time.time()-t>wait: break
        time.sleep(.05)
    print('ok  ' if good else 'FAIL',what,flush=True)
    if not good:
        for vm in VMS:
            print('-----',vm,open(f'{T}/{vm}/rotation.json').read() if os.path.exists(f'{T}/{vm}/rotation.json') else None, open(f'{T}/{vm}/out.txt').read()[-1500:] if os.path.exists(f'{T}/{vm}/out.txt') else '')
        for p in P: p.kill()
        os._exit(1)
P=[]
def cli(vm,*args,typed=''):
    return subprocess.run([PY,'go.py',*args],cwd=f'{T}/{vm}',input=typed,stdout=subprocess.PIPE,stderr=subprocess.STDOUT,text=True).stdout
def cfg(vm): return json.load(open(f'{T}/{vm}/rotation.json'))
def jobs(accounts): return [(a['name'],a['script'],a['preset']) for a in accounts]
def out(vm): return open(f'{T}/{vm}/out.txt').read()
SCRIPTS=[l.split("'")[1] for l in open(R+'/rotate.py').read().split('SCRIPTS = {')[1].split('\n}')[0].split('\n')[1:]]
def pick(script): return str(SCRIPTS.index(script)+1)
NONE=str(len(SCRIPTS)+1); CRAB,ROUTINE,CRAFT=pick('gem_crab.py'),pick('routine.py'),pick('AIO_Crafting.py')

# ---- on the VM itself
t=cli('VM2','setup',typed='\n'.join(['cat','dog','Gem crab',CRAB,'1',pick('AIO_Combat.py'),CRAB,'2'])+'\n')
ok('first setup: names, then a rotation; a script without presets asks again',lambda:cfg('VM2')['rotation']=='Gem crab' and jobs(cfg('VM2')['accounts'])==[('cat','gem_crab.py','crab melee'),('dog','gem_crab.py','crab range')] and 'No presets saved for AIO_Combat.py' in t,.1)
t=cli('VM2','setup',typed='n\n'); ok('setup again: nothing to type for known accounts',lambda:'cat: known already' in t and 'dog: known already' in t and cfg('VM2')['rotation']=='Gem crab',.1)
t=cli('VM2','new_rotation',typed='\n'.join(['gem CRAB','Bank',ROUTINE,'1',NONE,'n'])+'\n')
ok('a second one, leaving an account out',lambda:'already a rotation called "Gem crab"' in t and jobs(cfg('VM2')['others']['Bank'])==[('cat','routine.py','pies and bows')] and cfg('VM2')['rotation']=='Gem crab',.1)
t=cli('VM2','use_rotation','bank',typed='n\n'); ok('use: the other one stays saved',lambda:cfg('VM2')['rotation']=='Bank' and [a['name'] for a in cfg('VM2')['accounts']]==['cat'] and list(cfg('VM2')['others'])==['Gem crab'],.1)
t=cli('VM2','use_rotation','nope'); ok('unknown name: lists them',lambda:'no rotation called "nope"' in t and 'Bank (on)' in t and 'Gem crab' in t,.1)
cli('VM2','use_rotation','Gem crab',typed='n\n')
old=json.dumps({'accounts':[{'name':'fox','script':'AIO_Crafting.py','preset':'gems'}]})
w('VM1/rotation.json',old[:-3]); t=cli('VM1','list_rotations'); ok('damaged file is not touched',lambda:'No usable' in t and open(T+'/VM1/rotation.json').read()==old[:-3],.1)
# a rotation.json from before there were names
json.dump({'accounts':[{'name':'fox','script':'AIO_Crafting.py','preset':'gems'},{'name':'owl','script':'AIO_Crafting.py','preset':'gems'}],'daily_hours':8},open(T+'/VM1/rotation.json','w'))
w('VM1/accounts/elk.png','')

# ---- from the dashboard
def http(p,d=None):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request(f'http://127.0.0.1:{PORT}'+p,json.dumps(d).encode() if d is not None else None,{'Content-Type':'application/json'})).read())
    except urllib.error.HTTPError as e: return e.code
def rot(vm='VM1'): return next(r for r in http('/api/data')['rotations'] if r['vm']==vm)
def order(action,value,vm='VM1',account=''): return http('/api/order',{'vm':vm,'account':account,'action':action,'value':value})
def saved(vm='VM1'): return {r['name']:jobs(r['accounts']) for r in rot(vm)['saved']['all']}
def start(vm):
    p=subprocess.Popen([PY,'-u','go.py'],cwd=f'{T}/{vm}',stdout=open(f'{T}/{vm}/out.txt','w'),stderr=subprocess.STDOUT); P.append(p); return p
def plays(n,vm='VM1'): return lambda:rot(vm)['doing']['what']=='playing' and rot(vm)['doing']['account']==n
def account(n,script,preset): return {'name':n,'script':script,'preset':preset}
P.append(subprocess.Popen([PY,T+'/pc/dashboard.py','--no-browser'],stdout=subprocess.DEVNULL)); time.sleep(1.2)
for vm in VMS: subprocess.run([PY,'run_report.py','setup',f'127.0.0.1:{PORT}','k'*32,'--vm',vm],cwd=f'{T}/{vm}',check=True,stdout=subprocess.DEVNULL)
V1,V2=start('VM1'),start('VM2')
ok('the old rotation has a name, all accounts are known',lambda:rot()['saved']['on']=='My rotation' and saved()=={'My rotation':[('fox','AIO_Crafting.py','gems'),('owl','AIO_Crafting.py','gems')]} and sorted(rot()['saved']['known'])==['elk','fox','owl'])
crab=[account('elk','gem_crab.py','crab melee'),account('fox','gem_crab.py','crab range')]
order('save',{'was':'','name':'Gem crab','accounts':crab}); ok('made on the page, rotation goes on as it was',lambda:jobs(cfg('VM1')['others']['Gem crab'])==jobs(crab) and cfg('VM1')['rotation']=='My rotation' and not rot()['saved']['waiting'])
order('save',{'was':'My rotation','name':'Bank','accounts':[account('fox','routine.py','pies and bows'),account('owl','routine.py','pies and bows')]})
ok('the one that is on: renamed and changed',lambda:cfg('VM1')['rotation']=='Bank' and cfg('VM1')['accounts'][0]['script']=='routine.py' and cfg('VM1')['daily_hours']==8 and 'Session: owl - routine.py' in out('VM1'))
w('VM1/long','4'); ok('owl plays',plays('owl')); ok('fox plays',plays('fox')); order('use',{'name':'Gem crab','hold':False})
ok('what a script prints shows up at once where rotate.py runs',lambda:'busy as fox' in out('VM1').split('Session: ')[-1],1)
ok('the rotation has a log on the page',lambda:'VM1/rotation' in http('/api/data')['logs'] and any('Session: fox' in l for l in http('/api/log?run=VM1/rotation')['lines']))
ok('switch reaches the VM, fox plays on',lambda:cfg('VM1')['rotation']=='Gem crab' and rot()['doing']['account']=='fox' and rot()['doing']['script']=='routine.py')
n=out('VM1').count('Session:'); ok('elk, new in it, is next with gem crab',lambda:out('VM1').split('Session: ')[n+1].startswith('elk - gem_crab.py "crab melee"')); ok('then fox',lambda:out('VM1').split('Session: ')[n+2].startswith('fox - gem_crab.py "crab range"'))
w('VM1/long_elk','60'); ok('elk again',plays('elk')); order('use',{'name':'Bank','hold':True}); ok('switch that waits for me',lambda:[a.get('hold') for a in cfg('VM1')['accounts']]==[True,True])
ok('End run for an account that is not in it any more',lambda:order('end',{'run':rot()['doing']['run'],'rest':False},account='elk')=={},.1)
os.remove(T+'/VM1/long_elk'); w('VM1/long','2')
ok('it stops at the first account of the new one',lambda:rot()['doing']['what']=='hold' and rot()['doing']['account']=='fox')
order('hold',False,account='fox'); ok('fox plays, then owl is waited for',lambda:rot()['doing']['what']=='hold' and rot()['doing']['account']=='owl' and 'Session: fox - routine.py' in out('VM1').split('no longer on hold - going on')[1])
order('use',{'name':'Gem crab','hold':False}); ok('away from a hold: goes on with the others',lambda:cfg('VM1')['rotation']=='Gem crab' and rot()['doing']['what']=='playing')
ok('the hold on owl is kept with the old one',lambda:[bool(a.get('hold')) for a in cfg('VM1')['others']['Bank']]==[False,True],.1)
order('use',{'name':'Bank','hold':False}); ok('...and counts when it is back',lambda:rot()['doing']['what']=='hold' and rot()['doing']['account']=='owl' and not cfg('VM1')['accounts'][0].get('hold'))
order('hold',False,account='owl')
w('VM1/why','no more supplies'); ok('all sit out',lambda:rot()['doing']['what']=='done_today'); os.remove(T+'/VM1/why')
order('use',{'name':'Gem crab','hold':False}); ok('another rotation lets them play again',lambda:plays('elk')() or plays('fox')())
ok('bad changes refused',lambda:[order('use',{'name':'nope','hold':False}),order('save',{'was':'','name':' gem CRAB ','accounts':crab}),order('save',{'was':'','name':'x','accounts':[]}),order('save',{'was':'','name':'x','accounts':crab+crab}),order('save',{'was':'','name':'x','accounts':['fox']}),order('end',{'run':'1','rest':False})]==[400]*6,.1)
order('save',{'was':'','name':'Broken','accounts':[account('fox','gem_crab.py','gone')]}); ok('a missing preset is explained',lambda:'no preset "gone"' in rot()['saved']['note'] and 'Broken' not in saved())
order('save',{'was':'','name':'Broken','accounts':[account('cat','gem_crab.py','crab melee')]}); ok('so is an account of another VM',lambda:'cat: not set up on this VM' in rot()['saved']['note'] and 'Broken' not in saved())
ok('VM1 and VM2 both on Gem crab',lambda:rot()['saved']['on']==rot('VM2')['saved']['on']=='Gem crab',.1)
for vm in VMS: order('use',{'name':'Bank','hold':False},vm)
ok('switch both',lambda:cfg('VM1')['rotation']==cfg('VM2')['rotation']=='Bank' and not rot()['saved']['note'])
# ---- changes made while rotate.py is off
V1.kill(); V1.wait(); w('VM1/long','60')
order('save',{'was':'','name':'Gems','accounts':[account('owl','AIO_Crafting.py','gems')]}); order('save',{'was':'Gem crab','name':'Crabs','accounts':crab[:1]}); order('use',{'name':'Crabs','hold':False}); order('use',{'name':'Gems','hold':False})
ok('page shows them at once',lambda:rot()['saved']['on']=='Gems' and rot()['saved']['changing'] and saved()['Crabs']==jobs(crab[:1]) and 'Gem crab' not in saved() and cfg('VM1')['rotation']=='Bank',.1)
V1=start('VM1'); ok('all carried out in order before the first turn',lambda:cfg('VM1')['rotation']=='Gems' and sorted(cfg('VM1')['others'])==['Bank','Crabs'] and plays('owl')() and out('VM1').count('Session:')==1 and not rot()['saved']['changing'])
order('forget',{'name':'Crabs'}); ok('deleted',lambda:sorted(saved())==['Bank','Gems'] and list(cfg('VM1')['others'])==['Bank'])
order('forget',{'name':'Gems'}); ok('not the one that is on',lambda:'is on: switch' in rot()['saved']['note'] and 'Gems' in saved())
print(k,'checks passed')
if 'keep' in sys.argv: print('pids',*[p.pid for p in P if p.poll() is None]); os._exit(0)
for p in P: p.kill()
subprocess.run(['pkill','-f',f'^{PY} (gem_crab|routine|AIO_Crafting).py$'])
