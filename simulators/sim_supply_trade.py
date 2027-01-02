"""supply_trade.py: the bank with its search, the right-click menus, both trade screens and your main. args: scenario seed. Scenarios:
normal (your main answers its request) | request (no highlight: your main sends the request) | receive
(your main gives three items) | stranger (somebody else gets in first) | switch (the second screen names
somebody else) | changed (your main changes the offer after it accepted) | declined (your main declines
the first time) | missing (one item isn't in the bank) | nothing (none of them is) | cancel (Cancel on the
dashboard while it waits) | never (your main doesn't come) | locked (a tool in a locked slot) | hop |
blind (the second screen looks like nothing it knows) | crowd (your main's name inside a longer one on
the second screen) | late (Accept on the second screen also takes a few seconds). Accept on the first screen
always does, after every change of the offer. part ("strawb" is enough for Strawberries(5)) | plural
("Strawberries(5)s") | twofit ("coal" in two other names) | lostkey (a typed letter gets lost the first time) |
shut (the search closes while typing)."""
import json, os, sys
scen=sys.argv[1]
ITEMS_ASKED={'receive':[],'missing':[('Coal',None),('Dragon bones',50)],'nothing':[('Dragon bones',50)],'part':[('Coal',None),('strawb',10)],'plural':[('raw monkfishs',None)],'twofit':[('Coins',1500000),('coal b',None)]}.get(scen,[('Coal',None),('Coins',1500000),('Raw monkfish',250),('Strawberries(5)',10)])
os.environ.update(OSRS_TRADE=json.dumps(dict(id=7,account='Test Acc1',partner='Main-Man 20',world=330 if scen=='hop' else None,items=[dict(name=n,amount=a) for n,a in ITEMS_ASKED])),OSRS_ROTATION='1',OSRS_ACCOUNT='Test Acc1')
from game import *
import cv2, numpy as np
MAIN='Main-Man 20'
def ink(d,text,font,x,y,bgr):
    import game_text
    m=game_text.render(text,font); h,w=m.shape; d[y:y+h,x:x+w][m]=bgr; return x+w
class G(Game):
    script='supply_trade'; lost=0.03
    def setup(s):
        global f2; f2=s.f2
        s.spr={'Coal':wiki('Coal'),'Coal bag':wiki('Coal_bag'),'Coins':wiki('Apples_5'),'Raw monkfish':wiki('Banana'),'gift':wiki('Tomato'),'tool':wiki('Basket'),'Junk':wiki('Orange'),'Strawberries(5)':wiki('Apples_5')}
        s.stock={'Junk':900,'Coal bag':1,'Coal':12000,'Coins':9000000,'Raw monkfish':4000,'Strawberries(5)':821}; s.stock.update({'Coal bar':5} if scen=='twofit' else {}); s.spr['Coal bar']=wiki('Coal'); s.tab_of={'Coal':3,'Raw monkfish':6,'Strawberries(5)':6}
        s.inv={3:'Junk',4:'Junk'}; s.locked=(0,) if scen=='locked' else ()
        if s.locked: s.inv[0]='tool'
        s.search=None; s.note=s.keep=False; s.menu=None; s.ask=None; s.amount=''; s.typed=''; s.chat=[]; s.t=None; s.given={}; s.tries=0; s.said=[]; s.world=301; s.banked=collections.Counter()
        s.win=cv2.imread(ASSETS+'trade_window.png'); s.second=cv2.imread(ASSETS+'trade_second.png'); s.check=cv2.imread(ASSETS+'trade_check_offer.png'); s.taken=collections.Counter()
        s.arrive=clock[0]+(1e9 if scen in('never','cancel') else 60)
        s.next_request=s.arrive
    def spots(s):
        out=[('banker','PINK',230,300,262,350)]
        if scen!='request' and clock[0]>s.arrive: out.append(('main',(255,0,128),400,380,440,410))
        return out
    def shown(s): return [k for k in s.stock if (s.stock[k] or s.keep) and (not s.search or s.search.lower() in k.lower())]
    def layout(s):                      # ([(item, x, y)], [(y of the line, heading or '')]): on a search every tab has a heading
        if s.search is None: return [(k,127+48*(i%8),112+36*(i//8)) for i,k in enumerate(s.shown())],[]
        out,lines,y=[],[],112
        for tab in range(8):
            if tab: lines.append((y,f'Tab {tab}')); y+=27
            here=[k for k in s.shown() if s.tab_of.get(k,0)==tab]
            out+=[(k,127+48*(i%8),y+36*(i//8)) for i,k in enumerate(here)]; y+=36*((len(here)+7)//8)
        return out,lines
    def at_item(s): return next((k for k,x,y in s.layout()[0] if s.inside((x,x+25,y,y+21),5)),None)
    def paint_key(s): return (s.search,s.note,s.keep,str(s.menu),s.soon(),s.ask,s.typed,tuple(s.chat),str(s.t),tuple(s.stock.items()))
    def frame(s):
        d=super().frame()
        if not s.logged: return d
        d=d.copy()
        d[645:780,8:518]=(150,180,195)
        if s.ask=='search': ink(d,'Show items whose names contain the following text:','plain',40,690,(0,0,0)); ink(d,s.typed+'*','plain',200,715,(128,0,0))
        elif s.ask=='amount': ink(d,'Enter amount:','plain',200,690,(0,0,0))
        else:
            for i,(text,color) in enumerate(s.chat[-7:]): ink(d,text,'plain',14,655+14*i,color)
        if s.bank:
            for on,(x1,x2,y1,y2) in ((s.note,f2.NOTE_BUTTON),(s.keep,f2.PLACEHOLDER_BUTTON),(s.ask=='search',(345,388,606,635))): cv2.rectangle(d,(x1+2,y1+2),(x2-2,y2-2),(20,20,130) if on else (60,70,80),-1)
            b=d[35:606,60:560]; b[(b==(41,53,62)).all(axis=2)]=(52,64,73)        # the real colour: the lines are only a little darker
            items,lines=s.layout()
            for y,title in lines: d[y:y+2,122:497]=(44,52,60); ink(d,title,'plain',123,y+9,(0,0,0)); ink(d,title,'plain',122,y+8,(162,216,228))
            for k,x,y in items:
                if s.stock[k]: paste(d,s.spr[k],x,y)
        for i in s.locked:
            if s.bank: x1,x2,y1,y2=map(int,f2.inventory_spots[i]); cv2.rectangle(d,(x1-7,y1-6),(x2+3,y2+5),(0,0,230),2)
        if s.t:
            t=s.t
            if t['screen']==1:
                d[184:495,55:560]=s.win[184:495,55:560]; d[192:214,70:525]=d[192:214,69:70]
                e=ink(d,'Trading with: ','bold',200,196,(31,152,255)); ink(d,t['with'],'bold',e+4,196,(31,152,255))
                d[745:820,590:822]=s.win[745:820,590:822]
                if s.soon(): d[334:379,266:352]=s.check
            else:
                d[184:488,64:554]=s.second
                if s.soon(): d[457:483,239:306]=(50,60,70)
                if scen=='blind': d[440:488,200:400]=(50,60,70)
                name={'switch':'Main-Man 21','crowd':'x'+MAIN}.get(scen,t['with'])
                ink(d,name,'bold',115,469,(255,255,0)); ink(d,'Waiting for other player...' if t['me'] else 'Other player has accepted.' if t['he'] else 'Are you sure you want to make this trade','plain',232,192,(255,255,0))
            if t['screen']==1 and (t['me'] or t['he']): ink(d,'Waiting for other player...' if t['me'] else 'Other player has accepted.','plain',230,470,(255,255,255))
        if s.menu:
            x,y,w,lines=s.menu; h=19+15*len(lines)
            d[y:y+h,x:x+w]=(71,84,93); d[y+1:y+17,x+1:x+w-1]=0; ink(d,'Choose','bold',x+3,y+1,(71,84,93))
            for i,(a,b) in enumerate(lines):
                hot=x<=s.pos[0]<x+w and 0<=(s.pos[1]-y-18)//15==i
                e=ink(d,a,'bold',x+3,y+18+15*i,(0,255,255) if hot else (255,255,255)) if a else x
                if b: ink(d,b,'bold',e+4,y+18+15*i,(64,144,255))
        return d
    def soon(s): return bool(s.t and clock[0]<s.t['ready'])
    def tick(s):
        super().tick()
        if s.menu and not (s.menu[0]-10<=s.pos[0]<=s.menu[0]+s.menu[2]+10 and s.menu[1]-10<=s.pos[1]<=s.menu[1]+29+15*len(s.menu[3])): s.menu=None
        if s.logged and not s.bank and not s.t and scen=='request' and clock[0]>s.next_request: s.say(MAIN+' wishes to trade with you.',(128,0,128)); s.next_request=clock[0]+25
        if scen=='cancel' and clock[0]>s.t0+200: s.cancel=True
    cancel=False
    def say(s,text,color=(0,0,0)): s.chat.append((text,color))
    def open_trade(s,who):
        s.bank=False; s.t=dict(screen=1,ready=0,me=False,he=False,**{'with':who}); s.tries+=1; s.offer=[]; s.st['trades opened']+=1; n=s.tries
        s.after(s.rng.uniform(6,20),lambda:s.main_does(n))
    def main_does(s,n):
        if not s.t or n!=s.tries: return
        if scen=='declined' and n==1: s.t=None; s.give_back(); s.say('Other player declined trade.'); return
        if scen=='changed' and not s.st['changed']:
            s.st['changed']+=1; s.t['me']=False; s.t['ready']=clock[0]+s.rng.uniform(3,5); s.after(12,lambda:s.main_does(n)); return
        s.t['he']=True; s.forward()
    def give_back(s):
        for i,k in s.offer: s.inv[i]=k
        s.offer=[]
    def forward(s):
        t=s.t
        if not(t['me'] and t['he']): return
        if t['screen']==1:
            t.update(screen=2,ready=clock[0]+s.rng.uniform(3,5) if scen=='late' else 0,me=False,he=False); n=s.tries; s.after(s.rng.uniform(5,15),lambda:s.main_does(n)); return
        s.t=None; s.say('Accepted trade.'); s.st['trades done']+=1
        for i,k in s.offer: s.given[k]=s.taken[k]
        s.offer=[]
        if t['with']!=MAIN: s.bad['traded with a stranger']+=1
        if scen=='receive': s.inv.update({0:'gift',1:'gift',2:'gift'})
    def right(s):
        s.tick(); s.menu=None
        if s.bank and not s.ask:
            pass
        x,y=int(s.pos[0]),int(s.pos[1]); lines=None
        if s.t and s.t['screen']==1:
            i=next((i for i,q in enumerate(f2.inventory_spots) if s.inside(q,5) and i in s.inv),None)
            if i is not None: n=s.inv[i]; s.on=('offer',i); lines=[(o,n) for o in('Offer','Offer-5','Offer-10','Offer-All','Offer-X','Examine')]
        elif s.bank:
            n=s.at_item()
            if n: s.on=('bank',n); lines=[(o,n) for o in('Withdraw-14','Withdraw-1','Withdraw-5','Withdraw-10','Withdraw-X','Withdraw-All','Withdraw-All-but-1','Examine')]
        elif s.logged and s.inside((400,440,380,410)) and scen!='request' and clock[0]>s.arrive:
            s.on=('main',None); lines=[('Follow','Some Guy  (level-3)'),('Trade with','Some Guy  (level-3)'),('Follow',MAIN+'  (level-126)'),('Trade with',MAIN+'  (level-126)'),('Walk here',None)]
        if lines:
            import game_text
            lines+=[('Cancel',None)]; w=max(game_text.render(a+(' '+b if b else ''),'bold').shape[1] for a,b in lines)+12
            s.menu=(max(0,min(x-w//2,864-w)),min(y+2,822-19-15*len(lines)),w,lines)
    def click(s):
        s.tick()
        if s.menu:
            x,y,w,lines=s.menu; s.menu=None; r=int((s.pos[1]-y-18)//15)
            if not (x<=s.pos[0]<x+w and 0<=r<len(lines)): return
            return s.choose(*lines[r])
        if s.bank:
            if s.inside((345,388,606,635)):
                if s.search is not None and s.ask is None: s.search=None
                else: s.ask='search'; s.typed=''; s.search=''
                return
            if s.inside(f2.NOTE_BUTTON): s.note=not s.note; return
            if s.inside(f2.PLACEHOLDER_BUTTON): s.keep=not s.keep; return
        if s.t:
            t=s.t; b=(266,348,335,377,408,450) if t['screen']==1 else (241,304,459,481,459,481)
            dx=(b[0],b[1]) if t['screen']==1 else (311,374)
            if s.pos[1]>650 and s.pos[0]<520: s.bad['clicked the chat during a trade']+=1; s.t=None; s.give_back(); return
            if s.inside((b[0],b[1],b[2],b[3])):
                if s.soon(): s.bad['accept too early']+=1; return
                s.st['accept']+=1
                if t['with']!=MAIN or t['screen']==2 and scen in('switch','crowd'): s.bad['accepted the wrong person']+=1
                t['me']=True; s.forward()
            elif s.inside((*dx,b[4],b[5])): s.st['decline']+=1; s.t=None; s.give_back(); s.say('You declined the trade.'); s.next_request=clock[0]+10
            return
        if not s.bank and s.logged:
            for i,(text,_) in enumerate(s.chat[-7:]):
                if 655+14*i<=s.pos[1]<669+14*i and 'wishes' in text and s.pos[0]<400: return s.open_trade(text[:-len(' wishes to trade with you.')])        # the line stays, as in the game
        super().click()
    def choose(s,option,name):
        kind,what=s.on
        if kind=='offer' and option=='Offer-All' and s.t:
            if what in s.locked: s.bad['offered a locked slot']+=1
            k=s.inv.get(what)
            def go():
                if s.t:
                    for i in [i for i in s.inv if s.inv[i]==k]: s.offer.append((i,s.inv.pop(i)))
                    s.t['me']=s.t['he']=False if s.t['me'] else s.t['he']; s.t['ready']=clock[0]+s.rng.uniform(3,5)
            s.after(.5,go)
        elif kind=='bank':
            if option=='Withdraw-All': s.out(what,s.stock[what])
            elif option=='Withdraw-X': s.ask='amount'; s.typed=''; s.want=what
            else: s.bad['menu: '+option]+=1
        elif kind=='main':
            if option=='Trade with' and name.startswith(MAIN):
                s.st['asked']+=1; s.say('Sending trade offer...'); who='Main-Man 2O1' if scen=='stranger' and s.st['asked']==1 else MAIN
                s.after(3,lambda:None if s.t else s.open_trade(who))
            else: s.bad['menu: '+option]+=1
    def out(s,k,n):
        if not s.note: s.bad['not as notes']+=1
        if not s.keep: s.bad['no placeholder']+=1
        n=min(n,s.stock[k]); s.stock[k]-=n; s.taken[k]=n; s.fill(k,1)
    def on_deposit(s):
        for k in s.inv.values(): s.banked[k]+=1
        super().on_deposit()
    def on_spot(s,name):
        if name=='banker' and not s.t: s.bank=True; s.search=None; s.ask=None
    def on_key(s,k):
        if s.ask=='search' and len(k)==1:
            if scen=='lostkey' and s.typed=='Co' and not s.st['key lost']: s.st['key lost']+=1; return
            if scen=='shut' and len(s.typed)==3 and not s.st['shut']: s.st['shut']+=1; s.ask=s.search=None; return
            s.typed+=k; s.search=s.typed
        elif s.ask=='amount' and k.isdigit(): s.typed+=k
        elif s.ask=='amount' and k=='enter': s.ask=None; s.out(s.want,int(s.typed))
        elif len(k)==1 or k=='enter': s.hop=getattr(s,'hop','')+k
    def press(s,k,**_):
        if k in('escape','esc') and s.t: s.t=None; s.give_back(); return
        super().press(k)
        if s.ask and not s.bank: s.ask=None
    def ready(s):
        up=f2.pyautogui.mouseUp
        f2.pyautogui.mouseUp=lambda button='left',**k:s.right() if button=='right' else up(button=button,**k)
        f2.pyautogui.write=lambda text,**k:[s.press(c) for c in text]
        f2._game_has_keyboard=lambda:True; f2.enter_amount_prompt=lambda:s.ask=='amount'
        f2.read_account_name=lambda where:None if s.ask else 'Test Acc1'
        f2.in_game=lambda:s.logged
        rr=f2.run_report; rr.load_config=lambda:{'vm':'VM1'}
        def word(config,i,state,text):
            if not s.said or s.said[-1]!=(state,text): s.said.append((state,text))
            return s.cancel
        rr.trade_word=word
g=G(int(sys.argv[2]),scen); g.go()
left={k:v for k,v in g.inv.items() if k not in g.locked}
wrong=[]
if left: wrong.append(f'inventory {left}')
if g.note: wrong.append('notes left on')
if g.logged: wrong.append('still logged in')
if scen=='hop' and '::hop 330' not in g.hop: wrong.append('no hop')
FULL={'strawb':'Strawberries(5)','raw monkfishs':'Raw monkfish'}
want={FULL.get(k,k):min(g.taken[FULL.get(k,k)],a or 10**9) for k,a in ITEMS_ASKED if k not in('Dragon bones','coal b')} if scen not in('switch','crowd','nothing','cancel','never','blind') else {}
if g.given!=want: wrong.append(f'gave {g.given} not {want}')
if scen not in('switch','crowd','nothing','cancel','never','blind') and dict(ITEMS_ASKED).get('Coins') and g.given.get('Coins')!=1500000: wrong.append('wrong amount')
print('  ',g.said[-1],'| PROBLEM: '+'; '.join(wrong) if wrong else '| ok')
