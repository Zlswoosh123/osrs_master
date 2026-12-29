"""Simulated fights for AIO_Combat.py: python3 sim_combat.py <scenario> <seed> <hours>
Scenarios: normal, walks (left click only walks), big (large monsters, gaps in the outlines), restless (monsters keep walking), nomark (no click crosses), nomiddle, food, nofood, aggressive, onehit, ammo, others, empty, logout, kills. Draws the health box
the way RuneLite's Opponent Information plugin does (old target until the new one is hit, 5 s after the fight).
"""
import sys, math
from game import *
import game
ME=(417,424)
class G(Game):
    script='AIO_Combat'; green=('food',); settings={}
    def setup(s):
        sc=s.scen or 'normal'; f=s.f2
        eat=None if sc in('normal','onehit','ammo','others','empty','kills','logout','nomiddle','restless','nomark','walks','big') else (20,25)
        mod('combat_box',settings=dict(monster_color='PINK',kills=40 if sc=='kills' else None,eat_below=eat,
            tile_color='TEAL' if sc in('nofood','aggressive') else '(none)',middle_color='(none)' if sc=='nomiddle' else 'YELLOW',run_hours=s.hours,camera_zoom=None,
            short_break_every=(4,12),short_break_length=(20,150),long_break_every=(45,100),long_break_length=(5,13)))
        COL['TEAL']=(255,255,0)
        s.spr={'food':wiki('Jug_of_wine')}; s.inv={i:'food' for i in range({'food':28,'aggressive':28,'nofood':5}.get(sc,0))}
        if sc=='logout': s.kick=0.03
        s.maxhp=s.hp=40; s.xp=15000; s.runes=60 if sc=='ammo' else 10**9
        s.world=[0,0]; s.n=0; s.mon={}; s.target=None; s.box=None; s.box_until=None; s.hit_seen=0; s.last_combat=-99; s.killed=0; s.lastbite=0
        for _ in range(0 if sc=='empty' else 6): s.spawn()
        if sc!='nomark':
            from PIL import ImageSequence
            s.marks={k:[x.convert('RGBA').copy() for x in ImageSequence.Iterator(Image.open(f'{ASSETS}{n}_x_click.webp'))] for k,n in (('miss','Yellow'),('hit','Red'))}
        s.turn=0; s.safe=False; s.tick6()
        def later(): f.LOGOUT_WHEN_DONE=True; f.logout=s.try_logout
        s.after(0.5,later)
        s.after(1,s.regen)
    mark=None
    def shot(s,l,t,r,b):
        im=super().shot(l,t,r,b)
        if s.mark and clock[0]-s.mark[2]<.4:
            fr=int((clock[0]-s.mark[2])*10); c=s.marks[s.mark[1]][fr]; im.paste(c,(int(s.mark[0][0])-8-l,int(s.mark[0][1])-8-t),c)
            p=int(s.pos[0])-l,int(s.pos[1])-t      # the pointer is on top of it
            from PIL import ImageDraw; ImageDraw.Draw(im).polygon([p,(p[0],p[1]+15),(p[0]+10,p[1]+10)],fill=(255,255,255),outline=(0,0,0))
        return im
    def on_floor(s): super().on_floor(); s.cross('miss')
    def cross(s,k):
        if s.marks: s.mark=(tuple(s.pos),k,clock[0])
    marks=None
    @property
    def big(s): return 3 if s.scen=='big' else 1
    def frame(s):
        d=super().frame()
        if s.scen!='big' or not s.logged: return d
        d=d.copy()
        for n,c,x1,y1,x2,y2 in s.spots():
            if c=='PINK': d[y1+20:y1+40,x1-3:x1+4]=(70,90,80); d[y2-3:y2+4,x2-40:x2-15]=(70,90,80)
        return d
    def try_logout(s):
        clock[0]+=8
        if clock[0]-s.last_combat<10: s.st['logout refused']+=1; return False
        s.logged=False; s.on_logout(); s.st['logouts']+=1; return True
    def regen(s): s.after(60,s.regen); s.hp=min(s.maxhp,s.hp+1)
    def spawn(s):
        s.n+=1; r=s.rng
        s.mon[s.n]=dict(x=r.uniform(-280,280),y=r.uniform(-260,260),hp=12,max=12,bar=0,other=s.scen=='others' and r.random()<.5,dead=False)
    def scr(s,m): return m['x']-s.world[0]+ME[0],m['y']-s.world[1]+ME[1]
    def tick6(s):
        s.after(0.6,s.tick6); r=s.rng; s.turn+=1
        if not s.logged: return
        for k,m in list(s.mon.items()):
            if m['dead']: continue
            if k!=s.target and r.random()<(.8 if s.scen in('restless','nomark') else .12): m['x']=max(-280,min(280,m['x']+r.choice((-24,0,24)))); m['y']=max(-260,min(260,m['y']+r.choice((-24,0,24))))
            if m['other']:
                m['bar']=clock[0]+5
                if r.random()<.02: s.die(k,mine=False)
        t=s.mon.get(s.target)
        if s.target is None and not s.safe and s.scen in('aggressive','nofood') and r.random()<.1 and s.mon:
            near=[k for k,m in s.mon.items() if not m['dead'] and math.dist(s.scr(m),ME)<150]
            if near: s.target=near[0]; s.st['attacked by']+=1
        if t and not t['dead']:
            x,y=s.scr(t); d=math.dist((x,y),ME)
            if t['other']: s.target=None; s.st['someone else']+=1; s.lose(); return
            if d>40: f=min(48,d-30)/d; s.world[0]+=(x-ME[0])*f; s.world[1]+=(y-ME[1])*f
            elif s.turn%4==0:
                if s.runes>0:
                    s.runes-=1; s.last_combat=clock[0]; h=12 if s.scen=='onehit' else r.choice((0,0,1,2,3,4)); h=min(h,t['hp'])
                    if s.scen=='onehit' and r.random()<.3: h=0
                    t['hp']-=h; s.xp+=h*4; t['bar']=clock[0]+6; s.box=s.target; s.box_until=None; s.shown=t['hp']/t['max']
                    if t['hp']<=0: s.die(s.target)
                elif s.box==s.target: pass
            if s.target and s.turn%4==2 and s.eatok():
                s.last_combat=clock[0]; h=r.choice((0,0,0,1,2,3)) if s.scen in('food','nofood','aggressive') else r.choice((0,0,0,0,0,1)); s.hp-=h
                if s.scen not in('food','nofood','aggressive'): s.hp=max(5,s.hp)
                if s.hp<=0: s.bad['DIED']+=1; s.hp=40
                s.st['min hp']=min(s.st['min hp'] or 99,s.hp)
        if s.box_until and clock[0]>s.box_until: s.box=None; s.box_until=None
    def eatok(s): return True
    def lose(s): s.box_until=clock[0]+5
    def die(s,k,mine=True):
        m=s.mon[k]; m['dead']=True; m['hp']=0
        if mine: s.killed+=1; s.target=None; s.lose()
        s.after(1.8,lambda:s.mon.pop(k,None)); s.after(s.rng.uniform(5,25),s.spawn)
    def on_logout(s): s.target=None; s.box=None; s.box_until=None
    def maybe_kick(s):
        ev=s.events; super().maybe_kick()
        if not s.logged: s.events=ev
    def seen(s,x,y): return (30<x<570 or 630<x<800 and 260<y<440) and 110<y<620
    def click(s):
        s.tick()
        if s.logged and 600<s.pos[0]<815 and 240<s.pos[1]<466:
            for z in reversed(s.spots()):
                if s.inside((z[2],z[4],z[3],z[5]),2): return s.on_spot(z[0])
            return s.on_floor()
        super().click()
    def spots(s):
        o=[]
        tx,ty=200-s.world[0]+ME[0]-417+0,560-s.world[1]-0
        if s.scen in('nofood','aggressive') and 20<tx<560 and 90<ty<600: o.append(('tile','TEAL',int(tx),int(ty),int(tx)+26,int(ty)+26))
        x,y=s.scr(dict(x=0,y=0))
        if s.seen(x,y): o.append(('mid','YELLOW',int(x)-13,int(y)-13,int(x)+13,int(y)+13))
        for k,m in s.mon.items():
            x,y=s.scr(m)
            if not m['dead'] and s.seen(x,y): o.append((k,'PINK',int(x)-14*s.big,int(y)-16*s.big,int(x)+14*s.big,int(y)+16*s.big))
        return o
    def ring(s): return int((clock[0]-s.t0)%60*6)//12*12
    def paint_key(s): return (s.ring() if s.hp<s.maxhp else 0,s.box,getattr(s,'shown',0) if s.box else 0,s.xp,int(clock[0]*2) if s.scen=='others' else 0,s.target)
    def paint(s,d):
        if s.hp<s.maxhp:                          # RuneLite's Regeneration Meter ring around the heart
            yy,xx=np.mgrid[75:110,630:670]; q=np.hypot(xx+.5-651,yy+.5-91.5); an=(np.degrees(np.arctan2(xx+.5-651,91.5-yy-.5))+360)%360
            d[75:110,630:670][(q>=12)&(q<=14)&(an<=s.ring())]=(0,6,255)
        if s.box:
            d[49:86,17:146]=(31,37,43); d[68:84,19:144]=(17,18,96); w=int(125*s.shown); d[68:84,19:19+w]=(52,136,4)
            s.text(d,'orb',str(int(s.shown*12)),70,72,(255,255,255))
        s.text(d,'orb',str(s.xp),560,38,(230,230,230))
        for k,m in s.mon.items():
            x,y=map(int,s.scr(m))
            if m['bar']>clock[0] and 30<x<560 and 100<y<620: d[y-26:y-21,x-15:x+15]=(0,255,0)
    def on_spot(s,n):
        if s.scen=='walks' and n not in('mid','tile'): return s.on_floor()
        s.cross('miss' if n in('mid','tile') else 'hit')
        if n=='mid':
            s.st['walked to the middle']+=1; s.target=None; s.lose(); s.after(4,lambda:s.world.__setitem__(slice(None),[0,0])); return
        if n=='tile':
            s.st['tile']+=1; s.target=None; s.lose(); s.safe=True; s.last_combat=clock[0]
            return
        if s.target==n: s.st['clicked own target']+=1
        elif s.target: s.st['switched in fight']+=1
        s.target=n; s.safe=False; s.st['attacks']+=1
    def on_slot(s,i):
        if s.inv.get(i)=='food':
            if clock[0]-s.lastbite<1.8: s.st['too fast bite']+=1; return
            s.lastbite=clock[0]
            if s.hp>30: s.bad['ate at '+str(s.hp)]+=1
            del s.inv[i]; s.hp=min(s.maxhp,s.hp+11); s.st['ate']+=1
if __name__=='__main__':
    g=G(int(sys.argv[2]),sys.argv[1] if sys.argv[1]!='normal' else '',float(sys.argv[3])); g.go()
    out=open('out.txt').read() if '-v' not in sys.argv else ''
    import re
    k=re.findall(r'(\d+)(?:/\d+)? kills',out); print(f'   really killed {g.killed}, counted {k[-1] if k else 0}, food left {len(g.inv)}')
