"""A drawn game window with a fake clock and mouse, for running the real scripts without the game.
A model subclasses Game: spots() says what is highlighted, on_spot/on_slot/on_key react."""
import sys, os, threading, types, random, runpy, collections, time, json
import numpy as np, cv2
from PIL import Image, ImageGrab
from setup_paths import REPO as R, ASSETS, ITEMS, work_folder
class Any(types.ModuleType):
    def __getattr__(s,n):
        if n.startswith('__'): raise AttributeError(n)
        return lambda *a,**k:0
def mod(name,**k):
    x=types.ModuleType(name); x.__dict__.update(k); sys.modules[name]=x; return x
clock=[time.time()]; real=time.perf_counter; T0=real()
f2=None
COL=dict(BLUE=(255,0,0),PINK=(255,0,255),GREEN=(0,255,0),PURPLE=(65,4,41),RED=(0,0,255),YELLOW=(0,255,255),ORANGE=(0,130,255),DKYEL=(4,143,143),AZURE=(255,173,0))
def im(p):
    x=cv2.imread(p,cv2.IMREAD_UNCHANGED); assert x is not None,p
    if x.shape[2]==3: x=np.dstack([x,np.full(x.shape[:2],255,np.uint8)])
    return x
def paste(d,s,x,y):
    h,w=s.shape[:2]; a=s[...,3:]>127; d[y:y+h,x:x+w]=np.where(a,s[...,:3],d[y:y+h,x:x+w])
def wiki(n): return im(f'{ITEMS}{n}.png')
class Game:
    real=cv2.imread(ASSETS+'login_screen.png'); script=''; lost=0.05; kick=0.0; settings={}; readable_hp=True
    def __init__(s,seed,scen='',hours=2.0):
        global f2
        s.seed,s.scen,s.hours=seed,scen,hours; s.rng=random.Random(seed+999)
        W=work_folder(f'{s.script}_{scen}_{seed}_{os.getpid()}')
        os.chdir(W); sys.path.insert(0,R)
        time.time=lambda:clock[0]; time.perf_counter=lambda:clock[0]
        end=[clock[0]+float(os.environ.get('SIM_END_RUN') or 1e9)]          # End run on the dashboard, after this many seconds
        def sl(t):
            clock[0]+=max(t,0.0005)
            if clock[0]>end[0]:
                import end_run; end_run._asked=True
                if not end_run._stopping.is_set(): end[0]=1e99; raise KeyboardInterrupt
        time.sleep=sl
        lt,sf=time.localtime,time.strftime
        time.localtime=lambda t=None:lt(clock[0] if t is None else t)
        time.strftime=lambda f,t=None:sf(f,lt(clock[0]) if t is None else t)
        for n in ('win32gui','win32con','win32api','win32process','functions'): sys.modules[n]=Any(n)
        mod('core',getWindow=lambda t:(0,30,865,830),printWindows=lambda:None)
        sys.modules['pyautogui']=Any('pyautogui'); sys.modules['pyautogui'].FailSafeException=type('FailSafeException',(Exception,),{})
        random.seed(seed); np.random.seed(seed)
        import functions2; f2=functions2; s.f2=f2
        s.logged=True; s.inv={}; s.bank=False; s.tab=True; s.events=[]; s.st=collections.Counter(); s.bad=collections.Counter()
        s.pos=[300.,300.]; s.hp=None; s.spec=None; s.selected=None; s.cache={}; s.dialog=False; s.end=None
        s.fonts=json.load(open(R+'/name_fonts.json'))
        s.wiki=im('images/ingame_wiki.png'); s.icon=im('images/empty_all_icon.PNG'); s.xbtn=im('images/bank_close_x.png')
        s.cont=im('images/click_to_continue.png'); s.xq=True; s.xamt=14
        s.skills=False; s.skills_art=cv2.imread(ASSETS+'skills.png'); s.skills_button=cv2.imread(ASSETS+'skills_tab_button.png')
        s.levels=[s.rng.choice((1,s.rng.randint(2,99),99)) for _ in range(24)]
        s.spr={}; s.t0=clock[0]; s.kicked_at=None; s.setup()
    # --- to override
    def setup(s): pass
    def spots(s): return []             # (name, colour, x1, y1, x2, y2)
    def on_spot(s,name): pass
    def on_slot(s,i): pass
    def on_bank_slot(s,i): pass
    def on_deposit(s): s.inv={k:v for k,v in s.inv.items() if k in s.locked}
    def on_key(s,k): pass
    def on_logout(s): pass
    def paint(s,d): pass
    def ready(s): pass                  # everything of go() is in place, the script starts next
    def paint_key(s): return ()
    def hover_text(s): return 0        # width of the hover text where the pointer is now
    locked=()
    # ---
    def after(s,dt,fn): s.events.append((clock[0]+dt,fn))
    def tick(s):
        while True:
            due=[e for e in s.events if e[0]<=clock[0]]
            if not due: return
            e=min(due,key=lambda e:e[0]); s.events.remove(e)
            now=clock[0]; clock[0]=e[0]; e[1](); clock[0]=max(now,clock[0])      # it happened back then, while the script slept
    def text(s,d,font,txt,x,y,bgr):
        for c in txt:
            g=np.array([[p=='#' for p in r] for r in s.fonts[font][c]]) if c!=' ' else np.zeros((8,3),bool)
            h,w=g.shape; d[y:y+h,x:x+w][g]=bgr; x+=w+1
    def frame(s):
        sp=tuple(s.spots()) if s.logged else ()
        key=(sp,tuple(sorted(s.inv.items())),s.bank,s.tab,s.logged,s.hp,s.spec,s.selected,s.dialog,s.skills,tuple(s.levels),s.paint_key())
        if key in s.cache: return s.cache[key]
        if len(s.cache)>60: s.cache.clear()
        d=np.full((830,865,3),(70,90,80),np.uint8)
        if not s.logged and s.real is not None: d=s.real.copy()
        if s.logged:
            paste(d,s.wiki,770,175); s.paint(d)
            for n,c,x1,y1,x2,y2 in sp: cv2.rectangle(d,(x1,y1),(x2,y2),COL.get(c,c),3)
            d[466:745,612:830]=(41,53,62)
            if s.tab or s.bank:
                d[722:750,695:745]=(25,30,110)
                for i,k in s.inv.items():
                    x1,x2,y1,y2=f2.inventory_spots[i]; q=s.spr[k]; h,w=q.shape[:2]
                    X,Y=int(x1)+13-w//2,int(y1)+11-h//2
                    if s.selected==i:
                        a=np.pad(q[...,3]>127,2); o=cv2.dilate(a.astype(np.uint8),np.ones((3,3),np.uint8)).astype(bool)&~a
                        d[Y-2:Y+h+2,X-2:X+w+2][o]=255
                    paste(d,q,X,Y)
                    if (k in s.green): cv2.rectangle(d,(X-1,Y-1),(X+w,Y+h),(0,255,0),2)
            if s.skills and not s.tab and not s.bank: s.draw_skills(d)
            for v,(l,t) in ((s.hp,(616,92)),(s.spec,(650 if s.spec==100 else 652,183))):
                if v is not None: s.text(d,'orb',str(v),l,t,(0,230,120))
            if s.dialog: paste(d,s.cont,190,740)
            if s.bank:
                d[35:640,60:560]=(41,53,62); paste(d,s.icon,480,608); paste(d,s.xbtn,520,36)
                cv2.rectangle(d,(265,607),(296,633),(20,20,130),-1)
        s.cache[key]=d; return d
    def draw_skills(s,d):
        d[470:745,618:824]=s.skills_art; d[745:778,624:656]=s.skills_button
        for i,v in enumerate(s.levels):
            x,y=63*(i%3),30*(i//3)
            s.text(d,'stack',str(max(1,v-s.rng.choice((0,0,3)))),661+x,484+y,(0,255,255)); s.text(d,'stack',str(v),673+x,496+y,(0,255,255))
        s.text(d,'stack',str(sum(s.levels)),744,725,(0,255,255))
    green=()
    def shot(s,l,t,r,b):
        clock[0]+=0.02; s.tick(); d=s.frame()[t:b,l:r].copy()
        tip=s.logged and not s.bank and s.hover_text()   # RuneLite's text box beside the pointer
        if tip: a,b=int(s.pos[0])+2-l,int(s.pos[1])+5-t; d[max(b,0):max(b+17,0),max(a,0):max(a+tip,0)]=(50,60,75)
        if s.logged and s.skills and not s.tab and not s.bank and s.inside((618,824,470,745)):     # the box with the xp
            a,b=int(s.pos[0])-60-l,int(s.pos[1])+20-t; d[max(b,0):max(b+40,0),max(a,0):max(a+120,0)]=(160,225,255)
        x,y=int(s.pos[0])-l,int(s.pos[1])-t             # the pointer shows in a VM's screenshots
        for i in range(16):
            for j in range(max(1,i*10//16)):
                if 0<=y+i<d.shape[0] and 0<=x+j<d.shape[1]: d[y+i,x+j]=255 if 0<j<i*10//16-1 else 0
        return Image.fromarray(d[...,::-1])
    def inside(s,b,m=0): return b[0]-m<=s.pos[0]<=b[1]+m and b[2]-m<=s.pos[1]<=b[3]+m
    def maybe_kick(s):
        if s.kick and s.rng.random()<s.kick:
            s.st['kicked']+=1; s.logged=False; s.bank=False; s.events=[]; s.dialog=False; s.selected=None; s.on_logout()
    def click(s):
        s.tick()
        if not s.logged: s.bad['clicked while logged out']+=1; return
        s.maybe_kick()
        if not s.logged: return
        if s.rng.random()<s.lost: s.st['lost clicks']+=1; return
        if s.bank:
            if s.inside(f2.special_spots['BANK_CLOSE_X'],3): s.bank=False; return
            if s.inside(f2.special_spots['empty'],3): s.on_deposit(); return
            for i,q in enumerate(f2.bank_spots):
                if s.inside(q,5): return s.on_bank_slot(i)
        for i,q in enumerate(f2.inventory_spots):
            if (s.tab or s.bank) and s.inside(q,5):
                return s.on_slot(i)
        if s.bank or s.pos[0]>=612: return
        hit=[z for z in s.spots() if s.inside((z[2],z[4],z[3],z[5]),2)]
        if hit: s.on_spot(hit[-1][0])
        elif s.selected is not None: s.selected=None
        else: s.on_floor()
    def on_floor(s): s.st['floor clicks']+=1
    def fill(s,what,n=28):
        for k in range(28):
            if n and k not in s.inv: s.inv[k]=what; n-=1
    def press(s,k,**_):
        s.tick()
        if not s.logged: return
        s.skills=k=='f2' and not s.skills
        if k in('escape','esc'):
            if s.bank: s.bank=False
            else: s.tab=not s.tab
        elif k in('f1','f2'): s.tab=False
        else: s.on_key(k)
    def go(s):
        def move(x,y,*a,**k): s.pos[:]=[x,y]; clock[0]+=k.get('duration') or 0.001
        ImageGrab.grab=lambda bbox=None,**k:s.shot(*map(int,bbox or (0,0,865,830)))
        rclick=lambda button='left',**k: s.click() if button=='left' else None
        pa=mod('pyautogui',FailSafeException=type('FailSafeException',(Exception,),{}),screenshot=lambda region=None:(lambda r:s.shot(r[0],r[1],r[0]+r[2],r[1]+r[3]))(tuple(map(int,region or(0,0,865,830)))),
          position=lambda:(int(s.pos[0]),int(s.pos[1])),moveTo=move,mouseDown=lambda **k:None,mouseUp=rclick,press=s.press,
          keyDown=lambda k,**_:s.press(k),keyUp=lambda *a,**k:None,size=lambda:(1920,1080),FAILSAFE=False,PAUSE=0,click=lambda *a,**k:s.click())
        f2.pyautogui=pa
        f2.ensure_client_foreground=lambda:None; f2.focus_game=lambda:None; f2.client_window=lambda *a:1
        f2.start_pause_hotkey=lambda:None; f2.x_win,f2.y_win=0,30
        f2.bank_selected_tab=lambda:1; f2._other_screen_point=lambda:(-500,400); f2._move_off_client=lambda:move(-500,400)
        def login(look_at_skills=True):
            if s.logged and look_at_skills: f2.check_skills()
            if not s.logged:
                clock[0]+=60; s.logged=True; s.tab=False
                if hasattr(f2,'MAKE_MEMORY'): f2.MAKE_MEMORY[0]+=1     # as the real login() does
        f2.ensure_logged_in=login; f2.LOGOUT_WHEN_DONE=False; f2.logout=lambda:(s.on_logout(),setattr(s,'logged',False),True)[-1]
        # a dashboard that listens, so the script looks at its skills now and then
        if hasattr(f2,'check_skills'):
            f2.run_report.start=lambda *a,**k:types.SimpleNamespace(event=lambda *a:0,finish=lambda *a:0,wake=threading.Event())
            look=f2._look_at_skills
            def check():
                f2.SEEN_SKILLS[0]=None; look(); got=f2.SEEN_SKILLS[0]
                if got and 'levels' in got: s.st['skills read']+=1; s.bad['wrong skill levels']+=list(got['levels'].values())!=s.levels
                else: s.st['skills not read']+=1
                if s.logged and not s.tab: s.bad['inventory not back after the skills']+=1
                s.bad=+s.bad; s.levels[s.rng.randrange(24)]=s.rng.randint(1,99)
            f2._look_at_skills=check
        f2.enter_amount_prompt=lambda:False
        def setx(slot,n): s.xamt=n; f2.NEED_WITHDRAW_X[0]=False; clock[0]+=4; s.on_bank_slot(slot); return True
        f2.set_withdraw_x=setx
        base=dict(run_hours=s.hours,camera_zoom=None,short_break_every=(4,12),short_break_length=(20,150),long_break_every=(45,100),long_break_length=(5,13),total=None)
        v={**base,**s.settings}; mod(s.script+'_box',settings=v,ask=lambda:v)
        orig=f2.SessionLog.close if hasattr(f2,'SessionLog') else None
        if orig:
            def close(self,reason,*a,**k): s.end=reason; return orig(self,reason,*a,**k)
            f2.SessionLog.close=close
        out=sys.stdout
        if '-v' not in sys.argv: sys.stdout=open('out.txt','w')
        s.ready()
        try: runpy.run_path(f'{R}/{s.script}.py',run_name='__main__')
        except BaseException as e: s.end=f'CRASH {e!r}'; import traceback; traceback.print_exc()
        finally:
            sys.stdout=out
            print(f'{s.script} {s.scen or "normal"} {s.seed}: {s.end} | {dict(s.st)} | WRONG: {dict(s.bad) or "nothing"} | {(clock[0]-s.t0)/60:.0f} min, {real()-T0:.0f}s real',flush=True)
