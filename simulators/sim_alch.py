"""Model of the spellbook/inventory for AIO_Magic.py. args: scenario spell seed stock [mode teleport lockticks]
scenarios: full runes many logout noalch warn total norunes_tele
With a curse before each alch (the mode is set by itself): curse, curse_hits (no splash gear: a guard can be
cursed once a minute), curse_nobody, curse_noxp (no XP counter), curse_runes (they run out), curse_logout,
curse_hurt (low on health), curse_drops (XP drops float over the counter), curse_Stun (that spell),
SIM_ROUTINE=1 in front: as a step of routine.py. curse_calm (guards lose interest when you teleport), curse_flat (bare ground: can't see the teleport land). A cursed guard comes after you and hits, and while it does the
game refuses curses on the others. The teleport lands a few tiles off and the camera glides there"""
import sys, os, types, random, runpy, collections, time
import numpy as np, cv2
from PIL import Image, ImageGrab
scen, spell, seed, stock = sys.argv[1], sys.argv[2], int(sys.argv[3]), int(sys.argv[4])
CURSE=scen.startswith('curse'); CSPELL='Stun' if scen=='curse_Stun' else 'Curse'
MODE='Curse + alch + teleport' if CURSE else sys.argv[5] if len(sys.argv)>5 else 'Alch'; TELE=sys.argv[6] if len(sys.argv)>6 else 'Falador' if CURSE else 'Varrock'; LOCK=float(sys.argv[7]) if len(sys.argv)>7 else 3
from setup_paths import REPO as R, ASSETS, work_folder
W=work_folder(f'alch_{scen}_{os.getpid()}')
os.chdir(W); sys.path.insert(0,R)
clock=[1.8e9]; _pc=time.perf_counter; time.perf_counter=lambda:clock[0]; time.time=lambda:clock[0]
_end=[clock[0]+float(os.environ.get('SIM_END_RUN') or 1e9)]      # like in game.py
def _sl(t):
    clock[0]+=max(t,0.0005)
    if clock[0]>_end[0]:
        import end_run; end_run._asked=True
        if not end_run._stopping.is_set(): _end[0]=1e99; raise KeyboardInterrupt
time.sleep=_sl
_lt=time.localtime; _sf=time.strftime
time.localtime=lambda t=None:_lt(clock[0] if t is None else t)
time.strftime=lambda f,t=None:_sf(f,_lt(clock[0]) if t is None else t)
def mod(n,**k):
    x=types.ModuleType(n); x.__dict__.update(k); sys.modules[n]=x; return x
class Any(types.ModuleType):
    def __getattr__(s,n):
        if n.startswith('__'): raise AttributeError(n)
        return lambda *a,**k:0
for n in ('win32gui','win32con','win32api','win32process','functions','pyautogui'): sys.modules[n]=Any(n)
mod('core',getWindow=lambda t:(0,30,865,830),printWindows=lambda:None)
rng=random.Random(seed+999); random.seed(seed); np.random.seed(seed)
CY=5 if spell=='High alch' else 3
home=11 if spell=='High alch' else 4
slots=[home]
if scen=='many': slots=[home,16,17,18]
inv={0:['rune',10**5 if scen!='runes' else 12]}
for x in slots: inv[x]=['item',1 if scen=='many' else stock]
if scen=='wrong': inv[home+1]=['rune',5]
g=dict(tab='inv',sel=False,curse=False,busy=0,logged=True,warn=0)
crunes=[40 if scen=='curse_runes' else 10**6]; xp=[15000]; hp=[30. if scen=='curse_hurt' else 500.]; hit=[0.,None]; drops=[]; pend=[None]; cool=[0.]; ctimes=[]
law=[25 if scen=='norunes_tele' else 10**6]; tl=[0.]; tt=[]; lock=[0.]
st=collections.Counter(); viol=collections.Counter(); pos=[300.,300.]
book=cv2.imread(ASSETS+'spellbook.png'); invs=cv2.imread(ASSETS+'inventory.png')
lit=cv2.imread(ASSETS+'high_alch.png')
low=book[528:548,632:652].copy()
full=book.copy(); full[577:597,789:807]=lit
dim=book.copy(); q=dim[528:548,632:652]; bg=np.array([41,53,62]); m=np.abs(q.astype(int)-bg).max(2)>14; q[m]=(q[m]*.22).astype(np.uint8)
TP={'Varrock':(684,528),'Lumbridge':(736,528),'Falador':(632,552),'Camelot':(788,552),'House':(684,552),'Ardougne':(762,576)}[TELE]
ticon=cv2.imread(R+f'/images/tele_{TELE.lower()}.png')
def withtele(b):
    b=b.copy(); a=b[TP[1]:TP[1]+20,TP[0]:TP[0]+20]
    if law[0]>0: a[:]=ticon
    else:
        a[:]=ticon; m=np.abs(ticon.astype(int)-bg).max(2)>14; a[m]=(ticon[m]*.1).astype(np.uint8)
    return b
CP={'Curse':(763,505),'Stun':(710,673)}[CSPELL]
cicon=cv2.imread(R+f'/images/curse_{CSPELL.lower()}.png')
cam=[0.,0.,clock[0]]; ground=cv2.resize(np.random.RandomState(1).randint(-16,17,(70,70)).astype(np.float32),(1400,1400),interpolation=cv2.INTER_CUBIC)[...,None]
if scen=='curse_flat': ground[:]=0
world=[0,0]; move_at=[None]        # the teleport: when you arrive, somewhere else on its landing place
guards=[] if scen=='curse_nobody' else [dict(x=rng.uniform(200,420),y=rng.uniform(250,560),weak=0.,after=0.,next=0.) for _ in range(3)]
turn=[clock[0]]; hit_at=[0.]
def gain(n): xp[0]+=n; drops.append((clock[0],n))
def tick():
    '''What the game did since the last look.'''
    while turn[0]+.6<=clock[0]:
        turn[0]+=.6; t=turn[0]
        if move_at[0] and t>=move_at[0]: move_at[0]=None; [v.update(after=0) for v in guards if scen=='curse_calm']; world[:]=[rng.choice((-56,-28,0,28,56)),rng.choice((-56,-28,0,28,56))]
        for v in guards:
            v['from']=(v['x'],v['y'])
            dx,dy=417+world[0]-v['x'],424+world[1]-v['y']
            if t<v['after'] and not g['logged']: v['after']=0
            if t<v['after']:
                if max(abs(dx),abs(dy))>40: v['x']+=max(-28,min(28,dx)); v['y']+=max(-28,min(28,dy))
                elif t>=v['next'] and (t-hit[0]>=4.8 or hit[1] is v): v['next']=t+2.4; v['after']=t+10; hit[:]=[t,v]; st['hits taken']+=1; hit_at[0]=t; hp[0]-=rng.random()<.3
            elif rng.random()<.15: v['x']=max(150,min(470,v['x']+rng.choice((-25,0,25)))); v['y']=max(220,min(590,v['y']+rng.choice((-25,0,25))))
        if scen=='curse_hurt' and rng.random()<.02 and g['logged']: hp[0]-=rng.choice((1,2)); hit_at[0]=t
        if pend[0] and t>=cool[0]:
            v=pend[0]; pend[0]=None
            if v['weak']>t: st['curse refused: weakened']+=1; continue
            if t-hit[0]<4.8 and hit[1] is not v: st['curse refused: under attack by another']+=1; continue
            v['after']=t+10
            if scen=='curse_hits' and rng.random()<.6: v['weak']=t+60
            crunes[0]-=1; cool[0]=t+3; st['curses']+=1; ctimes.append(t); gain(90 if CSPELL=='Stun' else 29)
def at(v):
    '''Where a guard is drawn: it walks a tile in a tick.'''
    k=min(1,(clock[0]-turn[0])/.6); a=v.get('from',(v['x'],v['y'])); return a[0]+(v['x']-a[0])*k-cam[0],a[1]+(v['y']-a[1])*k-cam[1]
def scene(d):
    k=(15/16)**((clock[0]-cam[2])/.02); cam[2]=clock[0]
    for i in (0,1): cam[i]=world[i]+(cam[i]-world[i])*k if abs(world[i]-cam[i])<110 else world[i]
    a,b=int(cam[0])+300,int(cam[1])+300; d[90:648,14:600]=np.clip(ground[b:b+558,a:a+586]+(70,90,80),0,255)
    if clock[0]-hit[0]<5: cv2.rectangle(d,(402,401),(431,405),(0,255,0),-1)
    for v in guards:
        x,y=map(int,at(v)); cv2.rectangle(d,(x-11,y-20),(x+11,y+20),(255,0,255),2)
    d[30:66,470:606]=(41,53,62)
    if scen!='curse_noxp': cv2.putText(d,f'{xp[0]:,}',(535,46),cv2.FONT_HERSHEY_PLAIN,.9,(255,255,255),1)
    for t,n in drops[-4:]:
        y=int(200-90*(clock[0]-t)); 
        if (34 if scen=='curse_drops' else 66)<y<200: cv2.putText(d,str(n),(555,y),cv2.FONT_HERSHEY_PLAIN,.9,(255,255,255),1)
    return d
books={}
BLANK=invs[666:698,642:676].copy()         # an empty slot
def cut(s): 
    x,y=641+42*(s%4),486+36*(s//4); return invs[y:y+32,x:x+36].copy()
SPR={'item':cut(6),'rune':cut(3),'coins':cut(8)}
for k in SPR: 
    if k!='item': SPR[k][:9]=SPR[k][9:10]
import functions2 as f2
base=invs.copy()
for s in range(28):
    x,y=641+42*(s%4),486+36*(s//4); base[y+1:y+31,x+1:x+35]=(41,53,62)
def frame():
    if not CURSE: return panel()
    tick(); return scene(panel().copy())
def panel():
    if g['tab']=='magic':
        k=(inv.get(0,[0,0])[1]>0,law[0]>0,crunes[0]>0)
        if k not in books:
            books[k]=withtele(full if k[0] else dim)
            if CURSE and k[2]: h,w=cicon.shape[:2]; books[k][CP[1]:CP[1]+h,CP[0]:CP[0]+w]=cicon
        return books[k]
    if g['tab']=='other': return book*0+60
    d=base.copy()
    for s,(k,n) in inv.items():
        x,y=641+42*(s%4),486+36*(s//4); d[y:y+32,x:x+36]=SPR[k]
        if n>1: 
            d[y:y+9,x:x+36]=(41,53,62); cv2.putText(d,str(n),(x+1,y+8),cv2.FONT_HERSHEY_PLAIN,.6,(0,255,255),1)
    return d
def shot(l,t,r,b):
    clock[0]+=0.02; d=frame()[t:b,l:r].copy()
    if not g['logged']: d[:]=0
    x,y=int(pos[0])-l,int(pos[1])-t
    for i in range(16):
        for j in range(max(1,i*10//16)):
            if 0<=y+i<d.shape[0] and 0<=x+j<d.shape[1]: d[y+i,x+j]=255 if 0<j<i*10//16-1 else 0
    return Image.fromarray(d[...,::-1])
ImageGrab.grab=lambda bbox=None,**k:shot(*map(int,bbox or(0,0,865,830)))
box=(785,809,575,599) if spell=='High alch' else (630,654,526,550)
last=[None]; gaps=[]
def click():
    if not g['logged']: g.update(logged=True,tab='other'); return
    x,y=pos
    if CURSE:
        tick()
        if g['tab']=='magic':
            on_icon=CP[0]<=x<CP[0]+cicon.shape[1] and CP[1]<=y<CP[1]+cicon.shape[0]
            if g['curse']:                                  # a spell is selected: only a target can be clicked
                g['curse']=False; v=next((v for v in guards if abs(x-at(v)[0])<=11 and abs(y-at(v)[1])<=20),None)
                if v is None:
                    st['spell put away' if on_icon else 'curse clicked on nothing']+=1
                    if not on_icon and os.environ.get('WHY'): print('MISS since tele %.2f, landing in %s, glide left %s, off by %s'%(clock[0]-tt[-1] if tt else 0,round(move_at[0]-clock[0],2) if move_at[0] else '-',[round(world[i]-cam[i]) for i in (0,1)],sorted((round(x-v['x']+cam[0]),round(y-v['y']+cam[1])) for v in guards)),file=sys.stderr)
                    return
                if clock[0]<lock[0]: st['curse ignored: teleporting']+=1; return
                pend[0]=v; return
            if on_icon:
                if crunes[0]<=0: st['curse click without runes']+=1; return
                if rng.random()<.03: st['lost click']+=1; return
                g['curse']=True; return
        if x<600 and y<648:
            st['attacked a guard by hand' if any(abs(x-at(v)[0])<=11 and abs(y-at(v)[1])<=20 for v in guards) else 'clicked the ground']+=1; return
    if g['tab']=='magic':
        if box[0]<=x<box[1] and box[2]<=y<box[3]:
            if inv.get(0,[0,0])[1]<=0: st['click without runes']+=1; return
            if rng.random()<.03: st['lost click']+=1; return
            g.update(tab='inv',sel=True)
        elif TP[0]-2<=x<TP[0]+22 and TP[1]-2<=y<TP[1]+22:
            if law[0]<=0: st['tele click without runes']+=1; return
            if clock[0]<tl[0]: st['tele click ignored']+=1; return
            law[0]-=1; st['teleports']+=1; tt.append(clock[0]); move_at[0]=clock[0]+1.8; gain(48); cut_short(); tl[0]=clock[0]+2.4; lock[0]=clock[0]+LOCK*.6
        else: viol[f'clicked other spell {int(x)},{int(y)}']+=1
        return
    if g['tab']=='inv':
        s=next((s for s in range(28) if 641+42*(s%4)<=x<677+42*(s%4) and 486+36*(s//4)<=y<518+36*(s//4)),None)
        if not g['sel']: viol['item click without spell']+=1; return
        g['sel']=False
        if s not in inv: viol['clicked empty slot']+=1; return
        if clock[0]<lock[0]: st['alch ignored after tele']+=1; return
        if clock[0]<g['busy']: viol['too early']+=1; return
        if inv[s][0]!='item': viol['alched '+inv[s][0]]+=1; return
        if 'logout' in scen and rng.random()<.03: st['kicked']+=1; g.update(logged=False); return
        if scen=='noalch': g['tab']='magic'; return
        if scen=='warn': g['warn']=1; g['pend']=s; return
        do(s)
def cut_short():
    if pend[0]: pend[0]=None; viol['curse cut short']+=1
def do(s):
    cut_short(); gain(65)
    g['tab']='magic'; g['busy']=clock[0]+CY*.6-.001
    if last[0]: gaps.append(clock[0]-last[0])
    last[0]=clock[0]; st['casts']+=1; inv[0][1]-=1; inv[s][1]-=1
    if inv[s][1]==0: del inv[s]
    c=next((k for k,v in inv.items() if v[0]=='coins'),None)
    if c is None: c=next(k for k in range(28) if k not in inv); inv[c]=['coins',0]
    inv[c][1]+=30
def press(k,**_):
    if not g['logged']: return
    if k in('escape','esc'): g['tab']='inv'
    elif k=='f6': g['tab']=None if g['tab']=='magic' else 'magic'
    elif k=='f1': g['tab']='other'
    elif k=='space' and g['warn']==1: g['warn']=2
    elif k=='1' and g['warn']==2: g['warn']=0; do(g['pend'])
def move(x,y,*a,**k): pos[:]=[x,y]; clock[0]+=k.get('duration') or .001
f2.pyautogui=mod('pyautogui',screenshot=lambda region=None:(lambda r:shot(r[0],r[1],r[0]+r[2],r[1]+r[3]))(tuple(map(int,region or(0,0,865,830)))),
 position=lambda:(int(pos[0]),int(pos[1])),moveTo=move,mouseDown=lambda **k:None,mouseUp=lambda button='left',**k:click(),press=press,
 keyDown=lambda *a,**k:None,keyUp=lambda *a,**k:None,size=lambda:(1920,1080),click=lambda *a,**k:click())
f2.ensure_client_foreground=f2.focus_game=f2.start_pause_hotkey=lambda:None; f2.client_window=lambda *a:1
f2._move_off_client=lambda:move(-500,400); f2._other_screen_point=lambda:(-500,400)
f2.in_game=lambda:g['logged']
f2.ensure_logged_in=lambda:(g['logged'] or g.update(logged=True,tab='other',sel=False)) and None
f2.LOGOUT_WHEN_DONE=CURSE; f2.LOGOUT_ON_LONG_BREAK_CHANCE=1 if CURSE else 0
def logout():
    clock[0]+=8
    if clock[0]-8-hit_at[0]<10: st['logout refused']+=1; return False
    g.update(logged=False); st['logouts']+=1; return True
if CURSE: f2.logout=logout
import bot_run; bot_run.hitpoints=lambda:int(hp[0])
T0=clock[0]
mod('alch_box',CURSE_MODE='Curse + alch + teleport',ask=lambda:dict(mode=MODE,from_bank=False,curse=CSPELL,target_color='PINK',stop_hp=10,teleport=TELE,teleport_ticks=4,spell=spell,item_slots=slots if scen=='many' else [],item_warning=scen=='warn',ge_color=None,
 total_casts=(300 if MODE=='Teleport' and scen!='total' else None) if scen!='total' else 30 if scen=='total' else None,run_hours=float(os.environ.get('HOURS') or 3),short_break_every=(4,12),short_break_length=(20,150),long_break_every=(2,4) if scen=='curse_logout' else (45,100),long_break_length=(5,13)))
if os.environ.get('SIM_ROUTINE'):       # the same as the only step of routine.py, with everything in the inventory already
    step=dict(sys.modules['alch_box'].ask(),keep_slots=[],staff=None,tools={},bank_slots=[0]); import teleport_activity as ta
    def load(self): self.caster.slots=list(slots); self.caster.items={}; self.fresh_look(); self.loaded=self.away=True
    ta.Teleporting.load=load; ta.Teleporting.not_ready=lambda self:None
    mod('routine_box',ask=lambda:dict(step,steps=[dict(preset='Magic: x',kind='Magic',settings=step,tab=None,minutes=(10,20),count='',tools={})],swap_tools=False))
import io,contextlib; out=io.StringIO()
try:
    with contextlib.redirect_stdout(out): runpy.run_path(R+('/routine.py' if os.environ.get('SIM_ROUTINE') else '/AIO_Magic.py'),run_name='__main__')
except BaseException as e: print('CRASH',repr(e))
open(W+'/out.txt','w').write(out.getvalue())
gg=sorted(gaps) or [0]
print(f'{scen:7}{spell:10}{MODE[:7]:8}{TELE:9} lock {LOCK}',dict(st),'| violations:',dict(viol) or 'none','| tele gap',round(float(np.median(np.diff(tt))),2) if len(tt)>1 else '-','| median gap',round(gg[len(gg)//2],2),'|',[l for l in out.getvalue().splitlines() if 'stopped:' in l], flush=True)
if tt and len(tt)>1:
    step=float(np.median(np.diff(tt))); print(f"        XP per loop {(xp[0]-15000)/max(1,len(tt)):.0f}, XP/h while casting {(xp[0]-15000)/max(1,len(tt))*3600/step:,.0f} | last hp {hp[0]:.0f}")
