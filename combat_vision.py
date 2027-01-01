"""What AIO_Combat sees: the target's health box, the tagged monsters and tiles, the XP counter and
the mark a click leaves.
Only looks at the screen, never moves the mouse.

    python combat_vision.py              # watch the game and print what it reads (Ctrl+C: end)
    python combat_vision.py shot.png     # ...or read a full-screen screenshot

The health box is RuneLite's Opponent Information plugin, top left. Its bar is green for the
health left and dark red for the rest, and only a dead monster has no green at all. Two things
to know about it: it stays for up to 5 seconds after a fight, and after attacking the next
monster it keeps showing the old one until the new one is hit.
"""
import sys
import time

import cv2
import numpy as np
import pyautogui

import functions2 as f2

# All positions are on the screen, with the game window where the scripts put it
SCREEN = (0, 0, 865, 830)
BOX_AREA = (14, 45, 330, 140)           # where the bar can be: long names make the box wider
BAR_MIN_WIDTH = 90                      # the bar is 125 px wide, or more
BAR_GREEN = (4, 136, 52)                # over black; the box is a little see-through, so the
BAR_RED = (96, 18, 17)                  # world behind it can make both up to this much lighter:
SEE_THROUGH = 28
XP_AREA = (478, 32, 604, 64)            # the XP counter
XP_CHANGE = 8                           # pixels
PLAYER = (417, 424)                     # you, in the middle of the game view
# Where something can be clicked: not under the health box, the orbs, the inventory or the chat
CLICKABLE = [(14, 90, 600, 648), (150, 32, 470, 90), (600, 240, 815, 466)]
MIN_SIZE = 12                           # px; smaller is a speck
MIN_FILL = 0.6                          # a whole outline fills at least this much of the space it spans
OVERHEAD = [(0, 255, 0), (255, 0, 0)]   # the bars over the heads of whoever is fighting
OVERHEAD_REACH = 35                     # px above a monster's outline

# The cross the game draws where you clicked, for 0.4 seconds: red = on something (an attack), yellow
# = on the ground. The upper half of its first three pictures; the pointer can hide the lower half.
MARK_COLORS = {'hit': (255, 0, 0), 'miss': (255, 255, 0)}
MARKS = [("""...###....###...
             ...#XX#..#XX#...
             ...#XXX##XXX#...
             ....#XXXXXX#....
             .....#XXXX#.....""", 3),
         (""".###........###.
             .#XX#......#XX#.
             .#XXX#....#XXX#.
             ..#XXX#..#XXX#..
             ...#XXX##XXX#...
             ....#XXXXXX#....
             .....#XXXX#.....""", 1),
         (""".###........###.
             .#XX#......#XX#.
             .#XXX#....#XXX#.
             ..#XXX#..#XXX#..
             ...#X#....#X#...
             ....#......#....""", 1)]            # the number: rows from the top of the 16x16 cross
MARKS = [(np.array([list(row) for row in text.split()]), top) for text, top in MARKS]
MARK_SECS = 0.4
MARK_SLACK = 3                          # px the cross can be off the click
MARK_MATCH = 0.9


def look():
    """The game window now, as an RGB picture."""
    left, top, right, bottom = SCREEN
    return np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB'))


def target_health(shot):
    """Health left in the target's box, 0.0 (dead) to 1.0, or None if there is no box."""
    left, top, right, bottom = BOX_AREA
    area = shot[top:bottom, left:right].astype(int)

    def like(color):
        extra = area - np.array(color)
        return ((extra >= -4) & (extra <= SEE_THROUGH)).all(axis=2)
    green, red = like(BAR_GREEN).sum(axis=1), like(BAR_RED).sum(axis=1)
    both = green + red
    rows = both >= max(BAR_MIN_WIDTH, 0.9 * both.max())     # not the rows broken up by the numbers
    if rows.sum() < 3:
        return None
    return float(np.median(green[rows] / both[rows]))


def xp_picture(shot):
    """The digits of the XP counter, for xp_changed()."""
    left, top, right, bottom = XP_AREA
    return shot[top:bottom, left:right].min(axis=2) > 200


def xp_changed(before, now):
    return int((before ^ now).sum()) >= XP_CHANGE and now.any()


def tagged(shot, bgr):
    """Everything outlined in this colour that can be clicked: [{'at': (x, y), 'shape': contour,
    'box': (x, y, w, h), 'busy': has a health bar over its head, 'far': px from you}], nearest first."""
    hsv = cv2.cvtColor(shot, cv2.COLOR_RGB2HSV).astype(int)
    hue, sat, val = (int(v) for v in cv2.cvtColor(np.uint8([[bgr]]), cv2.COLOR_BGR2HSV)[0, 0])
    away = np.abs(hsv[..., 0] - hue)
    mask = ((np.minimum(away, 180 - away) <= 10) & (np.abs(hsv[..., 1] - sat) <= 20)
            & (np.abs(hsv[..., 2] - val) <= 20)).astype(np.uint8) * 255
    clickable = np.zeros_like(mask)
    for left, top, right, bottom in CLICKABLE:
        clickable[top:bottom, left:right] = 255
    mask &= clickable
    round_ = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (3, 3))
    mask = cv2.dilate(cv2.morphologyEx(mask, cv2.MORPH_CLOSE, round_, iterations=2), round_)
    bars = _overhead_bars(shot)
    found = []
    for shape in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        x, y, w, h = cv2.boundingRect(shape)
        if min(w, h) < MIN_SIZE:
            continue
        around = cv2.convexHull(shape)
        if cv2.contourArea(shape) < MIN_FILL * cv2.contourArea(around):
            shape = around              # the outline has a gap, so its shape is only the line itself
        at = (x + w / 2, y + h / 2)
        busy = any(x - 10 <= bx <= x + w + 10 and y - OVERHEAD_REACH <= by <= y + h / 2 for bx, by in bars)
        found.append({'at': at, 'shape': shape, 'box': (x, y, w, h), 'busy': busy,
                      'far': float(np.hypot(at[0] - PLAYER[0], at[1] - PLAYER[1]))})
    return sorted(found, key=lambda m: m['far'])


def click_mark(at):
    """Call right after a click at this spot: 'hit' (red cross), 'miss' (yellow) or None if no
    cross shows up."""
    reach = 8 + MARK_SLACK
    left, top = int(at[0]) - reach, int(at[1]) - reach
    end = time.time() + MARK_SECS
    while time.time() < end:
        shot = np.array(pyautogui.screenshot(region=(left, top, 2 * reach, 2 * reach)).convert('RGB'))
        kind = read_mark(shot)
        if kind:
            return kind
        time.sleep(0.02)
    return None


def read_mark(shot):
    dark = shot.max(axis=2) < 12
    for kind, color in MARK_COLORS.items():
        lit = np.abs(shot.astype(int) - color).max(axis=2) < 12
        if lit.sum() < 8:
            continue
        for mark, down in MARKS:
            h, w = mark.shape
            for y in range(down, min(down + 2 * MARK_SLACK, shot.shape[0] - h) + 1):
                for x in range(shot.shape[1] - w + 1):
                    right = lit[y:y + h, x:x + w][mark == 'X'].sum() + dark[y:y + h, x:x + w][mark == '#'].sum()
                    if right >= MARK_MATCH * (mark != '.').sum():
                        return kind
    return None


def under_attack(shot):
    """True if there is a health bar over your own head."""
    return any(_own(x, y) for x, y in _all_bars(shot))


def _own(x, y):
    return abs(x - PLAYER[0]) < 30 and abs(y - PLAYER[1]) < 30


def _overhead_bars(shot):
    """The middles of the health bars over heads, without your own."""
    return [(x, y) for x, y in _all_bars(shot) if not _own(x, y)]


def _all_bars(shot):
    mask = np.zeros(shot.shape[:2], np.uint8)
    for color in OVERHEAD:
        mask |= (shot == np.array(color, np.uint8)).all(axis=2).astype(np.uint8)
    _, _, stats, middles = cv2.connectedComponentsWithStats(mask)
    return [(x, y) for (_, _, w, h, _), (x, y) in list(zip(stats, middles))[1:]
            if w >= 15 and 3 <= h <= 8]


def describe(shot, bgr=f2.PINK_BGR):
    health = target_health(shot)
    seen = tagged(shot, bgr)
    box = 'no health box' if health is None else 'target dead' if health == 0 else f'target at {health:.0%}'
    where = ', '.join(f"({m['at'][0]:.0f}, {m['at'][1]:.0f}){' in a fight' if m['busy'] else ''}" for m in seen)
    return f"{box} | {len(seen)} tagged pink{': ' + where if where else ''}"


if __name__ == '__main__':
    if len(sys.argv) > 1:
        picture = cv2.imread(sys.argv[1])
        if picture is None:
            sys.exit(f"Can't open {sys.argv[1]}")
        print(describe(cv2.cvtColor(picture, cv2.COLOR_BGR2RGB)))
    else:
        last = None
        while True:
            now = describe(look())
            if now != last:
                print(f"[{time.strftime('%H:%M:%S')}] {now}")
                last = now
            time.sleep(0.3)
