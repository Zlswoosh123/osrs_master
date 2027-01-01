import sys; from game import *
class G(Game):
    script='gem_crab'
    settings=dict(reclick_every=(200,290),eat_below=None,use_spec=True,spec_slot=20,spec_kind='Boosts you right away',spec_count=4,spec_every=(310,400))
    green=('food',)
    def setup(s):
        s.spr={'axe':wiki('Dragon_battleaxe'),'whip':wiki('Abyssal_whip'),'food':wiki('Jug_of_wine')}
        s.inv={20:'axe'}; s.worn='whip'; s.spec=100; s.hp=99; s.name=im('images/gemcrab_name.PNG'); s.here=False; s.fight=False; s.on=False; s.hung=0; s.off=[0,0]; s.last=-99
        s.settings=dict(s.settings); s.lastspec=0
        if s.scen=='hit': s.settings.update(spec_kind='Hits the crab')
        if s.scen=='food': s.settings.update(eat_below=(50,60)); s.inv.update({i:'food' for i in range(10)})
        if s.scen in ('hurt','blind','tinyfood'): s.settings.update(eat_below=(50,60)); s.inv.update({i:'food' for i in range(20)})
        if s.scen=='tinyfood': s.heal=0
        if s.scen=='blind': s.after(900,lambda:setattr(s,'hp',None))
        if s.scen=='logout': s.kick=0.03
        s.surface(); s.regen()
        s.dmg()
        s.after(1,lambda:(setattr(s.f2,'LOGOUT_WHEN_DONE',True),setattr(s.f2,'logout',s.log_out)))
    heal=15
    def dmg(s):
        if s.scen in ('hurt','tinyfood') and s.logged:     # hit hard, with or without the crab
            s.after(10,s.dmg); s.hp=max(1,s.hp-6); s.st['min hp']=min(s.st['min hp'] or 99,s.hp)
            if s.hp==1: s.bad['DIED']+=1
            return
        s.after(20,s.dmg)
        if s.scen=='food' and s.fight: s.hp=max(1,s.hp-3); s.st['min hp']=min(s.st['min hp'] or 99,s.hp)
    def regen(s): s.after(30,s.regen); s.spec=min(100,s.spec+10)
    # The world moves under you: off is how far you walked from the spot beside the crab. The cave only
    # opens once the crab is gone, and the name stays on the bar however far you walk (as in the game)
    def walk(s,dx,dy):
        if s.scen=='stuck' or s.scen=='trees' and s.rng.random()<0.6: s.st['way blocked']+=1; s.fight=s.scen=='stuck'; return
        s.off=[s.off[0]-dx,s.off[1]-dy]
    def on_floor(s):
        super().on_floor()
        if not s.near: return
        dx,dy=s.pos[0]-417,s.pos[1]-424; s.fight=False; s.after(2.5,lambda:s.walk(dx,dy)); s.st['walked away']+=1
    def log_out(s):
        s.tick()
        if s.here and s.near and s.fight: s.last=clock[0]
        if clock[0]-s.last<10: s.st['logout refused']+=1; clock[0]+=30; return False
        s.st['logged out']+=1; s.on_logout(); s.logged=False; return True
    def surface(s): s.here=True; s.near=False; s.off=[0,0]; s.st['crabs up']+=1; s.after(600,s.burrow)
    def burrow(s): s.here=False; s.fight=False; s.near=False; s.last=clock[0]; s.after(18,s.surface)
    def on_logout(s):
        s.tick()
        if s.fight: s.bad['logged out in fight']+=1
        s.events=[]; s.fight=False; s.armed=False; s.surface(); s.regen(); s.dmg()
    def spots(s):
        x,y=map(int,s.off); o=[]
        for n,c,x1,y1,x2,y2 in [('cave','BLUE',445,425,490,465)]+[('crab','PINK',310,320,400,410)]*s.near:
            x1,x2,y1,y2=max(x1+x,10),min(x2+x,600),max(y1+y,130),min(y2+y,650)
            if x2-x1>15 and y2-y1>15: o.append((n,c,x1,y1,x2,y2))
        return o
    def paint(s,d):
        if s.here and s.near: paste(d,s.name,260,75)
    def paint_key(s): return (s.here,s.near,*s.off)
    armed=False
    def on_spot(s,n):
        if n=='cave':
            if s.here and s.near: s.bad['clicked the blocked cave']+=1; s.fight=False; s.dialog=True; return
            s.after(9,lambda:setattr(s,'near',s.here))
        else:
            s.fight=True; s.off=[0,0]; s.last=clock[0]; s.dialog=False
            if s.armed: s.after(1.5,s.swing)
            if s.worn=='axe' and s.settings['spec_kind'][0]=='B': s.bad['fighting with axe']+=1
    def swing(s):
        if s.armed and s.fight and s.spec>=25: s.spec-=25; s.armed=False; s.st['specials']+=1
    def on_slot(s,i):
        if i==20: s.inv[20],s.worn=s.worn,s.inv[20]; s.armed=False; s.fight=False
        elif s.inv.get(i)=='food': del s.inv[i]; s.hp=min(99,s.hp+s.heal); s.st['ate']+=1; s.fight=False
    def click(s):
        s.tick()
        if s.logged and s.inside(s.f2.special_spots['spec_orb'],2):
            if s.settings['spec_kind'][0]=='B':
                if s.worn=='axe' and s.spec==100: s.spec=0; s.st['specials']+=1
                elif s.worn=='axe': s.bad['spec without energy']+=1
                else: s.st['orb with own weapon']+=1
            else:
                if s.worn!='axe': s.bad['spec with own weapon']+=1
                elif s.spec>=25: s.armed=not s.armed; s.st['orb toggled off']+=not s.armed
            return
        super().click()
g=G(int(sys.argv[2]),sys.argv[1] if sys.argv[1]!='normal' else '',float(sys.argv[3])); g.go(); print('  worn at end:',g.worn)
