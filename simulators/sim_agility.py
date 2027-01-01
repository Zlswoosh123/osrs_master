"""AIO_Agility on a drawn course, seen from above, with both RuneLite plugins and the numbered tiles.
    python3 sim_agility.py COURSE [normal|falls|marks|logout|far|notiles] [seed] [hours] [pixels a tile]
COURSE as in agility_courses.py. The real roofs, obstacles and walls (assets/agility_world.json), but where you
land after an obstacle is a guess. far: two of ten marks lie on a roof out of reach."""
import json, sys; from game import *
COURSE = sys.argv[1]
W = json.load(open(ASSETS + 'agility_world.json'))[COURSE]
TILES = json.load(open(f'{R}/routes/agility/{COURSE}.json'))
sys.path.insert(0, R)
import agility_courses; C = agility_courses.COURSES[COURSE]
PINK, YELLOW, RED, BLUE, GREEN = (255, 0, 255), (0, 255, 255), (0, 0, 255), (255, 0, 0), (0, 255, 0)   # BGR
TICK = 0.6
ADV = dict(zip('0123456789', (7, 4, 7, 6, 5, 6, 7, 6, 7, 7)))
class G(Game):
    script = 'AIO_Agility'
    mark = None
    def setup(s):
        def cross():                                     # once pyautogui is the drawn screen's
            import combat_vision; combat_vision.click_mark = lambda at: (s.mark, setattr(s, 'mark', None))[0]
        s.after(0, cross)
        # the module name of the settings window isn't script + '_box' here
        mod('agility_box', settings=dict(run_hours=s.hours, camera_zoom=None, short_break_every=(4, 12), short_break_length=(20, 150),
            long_break_every=(45, 100), long_break_length=(5, 13), total=None, course=C.name, marks=True, portals=True, eat_below=None))
        s.px = int(sys.argv[5]) if len(sys.argv) > 5 else 30
        s.obs = W['obstacles']; s.i = 0; s.busy = False; s.xp = 1000; s.path = []; s.goal = None; s.marks = []; s.portal = None; s.used = False
        s.at = [*W['obstacles'][-1]['land']]; s.rows = W['rows']; s.fontp = {c: np.array([[p == '#' for p in r] for r in g]) for c, g in s.fonts['stack'].items()}
        if s.scen == 'logout': s.kick = 0.01
        s.fail = 0.25 if s.scen == 'falls' else 0.05
        s.walking()
    # ------------------------------------------------ the world
    def free(s, x, y):
        y, x = y - W['y0'], x - W['x0']; r = s.rows[s.at[2]]
        return 0 <= y < len(r) and 0 <= x < len(r[0]) and r[y][x] == '.'
    def route(s, goals):
        goals = {tuple(g) for g in goals}; a = tuple(s.at[:2]); prev = {a: None}; q = collections.deque([a])
        while q:
            t = q.popleft()
            if t in goals:
                out = []
                while t != a: out.append(t); t = prev[t]
                return out[::-1]
            for u in ((-1, 0), (1, 0), (0, -1), (0, 1), (-1, -1), (1, -1), (-1, 1), (1, 1)):
                v = t[0] + u[0], t[1] + u[1]
                if v not in prev and (s.free(*v) or v in goals) and max(abs(v[0] - a[0]), abs(v[1] - a[1])) < 50: prev[v] = t; q.append(v)
    def walking(s):
        s.after(TICK, s.walking)
        if s.busy or not s.logged: return
        if s.path:
            for _ in range(2):
                if s.path: s.at[:2] = s.path.pop(0)
        if not s.path and s.goal: g, s.goal = s.goal, None; g()
    def on_logout(s): s.path = []; s.goal = None; s.busy = False; s.walking()
    def land(s, where, o=None, fell=False, portal=False):
        s.busy = False; s.at = list(where)
        if os.environ.get('SIM_TRACE'): print('   landed', where, 'after', o and o['n'], 'fell' if fell else '', s.xp, flush=True)
        n = len(s.obs)
        if fell:
            s.st['fell'] += 1
            if C.kind == 'plugin': s.i = 0
            return
        s.xp += 37 if o['n'] not in C.no_xp or portal else 0; s.st['crossed'] += 1
        if s.i == 0: s.st['laps'] += 1; s.used = False
        s.portal = None
        if COURSE == 'prifddinas' and not s.used and s.rng.random() < 0.25:
            s.portal = next((e for e in W['extra'] if e['n'] == 50 + s.obs[s.i]['n']), None)
        if s.scen in ('marks', 'far') and s.rng.random() < 0.3:
            near = [t for dx in range(-5, 6) for dy in range(-5, 6) for t in [(s.at[0] + dx, s.at[1] + dy)] if s.free(*t)]
            reach = [t for t in near if s.route([t]) is not None]; off = [t for t in near if t not in reach]
            pick = off if s.scen == 'far' and off and s.rng.random() < 0.5 else reach
            if pick: s.marks.append((*s.rng.choice(pick), s.at[2], pick is reach)); s.st['marks'] += 1
    def start(s, o):
        def go():
            s.busy = True; last = s.i; s.i = (last + 1) % len(s.obs)
            fell = last > 0 and s.rng.random() < s.fail and COURSE not in ('gnome', 'ape_atoll') and o['n'] not in C.no_xp and o['z'] > 0
            if fell:
                if COURSE == 'prifddinas' and o['n'] not in (2, 3, 8): fell = False
                elif C.kind == 'numbers' and COURSE != 'prifddinas': s.i = 0
            if fell and COURSE == 'prifddinas': s.i = 8 if o['n'] == 8 else 0
            where = o['land'] if not fell else [3266, 6144, 0] if (COURSE, o['n']) == ('prifddinas', 8) else o['fall']
            s.after(s.rng.uniform(1.8, 7), lambda: s.land(where, o, fell))
        return go
    # ------------------------------------------------ the screen
    def xy(s, x, y): return 417 + (x - s.at[0]) * s.px, 424 - (y - s.at[1]) * s.px
    def box(s, foot, grow=0.12):
        xs = [t[0] for t in foot]; ys = [t[1] for t in foot]
        (a, b), (c, d) = s.xy(min(xs) - .5 - grow, max(ys) + .5 + grow), s.xy(max(xs) + .5 + grow, min(ys) - .5 - grow)
        return int(a), int(b), int(c), int(d)
    def shape(s, d, b, color, alpha):
        x1, y1, x2, y2 = b
        if x2 < 0 or y2 < 0 or x1 > 865 or y1 > 830: return
        if alpha == 1: cv2.rectangle(d, (x1, y1), (x2, y2), color, -1); return
        part = d[max(y1, 0):max(y2, 0), max(x1, 0):max(x2, 0)]; part[:] = np.rint(part * (1 - alpha) + np.array(color) * alpha)
        cv2.rectangle(d, (x1, y1), (x2, y2), color, 1)
    def paint_key(s): return (*s.at, s.i, s.busy, s.xp, tuple(s.marks), s.portal is None, len(s.path) > 0)
    def paint(s, d):
        noise = np.random.RandomState(1).randint(-12, 12, (40, 40, 3)); d[:] = np.clip(d + cv2.resize(noise.astype(np.int16), (865, 830), interpolation=0), 20, 255)
        ox, oy = W['x0'], W['y0']
        for y, r in enumerate(s.rows[s.at[2]]):
            for x, c in enumerate(r):
                if c == '#':
                    b = s.box([(x + ox, y + oy)], 0)
                    if b[2] > 0 and b[3] > 0 and b[0] < 865 and b[1] < 830: cv2.rectangle(d, b[:2], b[2:], (40, 50, 45), -1)
        if s.scen != 'notiles':                          # Ground Markers: first, so under the rest
            for t in TILES:
                if t['z'] != s.at[2]: continue
                x, y = (t['regionId'] >> 8 << 6) + t['regionX'], ((t['regionId'] & 255) << 6) + t['regionY']
                if max(abs(x - s.at[0]), abs(y - s.at[1])) > 32: continue
                h = t['color'][3:]; col = tuple(int(h[k:k + 2], 16) for k in (4, 2, 0)); b = s.box([(x, y)], 0)
                if b[2] < 0 or b[3] < 0 or b[0] > 865 or b[1] > 830: continue
                part = d[max(b[1], 0):b[3], max(b[0], 0):b[2]]; part[:] = part * (1 - 50 / 255); cv2.rectangle(d, b[:2], b[2:], col, 2)
                X, Y = map(int, s.xy(x, y)); X -= sum(ADV[c] for c in t['label']) // 2
                for off, c in ((1, (0, 0, 0)), (0, col)):
                    p = X
                    for ch in t['label']:
                        g = s.fontp[ch]; q = d[Y - g.shape[0] + off:Y + off, p + 1 + off:p + 1 + off + g.shape[1]]
                        if Y > 30 and p > 5 and q.shape[:2] == g.shape: q[g] = c
                        p += ADV[ch]
        here = [m for m in s.marks if m[2] == s.at[2]]; everything = s.obs + [e for e in W['extra'] if e['n'] < 50]
        if C.kind == 'plugin':                           # Rooftop Agility Improved, and under it the other one
            nxt = s.obs[s.i]; stop = not s.busy and any(m[3] for m in here)
            s.shape(d, s.box(nxt['foot']), YELLOW if s.busy else RED if stop else PINK, 1)
            for m in s.marks: s.shape(d, s.box([m[:2]], 0), BLUE, 1)
        for o in everything:
            if o['z'] == s.at[2]: s.shape(d, s.box(o['foot']), BLUE if here else PINK, 0.2)
        if s.portal and s.portal['z'] == s.at[2]: s.shape(d, s.box(s.portal['foot'], 0.3), GREEN, 0.2)
        for m in here: s.shape(d, s.box([m[:2]], 0), BLUE, 0.2)
        d[31:54, 486:606] = d[31:54, 486:606] // 2 + 20      # the counter's box lets the game show through
        cv2.putText(d, str(s.xp), (540, 47), 0, 0.4, (255, 255, 255), 1)
        paste(d, s.wiki, 770, 175)
    # ------------------------------------------------ clicks
    def click(s):
        if s.pos[0] >= 612 and 240 <= s.pos[1] < 466 and s.logged: s.tick(); return s.on_floor()     # the game goes on above the inventory
        super().click()
    def on_floor(s):
        s.mark = 'miss'
        if os.environ.get('SIM_TRACE'): print('   click', s.pos, 'busy' if s.busy else '', s.at, s.path[:2], flush=True)
        if s.busy: return
        x, y = s.pos
        if x > 600 and y > 466: return
        t = s.at[0] + round((x - 417) / s.px), s.at[1] - round((y - 424) / s.px)
        inside = lambda b: b[0] <= x <= b[2] and b[1] <= y <= b[3]
        s.goal = None
        if s.portal and s.portal['z'] == s.at[2] and inside(s.box(s.portal['foot'], 0.3)):
            way = s.route(s.portal['near'])
            if way is not None:
                e, s.path = s.portal, way; k = 2 if e['n'] == 55 else 1; o = s.obs[s.i + k - 1]
                def through(): s.busy = True; s.used = True; s.st['portals'] += 1; s.i = (s.i + k) % len(s.obs); s.after(3, lambda: s.land(o['land'], o, portal=True))
                s.goal = through
            return
        for m in s.marks:
            if m[2] == s.at[2] and m[:2] == t:
                way = s.route([t])
                if way is not None: s.path = way; s.goal = lambda: (s.marks.remove(m), s.st.update(picked=1))
                return
        hit = [o for o in s.obs + [e for e in W['extra'] if e['n'] < 50] if (o['z'] == s.at[2]) and inside(s.box(o['foot']))]
        if hit:
            s.mark = 'hit'; o = hit[-1]; way = s.route(o['near'])
            if way is None: s.st['out of reach'] += 1; return
            s.path = way
            if o in s.obs and s.obs.index(o) != s.i:
                s.bad[f"clicked {o['n']}, next is {s.obs[s.i]['n']}"] += 1; s.goal = lambda: (setattr(s, 'i', s.obs.index(o)), s.start(o)()); return
            if o in s.obs: s.goal = s.start(o)
            else: s.goal = lambda: (setattr(s, 'busy', True), s.after(2, lambda: s.land(s.obs[7]['land'], o, True) if False else (setattr(s, 'at', list(s.obs[7]['land'])), setattr(s, 'busy', False))))
            return
        if os.environ.get('SIM_TRACE'): print('   at', s.at, 'clicked', t, 'free' if s.free(*t) else 'blocked', flush=True)
        s.st['ground clicks'] += 1
        if s.free(*t): s.path = s.route([t]) or []
from setup_paths import TEMP
g = G(int(sys.argv[3]) if len(sys.argv) > 3 else 1, sys.argv[2] if len(sys.argv) > 2 and sys.argv[2] != 'normal' else '', float(sys.argv[4]) if len(sys.argv) > 4 else 0.5)
if __name__ == '__main__':
    g.go()
    out = open('out.txt').read() if os.path.exists('out.txt') else ''
    print('  the script saw:', out.count('Fell off'), 'falls,', out.count(' laps\n'), 'laps,', out.count('something pink'), 'guesses')
