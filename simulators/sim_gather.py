"""Fishing in AIO_Gathering.py and as a routine step, on top of sim_routine.py. Resume in the walking popup
moves the account between the GE and the river.
  xvfb-run -a python3 sim_gather.py <routine|gather> <scenario> <seed> <hours>
routine: normal logout nofeathers fewfeathers early(Resume before arriving) stopwalk clash noanswer (nobody at the popup) | gather: normal logout
total bank banklogout (KICK=0.02: chance per click)"""
import sys, os, json
MODE,SCEN,SEED,HOURS=sys.argv[1],sys.argv[2],int(sys.argv[3]),float(sys.argv[4])
src=open(os.path.join(os.path.dirname(os.path.abspath(__file__)),'sim_routine.py')).read()
a,rest=src.split('g=G(SEED',1); tail=rest.split('\n',1)[1]
argv=sys.argv; sys.argv=[argv[0],'routine','base',argv[3],argv[4]]
exec(compile(a,'sim_routine.py','exec'),globals()); sys.argv=argv; MODE,SCEN=argv[1],argv[2]
TABS[8]=['rod','feather']
fish=dict(resource_color='BLUE',keep_slots='0,1',full_action='Drop',run_hours=H,total_items='')
if 'bank' in SCEN: fish.update(full_action='Bank nearby',banker_color='PINK')
if SCEN=='total': fish['total_items']='100'
if SCEN=='clash': fish['resource_color']='PINK'
json.dump({'presets':{'fly':fish}},open(R+'/gathering_presets.json','w'))
steps=[dict(preset='Processing: cook',tab='Tab 1',minutes='10',count=''),
       dict(preset='Gathering: fly',tab='',minutes='20-30',count='',tool_slots='0, 1 all',tool_tab='Tab 7'),
       dict(preset='Crafting: craft',tab='Main tab',minutes='',count='100')]
TABS.clear(); TABS.update({1:['A','B'],2:['raw'],8:['rod','feather']})
json.dump({'presets':{'r':dict(steps=steps,run_hours=H,short_break_every='4-12',short_break_length='20-150',long_break_every='45-100',long_break_length='5-13')}},open(R+'/routine_presets.json','w'))
os.environ['OSRS_PRESET']='r' if MODE=='routine' else 'fly'
class F(G):
    script='routine' if MODE=='routine' else 'AIO_Gathering'
    def setup(s):
        super().setup(); s.spr.update(rod=dot((60,90,120)),feather=dot((240,240,230)),trout=dot((150,120,90)))
        s.place='ge' if MODE=='routine' else 'river'; s.nf=0; s.stock['rod']=1; s.stock['feather']={'nofeathers':0,'fewfeathers':60}.get(SCEN,5000)
        if MODE!='routine': s.inv={0:'rod',1:'feather'}; s.nf=5000; s.locked=(0,1)
        s.shift=False; s.spot=0; s.fishing=False; s.fj=0; s.stopped=False; s.kick=float(os.environ.get('KICK','0.004')) if 'logout' in SCEN else 0
        s.walks=0
    def on_logout(s): super().on_logout(); s.fishing=False; s.fj+=1; s.stopped=False
    def spots(s):
        if s.place=='ge': return super().spots()
        x,y=[(200,300),(420,250),(300,480)][s.spot]; return [('fish','BLUE',x,y,x+36,y+36)]+([('bank','PINK',90,560,150,620)] if 'bank' in SCEN else [])
    def paint_key(s): return super().paint_key()+(s.place,s.spot,s.fishing,s.stopped)
    def paint(s,d):
        if s.place=='river' and (s.fishing or s.stopped):
            for i in range(8): d[60:69,20+i*8:24+i*8]=(0,255,0) if s.fishing else (0,0,255)
    def on_spot(s,n):
        if n!='fish': return super().on_spot(n)
        s.dialog=False; s.fj+=1; j=s.fj; at=s.spot
        def start():
            if s.fj!=j or s.spot!=at or 'feather' not in s.inv.values() or 'rod' not in s.inv.values(): return
            s.fishing=True; s.stopped=False; s.after(5,one)
        def one():
            if s.fj!=j or not s.fishing or not s.logged: return
            def stop(): s.fishing=False; s.stopped=True
            if len(s.inv)>=28: return stop()
            s.fill('trout',1); s.st['caught']+=1; s.nf-=1
            if s.nf<=0: s.inv={k:v for k,v in s.inv.items() if v!='feather'}; s.st['feathers used up']+=1; print('SIM feathers gone',s.stock['feather'],dict(s.st)); return stop()
            if s.rng.random()<.02: s.dialog=True; s.st['level-ups']+=1; return stop()
            if s.rng.random()<.08: s.spot=(s.spot+1)%3; return stop()
            s.after(5,one)
        s.after(2,start)
    def on_slot(s,i):
        k=s.inv.get(i)
        if s.shift and not s.bank:
            if k is None: return
            if k!='trout': s.bad['dropped '+k]+=1
            del s.inv[i]; s.st['dropped']+=1; return
        super().on_slot(i)
    def on_bank_slot(s,i):
        t=TABS[s.tabsel]
        if i<len(t) and t[i]=='feather':
            if s.stock['feather']<=0: return
            n=s.stock['feather'] if s.q=='All' else 1; s.stock['feather']-=n; s.nf+=n
            if 'feather' not in s.inv.values(): s.fill('feather',1)
            if n==1: s.bad['took one feather']+=1
            return
        super().on_bank_slot(i)
    def on_deposit(s):
        if 'trout' in s.inv.values(): s.st['fish banked']+=list(s.inv.values()).count('trout')
        for i,k in list(s.inv.items()):
            if k=='feather' and i not in s.locked: del s.inv[i]; s.stock['feather']+=s.nf; s.nf=0
        super().on_deposit()
    def press(s,k,**kw):
        if k=='shift': s.shift=True; return
        super().press(k,**kw)
g=F(SEED,MODE+'_'+SCEN,HOURS)
asked=[0]
def confirm(text='',title='',buttons=(),timeout=None):
    if SCEN=='noanswer': clock[0]+=(timeout or 0)/1000; g.st['popups']+=1; return 'Timeout'
    g.st['popups']+=1; asked[0]+=1; clock[0]+=60; g.tick()
    if SCEN=='stopwalk' and asked[0]==2: return 'Stop'
    if SCEN=='early' and asked[0]%2: return 'Resume'
    if g.bank: g.bad['bank open while walking']+=1
    to='river' if 'gathering' in text else 'ge'
    if to==g.place: g.bad['asked to walk to where it is']+=1
    if to=='river' and list(g.inv.values())[:3]!=['rod','feather'] : g.bad['left without tools '+str(g.inv)]+=1
    if to=='ge' and 'trout' in g.inv.values(): g.st['walked home with fish']+=1
    g.fishing=False; g.fj+=1; g.job+=1; g.place=to; g.walks+=1; return 'Resume'
def patched_go():
    real_go=runpy.run_path
    def rp(*a,**k):
        import pyautogui as p; p.confirm=confirm
        kd=p.keyDown; p.keyUp=lambda k='',**_: setattr(g,'shift',False) if k=='shift' else None
        p.write=lambda *a,**k:None; g.f2.pyautogui=p; return real_go(*a,**k)
    runpy.run_path=rp
right_src=tail.split('g.go()')[0]; exec(compile(right_src,'sim_routine.py','exec'),globals()); patched_go(); g.go()
print('   ends with',g.inv.get(0),g.inv.get(1),'at',g.place,'walks',g.walks,'made',{k:v for k,v in g.st.items() if 'made' in k})

print('   script counted',g.f2.PROGRESS.made)
