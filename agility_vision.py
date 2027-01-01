"""What AIO_Agility sees: the highlighted obstacles, the numbers on the ground, marks of grace.
Only looks at the screen, never moves the mouse. To watch it: python agility_courses.py look COURSE

The colors, the same for every course:
  pink    the obstacle to click          yellow  (rooftops) the next one, while you're still crossing
  blue    a mark of grace                red     (rooftops) the next one, but there's a mark to get first
  green   a Prifddinas portal
"Rooftop Agility Improved" fills its shapes completely when the color's opacity is at its highest, so those are
areas of one color. RuneLite's Agility plugin draws a thin line with a faint filling, so there the line counts.
That way both plugins can stay on: on a rooftop the thin lines are ignored.
"""
import sys
import time
from collections import namedtuple

import cv2
import numpy as np

import combat_vision as cv
import path_tiles
from agility_courses import NUMBERS, PLUGIN, PORTAL

PINK, BLUE, GREEN = (255, 0, 255), (0, 0, 255), (0, 255, 0)      # RGB, as RuneLite shows them
YELLOW, RED = (255, 255, 0), (255, 0, 0)
SOLID_OFF = 60          # a filled shape can be tinted a fifth by the other plugin's highlight
LINE_LEAD = 95          # a line's color stands out this much; half of it is enough where it is smoothed
MIN_SOLID = 7           # px; narrower is a speck, a letter or a health bar
MIN_LINE = 10
TEXT_VIEW = (0, 40, 815, 648)                   # where numbers can be: left, top, right, bottom
REACH = 1.6             # tiles: a number belongs to a highlight at most this far away
TILE = 30               # px, until the tiles on screen say otherwise

# state: 'go' (target can be clicked), 'busy' (crossing), 'mark first' or None (no obstacle in sight)
# numbers: {number: (x, y)} teal. ground / roofs: the same for the orange path tiles below and above 100
# spare: pink shapes without a number (numbers courses): something tagged by hand
Look = namedtuple('Look', 'state targets marks portals numbers ground roofs spare tile')


def _round(size=3):
    return cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (size, size))


def _clickable(mask):
    allowed = np.zeros_like(mask)
    for left, top, right, bottom in cv.CLICKABLE:
        allowed[top:bottom, left:right] = mask[top:bottom, left:right]
    return allowed


def solid(shot, color):
    """Shapes completely filled with this color, biggest first."""
    low, high = ([min(max(c + off, 0), 255) for c in color] for off in (-SOLID_OFF, SOLID_OFF))
    mask = cv2.inRange(shot, tuple(low), tuple(high))
    # opening removes lines and letters, closing the numbers and names written over a shape
    mask = cv2.morphologyEx(_clickable(mask), cv2.MORPH_OPEN, np.ones((MIN_SOLID, MIN_SOLID), np.uint8))
    mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, _round(5))
    return sorted(cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0],
                  key=cv2.contourArea, reverse=True)


def outlined(shot, color):
    """Shapes drawn with a thin line of this color, biggest first."""
    on = [i for i in range(3) if color[i]]
    off = [i for i in range(3) if not color[i]]
    channels = cv2.split(shot)
    low, rest = channels[on[0]], channels[off[0]]
    for i in on[1:]:
        low = cv2.min(low, channels[i])
    for i in off[1:]:
        rest = cv2.max(rest, channels[i])
    mask = ((cv2.subtract(low, rest) >= LINE_LEAD) & (low >= 120)).astype(np.uint8) * 255
    mask = cv2.morphologyEx(_clickable(mask), cv2.MORPH_CLOSE, _round(), iterations=2)
    found = []
    for shape in cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)[0]:
        if min(cv2.boundingRect(shape)[2:]) < MIN_LINE:
            continue
        around = cv2.convexHull(shape)
        if cv2.contourArea(shape) < cv.MIN_FILL * cv2.contourArea(around):
            shape = around              # the line has a gap, so its shape is only the line itself
        found.append(shape)
    return sorted(found, key=cv2.contourArea, reverse=True)


def clickable(x, y):
    return any(left + 4 <= x < right - 4 and top + 4 <= y < bottom - 4 for left, top, right, bottom in cv.CLICKABLE)


def middle(shape):
    x, y, w, h = cv2.boundingRect(shape)
    return x + w / 2, y + h / 2


def far(point, other=cv.PLAYER):
    return float(np.hypot(point[0] - other[0], point[1] - other[1]))


def _tile_size(view, colors):
    """How wide a tile is on screen, from the outlines of the numbered tiles."""
    sizes = []
    for color in colors:
        ink = path_tiles.ink_of(view, color).astype(np.uint8)
        n, _, stats, _ = cv2.connectedComponentsWithStats(ink, connectivity=8)
        sizes += [w for _, _, w, h, _ in stats[1:n] if 16 <= w <= 110 and h >= 0.5 * w]
    return float(np.median(sizes)) if sizes else None


def look(shot, kind, last_tile=TILE):
    """Everything that matters on a picture of the game window (RGB), as a Look."""
    left, top, right, bottom = TEXT_VIEW
    view = shot[top:bottom, left:right]
    teal, orange = path_tiles.ROUTE_COLORS['teal'], path_tiles.ROUTE_COLORS['orange']
    tints = (PINK, BLUE, GREEN)

    def numbers(color):
        return {n: (x, y) for n, x, y in path_tiles.read_numbers(view, color, (left, top), tints)
                if x < 600 or y < 466}              # not in the inventory
    paths = {n: at for n, at in numbers(orange).items() if clickable(*at)}
    ground = {n: at for n, at in paths.items() if n < 100}
    roofs = {n: at for n, at in paths.items() if n >= 100}
    tile = _tile_size(view, (teal, orange)) or last_tile

    if kind == PLUGIN:
        go, busy, wait = solid(shot, PINK), solid(shot, YELLOW), solid(shot, RED)
        state = 'mark first' if wait else 'go' if go else 'busy' if busy else None
        return Look(state, {i: shape for i, shape in enumerate(go or wait or busy)}, solid(shot, BLUE), {},
                    {}, ground, roofs, [], tile)

    labels = numbers(teal)
    obstacles, blue, green = outlined(shot, PINK), outlined(shot, BLUE), outlined(shot, GREEN)
    targets, portals, used = {}, {}, set()
    for n, at in labels.items():
        # With a mark of grace around, RuneLite draws the obstacles in the mark's color too
        pool = green if n > PORTAL else obstacles + blue
        near = [(cv2.pointPolygonTest(shape, (float(at[0]), float(at[1])), True), i) for i, shape in enumerate(pool)]
        if near and max(near)[0] >= -REACH * tile:
            best = pool[max(near)[1]]
            (portals if n > PORTAL else targets)[n] = best
            used.add(id(best))
    marks = [s for s in blue if id(s) not in used and max(cv2.boundingRect(s)[2:]) <= 1.7 * tile]
    spare = [s for s in obstacles if id(s) not in used]
    return Look('go' if targets else None, targets, marks, portals, labels, ground, roofs, spare, tile)


def describe(seen, course):
    parts = [{'go': 'obstacle ready', 'busy': 'crossing', 'mark first': 'get the mark first',
              None: 'no obstacle in sight'}[seen.state]]
    if course.kind == NUMBERS:
        parts = [f"obstacles {', '.join(map(str, sorted(seen.targets))) or '-'}"]
        missing = sorted(n for n in seen.numbers if n < PORTAL and n not in seen.targets)
        parts += [f"no highlight at {', '.join(map(str, missing))}"] * bool(missing)
        parts += [f"portal {n - PORTAL}" for n in seen.portals]
        parts += [f'{len(seen.spare)} without a number'] * bool(seen.spare)
    parts += [f'{len(seen.marks)} mark(s) of grace'] * bool(seen.marks)
    path = sorted([*seen.ground, *seen.roofs])
    parts.append(f"path {', '.join(map(str, path)) or '-'}")
    return ' | '.join(parts + [f'{seen.tile:.0f} px a tile'])


def watch(course, picture=None):
    """Print what it sees whenever that changes."""
    if picture:
        shot = cv2.imread(picture)
        if shot is None:
            sys.exit(f"Can't open {picture}")
        print(describe(look(cv2.cvtColor(shot, cv2.COLOR_BGR2RGB)[:830, :865], course.kind), course))
        return
    print(f'{course.name}: watching the game. Walk the course by hand, with this window off the game. Ctrl+C: end')
    last, tile = None, TILE
    try:
        while True:
            seen = look(cv.look(), course.kind, tile)
            tile, now = seen.tile, describe(seen, course)
            if now != last:
                print(f"[{time.strftime('%H:%M:%S')}] {now}")
                last = now
            time.sleep(0.3)
    except KeyboardInterrupt:
        pass
