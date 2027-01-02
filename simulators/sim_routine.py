"""routine.py, AIO_Crafting.py, AIO_Processing.py and AIO_Magic.py at one bank with tabs, using the real settings
windows' code (it writes presets files into the copy of the repo that it tests).
scenarios: normal logout option optionkick runout allout leftover emptystart locked short fish* herb* swap*
pie piemiss piemoved piestop: four ingredients; many misclicks; the bank's order changes after 10 min
stop gemstop gemstopoften fishstop: level-ups interrupt (gem*: one tool on 27 items)
swapxprompt optionxprompt: the bank asks for an amount when X is clicked. swapxdead: X can't be chosen
end-<preset>-<material that runs out>-<then>: the last materials. preset (craft): fletch (locked knife, real
  pictures of logs), two, pie; (process): cook; material: its bank slot 0-3; then: keep = a placeholder stays,
  next = the next usable item moves up, junk = one that can't be used does, none = nothing left behind it.
  Add -now: the bank moves items up while it's open (else once it closes), -num: draw the numbers on the
  stacks, -kick: random logouts. Says how many were made of how many. `routine end-cook-0-junk` works too.
stack*: tips on bolts, both stacks taken out once (bank_once). stackheld: starts with them in the inventory.
  stackout: the tips run out, a placeholder stays; stacknext / stackjunk: other tips / something useless move up.
  routine: stacktool: a step before it swaps its own tool in and out. stackkeep: a step's locked tool stays in slot 0.
  Add kick (logouts), stop (level-ups), slow (3 ticks instead of 2), blind (the numbers can't be read).
alch*: an alch step between two others. Ten items on two rows of the bank, runes in another tab. Add: low
  (Low alch), few (small stacks, so all get used up), staff (nature runes and a fire staff; an axe is worn),
  bare (no weapon worn), worn (the same staff is worn already; wornonly: and none is in the bank; nof4: the
  equipment tab doesn't open), lowlevel (the staff can't be worn), move (no placeholders: the next item moves up), bad
  (some can't be alched, ask to confirm, or have no noted form), runes (they run out), switch (the bank's
  note button is on and its placeholder button off at the start), arc (on Arceuus), nodrag (the game
  ignores drags), only (no other steps), kick (logouts), swapped (runes and staff filled in the wrong way
  round), places (the alch preset says where the runes are, not the Tool slot). Says whether any item got lost.
  magic alch*: AIO_Magic.py on its own, with the same words. Add: tele (a teleport after every alch: it leaves
  the bank), teleonly, total (200 casts).
tele*: routine only. Alch + teleport between two other steps, with the words of alch*. Add: near (the banker is in
  sight where most teleports land), noanswer (nobody answers the popup that asks to walk back), last (it's the
  last step and has no limit), teleonly.
dailyherbhand*: fruit, herbs by hand, arrows, alching (Tool slot filled in although its preset says it all) and
  crafting in one routine. Add: notab (this account doesn't have the herbs' tab), warnall (the game asks to
  confirm every alch), kick (logouts), boom (an error in the script of the fruit step), loop (logged out again
  within seconds, all the time, after 20 min), bankgone (no banker any more after 20 min).
...oldknife (added to any scenario): another script left a knife in locked slot 0, and slot 5 is locked but empty.
fruitplain: fruit first, and no step has a tool. fruit*: a fruit basket step between two others. fruitout: the fruit runs out. fruitkick: logouts.
othertab: the bank opens on the main tab, at the start and after every login; the presets say which tab their
  materials are in, the routine's steps don't. othertabkick: random logouts. othertabblank: nothing says it
  (craft and process can't work then).
Every routine first collects from the Grand Exchange (ge_collect.py): 4 items are waiting. collect*, otherwise
  like normal: collectnothing (none waiting), collectkick (logged out while collecting), collectfull (the bank
  is full), collectnomenu (the banker has no Collect), collectnowindow (it never opens), collectpin (it asks for
  the bank PIN first), collectbank (the bank is open at the start), collecterror (an error in ge_collect.py).
clerk clerklogout: a clerk beside the banker, whose hover text covers the banker; a login leaves the pointer there. SIM_NOMENU=1: the make menu's title isn't drawn, so the script can't see it.
  xvfb-run -a python3 sim_routine.py <routine|craft|process|magic> <scenario> <seed> <hours>"""
import sys, os, json
import game; from game import *
# SIM_WATCH=1: pretend the VM is linked to the dashboard, draw the numbers on the bank stacks and check what gets reported
WATCH=bool(os.environ.get('SIM_WATCH'))
MODE,SCEN,SEED,HOURS=sys.argv[1],sys.argv[2],int(sys.argv[3]),float(sys.argv[4])
_mod=game.mod; game.mod=lambda n,**k: None if n.endswith('_box') else _mod(n,**k)      # the real windows
H=str(HOURS)
craft=dict(steps=[dict(a='0-13',b='14-27',actions='14',ticks='2')],bank_slots='0,1',object_count='100000',run_hours=H,bank_color='PINK',banking=True)
if 'option' in SCEN: craft['steps'][0]['option']='3'      # the game's own default makes something else
gems=dict(steps=[dict(a='0',b='1-27',actions='27',ticks='2')],bank_slots='0',keep_slots='0',object_count='100000',run_hours=H,bank_color='PINK',banking=True)
arrows=dict(craft,steps=[dict(a='1-13',b='14-26',actions='13',ticks='2')],finish_watch='Highest Slot B slot')
cook=dict(processor_color='GREEN',walk_ticks='4',actions_per_trip='28',ticks_per_action='4',bank_slot='0',total_actions='100000',run_hours=H)
if 'inv' in SCEN: cook.update(use_inv_slot=True,inv_slots='0',finish_early=True)     # like GE Cooking
steps=[dict(preset='Processing: cook',tab='Tab 2',minutes='12-20',count=''),dict(preset='Crafting: craft',tab='Tab 1',minutes='',count='150-250'),dict(preset='Crafting: arrows',tab='Tab 3',minutes='10',count='100')]
if SCEN.startswith('locked'): steps=[dict(preset='Crafting: gems',tab='Tab 4',minutes='10-15',count=''),dict(preset='Processing: cook',tab='Tab 2',minutes='10-15',count=''),dict(preset='Crafting: arrows',tab='Tab 3',minutes='',count='100-200')]
if SCEN=='short': steps=[dict(preset='Crafting: craft',tab='Tab 1',minutes='1',count='100'),dict(preset='Crafting: arrows',tab='Tab 3',minutes='1',count='100')]
pies=dict(craft,steps=[dict(a='0-13',b='14-27',actions='14',ticks='2')])
if SCEN.startswith('swap'):      # a knife step, a step that needs slot 0, and one with another tool or the same one
    steps=[dict(preset='Crafting: craft',tab='Tab 1',minutes='8-12',count=''),dict(preset='Crafting: gems2',tab='Tab 4',minutes='',count='100-150',tool_slots='1'),
           dict(preset='Crafting: gems2',tab='Tab 5',minutes='6',count='',tool_slots='1',tool_tab='Tab 4') if 'same' in SCEN else dict(preset='Crafting: gems2',tab='Tab 6',minutes='6',count='',tool_slots='2'),
           dict(preset='Processing: cook',tab='Tab 2',minutes='6',count='')]
gems2=dict(gems)
# herb*: a herb cleaning step (Degrime). herbrunes: its runes come out of the bank. herbwrong: not on
# Arceuus. herbfix: not on Arceuus until a pause after 20 min. herblogout: random logouts.
# herbhand*: click the herbs instead, not on Arceuus. herbhandlogout: with random logouts.
HERB='herb' in SCEN
if HERB:
    steps=[dict(preset='Crafting: craft',tab='Tab 1',minutes='6-9',count=''),dict(preset='Herb cleaning: herbs',tab='Tab 7',minutes='6-9',count=''),dict(preset='Processing: cook',tab='Tab 2',minutes='6',count='')]
    if 'first' in SCEN: steps=steps[1:]+steps[:1]
    if 'runes' in SCEN: next(x for x in steps if 'herbs' in x['preset']).update(tool_slots='0 all',tool_tab='Tab 8')
json.dump({'presets':{'herbs':dict(**(dict(method='Click the herbs') if 'hand' in SCEN else {}),bank_slot='0',keep_slots='0' if 'runes' in SCEN else '',total_herbs='100000',run_hours=H)}},open(R+'/herb_clean_presets.json','w'))
json.dump({'presets':{'gems2':gems2,'craft':craft,'gems':gems,'arrows':arrows}},open(R+'/presets.json','w'))
json.dump({'presets':{'cook':cook}},open(R+'/processing_presets.json','w'))
json.dump({'presets':{'r':dict(steps=steps,run_hours=H,short_break_every='4-18',short_break_length='20-90',long_break_every='45-100',long_break_length='5-13')}},open(R+'/routine_presets.json','w'))
PIE='pie' in SCEN
if PIE:                                                   # four ingredients, three steps
    pie=dict(craft,bank_slots='0-3',steps=[dict(a='0-6',b='7-13',actions='7',ticks='2'),dict(a='7-13',b='14-20',actions='7',ticks='2'),dict(a='14-20',b='21-27',actions='7',ticks='2')])
    json.dump({'presets':{'craft':pie}},open(R+'/presets.json','w'))
STACK=SCEN.startswith('stack')
if STACK:
    tip=dict(craft,steps=[dict(a='0',b='1',actions='10',ticks='2')],bank_once=True,banking=False,keep_slots='0')      # as Zac filled it in
    json.dump({'presets':{'craft':tip,'arrows':arrows,'gems':gems,'gems2':gems2}},open(R+'/presets.json','w'))
    if MODE=='routine': json.dump({'presets':{'r':dict(steps=[dict(preset='Crafting: craft',tab='Tab 9',minutes='5-8',count=''),
        *([dict(preset='Crafting: gems2',tab='Tab 4',minutes='5',count='',tool_slots='1')] if 'tool' in SCEN else [dict(preset='Crafting: gems',tab='Tab 4',minutes='5',count='')] if 'keep' in SCEN else []),steps[0]],run_hours=H)}},open(R+'/routine_presets.json','w'))
if 'gem' in SCEN: json.dump({'presets':{'craft':gems}},open(R+'/presets.json','w'))      # one tool on 27 items
END=SCEN.split('-') if SCEN.startswith('end-') else None
if END:
    fletch=dict(gems,steps=[dict(a='0',b='1-27',actions='27',ticks='2',option='1')])
    if END[1]=='pie': pies=dict(craft,bank_slots='0-3',finish_watch='Highest Slot B slot',steps=[dict(a=f'{7*i}-{7*i+6}',b=f'{7*i+7}-{7*i+13}',actions='7',ticks='2') for i in range(3)])
    json.dump({'presets':{'craft':dict(fletch=fletch,two=craft,pie=pies).get(END[1],craft),'arrows':arrows}},open(R+'/presets.json','w'))
    if END[1]=='cook' and MODE=='routine': json.dump({'presets':{'r':dict(steps=steps[:2],run_hours=H)}},open(R+'/routine_presets.json','w'))
DAILY=SCEN.startswith('daily')
ALCH=SCEN.startswith(('alch','tele','daily'))
FRUIT=SCEN.startswith(('fruit','daily'))
if ALCH:
    json.dump({'presets':{'al':dict(spell='Low alch' if 'low' in SCEN else 'High alch',bank_slots='0' if 'move' in SCEN else '0-9',keep_places='move' not in SCEN,staff='staff' in SCEN)}},open(R+'/alch_presets.json','w'))
    if MODE=='magic' or 'places' in SCEN or 'tele' in SCEN or DAILY:
        rs,st=('2','0') if 'swapped' in SCEN else ('0','2') if 'staff' in SCEN else ('0, 1','')
        new=dict(from_bank=True,rune_slots=rs+(', 3' if 'tele' in SCEN else ''),staff_slot=st,rune_tab='Tab 8',item_tab='Tab 9',staff=False,run_hours=H,total_casts='200' if 'total' in SCEN else '',
            mode='Teleport' if 'teleonly' in SCEN else 'Alch + teleport (max XP)' if 'tele' in SCEN else 'Alch')
        d=json.load(open(R+'/alch_presets.json')); d['presets']['al'].update(new); json.dump(d,open(R+'/alch_presets.json','w'))
    al=dict(preset='Alch: al',tab='Tab 9',minutes='' if 'few' in SCEN else '8-12',count='',tool_slots='' if 'places' in SCEN else '2, 0' if 'swapped' in SCEN else '0, 2' if 'staff' in SCEN else '0, 1',tool_tab='' if 'places' in SCEN else 'Tab 8')
    json.dump({'presets':{'r':dict(steps=[al] if 'only' in SCEN else [dict(preset='Crafting: craft',tab='Tab 1',minutes='4',count=''),al,dict(preset='Crafting: gems2',tab='Tab 4',minutes='4',count='',tool_slots='1')],run_hours=H)}},open(R+'/routine_presets.json','w'))
    if MODE=='routine' and 'tele' in SCEN:
        al.update(tool_slots='',tool_tab='',preset='Magic: al',minutes='' if 'last' in SCEN or 'few' in SCEN else '8-12')
        other=dict(preset='Crafting: gems2',tab='Tab 4',minutes='4',count='',tool_slots='1'); first=dict(preset='Crafting: craft',tab='Tab 1',minutes='4',count='')
        json.dump({'presets':{'r':dict(steps=[al] if 'only' in SCEN and 'teleonly' not in SCEN else [first,other,al] if 'last' in SCEN else [first,al,other],run_hours=H)}},open(R+'/routine_presets.json','w'))
    ITEMS_=[f'a{i}' for i in range(10)]; KIND={}
    if 'warnall' in SCEN: KIND=dict.fromkeys(ITEMS_,'warn')
    if 'bad' in SCEN: KIND={'a1':'junk','a2':'warn','a4':'odd'}
if FRUIT:
    json.dump({'presets':{'oranges':dict(run_hours=H)}},open(R+'/fruit_basket_presets.json','w'))
    json.dump({'presets':{'r':dict(steps=[dict(preset='Fruit baskets: oranges',tab='Tab 9',minutes='6-9',count=''),dict(preset='Crafting: craft',tab='Tab 1',minutes='5',count='')] if 'plain' in SCEN else [dict(preset='Crafting: craft',tab='Tab 1',minutes='5',count=''),dict(preset='Fruit baskets: oranges',tab='Tab 9',minutes='6-9',count=''),dict(preset='Crafting: gems2',tab='Tab 4',minutes='4',count='',tool_slots='1')],run_hours=H)}},open(R+'/routine_presets.json','w'))
OTHER=SCEN.startswith('othertab')
if OTHER and 'blank' not in SCEN:
    json.dump({'presets':{'craft':dict(craft,bank_tab='Tab 1'),'arrows':dict(arrows,bank_tab='Tab 3')}},open(R+'/presets.json','w'))
    json.dump({'presets':{'cook':dict(cook,bank_tab='Tab 2')}},open(R+'/processing_presets.json','w'))
    json.dump({'presets':{'r':dict(steps=[dict(x,tab='') for x in steps],run_hours=H)}},open(R+'/routine_presets.json','w'))
if DAILY:
    daily=dict(minutes='5-9',count='100-400')
    json.dump({'presets':{'r':dict(steps=[dict(daily,preset='Fruit baskets: oranges',tab='Tab 5',count='40-90'),dict(daily,preset='Herb cleaning: herbs',tab='Tab 7'),dict(daily,preset='Crafting: arrows',tab='Tab 3'),
        dict(daily,preset='Alch: al',tab='Tab 9',tool_slots='0,1',tool_tab='Tab 1'),dict(daily,preset='Crafting: craft',tab='Tab 1',tool_tab='Tab 7')],run_hours=H,long_break_every='25-45',long_break_length='5-13')}},open(R+'/routine_presets.json','w'))
os.environ['OSRS_PRESET']={'routine':'r','craft':'craft','process':'cook','magic':'al'}[MODE]
def dot(c):
    q=np.zeros((20,20,4),np.uint8); cv2.circle(q,(10,10),8,(*c,255),-1); cv2.circle(q,(10,10),8,(0,0,1,255),1); return q
TABS={1:[],2:['A','B'],3:['raw'],4:['shaft','head'],5:['gem','chisel'],6:['ruby'],7:['log','x','knife'],8:['grimy'],9:['rune'],10:['shell','fr1','fr2','fr3']}
MAKES={('iknife','logs'):'shaft',('iknife','oak'):'shaft',('A','B2'):'AB',('A','B'):'AB',('shaft','head'):'arrow',('chisel','gem'):'cut',('chisel','ruby'):'cutruby',('knife','log'):'bow',('tips','bolts'):'tipped',('tips2','bolts'):'tipped2',('shell','fr1'):'pie1',('pie1','fr2'):'pie2',('pie2','fr3'):'pie3'}
A=ASSETS+'menu_'
MENU={True:cv2.imread(A+'unlock.png'),False:cv2.imread(A+'lock.png')}
# fish*: real pictures of raw / cooked / burnt fish (FISH=salmon|monkfish|...), which look much alike.
# fishstop: level-ups interrupt. fishshift: the stack runs out and the next bank item moves into its place.
FISH=os.environ.get('FISH','salmon'); SPR=ASSETS
TITLE=cv2.imread(ASSETS+'make_menu_title.png'); NOMENU=bool(os.environ.get('SIM_NOMENU'))
STACKS=set()
BANKER_MENU,BOX=cv2.imread(ASSETS+'menu_banker.png'),cv2.imread(ASSETS+'collection_box.png')     # the real ones, 4 places filled
def box_place(i): return 23+(i%8)//2*110+(i%2)*44,74+i//8*84     # the top left corner of a place in the window
def f2_spots(): return game.f2.inventory_spots
class G(Game):
    script={'routine':'routine','craft':'AIO_Crafting','process':'AIO_Processing','magic':'AIO_Magic'}[MODE]; lost=0.03
    def setup(s):
        s.spr={k:dot(c) for k,c in dict(A=(200,40,40),B=(40,200,40),AB=(40,220,220),raw=(180,150,220),cooked=(30,90,160),shaft=(90,130,170),head=(200,200,210),arrow=(120,60,200),chisel=(150,150,150),gem=(220,40,200),cut=(250,160,60),ruby=(60,20,180),cutruby=(90,60,240),log=(40,80,120),x=(9,99,9),knife=(180,180,180),bow=(230,230,60),shell=(120,170,200),fr1=(60,60,230),fr2=(60,160,60),fr3=(0,90,220),pie1=(90,120,250),pie2=(120,220,150),pie3=(20,190,250)).items()}
        if 'fish' in SCEN:
            for k,f in dict(raw='raw_'+FISH,cooked=FISH,burnt='burnt').items(): s.spr[k]=im(f'{SPR}{f}.png')
        else: s.spr['burnt']=s.spr['cooked']
        for k in ('grimy','clean','rune'): s.spr[k]=im(f'{SPR}{k}.png')
        for k,f in dict(logs='Logs',oak='Oak_logs',willow='Willow_logs',iknife='Knife').items(): s.spr[k]=wiki(f)
        s.spr.update(raw2=dot((90,60,250)),B2=dot((10,120,250)),junk=dot((250,250,10)))
        s.spr.update(tips=dot((60,160,60)),bolts=dot((90,60,60)),tipped=dot((120,200,60)),tips2=dot((60,60,200)),tipped2=dot((140,60,200)))
        s.qty={}; STACKS.update(('tips','bolts','tipped','tips2','tipped2'))
        if STACK: TABS[10]=['tips','bolts']+(['junk'] if 'junk' in SCEN else ['tips2'] if 'next' in SCEN else [])+['tipped']
        s.magic=False; s.arceuus='wrong' not in SCEN and 'hand' not in SCEN and 'fix' not in SCEN; s.casting=False
        s.book=im(ASSETS+'spells.png')[...,:3]; s.book2=s.book.copy(); q=s.book2[8:36,8:34]; q[:]=s.book2[8,34]; paste(s.book2,im(f'{SPR}lumbridge_home.png'),10,12); s.book2[128:158,134:166]=s.book2[8,34]
        s.stock=collections.Counter({k:10**6 for t in TABS.values() for k in t})
        n=SCEN
        if n=='runout': s.stock['raw']=28*5+9; s.stock['B']=14*12+5
        if WATCH:
            for k in s.stock: s.stock[k]=int(os.environ.get('SIM_STOCK',4000))
        if 'shift' in n: s.stock['raw']=28*6
        if n=='allout': s.stock['raw']=28*5+9; s.stock['B']=14*12; s.stock['head']=60
        if n=='emptystart': s.stock['B']=0
        if n=='optionkick': s.kick=0.01
        if n in('herblogout','herbhandlogout','clerklogout'): s.kick=0.01
        if n=='logout': s.kick=0.01
        s.tabsel=int(dict(craft=2,process=3).get(MODE,1)); s.q='All' if MODE=='process' else 'X'; s.menu=None; s.job=0; s.last=1
        if OTHER: s.tabsel=1; s.kick=0.01 if 'kick' in n else 0
        if 'one' in n: s.q='1'
        s.prompt=None; s.xset=False; s.pages=1
        if n in('swapxprompt','swapxdead','optionxprompt'): s.q='1'
        s.stock['chisel']=s.stock['knife']=1; s.stock['x']=0; s.rmenu=None
        s.locked=(0,) if n=='locked' else ()
        if n.startswith('swap'):
            if 'held' in n: s.inv={0:'chisel'}; s.stock['chisel']=0; s.locked=(0,)
            if 'other' in n: s.inv={0:'knife'}; s.stock['knife']=0; s.locked=(0,)
            if 'kick' in n and 'swap' in n: s.kick=0.01
            if 'notool' in n: s.stock['knife']=0
        if PIE:
            s.tabsel=10; f2=sys.modules['functions2']; f2.MISCLICK_RATE=.25 if 'miss' in n else f2.MISCLICK_RATE; TABS[10]=['shell','fr1','fr2','fr3']
        if STACK:
            few=any(x in n for x in ('out','next','junk')); s.stock['tips'],s.stock['bolts'],s.stock['tipped'],s.stock['tips2']=2345 if few else 18168,41924,100,1007
            s.tabsel=10 if MODE=='craft' else 1; s.kick=0.01 if 'kick' in n else 0; s.q='X'
            if 'held' in n: s.inv={0:'tips',1:'bolts',2:'tipped'}; s.qty={i:s.stock[k] for i,k in s.inv.items()}; s.stock['tips']=s.stock['bolts']=s.stock['tipped']=0
        if STACK and 'keep' in n: s.inv={0:'chisel'}; s.stock['chisel']=0; s.locked=(0,)
        s.note,s.keep=('switch' in n,'switch' not in n)     # the bank's two switches: withdraw as note, placeholders
        if ALCH:
            TABS[9]=['nature','fire','staff','law']; TABS[10]=list(ITEMS_); s.tabsel=1; s.q='X'
            s.spr.update({k:dot(c) for k,c in dict(axe=(170,170,120),coins=(40,200,240)).items()}); s.away=s.near=False; s.tlock=0
            s.spr.update(nature=wiki('Nature_rune'),fire=wiki('Fire_rune'),staff=wiki('Staff_of_fire'),law=wiki('Law_rune'))
            for i,k in enumerate(ITEMS_):
                s.spr[k]=dot((25*i,255-20*i,120+12*i)); q=s.spr['n:'+k]=s.spr[k].copy(); q[3:7,6:14,:3]=(190,220,230)
                s.stock[k]=s.rng.randint(8,25) if 'few' in n else s.rng.randint(60,500)
            s.stock.update(dict.fromkeys(('nature','fire','staff','axe','coins'),0)); s.stock['a3']=1
            s.stock['nature']=60 if 'runes' in n else 12345; s.stock['fire']=54321; s.stock['staff']=0 if 'wornonly' in n else 5; s.equip=False; s.stock['law']=9999
            s.worn='staff' if 'worn' in n else None if 'bare' in n else 'axe'; s.spell=False; s.busy=0; s.pend=None
            s.was=(s.note,s.keep); s.book3=cv2.imread(ASSETS+'spellbook.png')
            s.book3[577:597,789:807]=cv2.imread(ASSETS+'high_alch.png'); s.dim=s.book3.copy()
            for a in ((577,597,785,809),(526,550,630,654)): q=s.dim[a[0]:a[1],a[2]:a[3]]; m=np.abs(q.astype(int)-(41,53,62)).max(2)>14; q[m]=(q[m]*.22).astype(np.uint8)
            s.book4=s.book3.copy(); s.book4[528:548,684:704]=cv2.imread(R+'/images/tele_varrock.png')
            s.arceuus='arc' in n; s.kick=0.006 if 'kick' in n else 0; s.start=s.owned()
        if FRUIT:
            TABS[6 if DAILY else 10]=['fruit','basket']; s.spr.update(fruit=wiki('Orange'),basket=wiki('Basket'),full=wiki('Oranges_5')); s.stock['fruit']=20*12+7 if 'out' in n else 10**6; s.stock['basket']=10**6; s.tabsel=1; s.kick=0.01 if 'kick' in n else 0
        if 'notab' in n: del TABS[8]
        if 'gem' in n: s.inv={0:'chisel'}; s.stock['chisel']=0; s.locked=(0,); s.tabsel=5
        if n.startswith('locked'): s.inv={0:'chisel'}
        if n=='leftover': s.inv={i:'cooked' for i in range(20)}
        if 'oldknife' in n: s.inv={0:'knife'}; s.stock['knife']=0; s.locked=(0,5)
        s.gone=[]; s.target=None
        s.bmenu=None; s.box=False; s.offers=set() if 'nothing' in n else {6,8,14,15}; s.pin='collectpin' in n
        if 'collectbank' in n: s.bank=True
        if END:
            what,at,then=END[1],int(END[2]),END[3]; tab,per={'fletch':(5,27),'two':(2,14),'pie':(10,7),'cook':(3,28)}[what]
            if what=='fletch': s.inv={0:'iknife'}; s.locked=(0,); TABS[5]=['logs']
            t=TABS[tab]; short=t[at]; s.tabsel=tab if MODE!='routine' else 1
            s.stock[short]=per*3+max(2,per//3); s.target=s.stock[short]; s.endtab=tab
            if then in('next','junk'):
                k='junk' if then=='junk' else dict(fletch='oak',two='B2',cook='raw2').get(what,'junk'); t.append(k); s.stock[k]=10**4 if then=='junk' else per+5
                if then=='next' and (what,at) in(('fletch',0),('two',1),('cook',0)): s.target+=per+5
            if 'kick' in END: s.kick=0.01
    def land(s): s.away=True; s.near='near' in SCEN and s.rng.random()<.6; s.cache.clear()
    def owned(s):
        """Everything of the alch step that exists, in the bank, the inventory or worn."""
        have=collections.Counter({k:s.stock[k] for k in ITEMS_+['staff','axe','nature']})
        for i,k in s.inv.items(): have[k.replace('n:','')]+=s.qty.get(i,1)
        if s.worn: have[s.worn]+=1
        return {k:have[k] for k in ITEMS_+['staff','axe','nature']}
    def can_cast(s): return 'nature' in s.inv.values() and (s.worn=='staff' or 'fire' in s.inv.values())
    def use_up(s,k,n):
        i=next(i for i in s.inv if s.inv[i]==k); s.qty[i]-=n
        if s.qty[i]<=0: del s.inv[i],s.qty[i]
    def alch(s,i):
        k=s.inv[i].replace('n:',''); s.spell=False
        if clock[0]<s.tlock-.6: s.st['alch ignored: teleporting']+=1; return
        if clock[0]<s.busy: s.st['cast too early']+=1; return
        if k not in ITEMS_: s.bad['alched '+k]+=1; return
        kind=KIND.get(k)
        if kind=='warn': s.dialog=True; s.st['asked to confirm']+=1; return
        s.tab=False; s.magic=True
        if kind: s.st['cannot alch']+=1; return
        s.busy=clock[0]+(1.8 if 'low' in SCEN else 3)-.001; s.st['alchs']+=1; s.st['alchs away from the spell']+=i!=(4 if 'low' in SCEN else 11)
        s.qty.setdefault(i,1); s.use_up(s.inv[i],1); s.use_up('nature',1)
        if s.worn!='staff': s.use_up('fire',5)
        c=next((j for j in s.inv if s.inv[j]=='coins'),None)
        if c is None: c=next(j for j in range(28) if j not in s.inv); s.inv[c]='coins'; s.qty[c]=0
        s.qty[c]+=30
    def press_down(s): s.down=(clock[0],*s.pos)
    def dragged(s):
        """The mouse button came up somewhere else than where it went down."""
        at,x,y=s.down
        if abs(x-s.pos[0])+abs(y-s.pos[1])<12: return False
        slots=[next((i for i,q in enumerate(f2_spots()) if q[0]-6<=u<=q[1]+6 and q[2]-5<=v<=q[3]+8),None) for u,v in ((x,y),s.pos)]
        if clock[0]-at<.6 or not s.tab or s.bank or None in slots or 'nodrag' in SCEN or s.rng.random()<.1: s.st['drag failed']+=1; return True
        a,b=slots; s.st['drags']+=1
        for m in (s.inv,s.qty):
            u,v=m.pop(a,None),m.pop(b,None)
            if u is not None: m[b]=u
            if v is not None: m[a]=v
        return True
    def move_up(s):
        """Without placeholders, an emptied bank slot is taken by the next item."""
        for k in s.gone:
            t=TABS[s.endtab]
            if k in t and not s.stock[k]: t.remove(k)
        s.gone=[]
    def tick(s):
        super().tick()
        if 'loop' in SCEN and clock[0]-T0>1200:
            s.since=s.since+1 if s.logged else 0          # looks at the game since the last login
            if s.since>40: s.logged=s.bank=s.tab=s.dialog=False; s.events=[]; s.selected=None; s.on_logout(); s.st['logged out again']+=1
        if s.gone and not STACK and not ALCH and (not s.bank or 'now' in END): s.move_up()
    def on_logout(s): s.bmenu=None; s.box=False; s.menu=None; s.job+=1; s.rmenu=None; s.last=1; s.spell=False; s.magic=False; s.equip=False; s.busy=0; s.tabsel=1 if OTHER else s.tabsel
    def spots(s):
        if 'bankgone' in SCEN and clock[0]-T0>1200: return []
        if ALCH and s.away: return [('bank','PINK',260,520,310,570)] if s.near else []
        if 'clerk' in SCEN: return [('bank','PINK',386,382,394,390),('clerk','BLUE',374,366,384,379),('fire','GREEN',300,500,350,550)]
        return [('bank','PINK',120,450,170,500),('fire','GREEN',400,300,450,350)]
    def hover_text(s): return 160 if 'clerk' in SCEN and s.inside((372,386,364,381)) else 0
    def paint_key(s): return (s.bmenu,s.box,len(s.offers),tuple(s.qty.items()),tuple(s.stock.values()) if STACK else 0,bool(s.menu),(tuple(s.stock.values()),str(TABS)) if WATCH or END else 0,s.magic,s.arceuus,ALCH and s.equip,s.stock['rune']>0,s.note,s.keep,(s.worn,tuple(TABS[10]),tuple(s.stock.values())) if ALCH else 0,s.tabsel,s.q,tuple(s.locked),s.rmenu)
    def frame(s):
        if ALCH and s.tab: s.equip=False
        fresh=(len(s.cache)); d=super().frame()
        if s.magic and s.tab: s.magic=False
        if s.logged and (s.tab or s.bank):
            for i,n in s.qty.items():
                if n>1: x1,_,y1,_=game.f2.inventory_spots[i]; s.stack(d,str(n) if n<10**5 else f'{n//1000}K',x1-4,y1-5,(0,255,255) if n<10**5 else (255,255,255))
        if s.magic and s.logged and not s.bank:
            q=(s.book if s.arceuus else s.book2)
            if ALCH and not s.arceuus: 
                d[466:745,612:830]=(s.book3 if s.can_cast() else s.dim)[466:745,612:830]
                if 'law' in s.inv.values(): d[528:548,684:704]=s.book4[528:548,684:704]
            else: d[470:470+q.shape[0],620:620+q.shape[1]]=q
            if 'runes' in SCEN and 'rune' not in s.inv.values() and s.arceuus: w=d[602:626,757:782]; w[w.max(2)>75]=(8,8,8)
        if ALCH and s.equip and s.logged and not s.bank:
            d[540:620,640:700]=(85,88,90)
            if s.worn: q=s.spr[s.worn]; paste(d,q,651,564)
        if s.menu and s.logged and not s.bank and not NOMENU: h,w=TITLE.shape[:2]; d[652:652+h,150:150+w]=TITLE
        if s.bank and s.logged:
            if s.q!='X': d[607:634,265:297]=(41,53,62); x={'All':302,'1':154}[s.q]; d[607:634,x:x+32]=(20,20,130)
            for i in s.locked:
                x1,x2,y1,y2=f2_spots()[i]; cv2.rectangle(d,(x1-7,y1-6),(x2+2,y2+7),(0,0,255),1)
            if s.rmenu:
                slot,x,y=s.rmenu; q=MENU[slot in s.locked]; d[y:y+q.shape[0],x:x+q.shape[1]]=q
            for i in range(1,11):
                if i!=s.tabsel and i in TABS: x=74+i*40; d[103,x:x+40]=130; d[104,x:x+40]=20
                elif i!=s.tabsel: d[103,74+i*40:114+i*40]=130; d[104,74+i*40:114+i*40]=20
            for on,x in ((s.note,111),(s.keep,395)):
                if on: d[607:634,x:x+33]=(20,20,130)
            if ALCH:
                for i,k in enumerate(TABS.get(s.tabsel,[])):
                    x1,x2,y1,y2=game.f2.bank_spots[i]; q=s.spr[k].copy(); h,w=q.shape[:2]
                    if not s.stock[k]: q[...,:3]=(q[...,:3]*.35+np.array((41,53,62))*.65).astype(np.uint8)
                    paste(d,q,x1+13-w//2,y1+11-h//2)
            if WATCH or STACK or ALCH or END and 'num' in END:        # the numbers on the stacks
                for i,k in enumerate(TABS.get(s.tabsel,[])):
                    n=s.stock[k]; x1,_,y1,_=game.f2.bank_spots[i]; q=(str(n),(0,255,255)) if n<10**5 else (f'{n//1000}K',(255,255,255)) if n<10**7 else (f'{n//10**6}M',(128,255,0))
                    if n!=1: s.stack(d,q[0],x1-4,y1-5,q[1] if n else (26,160,165))
        if s.logged and not s.bank:
            if s.box:
                q=BOX.copy(); e=box_place(0); empty=BOX[e[1]:e[1]+34,e[0]:e[0]+38].copy()
                for i in {6,8,14,15}-s.offers: x,y=box_place(i); q[y:y+34,x:x+38]=empty
                d[213:213+q.shape[0],80:80+q.shape[1]]=q
            if s.bmenu: x,y=s.bmenu; d[y:y+BANKER_MENU.shape[0],x:x+BANKER_MENU.shape[1]]=BANKER_MENU
        return d
    def stack(s,d,txt,x,y,bgr):
        for c in txt:
            g=np.array([[p=='#' for p in r] for r in s.fonts['stack'][c]]); h,w=g.shape; d[y+1:y+1+h,x+1:x+1+w][g]=1; d[y:y+h,x:x+w][g]=bgr; x+=w+1+(c in '0789')
    def collect_click(s):
        """A click while the banker's menu or the Collection Box is open. True: it did nothing else."""
        x,y=s.pos
        if s.bmenu:
            a,b=s.bmenu; s.bmenu=None
            if not(a<=x<=a+108 and 48<=y-b<=61): s.bad['wrong line in the banker menu']+=1; return True
            s.maybe_kick()
            if not s.logged: return True
            if s.rng.random()<s.lost: s.st['lost clicks']+=1; return True
            if 'nowindow' in SCEN: return True
            s.after(2,lambda:setattr(s,'pinned' if s.pin else 'box',True)); return True
        if s.box and 80<=x<=539 and 213<=y<=459:
            if not(315<=x<=398 and 426<=y<=443): s.bad['clicked beside the Bank button']+=1; return True
            s.maybe_kick()
            if not s.logged: return True
            if s.rng.random()<s.lost: s.st['lost clicks']+=1; return True
            s.st['collect clicks']+=1
            def done():
                if s.box: n=len(s.offers); s.offers={14} if 'full' in SCEN else set(); s.st['collected']+=n-len(s.offers)
            s.after(.6,done); return True
        if s.box: s.bad['clicked with the Collection Box open']+=1
    pinned=False
    def press(s,k,**_):
        if s.box and k=='escape' and s.logged: s.tick(); s.box=False; return
        super().press(k)
    def click(s):
        s.tick()
        if s.logged and (s.bmenu or s.box) and s.collect_click(): return
        if s.logged and s.magic and not s.bank and s.pos[0]>=612 and s.pos[1]>=466:
            x,y=s.pos
            if ALCH:
                if 'tele' in SCEN and 682<=x<706 and 526<=y<550 and 'law' in s.inv.values():
                    if clock[0]<s.tlock: s.st['teleport click ignored']+=1; return
                    s.tlock=clock[0]+2.4; s.after(1.8,s.land); s.use_up('law',1); s.st['teleports']+=1; return
                a=(630,654,526,550) if 'low' in SCEN else (785,809,575,599)
                if s.arceuus or not(a[0]<=x<a[1] and a[2]<=y<a[3]): s.bad['clicked other spell %d,%d'%(x,y)]+=1; return
                s.maybe_kick()
                if not s.logged: return
                if s.rng.random()<s.lost or not s.can_cast(): s.st['spell click did nothing']+=1; return
                s.magic,s.tab,s.spell=False,True,True; return
            if not(s.arceuus and 757<=x<=782 and 602<=y<=626): s.bad['clicked other spell']+=1; return
            if 'runes' in SCEN and 'rune' not in s.inv.values(): s.bad['cast without runes']+=1; return
            if s.casting: s.bad['double cast']+=1; return
            if s.rng.random()<.08: s.st['cast lost']+=1; return
            s.casting=True; s.job+=1; s.st['casts']+=1
            def done():
                s.casting=False
                if not s.logged or s.bank: s.bad['cast interrupted']+=1; return
                for i,k in list(s.inv.items()):
                    if k=='grimy': s.inv[i]='clean'; s.st['cleaned']+=1
            s.after(4.8,done); return
        if s.bank and s.logged and s.rmenu:
            slot,mx,my=s.rmenu; s.rmenu=None; x,y=s.pos
            if mx<=x<=mx+122 and my<=y<=my+155:
                if s.rng.random()<s.lost: s.st['lost clicks']+=1; return
                if 123<=y-my<=138:
                    s.locked=tuple(i for i in s.locked if i!=slot) if slot in s.locked else (*s.locked,slot); s.st['lock changes']+=1
                else: s.bad['wrong menu line']+=1
                return
        if s.bank and s.logged:
            x,y=s.pos
            if 60<=y<=104 and x<530:
                if s.rng.random()<s.lost: s.st['lost clicks']+=1; return
                i=int((x-74)//40)
                if i in TABS: s.tabsel=i; s.st['tab clicks']+=1
                else: s.bad['click on tab %d'%i]+=1
                return
            if 606<=y<=635 and 150<=x<=334:
                if s.rng.random()<s.lost: s.st['lost quantity clicks']+=1; return
                if 'xdead' in SCEN and 264<=x<298: return
                if 'xprompt' in SCEN and 264<=x<298 and not s.xset: s.prompt=''; return
                s.q='X' if 264<=x<298 else 'All' if x>300 else '1' if x<187 else s.q; return
            if 606<=y<=635 and (111<=x<=144 or 395<=x<=428):
                if s.rng.random()<s.lost: s.st['lost switch clicks']+=1; return
                if x<200: s.note=not s.note
                else: s.keep=not s.keep
                s.st['switch clicks']+=1; return
        if ALCH and s.logged and s.spell and not s.bank:          # the real slots, a little lower than functions2 has them
            i=next((i for i,q in enumerate(f2_spots()) if q[0]-5<=s.pos[0]<=q[0]+31 and q[2]+3<=s.pos[1]<=q[2]+35),None)
            s.maybe_kick()
            if not s.logged: return
            if i in s.inv: return s.alch(i)
            s.spell=False; s.st['spell cancelled' if s.pos[0]>612 else 'spell on something in the game']+=1; return
        super().click()
    def on_spot(s,n):
        if n=='clerk': s.st['clerk clicked']+=1; return
        s.dialog=False; s.job+=1; s.menu=None; j=s.job; sel=s.selected; s.selected=None
        def arrive():
            if s.job!=j: return
            if n=='bank': s.kick=0 if 'collectkick' in SCEN else s.kick; s.bank=True; s.st['walked back by itself']+=ALCH and s.away; s.away=False
            elif 'inv' in SCEN and s.inv.get(sel)!='raw': s.bad['nothing raw used on the fire']+=sel is not None
            elif 'raw' in s.inv.values(): s.menu=('raw',)
            elif 'raw2' in s.inv.values(): s.menu=('raw2',)
        s.after(2.4 if n=='fire' else 2,arrive)
    def on_slot(s,i):
        k=s.inv.get(i)
        if s.bank or k is None: return
        if ALCH and k=='staff' and 'lowlevel' in SCEN: s.st['staff refused']+=1; return
        if ALCH and k in('staff','axe'):
            old,s.worn=s.worn,k; s.st['wielded '+k]+=1
            if old: s.inv[i]=old
            else: del s.inv[i]
            return
        if FRUIT and k in('fruit','full'): s.bad['clicked '+k]+=1; return
        if k=='basket':
            def fill():
                f=[q for q in sorted(s.inv) if s.inv[q]=='fruit'][:5]
                if s.inv.get(i)!='basket' or s.bank or len(f)<5: return
                for q in f: del s.inv[q]
                s.inv[i]='full'; s.st['baskets filled']+=1
            s.after(s.rng.uniform(.05,.65),fill); return
        if s.dialog and MODE=='craft': s.dialog=False; return      # a level-up message swallows the click
        if k=='grimy' and s.selected is None:            # clean it, then the others by itself
            s.job+=1; j=s.job
            def clean(i,first=True):
                if (s.job!=j and not first) or not s.logged or s.bank: return
                if s.inv.get(i)=='grimy': s.inv[i]='clean'; s.st['cleaned']+=1
                rest=[x for x in range(28) if s.inv.get(x)=='grimy']
                if rest: s.after(1.2,lambda:clean(rest[0],False))
            s.after(s.rng.uniform(.05,.65),lambda:clean(i)); return
        if s.selected is None: s.selected=i; return
        a=s.inv.get(s.selected)
        for (p,q) in MAKES:
            if {a,k}=={p,q}: s.menu=(p,q)
        s.selected=None
    def move_off(s):
        if s.bmenu:
            x,y=s.bmenu
            if not(x-10<=s.pos[0]<=x+118 and y-15<=s.pos[1]<=y+120): s.bmenu=None
        if s.rmenu:
            _,x,y=s.rmenu
            if not(x-10<=s.pos[0]<=x+132 and y-15<=s.pos[1]<=y+165): s.rmenu=None
    def shot(s,*a): s.move_off(); return super().shot(*a)
    def on_key(s,k):
        if s.prompt is not None:
            if k=='enter': s.xamt=int(s.prompt); s.q='X'; s.xset=True; s.prompt=None; s.st['amount typed']+=1
            else: s.prompt+=k
            return
        if k=='space' and s.dialog: s.dialog=s.pages>1; s.pages-=1; return
        if ALCH and k=='f4' and not s.bank and 'nof4' not in SCEN: s.equip=not s.equip; s.tab=s.magic=False; s.st['equipment looked at']+=s.equip; return
        if ALCH and k in('f1','f6','escape'): s.equip=False
        if k=='f6' and not s.bank: s.magic=not s.magic; s.tab=False; return
        if s.menu and (k=='space' or k in '123456789'):
            m,s.menu=s.menu,None
            if 'option' in SCEN:
                if k!='space': s.last=int(k); s.st['number keys']+=1
                if m!=('A','B'): s.last=1
                elif s.last!=3: s.bad['made the wrong item']+=1
            s.job+=1; j=s.job; done=[0]; s.st['batches']+=1
            def one():
                if s.job!=j or not s.logged or s.bank: return
                at=[next((i for i in range(28) if s.inv.get(i)==p),None) for p in m]
                if None in at: return
                out=('burnt' if 'fish' in SCEN and s.rng.random()<.1 else 'cooked') if m in(('raw',),('raw2',)) else MAKES[m]
                if m[0] in STACKS: pass
                elif m[0] in('chisel','knife','iknife'): s.inv[at[1]]=out
                else:
                    for i in at: del s.inv[i]
                    s.inv[at[-1]]=out
                if m[0] in STACKS:
                    n=min(10,*(s.qty[i] for i in at));
                    for i,k in zip(at,m):
                        s.qty[i]-=n
                        if not s.qty[i]: del s.inv[i],s.qty[i]
                    to=next((i for i in s.inv if s.inv[i]==out),None)
                    if to is None: to=next(i for i in range(28) if i not in s.inv); s.inv[to]=out; s.qty[to]=0
                    s.qty[to]+=n; s.st['made '+out]+=n; done[0]+=1
                    if done[0]<10: s.after(1.8 if 'slow' in SCEN else 1.2,one)
                    if 'stop' in SCEN and s.rng.random()<.03: s.job+=1; s.dialog=True; s.pages=s.rng.choice((1,1,2)); s.st['level-ups']+=1
                    return
                s.st['made '+out]+=1; s.after(2.4 if m[0] in('raw','raw2') else 1.2,one)
                if 'stop' in SCEN and s.rng.random()<(.1 if 'often' in SCEN else .03): s.job+=1; s.dialog=True; s.pages=s.rng.choice((1,1,2)); s.st['level-ups']+=1
            s.after(1.2,one)
    def on_deposit(s):
        for i,k in list(s.inv.items()):
            if i in s.locked: continue
            k=k.replace('n:','')
            if ALCH and not any(k in x for x in TABS.values()) and k in ITEMS_+['coins','axe','staff','nature','fire','law']: TABS[s.tabsel].append(k)
            s.stock[k]+=s.qty.pop(i,1); del s.inv[i]
            if STACK and not s.stock['tips'] and 'tips' in TABS[10] and any(x in SCEN for x in('next','junk')) and 'tips' not in s.inv.values(): TABS[10].remove('tips')
            if END and k not in TABS[s.endtab] and s.tabsel==s.endtab: TABS[s.endtab].append(k)
    def on_bank_slot(s,i):
        if 'moved' in SCEN and clock[0]-s.t0>600 and TABS[10][0]=='shell': TABS[10]=['fr1','shell','fr2','fr3']     # the bank's order changes
        t=TABS[s.tabsel]
        if 'shift' in SCEN and t==['raw'] and s.stock['raw']<28: s.stock['raw']=0; t=['cooked']
        if END and i>=len(t): return
        if i>=len(t): s.bad['empty bank slot %d in tab %d'%(i,s.tabsel)]+=1; return
        if ALCH and (s.tabsel in(9,10) or s.note):
            k=t[i]; have=s.stock[k]
            if not have: s.st['clicked a placeholder']+=1; return
            if s.tabsel!=10 and s.note: s.bad['noted '+k]+=1
            free=[x for x in range(28) if x not in s.inv]; noted=s.note and KIND.get(k)!='odd'
            if s.q!='All' and not (s.q=='1' and k=='staff'): s.bad['took %s of %s'%(s.q,k)]+=1
            if noted or k in('nature','fire','coins','law'): n=have; s.inv[free[0]]='n:'+k if noted and k!='coins' else k; s.qty[free[0]]=n
            else:
                n=min(have,len(free),1 if s.q=='1' else 99)
                for x in free[:n]: s.inv[x]=k
            s.stock[k]-=n; s.st['took '+('notes' if noted else k)]+=1
            if not s.stock[k] and not s.keep: t.remove(k)
            if not s.stock[k] and not s.keep and k not in ITEMS_+['coins']: s.bad['no placeholder for '+k]+=1
            return
        if t[i]=='rune':
            if s.q!='All': s.bad['took one rune']+=1
            elif s.stock['rune']: s.stock['rune']=0; s.fill('rune',1)
            return
        n={'X':s.xamt,'All':28,'1':1}[s.q]
        if t[i] in STACKS:
            k=t[i]; n=s.stock[k] if s.q=='All' else min(n,s.stock[k])
            if not n: return
            at=next((x for x in s.inv if s.inv[x]==k),None)
            if at is None: at=next(x for x in range(28) if x not in s.inv); s.inv[at]=k; s.qty[at]=0
            s.qty[at]+=n; s.stock[k]-=n; s.st['took '+k]+=1; return
        while n and len(s.inv)<28 and s.stock[t[i]]>0: s.fill(t[i],1); s.stock[t[i]]-=1; n-=1
        if END and not s.stock[t[i]] and END[3]!='keep' and s.tabsel==s.endtab: s.gone.append(t[i])
g=G(SEED,MODE+'_'+SCEN,HOURS)
if WATCH:
    import run_report, base64
    seen=[]
    class Rep:
        def __init__(s,progress): import threading; s.progress=progress; s.wake=threading.Event()
        def event(s,e,v=''):
            if e in('trip_end','trip_start','long_break_start','stop'): seen.append((clock[0],e,s.progress(),dict(g.stock)))
        def finish(s,reason,stop=None):
            s.stop=stop; seen.append((clock[0],'finish',s.progress(),dict(g.stock)))
            if stop: open('stop.jpg','wb').write(base64.b64decode(stop['picture'])); json.dump(stop['lines'],open('stop.json','w'),indent=1)
            print('STOP',reason,'| picture',stop and len(stop['picture'])*3//4)
    run_report.start=lambda run_id,script,account,online,progress: Rep(progress)
def right():
    if MODE=='routine' and g.logged and not g.bank and not g.box and any(n=='bank' and g.inside((a,c,b,d),2) for n,_,a,b,c,d in g.spots()):
        if g.rng.random()<g.lost: return
        g.st['banker menus']+=1
        if 'nomenu' not in SCEN: g.bmenu=(int(g.pos[0])-54,int(g.pos[1])+5)
        return
    if not (g.bank and g.logged): g.bad['right click elsewhere']+=1; return
    if g.rng.random()<g.lost: return
    for i,q in enumerate(g.f2.inventory_spots):
        if g.inside(q,5) and i in g.inv: g.rmenu=(i,max(0,int(g.pos[0])-61),int(g.pos[1])+7)
_real=g.f2.bank_selected_tab; _rp=runpy.run_path
def run_path(*a,**k):
    g.f2.bank_selected_tab=_real; up=g.f2.pyautogui.mouseUp
    if ALCH: g.f2.pyautogui.mouseDown=lambda **k: g.press_down()
    g.f2.pyautogui.mouseUp=lambda button='left',**k: right() if button=='right' else None if ALCH and g.dragged() else up(button=button,**k); return _rp(*a,**k)
runpy.run_path=run_path
if 'xprompt' in SCEN:
    _run0=run_path
    def run_path(*a,**k): g.f2.enter_amount_prompt=lambda:g.prompt is not None; g.f2._game_has_keyboard=lambda:True; return _run0(*a,**k)
    runpy.run_path=run_path
if 'blind' in SCEN: import bank_counts; bank_counts.read_count=lambda crop: None
if 'clerk' in SCEN:
    _run=run_path; g.pos[:]=[379,373]
    def run_path(*a,**k):
        login=g.f2.ensure_logged_in
        def log_in():
            if not g.logged: login(); g.pos[:]=[379,373]
        g.f2.ensure_logged_in=log_in; return _run(*a,**k)
    runpy.run_path=run_path
if 'tele' in SCEN:
    _run1=runpy.run_path
    def confirm(text='',title='',buttons=(),timeout=None):
        g.st['popups']+=1
        if not g.away: g.bad['asked to walk, but at the bank']+=1
        if 'noanswer' in SCEN: game.clock[0]+=timeout/1000; return 'Timeout'
        game.clock[0]+=60; g.away=False; return 'Resume'
    def run_path(*a,**k): g.f2.pyautogui.confirm=confirm; return _run1(*a,**k)
    runpy.run_path=run_path
T0=game.clock[0]; g.since=0
if 'collectpin' in SCEN:
    def enter_pin(): g.st['pins typed']+=g.pinned; g.pinned=g.pin=False; game.clock[0]+=3; return True
    g.f2.bank_pin_screen=lambda:g.pinned; g.f2.enter_bank_pin=enter_pin
if 'collecterror' in SCEN:
    _run2=runpy.run_path
    def run_path(*a,**k):
        import ge_collect
        def items_waiting(title): raise ValueError('a mistake in the script')
        ge_collect.items_waiting=items_waiting; return _run2(*a,**k)
    runpy.run_path=run_path
if 'collectkick' in SCEN:                       # until the bank opens
    g.kick=.5
if 'boom' in SCEN:
    import fruit_activity
    def trip(*a): raise ValueError('a mistake in the script')
    fruit_activity.FruitBaskets.trip=trip
if 'fix' in SCEN:
    _t=game.clock[0]
    def pause():
        if game.clock[0]-_t>20*60 and not g.arceuus: g.arceuus=True; game.clock[0]+=60; return 60
        return 0
    g.f2.pause_point=pause
g.go(); print('   ends with',g.inv.get(0),'locked',g.locked,'tools banked',g.stock['chisel'],g.stock['knife'])
if g.target is not None: print('   END made',sum(n for k,n in g.st.items() if k in('made shaft','made AB','made pie3','made cooked')),'of',g.target,'| still in the inventory:',len(g.inv)-len(g.locked),'| dashboard:',g.f2.PROGRESS.left_out)
if HERB or ALCH: print('   dashboard:',g.f2.PROGRESS.left_out)
if ALCH:
    now=g.owned(); gone=sum(g.start[k]-now[k] for k in ITEMS_)
    print('   ALCH items gone',gone,'nature runes gone',g.start['nature']-now['nature'],'alchs',g.st['alchs'],'left',[now[k] for k in ITEMS_],'| worn',g.worn,'| switches','as before' if (g.note,g.keep)==(False,g.was[1]) else 'CHANGED','| tools lost',[k for k in('staff','axe') if now[k]!=g.start[k]] or 'none','|','OK' if gone==g.st['alchs']==g.start['nature']-now['nature'] else 'ITEMS LOST')

if WATCH:
    end=clock[0]; wrong=0; n=0; errs=[]
    for at,e,p,stock in seen:
        for x in p['supplies']:
            if e=='trip_end':      # exact, or up to 5 trips old
                n+=1; true=stock[TABS[g.tabsel][x['slot']]] if MODE!='routine' else None
                if true is not None and not x['rounded'] and x['left']!=true: wrong+=1; errs.append((x['left'],true))
        if p['seconds_left'] is not None and MODE!='routine': errs.append if 0 else None
    sys.path.insert(0,R); import dashboard                 # what the page would get, once a minute
    if not hasattr(dashboard,'save_stop') or 'progress_problem' not in open(R+'/run_report.py').read(): dashboard.clean_progress=lambda run: json.dumps(run['progress'])     # an older version
    told=[json.loads(dashboard.clean_progress({'progress':json.loads(json.dumps(p))})) for at,e,p,_ in seen]
    print('   of',len(told),'reports: no progress',sum('missing' in x for x in told),'| no time left',sum(x.get('seconds_left') is None for x in told),'| "up to"',sum(bool(x.get('at_most')) for x in told))
    print('   counts read',n,'not the current number',wrong,errs[:5])
    for f in (0.02,.1,.25,.5,.75,.9):
        at,e,p,_=min(seen,key=lambda x:abs(x[0]-(seen[0][0]+f*(end-seen[0][0]))))
        print(f'   {f:.0%} {p["step"]} {p["made"]}/{p["goal"]} left {(p["seconds_left"] or 0)/60:.0f} min ({p["limit"]}), really {(end-at)/60:.0f}; trips {p["trips_left"]} supply {p["supply_seconds"] and round(p["supply_seconds"]/60)} min', [(x['slot'],x['left']) for x in p['supplies']])
    begins=[at for at,e,p,_ in seen if e=='long_break_start']; off=[]
    for at,e,p,_ in seen:
        q=p.get('break') or {}; nx=next((t for t in begins if t>=at),None)
        if 'seconds_left' in q and not q.get('on') and nx: off.append((nx-at-q['seconds_left'])/60)
    print('   breaks',len(begins),'| began later than the bar said, minutes: ',[round(f(off),1) for f in (min,max)] if off else '-')
    print('   last',json.dumps(seen[-1][2]))

print('   script counted',g.f2.PROGRESS.made)
