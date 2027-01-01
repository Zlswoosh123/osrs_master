"""The dashboard server and one pretend VM reporting to it: prints what arrives, also after the server was off.
    python3 sim_dashboard.py"""
import sys,os,time,json,subprocess,sqlite3,shutil
from setup_paths import REPO, TEMP
T=TEMP+'/dashboard'; shutil.rmtree(T,ignore_errors=True); shutil.copytree(REPO,T+'/vm'); os.makedirs(T+'/pc'); os.makedirs(T+'/vm/logs',exist_ok=True)
for f in ('dashboard.py','dashboard.html','run_report.py','blackout.py'): shutil.copy(f'{REPO}/{f}',T+'/pc')
from unittest.mock import MagicMock
os.chdir(T+'/vm'); sys.path.insert(0,T+'/vm')
for m in 'win32gui core numpy cv2 yaml pyautogui PIL functions pynput win32api win32con'.split(): sys.modules.setdefault(m,MagicMock())
def server(): 
    p=subprocess.Popen([sys.executable,T+'/pc/dashboard.py','--no-browser'],stdout=subprocess.PIPE,text=True); time.sleep(1); return p
def q(s): 
    c=sqlite3.connect(T+'/pc/dashboard.db'); r=c.execute(s).fetchall(); c.close(); return r
s=server(); key=json.load(open(T+'/pc/dashboard.json'))['key']
def cli(*a): return subprocess.run([sys.executable,'run_report.py',*a],capture_output=True,text=True)
print(cli('setup','127.0.0.1','wrongkey','--vm','VM1').stderr); assert not os.path.exists('run_report.json')
print(cli('setup','127.0.0.1:9,127.0.0.1',key,'--vm','VM1').stdout)
import run_report, functions2 as f2
run_report.EVERY_SECONDS=0.3; f2.VERBOSE=False
state=['login']; f2.game_state=lambda: state[0]
os.environ['OSRS_ACCOUNT']='main <b>one'; os.environ['OSRS_PRESET']='gems'
# break with logout, driven through the real BreakScheduler
f2.bank_is_open=lambda: True; f2.human_wait=lambda **k: 1/60; f2._move_off_client=lambda:0
def lo(): state[0]='login'; f2.log_event('logout'); return True
def li(): state[0]='in_game'; f2.log_event('login'); return None
f2.logout=lo
log=f2.start_session_log('AIO_Crafting'); time.sleep(.5)
real=f2.ensure_logged_in; f2.ensure_logged_in=li; li()
time.sleep(.6)
f2.LOGOUT_ON_LONG_BREAK_CHANCE=0
b=f2.BreakScheduler((1,1),(1/60,1/60)); b.next_break=0; b.maybe_break(); time.sleep(.5)
log.start_trip(); log.end_trip()
f2.SEEN_SKILLS[0]={'at':time.time(),'levels':dict.fromkeys(run_report.SKILLS,7)}; time.sleep(.5)
print('live', q('select id,account,ended,trips from runs'), [x[0] for x in q('select state from stretches order by start')])
print('skills', [(r[0], sum(json.loads(r[1]).values())) for r in q('select run_id,levels from skills')], '(should be one run, 168)')
s.kill(); s.wait(); print('--- server off')
f2.LOGOUT_ON_LONG_BREAK_CHANCE=1; b.next_break=0; b.maybe_break(); time.sleep(.5)
f2.log_event('logged_out_detected'); state[0]='in_game'; time.sleep(.2); assert real() is None; time.sleep(.3)
f2.log_event('pause'); time.sleep(.3); f2.log_event('resume',0); time.sleep(.3)
t=time.time(); log.close('run time reached'); print('close took',round(time.time()-t,2)); print('kept',os.listdir('run_reports_unsent'))
s=server(); time.sleep(1.1)
log=f2.start_session_log('gotr'); time.sleep(1); print('kept after next run',os.listdir('run_reports_unsent')); log.close('x')
rows=q('select state,start,end from stretches order by run_id,start')
for r in rows: print(r[0],round(r[2]-r[1],2))
live=rows; print(q('select id,reason,trips,ended is not null from runs'))
print(cli('import').stdout)
print('after import', [(r[0],round(r[2]-r[1],2)) for r in q("select state,start,end from stretches where run_id like '%AIO%' order by start")])
# old format log + rotation
def w(n,t): open('logs/'+n,'w').write(t)
w('rotation_2026-12-20.csv','23:00:00,session_start,acc2,AIO_Processing.py pre set\n')
w('rotation_2026-12-21.csv','01:00:00,session_end,acc2,2.00h; run time reached\n')
H='time,elapsed_min,script,trip,event,value,detail\n'
w('AIO_processing_2026-12-20_230005.csv',H+'a,0,x,0,settings,,\na,1,x,0,login,,\na,20,x,1,trip_end,5,\na,30,x,1,logout,,\na,40,x,1,login,,\na,41,x,1,long_break,720,\na,60,x,1,short_break,60,\na,119,x,1,stop,,run time reached\n')
print(cli('import').stdout)
for r in q("select r.account,r.preset,s.state,round((s.start-r.started)/60,1),round((s.end-r.started)/60,1) from runs r join stretches s on r.id=s.run_id where r.id like '%processing%' order by s.start"): print(r)
import urllib.request as u, urllib.error
def get(p,h={},d=None):
    try: r=u.urlopen(u.Request('http://127.0.0.1:8765'+p,d,h)); return r.status,r.read()
    except urllib.error.HTTPError as e: return e.code,e.read()
print(get('/')[0],get('/',{'Host':'evil.com'}),get('/api/run',{},b'{}'),get('/api/account',{'Content-Type':'text/plain'},b'{}'),get('/api/data?day=x'))
d=json.loads(get('/api/data?day=2026-12-20')[1]); print(d['history']['hours']['acc2'],d['timeline']['stretches']['acc2'][-1][2]-d['timeline']['end'])
ext=run_report.socket.gethostbyname(run_report.socket.gethostname()); 
try: print(ext,u.build_opener(u.ProxyHandler({})).open(f'http://{ext}:8765/').status)
except urllib.error.HTTPError as e: print(ext,e.code)
s.kill()
