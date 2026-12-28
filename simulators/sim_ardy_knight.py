import sys; from game import *
class G(Game):
    script='ardy_knight'; green=('food','neck'); lost=0.02
    settings=dict(clicks=(80,98),pouch_slot=0,green_item='Food',eat_below=(30,45),stop_below=10)
    def setup(s):
        s.spr={'pouch':wiki('Coin_pouch') if os.path.exists(ITEMS+'Coin_pouch.png') else wiki('Coal_bag'),'coins':wiki('Coins_1000'),'food':wiki('Jug_of_wine')}
        s.inv={1:'coins',**{i:'food' for i in range(2,28)}}; s.hp=99; s.p=0; s.stun=0; s.at=0; s.settings=dict(s.settings); s.x=300
        if s.scen=='logout': s.kick=0.002
        if s.scen=='nohp': s.hp=None; s.real=99
        if s.scen=='food': s.inv={1:'coins',2:'food'}
        s.gone=False
        if s.scen=='gone': s.after(1200,lambda:setattr(s,'gone',True))
        s.regen(); s.sway()
    def sway(s): s.x=300+s.rng.randint(-20,20); s.after(s.rng.uniform(3,15),s.sway)
    def regen(s):
        s.after(60,s.regen)
        if s.hp: s.hp=min(99,s.hp+1)
    def spots(s): return [] if s.gone else [('knight','BLUE',s.x,280,s.x+45,360)]
    def on_spot(s,n):
        now=clock[0]
        if now<s.stun: s.st['clicks while stunned']+=1; return
        if now-s.at<0.55: return
        s.at=now; s.st['tries']+=1
        if s.p>=84*1: pass
        if s.rng.random()<0.12:
            s.stun=now+4.8; s.st['stuns']+=1
            if s.hp: s.hp-=3; s.st['min hp']=min(s.st['min hp'] or 99,s.hp)
            if s.hp is not None and s.hp<=0: s.bad['DIED']+=1; s.hp=99
        elif s.p>=140: s.bad['pouches full']+=1
        else: s.p+=1; s.inv[0]='pouch'
    def on_slot(s,i):
        k=s.inv.get(i)
        if k=='pouch': s.p=0; del s.inv[0]; s.st['opened']+=1
        elif k=='food':
            del s.inv[i]; s.st['ate']+=1
            if s.hp: s.hp=min(99,s.hp+11)
g=G(int(sys.argv[2]),sys.argv[1] if sys.argv[1]!='normal' else '',float(sys.argv[3])); g.go()
