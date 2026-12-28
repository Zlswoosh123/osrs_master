import sys; from game import *
class G(Game):
    script='Giants_Foundry'; lost=0.03
    settings=dict(metal1='Mithril',bank_slot1=0,metal2='Adamant',bank_slot2=1,sweet_spots=False)
    def setup(s):
        s.settings=dict(s.settings)
        if s.scen=='sweet': s.settings['sweet_spots']=True
        if s.scen=='logout': s.kick=0.008
        if s.scen=='single': s.settings['metal2']='(none)'
        s.spr={'m':wiki('Mithril_bar'),'a':wiki('Adamant_bar') if os.path.exists(ITEMS+'Adamant_bar.png') else wiki('Mithril_bar')}
        s.menuimg=im('images/GF_Menu.PNG'); s.stage='kovac'; s.window=False; s.parts=set(); s.tabn=None; s.bars=collections.Counter(); s.stock=10**6
        if s.scen=='runout': s.stock=28*2+10
        s.talk=0; s.sweet=False; s.busy=False; s.qual=100
        if s.scen=='midsword': s.start_sword()
    def paint(s,d):
        if s.window: d[170:560,60:520]=(41,53,62); paste(d,s.menuimg,215,186)
    def paint_key(s): return s.window
    def start_sword(s): s.stage='forge'; s.prog=0; s.temp='ok'; s.qual=100; s.busy=False; s.sweet=False
    def spots(s):
        if s.window: return []
        g=s.stage; B=('bank','YELLOW',60,520,110,560); o=[B]
        if g in('kovac','kovac2'): o.append(('kovac','BLUE',300,300,340,360))
        elif g=='jig': o.append(('jig','BLUE',400,300,460,340))
        elif g=='fill': o.append(('cruc','BLUE',200,300,250,350))
        elif g=='full': o.append(('cruc','GREEN',200,300,250,350))
        elif g=='poured': o.append(('jig','BLUE',400,300,460,340))
        elif g=='forge':
            if s.temp!='ok': o.append(('lava','PINK',150,240,190,280))
            else: o.append(('mach','PURPLE' if s.sweet else 'GREEN',320,430,380,480))
        return o
    def on_spot(s,n):
        g=s.stage
        if n=='bank': s.after(3,lambda:setattr(s,'bank',True)); return
        if n=='kovac': s.after(3,lambda:(setattr(s,'talk',1),setattr(s,'dialog',True)))
        elif n=='jig' and g=='jig': s.after(1.2,lambda:(setattr(s,'window',True),setattr(s,'parts',set())))
        elif n=='jig' and g=='poured': s.after(2.5,s.start_sword)
        elif n=='cruc' and g=='fill': s.after(2.6 if not s.bars else .7,lambda:setattr(s,'cmenu',True))
        elif n=='cruc' and g=='full': s.after(4,lambda:setattr(s,'stage','poured'))
        elif n=='lava':
            if not s.busy: s.busy=True; s.after(5,lambda:(setattr(s,'temp','ok'),setattr(s,'busy',False)))
        elif n=='mach':
            if s.sweet: s.sweet=False; s.st['sweet hits']+=1; s.prog+=1; return
            if not s.busy: s.busy=True; s.after(2.4,s.hit)
    cmenu=False
    def hit(s):
        if s.stage!='forge' or not s.busy: return
        if s.temp!='ok': s.busy=False; return
        s.prog+=1
        if s.prog>=24: s.stage='kovac'; s.busy=False; s.st['swords ready']+=1; return
        if s.prog%5==0: s.temp='off'; s.busy=False; return
        if s.scen=='sweet' and s.rng.random()<.2: s.sweet=True; s.after(1.5,lambda:setattr(s,'sweet',False))
        s.after(1.8,s.hit)
    def on_key(s,k):
        if k=='space' and s.talk:
            s.talk+=1
            if s.talk==3: s.dialog=False
        elif k=='1' and s.talk>=3: s.talk=0; s.stage='jig'; s.dialog=False
        elif s.cmenu and k in '123456':
            want={'4':'m','5':'a'}.get(k); s.cmenu=False
            n=[i for i,v in s.inv.items() if v==want]
            if not n: s.st['key for no bars '+k]+=1; return
            for i in n: del s.inv[i]
            s.bars[want]+=len(n)
            if sum(s.bars.values())==28:
                s.st['mix '+str(sorted(s.bars.values()))]+=1; s.stage='full'; s.bars.clear()
    def click(s):
        s.tick()
        if s.window and s.logged and s.rng.random()>=s.lost:
            for i,(x1,x2,y1,y2) in enumerate([(105,150,315,324),(105,150,355,365),(105,150,397,408)]):
                if s.inside((x1,x2,y1,y2),3): s.tabn=i
            if s.inside((268,384,325,333),3) and s.tabn is not None: s.parts.add(s.tabn)
            if s.inside((438,480,270,282),3) and len(s.parts)==3: s.window=False; s.stage='fill'; s.tabn=None
            return
        super().click()
    def on_bank_slot(s,i):
        if i>1: s.bad['bank slot']+=1; return
        n=min(s.xamt,28-len(s.inv),s.stock); s.fill('ma'[i],n); s.stock-=n
    def on_logout(s): s.window=False; s.talk=0; s.cmenu=False; s.busy=False
    def on_floor(s): s.st['floor clicks']+=1; s.busy=False
g=G(int(sys.argv[2]),sys.argv[1] if sys.argv[1]!='normal' else '',float(sys.argv[3])); g.go(); print('  stage',g.stage,'inv',collections.Counter(g.inv.values()))
