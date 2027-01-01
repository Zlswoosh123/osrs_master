"""End-to-end test of steering rotate.py from the dashboard: a real dashboard server and the real
rotate.py on a pretend VM (Windows/game modules stubbed, bot scripts faked, short sessions).
    python3 sim_rotation.py [keep]     keep = leave server+VM running"""
import glob, json, os, shutil, subprocess, sys, time, urllib.request, urllib.error
from setup_paths import REPO as R, TEMP
T=TEMP+'/rotation'; PY=sys.executable
shutil.rmtree(T,ignore_errors=True)
for d in ('pc','vm','vm/stubs','vm/logs'): os.makedirs(f'{T}/{d}')
for f in ('dashboard.py','dashboard.html','run_report.py','blackout.py'): shutil.copy(f'{R}/{f}',T+'/pc')
for f in ('rotate.py','rotation_link.py','run_report.py','shared_presets.py','blackout.py','end_run.py'): shutil.copy(f'{R}/{f}',T+'/vm')
def w(p,t): open(f'{T}/{p}','w').write(t)
w('vm/blackout.json','{"exempt":["fox","owl","elk"]}');            # works at any time of day
w('vm/stubs/cv2.py',''); w('vm/stubs/numpy.py',''); w('vm/stubs/win32con.py','SW_MINIMIZE=SW_RESTORE=0'); w('vm/stubs/pyautogui.py','def press(k):0\ndef keyUp(k):0\ndef mouseUp():0\nclass FailSafeException(Exception):0')
w('vm/stubs/win32gui.py','''
import os
def IsWindow(h): return not os.path.exists('missing_'+('fox','owl','elk')[h-1])
def __getattr__(n): return lambda *a:None''')
w('vm/stubs/msvcrt.py','''
import os
F=os.path.join(os.path.dirname(__file__),'enter')
def kbhit(): return os.path.exists(F)
def getwch(): os.remove(F); return '\\r'
''')
w('vm/go.py','''
import sys, subprocess; sys.path.insert(0,'stubs')
import rotate as r, rotation_link
rotation_link.EVERY_SECONDS=.5; r.GAP_SECONDS=(.3,.3); r.MISSING_WAIT=2; r.LOGOUT_WAITS=(0,.2,.2)
import os
def screen(h): return 'in_game' if os.path.exists('stuck') else 'login'
r.runelite_windows=lambda:[1,2]
r.identify=lambda n:{k:h for k,h in {'fox':1,'owl':2,'elk':3}.items() if not os.path.exists('missing_'+k)}
r.to_login_screen=screen
r.which_account=lambda n:n[0]
r.bring_to_front=lambda h,o=():print('FRONT',h,flush=True)
try: r.run()
finally: r.doing('stopped'); r.LINK.close()
''')
fake='''
import os,time,sys
n=os.path.basename(__file__)[:-3]; f=open(f"logs/{n}_{time.time()}.csv","w"); time.sleep(2)
why=open("why").read() if os.path.exists("why") else "run time reached"
f.write("time,elapsed_min,script,trip,event,value,detail\\na,0,x,1,stop,,"+why+"\\n"); f.close()
'''
for n in ('AIO_Crafting','salvaging','AIO_Magic'): w(f'vm/{n}.py',fake)
json.dump({'presets':{'gems':{},'bows <b>':{}}},open(T+'/vm/presets.json','w')); json.dump({'presets':{'reef':{}}},open(T+'/vm/salvaging_presets.json','w'))
json.dump({'accounts':[{'name':'fox','script':'AIO_Crafting.py','preset':'gems'},{'name':'owl','script':'salvaging.py','preset':'reef'}],'daily_hours':8},open(T+'/vm/rotation.json','w'))
def server():
    p=subprocess.Popen([PY,T+'/pc/dashboard.py','--no-browser'],stdout=subprocess.DEVNULL); time.sleep(1.2); return p
def vm():
    return subprocess.Popen([PY,'-u','go.py'],cwd=T+'/vm',stdout=open(T+'/vm/out.txt','a'),stderr=subprocess.STDOUT)
def out(): return open(T+'/vm/out.txt').read()
def http(p,d=None,h={'Content-Type':'application/json'}):
    try: return json.loads(urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8765'+p,json.dumps(d).encode() if d is not None else None,h)).read())
    except urllib.error.HTTPError as e: return e.code
def rot(): return http('/api/data')['rotations'][0]
def acc(n): return next(a for a in rot()['accounts'] if a['name']==n)
def cfg(n): return next(a for a in json.load(open(T+'/vm/rotation.json'))['accounts'] if a['name']==n)
def order(n,a,v): return http('/api/order',{'vm':'VM1','account':n,'action':a,'value':v})
k=0
def ok(what,cond,wait=15):
    global k; k+=1; t=time.time()
    while True:
        try: good=cond()
        except Exception as e: good=False; err=e
        if good or time.time()-t>wait: break
        time.sleep(.1)
    print('ok  ' if good else 'FAIL',what,flush=True)
    if not good: print(out()[-3000:],http('/api/data')['rotations']); V.kill(); S.kill(); os._exit(1)
S=server(); key=json.load(open(T+'/pc/dashboard.json'))['key']
subprocess.run([PY,'run_report.py','setup','127.0.0.1',key,'--vm','VM1'],cwd=T+'/vm',check=True,stdout=subprocess.DEVNULL)
open(T+'/vm/out.txt','w'); V=vm()
ok('page shows the rotation',lambda:rot()['running'] and rot()['doing']['what']=='playing' and rot()['doing']['account']=='fox')
order('fox','job',{'script':'salvaging.py','preset':'reef'}); ok('switch waits, then VM has it',lambda:cfg('fox')['script']=='salvaging.py' and not acc('fox')['waiting'])
ok('running session not touched',lambda:rot()['doing']['script']=='AIO_Crafting.py',.1)
ok('next turn runs the new script',lambda:'Session: fox - salvaging.py "reef"' in out())
order('owl','hold',True); ok('hold reaches VM',lambda:cfg('owl')['hold'] is True)
ok('rotation waits at owl',lambda:rot()['doing']['what']=='hold' and rot()['doing']['account']=='owl')
n=out().count('Session:'); time.sleep(4); ok('nothing runs meanwhile, client in front',lambda:out().count('Session:')==n and 'FRONT 2' in out()[out().rindex('done after'):],.1)
order('owl','job',{'script':'AIO_Crafting.py','preset':'bows <b>'}); order('owl','hold',False)
ok('released: owl plays right away with the new preset',lambda:out().split('no longer on hold - going on')[1].split('Session: ')[1].startswith('owl - AIO_Crafting.py "bows <b>"'))
order('fox','hold',True); ok('fox held',lambda:rot()['doing']['what']=='hold'); open(T+'/vm/stubs/enter','w')
ok('Enter releases',lambda:not cfg('fox')['hold'] and rot()['doing']['what']=='playing' and not acc('fox')['hold'])
order('fox','job',{'script':'AIO_Magic.py','preset':'nope'}); ok('missing preset is explained',lambda:'no preset "nope"' in (acc('fox')['note'] or '') and cfg('fox')['script']=='salvaging.py')
import hmac,hashlib
b=json.dumps({'script':'alch_presets.json','name':'Shared alch','settings':{'x':1},'base':None,'force':False,'vm':'VM2'}).encode()
urllib.request.urlopen(urllib.request.Request('http://127.0.0.1:8765/api/presets/save',b,{'X-Signature':hmac.new(key.encode(),b,hashlib.sha256).hexdigest()}))
ok('preset shared by another VM is offered',lambda:['AIO_Magic.py',['Shared alch']] in rot()['jobs'])
order('fox','job',{'script':'alch.py','preset':'Shared alch'}); ok('...and fetched when picked',lambda:cfg('fox')['script']=='AIO_Magic.py' and 'Shared alch' in open(T+'/vm/alch_presets.json').read() and not acc('fox')['note'])
w('vm/why','no more supplies'); ok('both sit out, rotation idles',lambda:all(acc(n)['benched']=='no more supplies' for n in('fox','owl')) and rot()['doing']['what']=='done_today')
os.remove(T+'/vm/why'); order('owl','again',True); ok('play again',lambda:rot()['doing']['account']=='owl' and acc('owl')['benched'] is None)
ok('owl alone is back',lambda:rot()['doing']['what'] in('playing','between') and acc('fox')['benched'],.1)
order('fox','job',{'script':'AIO_Crafting.py','preset':'gems'}); ok('a new script brings fox back',lambda:rot()['doing']['account']=='fox')
S.kill(); S.wait(); n=out().count('Session:'); ok('main PC off: goes on',lambda:out().count('Session:')>=n+2 and 'cannot steer' in out())
S=server(); ok('main PC back',lambda:'reachable again' in out() and rot()['running'])
c=json.load(open(T+'/vm/rotation.json')); c['accounts'].append({'name':'elk','script':'salvaging.py','preset':'reef'}); json.dump(c,open(T+'/vm/rotation.json','w')); ok('hand edit while running counts',lambda:'Session: elk' in out())
w('vm/why','stopped by you'); ok('stop ends it, page knows',lambda:V.poll()==0 and not rot()['running']); os.remove(T+'/vm/why')
order('fox','hold',True); order('fox','hold',False); order('fox','hold',True); order('owl','hold',True); order('elk','hold',True)
ok('newest order wins',lambda:acc('fox')['waiting']=={'hold':True},.1)
open(T+'/vm/out.txt','w'); V=vm(); ok('changes made while off count before the first turn',lambda:rot()['doing']['what']=='hold' and 'Session:' not in out())
ok('bad orders refused',lambda:order('nobody','hold',True)==400 and order('fox','rm',1)==400 and http('/api/rotation',{})==403 and http('/api/order',{},{'Content-Type':'text/plain'})==403,.1)
V.kill(); V.wait()
# a client that is gone for a moment, one that stays gone, a popup nobody answers or that you stop at, a logout that fails
os.remove(T+'/vm/rotation_state.json'); json.dump({'accounts':[{'name':n,'script':'salvaging.py','preset':'reef'} for n in ('fox','owl','elk')],'daily_hours':8},open(T+'/vm/rotation.json','w'))
S.kill(); S.wait(); shutil.rmtree(T+'/pc'); os.makedirs(T+'/pc'); [shutil.copy(f'{R}/{f}',T+'/pc') for f in ('dashboard.py','dashboard.html','run_report.py','blackout.py')]; S=server()
json.dump({**json.load(open(T+'/vm/run_report.json')),'key':json.load(open(T+'/pc/dashboard.json'))['key']},open(T+'/vm/run_report.json','w'))
# ---- End run: a script that would go on for a minute
long='''
import os,sys,time; sys.path.insert(0,'.')
import end_run; end_run.watch()
f=open(f"logs/{os.path.basename(__file__)[:-3]}_{time.time()}.csv","w"); why='run time reached'
def rest(s):
    for _ in range(int(s*10)): time.sleep(.1)
try:
    if os.path.exists('deaf'):
        while True:
            try: rest(60)
            except KeyboardInterrupt: print('deaf',flush=True)
    if os.path.exists('swallow'):
        try: rest(60)
        except KeyboardInterrupt: print('swallowed',flush=True)
    rest(60)
except KeyboardInterrupt: why=end_run.reason()
finally:
    end_run.stopping(); rest(.7); print('script logged out',flush=True)
    f.write("time,elapsed_min,script,trip,event,value,detail\\na,0,x,1,stop,,"+why+"\\n"); f.close()
'''
for n in ('AIO_Crafting','salvaging','AIO_Magic'): w(f'vm/{n}.py',long)
w('vm/go2.py',open(T+'/vm/go.py').read().replace('r.MISSING_WAIT=2','r.END_PATIENCE=8'))
def end(n,rest,run=None): return order(n,'end',{'run':run or rot()['doing']['run'],'rest':rest})
def plays(n): return lambda:rot()['doing']['what']=='playing' and rot()['doing']['account']==n
os.remove(T+'/vm/rotation_state.json') if os.path.exists(T+'/vm/rotation_state.json') else None
w('vm/end_run_request',''); open(T+'/vm/out.txt','w'); GO,V=V,subprocess.Popen([PY,'-u','go2.py'],cwd=T+'/vm',stdout=open(T+'/vm/out.txt','a'),stderr=subprocess.STDOUT)
ok('end run: fox plays, an old request does not count',plays('fox')); time.sleep(2); ok('...still',lambda:plays('fox')() and 'End run pressed' not in out(),.1)
first=rot()['doing']['run']; ok('page sends it',lambda:end('fox',False)=={},.1)
ok('fox is ended, logs out itself, owl follows',lambda:plays('owl')() and 'script logged out' in out() and 'fox done after' in out() and 'ended from the dashboard' in out())
ok('fox may play again, nobody stopped the rotation',lambda:not acc('fox')['benched'] and V.poll() is None,.1)
end('owl',False,first); ok('a late order does not hit the next run',lambda:'ended already' in (acc('owl')['note'] or '') and plays('owl')())
end('fox',False); ok('nor one for somebody else',lambda:'ended already' in (acc('fox')['note'] or '') and plays('owl')())
w('vm/swallow',''); end('owl',True); ok('done for today',lambda:acc('owl')['benched']=='ended from the dashboard' and rot()['doing']['account']=='elk' and plays('elk')())
end('elk',False); ok('an interrupt that gets lost is repeated',lambda:'swallowed' in out() and plays('fox')(),20); os.remove(T+'/vm/swallow')
w('vm/deaf',''); end('fox',False); ok('elk is next',plays('elk'),25); end('elk',False)
ok('a script that will not listen is killed, page says it is ending',lambda:rot()['doing']['what']=='ending'); ok('...and the next one plays',plays('fox'),25); os.remove(T+'/vm/deaf')
ok('request file is gone',lambda:not os.path.exists(T+'/vm/end_run_request'),.1)
V.kill(); V.wait(); subprocess.run(['pkill','-f','^'+PY+' (AIO_Crafting|salvaging|AIO_Magic).py$'])
for n in ('AIO_Crafting','salvaging','AIO_Magic'): w(f'vm/{n}.py',fake)
os.remove(T+'/vm/rotation_state.json')
w('vm/missing_owl',''); open(T+'/vm/out.txt','w'); V=vm()
ok('missing client: the others play on',lambda:'No client found for owl - trying again' in out() and 'Session: elk' in out())
os.remove(T+'/vm/missing_owl'); ok('...and it plays once it is back',lambda:'Session: owl' in out(),25)
w('vm/missing_owl',''); ok('missing three times: skipped today',lambda:acc('owl')['benched']=='client not found',40)
w('vm/why','stopped at the walking popup'); n=out().count('Session: fox'); ok('stopping at a popup does not bench',lambda:out().count('Session: fox')>=n+3 and not acc('fox')['benched'],30)
w('vm/why','nobody answered the walking popup for 15 min'); ok('a popup nobody answered does',lambda:'nobody answered' in (acc('fox')['benched'] or ''),20)
os.remove(T+'/vm/why'); os.remove(T+'/vm/missing_owl'); order('owl','again',True); ok('owl plays again',lambda:rot()['doing']['account']=='owl' and rot()['doing']['what']=='playing')
w('vm/stuck',''); ok('logout fails: the rotation ends',lambda:V.poll()==0 and "can't be logged out" in out())
# ---- an error in the rotation itself, a script that hangs, one that can't start
V.wait(); [os.remove(T+'/vm/'+f) for f in ('stuck','rotation_state.json')]
go=open(T+'/vm/go.py').read().replace('r.LOGOUT_WAITS=','r.ERROR_WAITS=(.02,.02,.02); r.SILENT_MINUTES=.1; r.SILENT_EVERY=1; r.LOGOUT_WAITS=').replace("def screen(h): return","def screen(h):\n    print('OFFLINE?',h,flush=True)\n    if os.path.exists('broken'): raise OSError('screen grab failed')\n    return")
w('vm/go3.py',go); open(T+'/vm/out.txt','w'); V=subprocess.Popen([PY,'-u','go3.py'],cwd=T+'/vm',stdout=open(T+'/vm/out.txt','a'),stderr=subprocess.STDOUT)
ok('plays',lambda:rot()['doing']['what']=='playing'); w('vm/broken',''); ok('an error after a session: says so, waits',lambda:'Something went wrong in the rotation itself' in out()); n=out().count('Session:')
os.remove(T+'/vm/broken'); ok('...then goes on',lambda:out().count('Session:')>n and V.poll() is None)
ok('...after getting that account offline first',lambda:'OFFLINE?' in out()[out().rindex('went wrong'):].split('Session:')[0],.1)
hang=fake.replace('time.sleep(2)','f.write("time,elapsed_min,script,trip,event,value,detail\\na,0,x,1,start,,\\n"); f.flush(); time.sleep(600)')
for n in ('AIO_Crafting','salvaging','AIO_Magic'): w(f'vm/{n}.py',hang)
ok('a script that hangs is stopped and the next account plays',lambda:'the script hung' in out() and out()[out().index('the script hung'):].count('Session:')>=1,40)
ok('...and that account sits out',lambda:any('hung' in (a['benched'] or '') for a in rot()['accounts']),.1)
for n in ('AIO_Crafting','salvaging','AIO_Magic'): w(f'vm/{n}.py',hang.replace('start,,','pause,,'))
n=out().count('Session:'); ok('a new session',lambda:out().count('Session:')>n,20); m=out().count('the script hung'); time.sleep(9); ok('paused by you is not hanging',lambda:out().count('the script hung')==m and rot()['doing']['what']=='playing',.1)
V.kill(); V.wait(); subprocess.run(['pkill','-f','^'+PY+' (AIO_Crafting|salvaging|AIO_Magic).py$']); os.remove(T+'/vm/rotation_state.json')
for n in ('AIO_Crafting','salvaging','AIO_Magic'): w(f'vm/{n}.py','import os,sys\nopen(os.environ["OSRS_WHY_FILE"],"w").write("routine x: step 2: no preset y")\nsys.exit(2)')
open(T+'/vm/out.txt','w'); V=subprocess.Popen([PY,'-u','go3.py'],cwd=T+'/vm',stdout=open(T+'/vm/out.txt','a'),stderr=subprocess.STDOUT)
ok("a preset that can't be used: the page says why",lambda:all(a['benched']=='routine x: step 2: no preset y' for a in rot()['accounts'])); V.kill(); V.wait()
for n in ('AIO_Crafting','salvaging','AIO_Magic'): w(f'vm/{n}.py',fake)
os.remove(T+'/vm/rotation_state.json'); w('vm/broken',''); open(T+'/vm/out.txt','w'); V=subprocess.Popen([PY,'-u','go3.py'],cwd=T+'/vm',stdout=open(T+'/vm/out.txt','a'),stderr=subprocess.STDOUT)
ok('errors all the time: the rotation ends',lambda:V.poll() is not None and 'Too many errors in a row' in out() and not rot()['running'],40)
print(k,'checks passed')
if 'keep' in sys.argv: print('server',S.pid,'vm',V.pid); os._exit(0)
V.kill(); S.kill()
