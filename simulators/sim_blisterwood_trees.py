import sys; from game import *
class G(Game):
    script='blisterwood_trees'
    settings=dict(chops=(25,28),tap_every=(6,10))
    def setup(s):
        s.spr={'empty':im('images/bucket.png'),'sap':wiki('Bucket_of_bloodwood_sap'),'coal':wiki('Coal')}
        s.inv={i:'empty' for i in range(5 if s.scen!='full' else 28)}; s.wound=0; s.back=0; s.tap=0; s.fill=0; s.under=False; s.settings=dict(s.settings)
        if s.scen=='logout': s.kick=0.004
        s.need=25 if s.scen!='tough' else 34
        s.drip()
    def place(s):
        for i in range(28):
            if s.inv.get(i)=='empty': del s.inv[i]; s.under=True; s.fill=0; return
        s.under=False
    def on_logout(s): s.wound=0; s.events=[]; s.under=False; s.fill=0; s.drip(); s.st['buckets lost']+=1
    def drip(s):
        s.after(1.8,s.drip)
        if s.wound>=s.need and clock[0]-s.tap<14:
            if not s.under: s.place()
            if not s.under: return
            s.fill+=1
            if s.fill>=20: s.fill=0; s.wound=0; s.st['saps']+=1; s.fill_slot(); s.place()
    def fill_slot(s): s.fill_('sap')
    def fill_(s,w): 
        for k in range(28):
            if k not in s.inv: s.inv[k]=w; return
    def spots(s): return [('me','PINK',290,320,330,360),('tree','BLUE',340,250,440,345)]
    def on_spot(s,n):
        if n=='me': s.back=min(2,s.back+1)
        elif s.wound>=s.need: s.tap=clock[0]; s.back=0; s.st['taps']+=1
        else:
            if s.back==2: s.wound+=1; s.st['good chops']+=1
            else: s.st['weak chops']+=1
            s.back=0
            if not s.under: s.place()
            if s.wound>=s.need: s.tap=clock[0]
g=G(int(sys.argv[2]),sys.argv[1] if sys.argv[1]!='normal' else '',float(sys.argv[3])); g.go(); print('  end inv:',collections.Counter(g.inv.values()))
