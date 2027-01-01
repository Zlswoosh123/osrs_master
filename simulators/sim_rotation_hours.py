"""Are today's hours right when rotate.py is stopped, killed or runs into the next day? Runs the real
rotate.py with the Windows and game modules stubbed and a fake script.   python3 sim_rotation_hours.py"""
import datetime as dt, json, os, shutil, signal, subprocess, sys, time, types
from setup_paths import REPO as R, TEMP
T=TEMP+'/rotation_hours'; PY=sys.executable
shutil.rmtree(T,ignore_errors=True); os.makedirs(T+'/logs')
for f in ('rotate.py','rotation_link.py','run_report.py','shared_presets.py','blackout.py','end_run.py'): shutil.copy(f'{R}/{f}',T)
def w(p,t): open(f'{T}/{p}','w').write(t)
w('blackout.json','{"exempt":["fox","owl"]}')
STUBS='''
import sys, types
for m in 'cv2 numpy win32con win32gui pyautogui'.split(): sys.modules[m]=types.ModuleType(m)
sys.modules['win32gui'].IsWindow=lambda h:True; sys.modules['pyautogui'].keyUp=lambda k:None; sys.modules['pyautogui'].mouseUp=lambda:None
import rotate as r
r.runelite_windows=lambda:[1,2]; r.identify=lambda n:{'fox':1,'owl':2}; r.to_login_screen=lambda h:'login'
r.which_account=lambda n:n[0]; r.bring_to_front=lambda h,o=():None; r.logged_out=lambda h:True
r.GAP_SECONDS=(30,30); r.SAVE_HOURS_EVERY=.2
'''
w('go.py',STUBS+'r.run()\n')
w('bot.py','import os,time\nopen("pid","w").write(str(os.getpid()))\ntime.sleep(float(open("secs").read()))\nopen(f"logs/bot_{time.time()}.csv","w").write("time,elapsed_min,script,trip,event,value,detail\\na,0,x,1,stop,,run time reached\\n")\n')
json.dump({'accounts':[{'name':n,'script':'bot.py','preset':'p'} for n in('fox','owl')],'daily_hours':8},open(T+'/rotation.json','w'))
sys.path.insert(0,T); import blackout as B
def state(): return json.load(open(T+'/rotation_state.json'))
def secs(n): return state()['hours'].get(n,0)*3600
def fresh(**h): json.dump({'period':B.period().isoformat(),'hours':{'fox':0,'owl':0,**h},'benched':{},'next':0},open(T+'/rotation_state.json','w'))
k=0
def ok(what,cond,note=''):
    global k; k+=1; print('ok  ' if cond else 'FAIL',what,note,flush=True)
    if not cond: print(open(T+'/out.txt').read()[-2000:]); sys.exit(1)
def go(wait,how=None,script=60):
    w('secs',str(script)); p=subprocess.Popen([PY,'-u','go.py'],cwd=T,stdout=open(T+'/out.txt','w'),stderr=subprocess.STDOUT,start_new_session=True)
    while 'Session:' not in open(T+'/out.txt').read(): time.sleep(.02)
    time.sleep(wait)
    if how: (os.killpg(p.pid,how) if how==signal.SIGINT else p.send_signal(how)); p.wait()      # Ctrl+C reaches the script too
    return p
def end_bot():
    try: os.kill(int(open(T+'/pid').read()),signal.SIGKILL)
    except OSError: pass
fresh(fox=2); go(2,signal.SIGKILL); end_bot(); a=secs('fox')-7200
ok('killed halfway: hours kept, on top of the earlier ones',1.6<a<2.4,f'{a:.2f}s of 2')
go(1.5,signal.SIGKILL); end_bot(); ok('after a restart it goes on from there',1.1<secs('owl')<1.9 and abs(secs('fox')-7200-a)<.01)
fresh(); go(1.5,signal.SIGINT); end_bot(); ok('Ctrl+C: counted to the end',1.4<secs('fox')<2,f"{secs('fox'):.2f}s of 1.5")
fresh(fox=1); p=go(3,script=2); b=secs('fox')-3600; time.sleep(1); ok('normal end: counted once, then it stops counting',1.9<b<2.6 and secs('fox')-3600==b and not state()['benched'],f'{b:.2f}s of 2')
said=[l for l in open(T+'/out.txt') if 'fox done after' in l]; p.kill(); ok('session log still says the whole session',len(said)==1 and 'run time reached' in said[0])
fresh(); s=state(); s['hours']['fox']=7.75; json.dump(s,open(T+'/rotation_state.json','w')); p=go(.5,signal.SIGKILL,2); end_bot(); ok('time left counts from the saved hours','up to 0.2h left' in open(T+'/out.txt').read())
# ---- in this process: a new day, reset, a locked file
os.chdir(T); exec(STUBS)
END=dt.datetime(2026,3,2)+dt.timedelta(minutes=B.END); clock=[END-dt.timedelta(minutes=1)]; B.now=lambda:clock[0]
class Date(dt.date): today=classmethod(lambda c:clock[0].date())
r.datetime=types.SimpleNamespace(date=Date)
def put(**s): json.dump(s,open('rotation_state.json','w'))
def at(day,h,m=0): clock[0]=dt.datetime(2026,3,day,h,m)
def hours(): return r.load_state(['fox'])['hours']['fox']
put(period='2026-03-01',hours={'fox':5},benched={},next=1)
at(1,23); a=hours(); at(2,0,30); b=hours(); at(2,2); ok('midnight changes nothing',a==b==hours()==5)
clock[0]=END; ok('the blackout is over: a new day',hours()==0 and r.load_state([])['next']==1)
for day,h,date,want in((2,0,'2026-03-02',2),(2,1,'2026-03-01',2),(2,15,'2026-03-02',2),(2,15,'2026-03-01',0),(2,15,'2026-02-20',0)):
    put(date=date,hours={'fox':2},benched={'owl':'x'},next=0); at(day,h); s=r.load_state(['fox'])
    ok(f'file of the older version, {date} read on the 2nd at {h}:00',s['hours']['fox']==want and 'date' not in s and bool(s['benched'])==bool(want))
    r.save_state(s); ok('   ...read again',hours()==want)
clock[0]=END-dt.timedelta(minutes=1)
json.dump({'period':'2026-03-01','hours':{'fox':5,'owl':3},'benched':{'owl':'x'},'next':1},open('rotation_state.json','w'))
with r.HoursCounter('fox'):
    time.sleep(1); before=secs('fox'); clock[0]=END; time.sleep(1)
s=state(); ok('into the next day: only the new part counts for the new day',18000.7<before<18001.3 and .9<secs('fox')<1.5 and s['period']=='2026-03-02' and s['benched']=={} and s['next']==1,f"{secs('fox'):.2f}s of 1")
with r.HoursCounter('fox'): time.sleep(.6); r.reset(True); time.sleep(.6)
ok('reset all during a session: counts from there',.4<secs('fox')<1.0,f"{secs('fox'):.2f}s of 0.6")
good=r.shared_presets.write_file; tries=[0]
def flaky(p,d):
    tries[0]+=1
    if tries[0]%3: raise PermissionError('locked')
    good(p,d)
r.shared_presets.write_file=flaky; x=secs('fox')
with r.HoursCounter('fox'): time.sleep(1.5)
ok('file locked for a moment: nothing lost',1.4<secs('fox')-x<2.2,f"{secs('fox')-x:.2f}s of 1.5")
def never(p,d): raise OSError('disk full')
r.shared_presets.write_file=never; x=secs('fox'); c=r.HoursCounter('fox')
with c: time.sleep(.7); r.shared_presets.write_file=good
ok('saving failed for a while: made up for afterwards',.6<secs('fox')-x<1.1)
print(k,'checks passed')
