"""functions2.check_skills: reading the skills tab for the dashboard, and when it should leave it alone.
    python3 sim_skills.py"""
from game import *
open(R+'/skills_check.py','w').write('import functions2 as f2, builtins\nlog=f2.start_session_log("skills_check")\nbuiltins.skills_check(f2)\nlog.close("finished")\n')
class G(Game):
    script='skills_check'; lost=0; stuck=cover=False; up=0
    def press(s,k,**kw):
        if k=='f2': s.st['f2']+=1
        if k=='f2' and s.stuck: return
        super().press(k,**kw)
    def draw_skills(s,d):
        super().draw_skills(d)
        if s.up: d[460:780,612:830]=d[460+s.up:780+s.up,612:830].copy()       # a window that is less tall
        if s.cover: d[600:620,740:790]=90
    def paint_key(s): return s.cover,s.up
g=G(1); f2=g.f2; real_login,real_logout=f2.ensure_logged_in,f2.logout
state=['in_game']
def check(what,ok):
    g.st[what]+=ok; g.bad[what]+=not ok; g.bad=+g.bad
def looks(do):
    """What do() saw on the skills tab, and how often it pressed F2."""
    f2.SEEN_SKILLS[0]=None; before=g.st['f2']; do(); return f2.SEEN_SKILLS[0],g.st['f2']-before
def scenes(f2):
    f2.game_state=lambda:state[0]; f2.reset_camera=lambda *a:None; minutes=lambda m: clock.__setitem__(0,clock[0]+m*60)
    f2.bank_is_open=lambda:g.bank; g.pos[:]=[700,600]
    seen,n=looks(real_login); check('read between trips, pointer on the tab',n==1 and 'levels' in seen and g.tab)
    minutes(20); check('not again after 20 min',looks(real_login)==(None,0))
    minutes(30); check('not in the middle of something',looks(lambda:real_login(look_at_skills=False))==(None,0))
    g.bank=True; check('not with the bank open',looks(real_login)==(None,0)); g.bank=False
    g.tab=False; g.skills=True; seen,n=looks(real_login); check('read when the tab was open already',n==0 and bool(seen) and g.tab)
    minutes(50); g.cover=True; seen,n=looks(real_login); check('picture when not readable','picture' in (seen or {}) and g.tab); g.cover=False
    for up in (8,-2): minutes(50); g.up=up; seen,n=looks(real_login); check('read with the panel moved',n==1 and 'levels' in (seen or {}) and g.tab)
    g.up=0
    minutes(50); g.stuck=True; check('tab will not open',looks(real_login)[0] is None and g.tab); g.stuck=False
    f2._close_interfaces=lambda *a:None
    def panel(*box,click=False): state[0]={'in_game':'logout_panel','logout_panel':'login'}[state[0]]
    f2.move_mouse=panel
    minutes(10); seen,n=looks(real_logout); check('read before logging out',n==1 and bool(seen) and state[0]=='login')
    state[0]='in_game'; minutes(2); check('not when it was just read',looks(real_logout)==(None,0))
    state[0]='in_game'; minutes(50); f2.LOG.stop={'lines':[]}; check('not after a problem',looks(real_logout)==(None,0) and state[0]=='login'); f2.LOG.stop=None
    state[0]='in_game'; f2.visit_ge=lambda:None; f2.LOGOUT_ON_LONG_BREAK_CHANCE=0
    b=f2.BreakScheduler((45,45),(5,5)); minutes(46); check('read at a long break',looks(b.maybe_break)[1]==1)
    b.next_break=0; minutes(50); check('not while the character works',looks(lambda:b.maybe_break(busy=True))==(None,0))
import builtins; builtins.skills_check=scenes
g.go()
