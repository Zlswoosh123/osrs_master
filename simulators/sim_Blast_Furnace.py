import sys; from game import *
class G(Game):
    script='Blast_Furnace'; locked=(0,1); lost=0.03
    settings=dict(bag_slot=0,gloves_slot=1,keep_slots=[],bar='Mithril',gold=False,ore_slot=0,coal_slot=1,gold_slot=2,coal_inside=0,always_log_out=False)
    def setup(s):
        s.settings=dict(s.settings); n=s.scen
        for b in ('Steel','Adamant','Rune'):
            if n.startswith(b): s.settings['bar']=b
        if 'gold' in n: s.settings['gold']=True
        s.gold=s.settings['gold']; s.locked=(0,1) if s.gold else (0,)
        s.need={'Steel':1,'Mithril':2,'Adamant':3,'Rune':4}[s.settings['bar']]
        s.orename={'Steel':'Iron','Mithril':'Mithril','Adamant':'Adamantite','Rune':'Runite'}[s.settings['bar']]+'_ore'
        s.barname=s.settings['bar']+'_bar' if s.settings['bar']!='Rune' else 'Runite_bar'
        s.spr={'bag':wiki('Coal_bag'),'gaunt':wiki('Goldsmith_gauntlets'),'ice':wiki('Ice_gloves'),'ore':wiki(s.orename),'coal':wiki('Coal'),'gold':wiki('Gold_ore'),'bar':wiki(s.barname) if os.path.exists(ITEMS+f'{s.barname}.png') else wiki('Mithril_bar'),'gbar':wiki('Gold_bar') if os.path.exists(ITEMS+'Gold_bar.png') else wiki('Mithril_bar')}
        s.inv={0:'bag'}; s.worn='ice'; s.bag=0; s.f=collections.Counter(); s.d=collections.Counter(); s.menu=False
        if s.gold: s.inv[1]='gaunt'
        s.stock=collections.Counter(ore=10**6,coal=10**6,gold=10**6)
        if n=='runout': s.stock['ore']=27*4+10
        if n=='unlocked': s.locked=()
        if n=='logout': s.kick=0.01
        s.t=0; s.view='bank'
    def on_logout(s): s.view='bank'; s.menu=False
    def spots(s):
        o=[('belt',"AZURE",200,300,260,360),('disp','PINK',380,330,430,380)]
        o.append(('chest','RED',640,310,700,350) if s.scen=='side' else ('chest','RED',120,450,170,500))
        return o
    def click(s):
        s.tick()
        # beside the minimap: the chest can stand right of x=612
        if s.scen=='side' and s.logged and not s.bank and s.inside((640,700,310,350)): s.on_spot('chest'); return
        super().click()
    def on_spot(s,n):
        s.menu=False; s.events=[e for e in s.events if e[1].__name__!='walk']
        def walk():
            if n=='chest': s.bank=True
            elif n=='belt':
                if s.d['bar']+s.d['gbar']>0 and any(s.inv.get(i) in('ore','gold') for i in range(28)): s.bad['ore on the belt with bars waiting']+=1
                for i in list(s.inv):
                    k=s.inv[i]
                    if k in('ore','coal','gold'): s.f[k]+=1; del s.inv[i]
                s.after(2.5,s.smelt)
            else:
                if s.d['bar']+s.d['gbar']: s.menu=True
        s.after(3.5 if n!='belt' else 3.0,walk)
    def smelt(s):
        while s.f['gold'] : s.f['gold']-=1; s.d['gbar']+=1; s.st['gold with gauntlets' if s.worn=='gaunt' else 'gold WITHOUT gauntlets']+=1
        iron=s.settings['bar']=='Steel'
        while s.f['ore'] and s.f['coal']>=s.need: s.f['ore']-=1; s.f['coal']-=s.need; s.d['bar']+=1
        if iron and s.f['ore']: s.bad['iron bars']+=s.f['ore']; s.f['ore']=0
        if s.f['ore']: s.after(3,s.smelt); s.st['waiting ore']=max(s.st['waiting ore'],s.f['ore'])
        if s.f['coal']>254: s.bad['too much coal']+=1
    def on_key(s,k):
        if k=='space' and s.menu:
            s.menu=False
            if s.worn!='ice': s.bad['bars without ice gloves']+=1; return
            for b in('bar','gbar'):
                while s.d[b] and len(s.inv)<28: s.d[b]-=1; s.fill(b,1)
    def on_deposit(s):
        for i,k in list(s.inv.items()):
            if i in s.locked: continue
            s.st['banked '+k]+=1; del s.inv[i]
    def on_bank_slot(s,i):
        k={0:'ore',1:'coal',2:'gold'}.get(i)
        if not k: s.bad['bank slot %d'%i]+=1; return
        while len(s.inv)<28 and s.stock[k]>0: s.fill(k,1); s.stock[k]-=1
    def on_slot(s,i):
        k=s.inv.get(i)
        if k=='bag':
            if s.bank: s.bag=27
            else:
                while s.bag and len(s.inv)<28: s.fill('coal',1); s.bag-=1
        elif k in('gaunt','ice') and not s.bank: s.inv[i],s.worn=s.worn,k
        elif s.bank and k: s.bad['clicked item in bank '+k]+=1
g=G(int(sys.argv[2]),sys.argv[1] if sys.argv[1]!='normal' else '',float(sys.argv[3])); g.go(); print('  furnace',dict(g.f),'waiting',dict(g.d))
