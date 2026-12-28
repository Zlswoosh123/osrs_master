"""Model of the trade screen for trade_all.py. args: scenario seed [stretch, 1.058 = a stretched client]
scenarios: full partial one dupes untradeable closes late empty"""
import sys,os,types,random,time,collections,io,contextlib
import numpy as np,cv2
from PIL import Image
scen,seed=sys.argv[1],int(sys.argv[2]); S=float(sys.argv[3]) if len(sys.argv)>3 else 1.0; OX,OY=(582-595*S,737-749*S) if S!=1 else (0,0)
if S!=1: scen_note=S
 
from setup_paths import REPO as R, ASSETS
os.chdir(R); sys.path.insert(0,R)
clock=[1.8e9]; time.time=lambda:clock[0]; time.perf_counter=lambda:clock[0]
def _sl(t): clock[0]+=max(t,.0005)
time.sleep=_sl
def mod(n,**k):
    x=types.ModuleType(n); x.__dict__.update(k); sys.modules[n]=x; return x
class Any(types.ModuleType):
    def __getattr__(s,n):
        if n.startswith('__'): raise AttributeError(n)
        return lambda *a,**k:0
for n in ('win32gui','win32con','win32api','win32process','functions','pyautogui'): sys.modules[n]=Any(n)
mod('core',getWindow=lambda t:(0,30,865,830),printWindows=lambda:None)
random.seed(seed); np.random.seed(seed); rng=random.Random(seed+99)
shot0=cv2.imread(ASSETS+'trade_window.png'); menu=shot0[507:634,566:751].copy()
inv=cv2.imread(ASSETS+'inventory.png')
xy=lambda s:(641+42*(s%4),486+36*(s//4))
def cut(im,s): x,y=xy(s); return im[y:y+32,x:x+36].copy()
base=shot0.copy(); base[471:749,620:822]=inv[471:749,620:822]
blank=inv[666:698,642:678].copy()
for s in range(28): x,y=xy(s); base[y:y+32,x:x+36]=blank
after=base.copy(); after[222:246,75:255]=after[260:284,75:255]   # headings change after the first offer
cv2.putText(after,'Your offer:',(125,232),cv2.FONT_HERSHEY_PLAIN,.75,(31,152,255),1); cv2.putText(after,'(Value: 250,000 coins)',(95,243),cv2.FONT_HERSHEY_PLAIN,.7,(31,152,255),1)
closed=base.copy(); closed[180:495,55:560]=(90,90,90)
# sprites: slots of that screenshot that hold an item (black outline), hue-shifted into many kinds
src=[cut(inv,s) for s in range(28)]; src=[a for a in src if (a.max(2)<25).sum()>30]
assert src,'no sprites'
def sprite(k,stack):
    a=src[k%len(src)].copy(); a[:9]=blank[:9]; m=np.abs(a.astype(int)-blank).max(2)>14; r=random.Random(k)
    b=np.clip(a.astype(float)*[r.uniform(.4,1.3) for _ in range(3)],0,255).astype(np.uint8); b[a.max(2)<25]=0; a[m]=b[m]
    if stack: cv2.putText(a,'1',(0,8),cv2.FONT_HERSHEY_PLAIN,.7,(0,255,255),1)
    return a
canon=lambda:((pos[0]-OX)/S,(pos[1]-OY)/S)
n={'full':28,'partial':rng.randint(2,27),'one':1,'dupes':28,'untradeable':20,'closes':28,'late':12,'empty':0}[scen]
slots=rng.sample(range(28),n); kinds=rng.randint(1,4) if scen=='dupes' else rng.randint(max(1,n//2),max(1,n))
items={s:rng.randrange(kinds) for s in slots}; bound={items[slots[0]]} if scen=='untradeable' else set()
per=collections.Counter(items.values()); art={k:sprite(k,per[k]==1 and k%4!=0) for k in per}
want=sorted(s+1 for s in items if items[s] in bound)
seq=[]; g=dict(open=scen!='late',menu=None); pend=[]; st=collections.Counter(); viol=collections.Counter(); pos=[1200.,500.]; t0=clock[0]
def tick():
    if scen=='late' and clock[0]>t0+30: g['open']=True
    for p in pend[:]:
        if clock[0]>=p[0]:
            pend.remove(p)
            for s in [s for s in items if items[s]==p[1]]: del items[s]
    if scen=='closes' and st['offer']>=4: g['open']=False
    if g['menu']:
        x,y=g['menu'][:2]
        cx,cy=canon()
        if not(x-10<=cx<=x+195 and y-10<=cy<=y+137): g['menu']=None
def frame():
    tick(); d=((after if st['offer'] else base) if g['open'] else closed).copy()
    for s,k in items.items():
        x,y=xy(s); d[y:y+32,x:x+36]=art[k]
    if g['menu'] and clock[0]>=g['menu'][3]:
        x,y=g['menu'][:2]; m=menu.copy(); a=m[63:78].copy(); yel=(a[...,2]>180)&(a[...,1]>180)&(a[...,0]<80); a[yel]=255; m[63:78]=a
        r=int((canon()[1]-y-19)//15)
        if 0<=r<7:
            q=m[18+15*r:33+15*r]; w=(q.min(2)>200); q[w]=(0,255,255)
        d[y:y+127,x:x+185]=m
    return d if S==1 else cv2.warpAffine(d,np.float32([[S,0,OX],[0,S,OY]]),(865,830))
def shot(region=None):
    l,t,w,h=map(int,region or(0,0,865,830)); clock[0]+=.05; d=frame()[t:t+h,l:l+w].copy(); x,y=int(pos[0])-l,int(pos[1])-t
    for i in range(16):
        for j in range(max(1,i*10//16)):
            if 0<=y+i<d.shape[0] and 0<=x+j<d.shape[1]: d[y+i,x+j]=255 if 0<j<i*10//16-1 else 0
    return Image.fromarray(d[...,::-1])
def up(button='left',**k):
    tick(); x,y=canon()
    if clock[0]-moved[0]<.02: viol['click before the mouse settled']+=1
    if button=='right':
        s=next((s for s in range(28) if xy(s)[0]<=x<xy(s)[0]+36 and xy(s)[1]<=y<xy(s)[1]+32),None)
        if s not in items: viol['right-click empty']+=1; return
        if not g['open']: st['right-click after close']+=1; return
        if rng.random()<.03: st['lost']+=1; return
        g['menu']=(int(min(x-92,865-45-185)),int(min(y,822-127)),s,clock[0]+rng.uniform(.01,.12)); return
    if not g['menu']: viol[f'left click no menu {int(x)},{int(y)}']+=1; return
    mx,my,s=g['menu'][:3]; r=int((y-my-18)//15); g['menu']=None
    if r!=3: viol[f'row {r}']+=1; return
    st['offer']+=1
    seq.append(s)
    if s in items and items[s] not in bound: pend.append(((clock[0]+rng.uniform(.03,.1))//.6*.6+.6,items[s]))
moved=[0]
def move(x,y,*a,**k): pos[:]=[x,y]; moved[0]=clock[0]; clock[0]+=k.get('duration') or .001; tick()
import functions2 as f2
f2.pyautogui=mod('pyautogui',screenshot=shot,position=lambda:(int(pos[0]),int(pos[1])),moveTo=move,mouseDown=lambda **k:None,mouseUp=up,size=lambda:(1920,1080))
f2.ensure_client_foreground=lambda:None; f2.client_window=lambda *a:1
import trade_all; t1=clock[0]; out=io.StringIO()
with contextlib.redirect_stdout(out): trade_all.main()
print('ORDERED' if (seq:=[q for q in seq if q+1 not in want])==sorted(seq) else f'DISORDER {seq}',end=' '); print(scen,seed,S,f'n={n} expected left={want} left={sorted(s+1 for s in items)}',dict(st),'VIOL' if viol else 'ok',dict(viol),f'{clock[0]-t1:.0f}s',out.getvalue().strip().splitlines()[-1])
