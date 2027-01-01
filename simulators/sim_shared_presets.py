"""End-to-end test of shared presets: a real dashboard server and three "VMs" (copies of the repo).
Needs tkinter and a display: xvfb-run python3 sim_shared_presets.py"""
import glob, importlib.util, json, os, shutil, sqlite3, subprocess, sys, time
from setup_paths import REPO as R, TEMP
T=TEMP+'/presets'; PY=sys.executable
shutil.rmtree(T,ignore_errors=True)
for d in ('pc','vm1','vm2','vm3'):
    os.makedirs(f'{T}/{d}')
    for f in glob.glob(R+'/*_box.py')+[R+'/'+n for n in ('ui_common.py','shared_presets.py','run_report.py','dashboard.py','dashboard.html','blackout.py')]: shutil.copy(f,f'{T}/{d}')
def server(where='pc'):
    p=subprocess.Popen([PY,f'{T}/{where}/dashboard.py','--no-browser'],stdout=subprocess.DEVNULL); time.sleep(1.2); return p
F='processing_presets.json'
def put(vm,p,**k): json.dump({'presets':p,'last_used':'',**k},open(f'{T}/{vm}/{F}','w'))
def get(vm): return json.load(open(f'{T}/{vm}/{F}'))
def P(vm): return get(vm)['presets']
def py(vm,code):
    r=subprocess.run([PY,'-c','import shared_presets as s\nF=%r\n'%f'{T}/{vm}/{F}'+code],cwd=f'{T}/{vm}',capture_output=True,text=True)
    assert r.returncode==0,r.stderr
    return r.stdout.strip()
def sync(vm): return py(vm,'print(s.sync(F))')
n=0
def ok(what,cond):
    global n; n+=1; print('ok  ' if cond else 'FAIL',what)
    if not cond: print({v:get(v) for v in("vm1","vm2","vm3") if os.path.exists(f"{T}/{v}/{F}")}); S.kill(); os._exit(1)
S=server(); key=json.load(open(T+'/pc/dashboard.json'))['key']
put('vm1',{'GE Cooking':{'t':1},'own':{'t':9}}); before=get('vm1')
ok('not set up: untouched, says why','not linked' in sync('vm1') and get('vm1')==before)
for v in ('vm1','vm2','vm3'): print(subprocess.run([PY,'run_report.py','setup','127.0.0.1:9,127.0.0.1',key,'--vm',v],cwd=f'{T}/{v}',capture_output=True,text=True).stdout.split('\n')[0])
ok('nothing shared yet: file unchanged',sync('vm1')=='None' and get('vm1')==before)
ok('share',py('vm1','print(s.share(F,"GE Cooking"))')=='True')
ok('new VM gets it, own presets not shared',sync('vm2')=='None' and P('vm2')=={'GE Cooking':{'t':1}})
put('vm3',{'GE Cooking':{'t':3}},last_used='GE Cooking') if False else json.dump({'presets':{'GE Cooking':{'t':3}},'last_used':'GE Cooking'},open(f'{T}/vm3/{F}','w'))
sync('vm3'); ok('name clash keeps both',P('vm3')=={'GE Cooking':{'t':3},'GE Cooking (all VMs)':{'t':1}} and get('vm3')['last_used']=='GE Cooking')
b=get('vm3'); sync('vm3'); ok('syncing again changes nothing',get('vm3')==b)
ok('edit online',py('vm2','print(s.save(F,"GE Cooking",{"t":2}))')=='None'); sync('vm1'); sync('vm3')
ok('edit reaches others',P('vm1')=={'GE Cooking':{'t':2},'own':{'t':9}} and P('vm3')['GE Cooking (all VMs)']=={'t':2})
ok('clashing share is refused',py('vm3','print(s.share(F,"GE Cooking"))')=='False')
ok('forced share replaces',py('vm3','print(s.share(F,"GE Cooking",force=True))')=='True' and P('vm3')=={'GE Cooking':{'t':3}})
sync('vm1'); sync('vm2'); ok('replacement arrives',P('vm1')['GE Cooking']=={'t':3}==P('vm2')['GE Cooking'])
S.kill(); S.wait()
t=time.time(); ok('PC off: reason, presets still there',"reached" in sync('vm1') and P('vm1')['GE Cooking']=={'t':3}); print('   took %.1fs'%(time.time()-t))
ok('PC off: edit kept',"reached" in py('vm1','print(s.save(F,"GE Cooking",{"t":4}))') and P('vm1')['GE Cooking']=={'t':4})
py('vm2','s.save(F,"GE Cooking",{"t":5})')
ok('PC off: delete refused','Unavailable' in py('vm1','try: s.unshare(F,"GE Cooking",False)\nexcept s.Unavailable: print("Unavailable")') and 'GE Cooking' in P('vm1'))
S=server(); sync('vm1'); sync('vm3'); ok('waiting edit goes out',P('vm3')['GE Cooking']=={'t':4})
sync('vm2'); ok('both edited while off: both survive',P('vm2')=={'GE Cooking':{'t':4},'GE Cooking (vm2)':{'t':5}})
b=get('vm2'); sync('vm2'); ok('stable afterwards',get('vm2')==b)
S.kill(); S.wait(); db=sqlite3.connect(T+'/pc/dashboard.db'); db.execute('DELETE FROM shared_presets'); db.commit(); db.close(); S=server()
sync('vm1'); sync('vm2'); ok('PC lost its data: refilled from VMs',P('vm1')['GE Cooking']==P('vm2')['GE Cooking']=={'t':4})
py('vm1','s.unshare(F,"GE Cooking",True)'); sync('vm2'); ok('stop sharing',P('vm1')['GE Cooking']=={'t':4} and P('vm2')=={'GE Cooking (vm2)':{'t':5}})
sync('vm1'); ok('kept local copy stays',P('vm1')=={'GE Cooking':{'t':4},'own':{'t':9}} and get('vm1')['shared']=={})
py('vm1','s.share(F,"GE Cooking")'); sync('vm2'); ok('share again after delete',P('vm2')['GE Cooking']=={'t':4})
open(f'{T}/vm3/{F}','w').write('{broken'); r=sync('vm3'); ok('damaged file left alone','failed' in r and open(f'{T}/vm3/{F}').read()=='{broken'); os.remove(f'{T}/vm3/{F}')
def wrongkey():
    p=f'{T}/vm3/run_report.json'; o=open(p).read(); open(p,'w').write(o.replace(key,'nope')); r=sync('vm3'); open(p,'w').write(o); return r
ok('wrong key refused','wrong key' in wrongkey())
S.kill(); S.wait()
old=subprocess.run(['git','-C',os.path.dirname(os.path.abspath(__file__)),'show','8421a05:dashboard.py'],capture_output=True,text=True).stdout
if old:                               # not in a shallow clone
    os.makedirs(T+'/old'); [shutil.copy(f'{T}/pc/{f}',T+'/old') for f in('run_report.py','dashboard.html','dashboard.json')]; open(T+'/old/dashboard.py','w').write(old)
    S=server('old'); ok('old dashboard explained','older version' in sync('vm1')); S.kill(); S.wait()
# --- the real windows, driven through their widgets
S=server()
code='''
import sys,os,json,tkinter as tk
from tkinter import messagebox,simpledialog,ttk
mod,act=sys.argv[1:3]; said=[]
for f in ('showerror','showwarning'): setattr(messagebox,f,lambda t,m,**k:said.append(t))
messagebox.askyesno=lambda t,m,**k:(said.append(t),True)[1]
simpledialog.askstring=lambda *a,**k:'Win'
def walk(w):
    yield w
    for c in w.winfo_children(): yield from walk(c)
def loop(win,*a):
    win.update(); W=list(walk(win)); b={w['text']:w for w in W if isinstance(w,(ttk.Button,ttk.Checkbutton))}
    box=[w for w in W if isinstance(w,ttk.Combobox)][0]; tick=b['Share with all VMs']
    print('values',box['values'],'tick',tick.instate(['selected']),'off',tick.instate(['disabled']))
    if act=='save':
        if mod=='alch_box': next(w for t,w in b.items() if t.startswith('Take everything')).invoke()     # off: no bank slots to fill in
        for w in W:
            if type(w) is ttk.Entry and not w.get() and str(w['state'])=='normal' and FILL(w): w.insert(0,'10')
        b['Save...'].invoke(); tick.invoke()
        win.update(); print('after',box.get(),tick.instate(['selected']))
        if len(sys.argv)>3: os.system('import -window root '+sys.argv[3])
    if act=='pick':
        box.set('Win'); box.event_generate('<<ComboboxSelected>>'); win.update(); print('picked',tick.instate(['selected']))
    if act=='delete':
        box.set('Win'); box.event_generate('<<ComboboxSelected>>'); win.update(); b['Delete'].invoke(); print('left',box['values'])
    print('said',said)
    if act=='delete': win.destroy()
    else: b['Start'].invoke()
FILL=lambda w: mod!='gathering_box' and (mod=='message_box' and False or w.winfo_toplevel().focus_lastfor() is w)
tk.Tk.mainloop=tk.Misc.mainloop=loop
m=__import__(mod); s=m.ask() if hasattr(m,'ask') else m.settings; print('RESULT',len(s))
'''
def win(vm,mod,act,*a,env={}):
    r=subprocess.run([PY,'-c',code,mod,act,*a],cwd=f'{T}/{vm}',capture_output=True,text=True,env={**os.environ,**env}); return r.stdout+r.stderr
for f in ('alch','gathering','gotr','herb_clean','message','salvaging','processing'):
    m=f+'_box'; a=win('vm1',m,'save',*([T+'/shot.png'] if f=='processing' else [])); b=win('vm2',m,'pick'); c=win('vm3',m,'none',env={'OSRS_PRESET':'Win'})
    good="after Win True" in a and 'RESULT' in a and 'picked True' in b and 'RESULT' in b and 'Using preset "Win"' in c and 'RESULT' in c
    if not good: print(a,b,c)
    ok(f'{m}: save+share on vm1, pick on vm2, rotation start on vm3',good)
    d=win('vm2',m,'delete'); e=win('vm1',m,'none'); ok('   delete on vm2 reaches vm1',"'Win'" not in d.split('left')[1] and "Win" not in e.split('tick')[0])
S.kill(); print(n,'checks passed')
