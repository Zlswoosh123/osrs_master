"""
Compare how you move/click (from record_me.py) with what the scripts do, and suggest
settings for functions2.py.

    python analyze_recording.py                       # newest file in recordings/
    python analyze_recording.py recordings/me_X.csv   # a specific file

Only numpy is needed (already installed with OpenCV).
"""
import csv
import glob
import math
import os
import sys

import numpy as np

GAME = (0, 0, 865, 830)        # game window: left, top, right, bottom
STILL_GAP = 0.08               # a pause this long (s) ends a mouse movement
MIN_MOVE_PX = 15               # ignore smaller movements (hand tremor)
AIM_CLICK_WINDOW = 0.6         # a click this soon after a movement ends = an aimed move
BURST_GAP_CLICK = 0.3          # clicks this close together (s) and...
BURST_PX = 12                  # ...this close in position count as one multi-click
BURST_GAP_KEY = 0.35
IDLE_GAP = 4.0                 # no clicks/keys for this long = an idle period


# ----------------------------------------------------------------------- loading
def load(path):
    moves, downs, ups, kdowns, kups = [], [], [], [], []
    with open(path, newline='', encoding='utf-8') as f:
        for r in csv.DictReader(f):
            t = float(r['t'])
            e = r['event']
            if e == 'move':
                moves.append((t, float(r['x']), float(r['y'])))
            elif e == 'down' and r['detail'] == 'left':
                downs.append((t, float(r['x']), float(r['y'])))
            elif e == 'up' and r['detail'] == 'left':
                ups.append((t, float(r['x']), float(r['y'])))
            elif e == 'key_down':
                kdowns.append((t, r['detail']))
            elif e == 'key_up':
                kups.append((t, r['detail']))
    return np.array(moves), downs, ups, kdowns, kups


def pct(values, *ps):
    if len(values) == 0:
        return ['-'] * len(ps)
    return [float(np.percentile(values, p)) for p in ps]


def in_game(x, y):
    return GAME[0] <= x < GAME[2] and GAME[1] <= y < GAME[3]


# --------------------------------------------------------------------- movements
def segment_moves(moves):
    """Split the mouse trail into movements separated by short stillness."""
    segs, start = [], 0
    for i in range(1, len(moves)):
        if moves[i, 0] - moves[i - 1, 0] > STILL_GAP:
            segs.append(moves[start:i])
            start = i
    segs.append(moves[start:])
    out = []
    for s in segs:
        if len(s) < 3:
            continue
        dist = math.hypot(s[-1, 1] - s[0, 1], s[-1, 2] - s[0, 2])
        if dist < MIN_MOVE_PX:
            continue
        steps = np.hypot(np.diff(s[:, 1]), np.diff(s[:, 2]))
        dur = s[-1, 0] - s[0, 0]
        if dur <= 0:
            continue
        # overshoot: did the path go past the end point along the move direction?
        ux, uy = (s[-1, 1] - s[0, 1]) / dist, (s[-1, 2] - s[0, 2]) / dist
        proj = (s[:, 1] - s[0, 1]) * ux + (s[:, 2] - s[0, 2]) * uy
        out.append({
            't0': s[0, 0], 't1': s[-1, 0], 'end': (s[-1, 1], s[-1, 2]),
            'dist': dist, 'dur': dur, 'path': float(steps.sum()),
            'overshoot': bool(proj.max() > dist + 3),
        })
    return out


def script_move_time(dist):
    """Median duration of the scripts' moves (functions2._move_duration, defaults)."""
    scale = math.log2(1 + dist / 40) / math.log2(1 + 300 / 40)
    return min(max(0.30 * scale, 0.06), 1.6)


# ------------------------------------------------------------------------ bursts
def bursts(events, gap, px=None):
    """Group presses that come quickly one after another (and, for clicks, in place)."""
    groups = []
    for ev in events:
        if groups:
            last = groups[-1][-1]
            close = ev[0] - last[0] <= gap
            if px is not None and close:
                close = math.hypot(ev[1] - last[1], ev[2] - last[2]) <= px
            if close:
                groups[-1].append(ev)
                continue
        groups.append([ev])
    return groups


def hold_times(downs, ups):
    """Press-to-release durations, pairing each press with the next release."""
    out, j = [], 0
    for t, *_ in downs:
        while j < len(ups) and ups[j][0] < t:
            j += 1
        if j < len(ups) and ups[j][0] - t < 1.0:
            out.append(ups[j][0] - t)
    return out


def weights_text(groups, max_n):
    sizes = [min(len(g), max_n) for g in groups]
    total = len(sizes)
    return {n: round(100 * sizes.count(n) / total) for n in range(1, max_n + 1)} if total else {}


# --------------------------------------------------------------------------- main
def main():
    files = sys.argv[1:] or sorted(glob.glob(os.path.join('recordings', 'me_*.csv')))[-1:]
    if not files:
        print('No recording found. Run record_me.py first.')
        return
    path = files[0]
    moves, downs, ups, kdowns, kups = load(path)
    if len(moves) < 50:
        print('Recording is too short to analyse.')
        return
    span = moves[-1, 0] - moves[0, 0]
    print(f'{path}: {span / 60:.1f} min, {len(downs)} left clicks, {len(kdowns)} key presses\n')
    suggest = []

    # ---- movement speed
    segs = segment_moves(moves)
    click_times = np.array([d[0] for d in downs]) if downs else np.array([])
    aimed = [s for s in segs if len(click_times) and
             np.any((click_times >= s['t1']) & (click_times <= s['t1'] + AIM_CLICK_WINDOW))]
    print('MOUSE MOVES THAT END IN A CLICK (aimed)')
    print(f'  {"distance":>12} {"count":>6} {"you (median)":>13} {"base":>8} {"ratio":>6}'
          '   (base = script speed at MOVE_SPEED_SCALE 1.0)')
    ratios = []
    for lo, hi in ((15, 100), (100, 200), (200, 400), (400, 700), (700, 4000)):
        b = [s for s in aimed if lo <= s['dist'] < hi]
        if len(b) < 5:
            continue
        you = float(np.median([s['dur'] for s in b]))
        mid = float(np.median([s['dist'] for s in b]))
        bot = script_move_time(mid)
        ratios += [you / bot] * len(b)
        print(f'  {f"{lo}-{hi}px":>12} {len(b):>6} {you:>12.2f}s {bot:>7.2f}s {you / bot:>6.2f}')
    if ratios:
        r = float(np.median(ratios))
        print(f'  -> your aimed moves take {r:.2f}x the base speed (set MOVE_SPEED_SCALE to this)')
        suggest.append(f'MOVE_SPEED_SCALE = {r:.2f}')
    curv = [s['path'] / s['dist'] for s in aimed if s['dist'] > 80]
    if curv:
        print(f'  path length / straight line: median {np.median(curv):.2f} (1.00 = perfectly straight)')
    if aimed:
        print(f'  overshoot then correct: {100 * np.mean([s["overshoot"] for s in aimed if s["dist"] > 120] or [0]):.0f}% '
              f'of moves over 120px (script: ~30%)')

    # ---- clicks
    print('\nCLICKS')
    holds = hold_times(downs, ups)
    p10, p50, p90 = pct(holds, 10, 50, 90)
    if holds:
        print(f'  button held down: median {p50 * 1000:.0f}ms (10%-90%: {p10 * 1000:.0f}-{p90 * 1000:.0f}ms); '
              f'script: ~91ms')
    groups = bursts(downs, BURST_GAP_CLICK, BURST_PX)
    multi = [g for g in groups if len(g) > 1]
    print(f'  multi-clicks: {len(multi)} of {len(groups)} click spots ({100 * len(multi) / max(len(groups), 1):.0f}%), '
          f'sizes {weights_text(groups, 4)} (% of spots by number of clicks)')
    gaps = [b[0] - a[0] for g in multi for a, b in zip(g, g[1:])]
    if gaps:
        g10, g50, g90 = pct(gaps, 10, 50, 90)
        print(f'  gap between repeat clicks: median {g50 * 1000:.0f}ms (10%-90%: {g10 * 1000:.0f}-{g90 * 1000:.0f}ms); '
              f'script: ~143ms')
    # by area: the script only multi-clicks banker / processor (game view) and deposit-all.
    # Game-view targets move on screen while you walk, so allow repeat clicks up to 40px apart there.
    def area(x, y):
        if 620 <= x <= 815 and 470 <= y <= 740:
            return 'inventory'
        if 470 <= x <= 512 and 596 <= y <= 642:
            return 'deposit-all'
        if in_game(x, y):
            return 'game view / bank'
        return 'outside the game'
    print('  by area (multi-click = repeat clicks within 0.3s on the same target):')
    for name in ('game view / bank', 'deposit-all', 'inventory', 'outside the game'):
        pts = [d for d in downs if area(d[1], d[2]) == name]
        if not pts:
            continue
        g = bursts(pts, BURST_GAP_CLICK, 40 if name == 'game view / bank' else BURST_PX)
        m = [x for x in g if len(x) > 1]
        gp = [q[0] - p_[0] for x in m for p_, q in zip(x, x[1:])]
        extra = f', repeat gap median {np.median(gp) * 1000:.0f}ms' if gp else ''
        print(f'    {name:>17}: {len(g):>4} targets, {100 * len(m) / len(g):>3.0f}% multi, '
              f'sizes {weights_text(g, 4)}{extra}')

    # ---- space bar
    spaces = [(t, 0, 0) for t, k in kdowns if k == 'space']
    if spaces:
        sg = bursts(spaces, BURST_GAP_KEY)
        w = weights_text(sg, 3)
        print(f'\nSPACE BAR\n  {len(spaces)} presses in {len(sg)} groups, sizes {w} (% by number of presses)')
        sgaps = [b[0] - a[0] for g in sg if len(g) > 1 for a, b in zip(g, g[1:])]
        if sgaps:
            a, m, b = pct(sgaps, 10, 50, 90)
            print(f'  gap between repeat presses: median {m * 1000:.0f}ms (10%-90%: {a * 1000:.0f}-{b * 1000:.0f}ms); '
                  f'script: ~240ms')
        if len(sg) >= 10:
            suggest.append(f'_SPACE_BASE = {w}')
        sh = hold_times([(t,) for t, k in kdowns if k == 'space'], [(t,) for t, k in kups if k == 'space'])
        if sh:
            print(f'  key held down: median {np.median(sh) * 1000:.0f}ms; script: ~128ms')

    # ---- idle behaviour
    acts = sorted([d[0] for d in downs] + [t for t, _ in kdowns])
    idles = [(a, b) for a, b in zip(acts, acts[1:]) if b - a >= IDLE_GAP]
    if idles:
        print(f'\nIDLE PERIODS (no clicks or keys for {IDLE_GAP:.0f}s+): {len(idles)}')
        still = away = 0
        away_share, premove_when = [], []
        for a, b in idles:
            # ignore the first 0.5s (finishing the last action) and the final 1.5s (the
            # normal move to the next click), so only the waiting in between counts
            seg = moves[(moves[:, 0] > a + 0.5) & (moves[:, 0] < b - 1.5)]
            moved = len(seg) >= 2 and np.hypot(np.ptp(seg[:, 1]), np.ptp(seg[:, 2])) > MIN_MOVE_PX
            if not moved:
                still += 1
            if len(seg) and any(not in_game(x, y) for _, x, y in seg):
                away += 1
                away_share.append(float(np.mean([not in_game(x, y) for _, x, y in seg])))
            # pre-move: did the mouse cover most of the way to the next click spot well before
            # clicking? (at least half the distance it had to go, settled 1.5s+ before the click)
            nxt = [d for d in downs if d[0] >= b - 0.01]
            full = moves[(moves[:, 0] > a + 0.5) & (moves[:, 0] <= b)]
            if nxt and len(full) >= 2:
                tx, ty = nxt[0][1], nxt[0][2]
                dist = np.hypot(full[:, 1] - tx, full[:, 2] - ty)
                if dist[0] > 150:
                    far_idx = np.where(dist > 0.5 * dist[0])[0]
                    if far_idx[-1] + 1 < len(full):
                        arrive = full[far_idx[-1] + 1, 0]
                        if arrive < b - 1.5:
                            premove_when.append((arrive - a) / (b - a))
        n = len(idles)
        print(f'  mouse stayed still while waiting: {100 * still / n:.0f}%   (script: roughly 40%)')
        print(f'  went off the game window:         {100 * away / n:.0f}%   (script: roughly 12%)')
        if away_share:
            print(f'    when it did, {100 * np.median(away_share):.0f}% of the wait was spent off the window')
        print(f'  moved near the next click spot well before clicking (pre-move): {100 * len(premove_when) / n:.0f}% of waits')
        if premove_when:
            w = np.array(premove_when)
            print(f'    timing: early {100 * np.mean(w < 0.4):.0f}%, mid {100 * np.mean((w >= 0.4) & (w < 0.75)):.0f}%, '
                  f'late {100 * np.mean(w >= 0.75):.0f}%   (script: 25/58/17)')

    print('\nSUGGESTED SETTINGS for functions2.py:')
    for line in suggest or ['(not enough data yet: record longer)']:
        print('  ' + line)
    print('Idle and pre-move numbers above are for setting IDLE_MOODS and the pre-move timing by eye.')


if __name__ == '__main__':
    main()