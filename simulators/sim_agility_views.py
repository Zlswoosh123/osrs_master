"""Is there always something to click? Stands on every spot where you land after an obstacle or a fall, and checks
that the script sees the next obstacle or a path tile.   python3 sim_agility_views.py COURSE [pixels a tile]"""
import sys
COURSE, PX = sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else '36'
sys.argv = ['', COURSE, 'normal', '1', '0.1', PX]
import sim_agility as sim, types, cv2
from sim_agility import W, C
sys.modules['pyautogui'].screenshot = lambda **k: None
import agility_vision as see
g, bad, n = sim.g, 0, len(W['obstacles'])
for i, o in enumerate(W['obstacles']):
    after = W['obstacles'][(i + 1) % n]
    for what, where, want in (('after', o['land'], after), ('falling off', o['fall'], W['obstacles'][0])):
        g.at, g.i = list(where), W['obstacles'].index(want)
        d = g.frame()[..., ::-1].copy(); seen = see.look(d, C.kind)
        ok = bool(seen.targets) if C.kind == 'plugin' else want['n'] in seen.targets
        path = seen.ground if g.at[2] == 0 else seen.roofs
        if ok and C.kind == 'numbers':                  # the right one?
            x1, y1, x2, y2 = g.box(want['foot']); x, y = see.middle(seen.targets[want['n']]); ok = x1 - 40 <= x <= x2 + 40 and y1 - 40 <= y <= y2 + 40
        if not ok and not path:
            bad += 1; print(f"  {what} {o['n']}: can't see {want['n']}: {see.describe(seen, C)}"); cv2.imwrite(f"{sim.TEMP}/view_{COURSE}_{what[0]}{o['n']}.png", d[..., ::-1])
        elif not ok and what == 'after': print(f"  after {o['n']}: path tiles to {want['n']}: {sorted(path)}")
print(COURSE, PX, 'px: ', bad or 'no', 'blind spots')
