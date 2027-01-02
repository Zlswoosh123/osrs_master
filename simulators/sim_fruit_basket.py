"""fruit_basket.py: bank, baskets that fill when clicked. args: scenario seed hours. Scenarios:
normal apples (other sprite) banana strawberry tomato | logout (KICK=0.01: chance per click) | few (30 baskets' worth of fruit, no
placeholders, so the bank closes the gap) fewplace (the same with
placeholders) nobaskets (runs out of those) | total (120 baskets) | locked
(items in slots 0 and 5) | leftover (items in the inventory at the start) | xwrong (X was on another
amount and setting it goes wrong once) | elsewhere (a full basket lands in the first free slot, not
where the empty one was) | nofill (a click does nothing) | swapped (wrong bank slots set: no baskets)
| laggy (a second click within a tick is lost) | tile (the safety tile is gone after 10 minutes)
| oldknife (another script left a
knife in locked slot 0, and slot 5 is locked but empty) | tab (fruit in Tab 3, the bank opens on the main tab, also after each of the logouts) | pointer (the hand stays on the basket)"""
import sys; from game import *
FRUIT={'apples':('Cooking_apple','Apples_5'),'banana':('Banana','Apples_5'),'strawberry':('Strawberry','Apples_5'),'tomato':('Tomato','Apples_5')}
class G(Game):
    script='fruit_basket'
    settings=dict(bank_tab=None,fruit_slot=0,basket_slot=1,keep_slots=[],safety_color=None,ge_color=None,afk_every=(1,5),afk_length=(8,75),
        short_break_every=(4,18),short_break_length=(20,90),long_break_every=(45,100),long_break_length=(6,13))
    def setup(s):
        s.settings=dict(s.settings); f,full=FRUIT.get(s.scen,('Orange','Oranges_5'))
        s.spr={'fruit':wiki(f),'basket':wiki('Basket'),'full':wiki(full),'tool':wiki('Coal_bag'),'other':wiki('Coal')}
        s.stock=[['fruit',10**6],['basket',10**6],['other',500]]
        if s.scen in('few','fewplace'): s.stock[0][1]=30*5+3
        if s.scen=='nobaskets': s.stock[1][1]=101
        if s.scen=='swapped': s.stock[0],s.stock[1]=s.stock[1],['other',9999]
        if s.scen=='total': s.settings['total']=120
        if s.scen=='tile': s.settings['safety_color']='GREEN'
        if s.scen=='locked': s.locked=(0,5); s.inv={0:'tool',5:'tool'}; s.settings['keep_slots']=[0,5]
        if s.scen=='leftover': s.inv={0:'fruit',1:'fruit',4:'basket',9:'full'}
        if s.scen=='oldknife': s.locked=(0,5); s.inv={0:'tool'}
        s.fruit_tab=1; s.tabsel=1; s.rmenu=None
        if s.scen=='tab': s.settings['bank_tab']=s.fruit_tab=4
        if s.scen=='pointer': s.f2.drift_toward_color=lambda *a,**k: False
        if s.scen in('logout','tab'): s.kick=float(os.environ.get('KICK','0.004'))
        s.xamt=14; s.bank=True; s.last=0; s.wrongx=s.scen=='xwrong'
    def frame(s):
        d=super().frame()
        if not s.bank or not s.logged or s.scen!='oldknife': return d
        d=d.copy()
        for i in s.locked: x1,x2,y1,y2=map(int,s.f2.inventory_spots[i]); cv2.rectangle(d,(x1-7,y1-6),(x2+2,y2+7),(0,0,255),1)
        if s.rmenu: i,x,y=s.rmenu; q=cv2.imread(ASSETS+('menu_unlock.png' if i in s.locked else 'menu_lock.png')); d[y:y+q.shape[0],x:x+q.shape[1]]=q
        return d
    def right(s):
        s.tick(); s.rmenu=next(((i,max(0,int(s.pos[0])-61),int(s.pos[1])+7) for i,q in enumerate(s.f2.inventory_spots) if s.bank and s.inside(q,5) and i in s.inv),None)
    def on_logout(s): s.tick(); s.tabsel=1
    def click(s):
        if s.rmenu:
            (i,x,y),s.rmenu=s.rmenu,None
            if 123<=s.pos[1]-y<=138 and 0<=s.pos[0]-x<=122: s.locked=tuple(set(s.locked)^{i}); s.st['lock changes']+=1
            else: s.bad['wrong menu line']+=1
            return
        if s.logged and s.bank and 70<=s.pos[1]<=100 and 74<=s.pos[0]<=514: s.tabsel=int(s.pos[0]-74)//40; s.st['tab clicks']+=1; return
        super().click()
    def spots(s): return [('bank','PINK',250,300,290,350)]+([('tile','GREEN',330,420,370,460)] if s.scen=='tile' and clock[0]-s.t0<600 else [])
    def on_spot(s,n): s.after(s.rng.uniform(.3,1.2),lambda:setattr(s,'bank',True))
    def on_floor(s): s.st['missed the banker']+=1        # on purpose, now and then (open_bank)
    def on_bank_slot(s,i):
        if s.tabsel!=s.fruit_tab: s.bad['withdrew from the wrong tab']+=1; return
        if i>=len(s.stock): return
        k,n=s.stock[i]
        if s.wrongx and s.xamt==20: s.xamt=10; s.wrongx=False
        for q in range(28):
            if q not in s.inv and n and s.took<s.xamt: s.inv[q]=k; n-=1; s.took+=1
        s.took=0; s.stock[i][1]=n
        if not n and s.scen!='fewplace': del s.stock[i]
    took=0
    def on_deposit(s):
        s.st['deposits']+=1; s.st['deposited full']+=sum(k=='full' for k in s.inv.values()); left=sum(k=='fruit' for k in s.inv.values())
        if left: s.st['deposits with fruit']+=1
        for k in s.inv.values():
            for x in s.stock:
                if x[0]==k: x[1]+=1
        super().on_deposit()
    def on_slot(s,i):
        k=s.inv.get(i)
        if s.bank: s.bad['clicked the inventory in the bank']+=1; return
        if k=='fruit': s.bad['ATE FRUIT']+=1; del s.inv[i]; return
        if k!='basket': s.bad[f'clicked {k}']+=1; return
        s.st['basket clicks']+=1
        if s.scen=='nofill': return
        if s.scen=='laggy' and clock[0]-s.last<.6: s.st['clicks in the same tick']+=1; return
        s.last=clock[0]
        def fill():
            f=[q for q in sorted(s.inv) if s.inv[q]=='fruit'][:5]
            if s.inv.get(i)!='basket' or s.bank: return
            if len(f)<5: s.bad['basket not full']+=1; return
            for q in f: del s.inv[q]
            if s.scen=='elsewhere': del s.inv[i]; s.inv[min(set(range(28))-set(s.inv))]='full'
            else: s.inv[i]='full'
            s.st['filled']+=1
        s.after(s.rng.uniform(.05,.65),fill)
g=G(int(sys.argv[2]),sys.argv[1] if sys.argv[1]!='normal' else '',float(sys.argv[3]))
_rp=runpy.run_path
def _run(*a,**k): g.f2.bank_selected_tab=lambda:g.tabsel; up=g.f2.pyautogui.mouseUp; g.f2.pyautogui.mouseUp=lambda button='left',**k: g.right() if button=='right' else up(button=button,**k); return _rp(*a,**k)     # after go() has put in its own
runpy.run_path=_run; g.go()
import csv,glob
rows=list(csv.DictReader(open(glob.glob('logs/fruit_basket_*.csv')[0]))); tot=collections.Counter()
for r in rows:
    if r['event'] in ('afk','short_break','long_break','distracted'): tot[r['event']]+=float(r['value'])/60; tot[r['event']+' x']+=1
mins=(clock[0]-g.t0)/60; trips=[float(r['value']) for r in rows if r['event']=='trip_end']
print(f"  {len(trips)} trips, {g.st['filled']/mins*60:.0f} baskets/h, trip {np.median(trips or [0]):.0f}s median | idle:",{k:round(v,1) for k,v in tot.items()},
      f"| {(tot['afk']+tot['short_break']+tot['long_break']+tot['distracted'])/mins:.0%} of the time | script counted",[r['value'] for r in rows if r['event']=='total'],'|',[r['detail'] for r in rows if r['event']=='stop'])
