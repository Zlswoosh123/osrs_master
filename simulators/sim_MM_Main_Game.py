import sys; from game import *
sys.argv_=sys.argv
from PIL import ImageDraw, ImageFont
REC={'Mammoth-might mix':'MMM','Mystic mana amalgam':'MMA',"Marley's moonlight":'MML','Alco-augmentator':'AAA','Azure aura mix':'AAM','Aqualux amalgam':'ALA','Liplack liquor':'LLL','Megalite liquid':'MLL','Anti-leech lotion':'ALL','Mixalot':'MAL'}
def ren(txt):
    f=ImageFont.truetype(ASSETS+'runescape.ttf',16); i=Image.new('1',(300,24)); ImageDraw.Draw(i).text((2,4),txt,font=f,fill=1); return np.array(i)
class G(Game):
    script='MM_Main_Game'; lost=0.03
    settings=dict(paste_every=(30,30))
    def setup(s):
        s.spr={'pot':wiki('Azure_aura_mix'),'raw':wiki('Mixalot'),'weed':wiki('Digweed')}
        s.new(); s.vat=''; s.station=None; s.orange=None; s.where='belt'; s.paste=60 if s.scen!='nopaste' else 2; s.boost=0; s.last={}
        if s.scen=='logout': s.kick=0.004
        if s.scen=='unread': s.orders=[]
        s.bloom()
    def bloom(s): s.after(s.rng.uniform(60,150),s.bloom); s.orange='plant'; s.st['blooms']+=1; s.after(19.8,lambda:s.orange=='plant' and setattr(s,'orange',None))
    def new(s): s.orders=[[n,False] for n in s.rng.choices(list(REC),k=3)]
    def paint(s,d):
        d[60:160,20:300]=(5,5,5)
        for (n,done),y in zip(s.orders,(74,99,126)):
            a=ren(f"{n} ({'done!' if done else REC[n]})"); a=a[:,:232-43]; h,w=a.shape; d[y:y+h,43:43+w][a]=(60,220,60) if done else (240,240,240)
    def paint_key(s): return tuple(map(tuple,s.orders))
    def spots(s):
        o=[('M','BLUE',100,300,125,325),('A','GREEN',140,300,165,325),('L','RED',180,300,205,325),('vat','PURPLE',240,300,280,340),('belt','YELLOW',420,500,470,540),('hop','DKYEL',60,520,100,560)]
        if s.orange=='plant': o.append(('plant','ORANGE',500,260,520,280))
        if s.station=='raw': o.append(('stat','ORANGE' if s.orange=='boost' else 'PINK',330,380,380,430))
        return o
    def go_to(s,w,near):
        t=0.6 if s.where==w else near; s.where=w; return t
    busy=0
    def on_spot(s,n):
        if n!='stat': s.working=False
        if n in 'MAL': s.after(s.go_to('levers',4.5),lambda:s.lever(n))
        elif n=='vat': s.after(1.0,s.take)
        elif n=='stat':
            if s.orange=='boost': s.orange=None; s.left-=3; s.st['boosts']+=1; return
            if not getattr(s,'working',False):
                s.working=True; s.left=12; s.after(s.go_to('station',4),s.work)
        elif n=='plant': s.after(s.go_to('plant',5),s.pick)
        elif n=='belt': s.after(s.go_to('belt',3.5),s.deliver)
        elif n=='hop': s.after(s.go_to('hop',5),lambda:setattr(s,'asking',True))
    asking=False
    def on_key(s,k):
        if k=='space' and s.asking: s.asking=False; s.paste=60; s.st['paste refills']+=1
    def lever(s,l):
        if len(s.vat)<3: s.vat+=l
    def take(s):
        if len(s.vat)<3: s.st['vat not full']+=1; return
        if s.paste<=0: s.st['no paste']+=1; return
        p,s.vat=s.vat,''; s.paste-=1
        if not any(sorted(REC[n])==sorted(p) and not d for n,d in s.orders): s.bad['potion nobody ordered '+p]+=1; return
        s.cur=p; s.station='raw'; s.fill('raw',1)
    def work(s):
        if not s.working or s.station!='raw': return
        s.left-=1
        if s.left<=0:
            s.station=None; s.working=False; s.orange=None if s.orange=='boost' else s.orange
            i=[k for k,v in s.inv.items() if v=='raw'][0]; s.inv[i]='pot'; s.st['potions']+=1
            for o in s.orders:
                if sorted(REC[o[0]])==sorted(s.cur) and not o[1]: o[1]=True; break
            return
        if s.orange is None and s.rng.random()<.08: s.orange='boost'; s.after(3,lambda:s.orange=='boost' and setattr(s,'orange',None))
        s.after(1.2,s.work)
    def pick(s):
        if s.orange=='plant': s.orange=None; s.fill('weed',1); s.st['digweed']+=1
    def on_slot(s,i):
        if s.selected is None: s.selected=i if i in s.inv else None
        else:
            if s.inv.get(s.selected)=='weed' and s.inv.get(i)=='pot': del s.inv[s.selected]; s.st['digweed used']+=1
            s.selected=None
    def deliver(s):
        if all(d for _,d in s.orders): s.inv={i:v for i,v in s.inv.items() if v=='weed'}; s.new(); s.st['delivered']+=3
        else: s.bad['delivered early']+=1
    def on_logout(s): s.orange=None; s.working=False; s.asking=False; s.after(60,s.bloom)
g=G(int(sys.argv[2]),sys.argv[1] if sys.argv[1]!='normal' else '',float(sys.argv[3])); g.go(); print('  inv',collections.Counter(g.inv.values()))
