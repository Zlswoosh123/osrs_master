"""Draws numbered path tiles the way RuneLite does over screenshots, and checks what path_tiles.py reads.
    python3 sim_path_tiles.py [FOLDER_WITH_SCREENSHOTS] [tile sizes, like 60,45]"""
import sys,os,glob,random,time
from setup_paths import REPO, ASSETS, TEMP; sys.path.insert(0,REPO)
import numpy as np, cv2, path_tiles as p
from name_reader import font
ADV=dict(zip('0123456789',(7,4,7,6,5,6,7,6,7,7))); LSB=1
rng=random.Random(5)
shots=[cv2.cvtColor(cv2.imread(ASSETS+f),cv2.COLOR_BGR2RGB) for f in ('login_screen.png','trade_window.png','spellbook.png')]
for f in sorted(glob.glob(os.path.join(sys.argv[1],'*.png')) if len(sys.argv)>1 else []):      # your own, 1920x1080 or 865x830
    a=cv2.imread(f)
    if a is not None and a.shape[0]>=700 and a.shape[1]>=860: shots.append(cv2.cvtColor(a[:830,:865],cv2.COLOR_BGR2RGB))
print(len(shots),'screenshots')
def text(img,t,cx,cy,col,scale=1):
    w=sum(ADV[c] for c in t); x0=cx-w//2
    for d,c in ((1,(0,0,0)),(0,col)):
        x=x0
        for ch in t:
            g=font('stack')[ch]; h,gw=g.shape; y1=cy-h+d; x1=x+LSB+d
            if y1>=0 and x1>=0 and y1+h<=img.shape[0] and x1+gw<=img.shape[1]: img[y1:y1+h,x1:x1+gw][g]=c
            x+=ADV[ch]
def tile(img,t,cx,cy,size,col):
    a=rng.uniform(0,90) if rng.random()<.5 else 0; k=rng.uniform(.55,1)
    pts=np.array([[cx+size*(np.cos(r)*u-np.sin(r)*v),cy+k*size*(np.sin(r)*u+np.cos(r)*v)] for r in [np.radians(a)] for u,v in((-.5,-.5),(.5,-.5),(.5,.5),(-.5,.5))])
    lay=img.copy(); cv2.fillPoly(lay,[pts.astype(int)],(0,0,0)); img[:]=(img*(1-50/255)+lay*(50/255)).astype(np.uint8)
    bgr=[pts.round().astype(int)]; cv2.polylines(img,bgr,True,col,2,cv2.LINE_AA)
    text(img,t,cx,cy,col)
SIZES=[int(x) for x in sys.argv[2].split(',')] if len(sys.argv)>2 else (60,45,35,28)
base=0
for s in shots: 
    r=p.look(s); base+=sum(len(l) for l,_ in r.values())
print('numbers read where there are none:',base)
for size in SIZES:
    right=wrong=miss=0; dt=0
    for s in shots:
        img=s.copy(); want=[]
        for name,col in p.ROUTE_COLORS.items():
            for _ in range(3):
                for _ in range(50):
                    x,y=rng.randint(45,560),rng.randint(85,570)
                    if all(abs(x-a)>75 or abs(y-b)>75 for a,b,_,_ in want): break
                else: continue
                n=rng.choice([rng.randint(1,9),rng.randint(10,99)]); tile(img,str(n),x,y,size,col); want.append((x,y,name,n))
        t=time.time(); got=p.look(img); dt=max(dt,time.time()-t)
        g=[(name,l.number,l.x,l.y) for name,(ls,_) in got.items() for l in ls]
        for x,y,name,n in want:
            m=[q for q in g if q[0]==name and abs(q[2]-x)<=4 and abs(q[3]-y)<=3]
            if m and m[0][1]==n: right+=1
            elif m: wrong+=1
            else: miss+=1
        wrong+=max(0,len(g)-sum(1 for q in g if any(q[0]==w[2] and q[1]==w[3] for w in want)))
    print(f'tile {size}px: right {right}, missed {miss}, wrong {wrong}, slowest {dt:.2f}s')
cv2.imwrite(TEMP+'/tiles.png',cv2.cvtColor(img,cv2.COLOR_RGB2BGR))
