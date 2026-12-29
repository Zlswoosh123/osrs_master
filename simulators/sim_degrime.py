"""Pixel-level model of bank + spellbook for herb_clean.py. args: scenario seed hours"""
import sys, os, types, random, runpy, collections, time, math
import numpy as np, cv2
from PIL import Image, ImageGrab
scen, seed, hours = sys.argv[1], int(sys.argv[2]), float(sys.argv[3])
from setup_paths import REPO as R, ASSETS, work_folder
W=work_folder(f'degrime_{scen}_{seed}_{os.getpid()}')
os.chdir(W); sys.path.insert(0,R)
clock=[time.time()]; _pc=time.perf_counter; time.perf_counter=lambda:clock[0]
time.time=lambda:clock[0]
def _sl(t): clock[0]+=max(t,0.0005)
time.sleep=_sl
_lt=time.localtime; _sf=time.strftime
time.localtime=lambda t=None:_lt(clock[0] if t is None else t)
time.strftime=lambda f,t=None:_sf(f,_lt(clock[0]) if t is None else t)
def mod(name,**k):
    x=types.ModuleType(name); x.__dict__.update(k); sys.modules[name]=x; return x
class Any(types.ModuleType):
    def __getattr__(s,n):
        if n.startswith('__'): raise AttributeError(n)
        return lambda *a,**k:0
for n in ('win32gui','win32con','win32api','win32process','functions'): sys.modules[n]=Any(n)
mod('core',getWindow=lambda t:(0,30,865,830),printWindows=lambda:None)
rng=random.Random(seed+999); random.seed(seed); np.random.seed(seed)
g=dict(bank=True,tab='inv',inv={0:'rune'},herbs=10**6,runes=10**6,cast=None,open_at=None,logged=True,moved=False)
if scen=='runes': g['runes']=20
if scen=='herbs': g['herbs']=27*12+9
if scen=='unlocked': g['inv'][5]='rune'
if scen=='leftover': g['inv'].update({1:'grimy',2:'clean'})
if scen=='nospell': g['runes']=0
g['q']='1'                # what the bank's quantity button was left on
st=collections.Counter(); viol=collections.Counter(); pos=[300.,300.]
def im(p):
    x=cv2.imread(p,cv2.IMREAD_UNCHANGED)
    if x.shape[2]==3: x=np.dstack([x,np.full(x.shape[:2],255,np.uint8)])
    return x
def paste(d,s,x,y):
    h,w=s.shape[:2]; a=s[...,3:]>127; d[y:y+h,x:x+w]=np.where(a,s[...,:3],d[y:y+h,x:x+w])
I=lambda n:im('images/'+n)
SPR={'grimy':im(ASSETS+'grimy.png'),'clean':im(ASSETS+'clean.png'),'rune':im(ASSETS+'rune.png')}
spells=im(ASSETS+'spells.png'); icon=I('empty_all_icon.PNG'); xbtn=I('bank_close_x.png'); wiki=I('ingame_wiki.png')
sys.modules['pyautogui']=Any('pyautogui')
import functions2 as f2
cache={}
def frame():
    key=(g['bank'],g['tab'],tuple(sorted(g['inv'].items())),g['logged'],g['runes']>0,g['q'])
    if key in cache: return cache[key]
    if len(cache)>40: cache.clear()
    d=np.full((830,865,3),(70,90,80),np.uint8)
    if g['logged']:
        paste(d,wiki,770,175); cv2.rectangle(d,(250,300),(290,350),(255,0,255),3)
        d[470:730,620:816]=(41,53,62)
        if g['bank'] or g['tab']=='inv':
            for i,k in g['inv'].items():
                x1,x2,y1,y2=f2.inventory_spots[i]; s=SPR[k]; h,w=s.shape[:2]
                paste(d,s,x1+13-w//2,y1+11-h//2)
        elif g['tab']=='magic':
            paste(d,spells,620,470)
            if not g['runes']:                       # no runes: dark shape like its neighbours
                r=d[602:626,757:782]; m=r.max(2)>75; r[m]=(8,8,8)
        if g['bank']:
            d[35:640,60:560]=(41,53,62); paste(d,icon,480,608); paste(d,xbtn,520,36)
            x={'1':154,'All':302}[g['q']]; d[607:634,x:x+32]=(20,20,130)
    cache[key]=d; return d
def tick():
    now=clock[0]
    if g['cast'] and now>=g['cast']:
        g['cast']=None; g['inv']={k:('clean' if v=='grimy' else v) for k,v in g['inv'].items()}
    if g['open_at'] and now>=g['open_at']: g['open_at']=None; g['bank']=True
def shot(l,t,r,b):
    clock[0]+=0.02; tick(); d=frame()[t:b,l:r].copy()
    x,y=int(pos[0])-l,int(pos[1])-t                    # VM pointer in the picture
    for i in range(16):
        for j in range(max(1,i*10//16)):
            if 0<=y+i<d.shape[0] and 0<=x+j<d.shape[1]: d[y+i,x+j]=255 if 0<j<i*10//16-1 else 0
    return Image.fromarray(d[...,::-1])
ImageGrab.grab=lambda bbox=None,**k:shot(*map(int,bbox or (0,0,865,830)))
def inside(b,m=0): return b[0]-m<=pos[0]<=b[1]+m and b[2]-m<=pos[1]<=b[3]+m
def click():
    tick()
    if not g['logged']: g.update(logged=True,tab='inv',bank=False); return
    if g['bank']:
        if inside(f2.special_spots['BANK_CLOSE_X'],3): g['bank']=False; return
        if inside(f2.special_spots['empty'],3):
            if rng.random()<.05: st['lost click']+=1; return
            n=sum(v=='grimy' for v in g['inv'].values())
            if n: st['deposited grimy']+=n
            st['deposited clean']+=sum(v=='clean' for v in g['inv'].values())
            keep={0,5} if scen=='unlocked' else {0}
            g['inv']={k:v for k,v in g['inv'].items() if k in keep and v=='rune'}; return
        if inside((301,334,606,635)): g['q']='All'; return
        for i,s in enumerate(f2.bank_spots):
            if inside(s,5):
                if g['q']!='All': viol['withdrew only 1']+=1
                if i: viol['wrong bank slot']+=1; return
                if rng.random()<.05: st['lost click']+=1; return
                for k in range(28):
                    if k not in g['inv'] and g['herbs']>0: g['inv'][k]='wrong' if False else 'grimy'; g['herbs']-=1
                return
        if inside((620,816,470,730)): viol['clicked inventory in bank']+=1
        return
    if inside((620,816,470,730)):
        if g['tab']!='magic': viol['clicked inventory item']+=1; return
        if not inside((757,782,602,626)): viol['clicked other spell']+=1; return
        if g['cast']: viol['double cast']+=1; return
        if rng.random()<.08: st['cast lost']+=1; return
        if g['runes']<=0: viol['cast without runes']+=1; return
        g['runes']-=1; st['casts']+=1
        if scen!='nolevel': g['cast']=clock[0]+4.8
        return
    if inside((245,295,295,355)):
        if g['cast'] and clock[0]<g['cast']: viol['banker clicked mid-cast']+=1
        g['open_at']=g['open_at'] or clock[0]+rng.uniform(.3,1.2)
def press(k,**_):
    tick()
    if not g['logged']: return
    if k in('escape','esc'):
        if g['bank']: g['bank']=False
        else: g['tab']='inv'
    elif not g['bank'] and k=='f6': g['tab']=None if g['tab']=='magic' else 'magic'
    elif not g['bank'] and k=='f1': g['tab']='other'
    if scen=='logout' and rng.random()<.03: st['kicked']+=1; g.update(logged=False,bank=False,cast=None,open_at=None)
def move(x,y,*a,**k): pos[:]=[x,y]; clock[0]+=k.get('duration') or 0.001
pa=mod('pyautogui',screenshot=lambda region=None:(lambda r:shot(r[0],r[1],r[0]+r[2],r[1]+r[3]))(tuple(map(int,region or(0,0,865,830)))),
 position=lambda:(int(pos[0]),int(pos[1])),moveTo=move,mouseDown=lambda **k:None,mouseUp=lambda button='left',**k:click(),
 press=press,keyDown=lambda *a,**k:None,keyUp=lambda *a,**k:None,size=lambda:(1920,1080),FAILSAFE=False,PAUSE=0,click=lambda *a,**k:click())
f2.pyautogui=pa
f2.ensure_client_foreground=lambda:None; f2.focus_game=lambda:None; f2.client_window=lambda *a:1
f2.start_pause_hotkey=lambda:None; f2.x_win,f2.y_win=0,30
f2.bank_selected_tab=lambda:1; f2._other_screen_point=lambda:(-500,400); f2._move_off_client=lambda:move(-500,400)
if scen=='logout':
    f2.ensure_logged_in=lambda:(g['logged'] or g.update(logged=True,tab='inv',bank=False)) and None
f2.LOGOUT_WHEN_DONE=False; f2.LOGOUT_ON_LONG_BREAK_CHANCE=0
_set=dict(safety_color=None,ge_color=None,bank_slot=0,keep_slots=[0],total_herbs=10**6,run_hours=hours,camera_zoom=None,short_break_every=(4,12),short_break_length=(20,150),long_break_every=(45,100),long_break_length=(5,13))
mod('herb_clean_box',ask=lambda:_set)
t0=clock[0]; real=_pc()
try: runpy.run_path(R+'/herb_clean.py',run_name='__main__')
finally: print('MODEL','herb',scen,seed,dict(st),'| violations:',dict(viol) or 'none','| min',round((clock[0]-t0)/60,1),'| real s',round(_pc()-real,1))
