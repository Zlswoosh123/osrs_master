"""
Read the numbers on marked path tiles (RuneLite Ground Markers with a label). Only looks at the
screen: it never moves the mouse or the account.

    python path_tiles.py copy         # put the test route on the clipboard, for RuneLite's import
    python path_tiles.py              # watch the game and print which numbers it reads (Ctrl+C: end)
    python path_tiles.py shot.png     # ...or read a full-screen screenshot

A route is a row of tiles in one color, numbered from its start. RuneLite writes a tile's label in
the tile's own color over a black shadow, always in the same small pixel font however far the
camera is zoomed out or turned, so the numbers are compared pixel by pixel with name_fonts.json,
like the numbers in bank_counts.py. Needs RuneLite's "Dynamic overlay font" on Small (its default)
and the window where the scripts put it.
"""
import collections
import os
import sys
import time

import cv2
import numpy as np

from name_reader import font

HERE = os.path.dirname(os.path.abspath(__file__))
TEST_ROUTE = os.path.join(HERE, 'routes', 'ge_to_barbarian_village.json')
# RGB, as in the routes. Pale on purpose: the scripts look for bright highlight colors and would
# take a bright path tile for their own (a teal safety tile, say).
ROUTE_COLORS = {'teal': (120, 255, 255), 'orange': (255, 180, 100)}
GAME_VIEW = (0, 40, 600, 610)           # left, top, right, bottom on the screen
MAX_ODD = 3             # pixels around a digit that may be off (a tile's outline crossing it)
BESIDE = 4              # columns next to a number that must be empty: ink there can be a digit it missed
TINT = 0.2              # how strongly a highlight's filling covers what is under it
MIN_TILE = 14           # a marked tile is at least this wide and high
MAX_PICTURES = 8        # of tiles it couldn't read, per run

Label = collections.namedtuple('Label', 'number x y')      # x, y: the middle of the tile, on the screen


def ink_of(view, color):
    color = np.array(color, float)
    low, high = np.clip(np.ceil(color - 3), 0, 255), np.clip(np.floor(color + 3), 0, 255)
    return cv2.inRange(np.ascontiguousarray(view), low, high) > 0


def _count(mask, pattern):
    """How many of the pattern's pixels are set in the mask, with its corner at every pixel."""
    return np.rint(cv2.matchTemplate(mask.astype(np.float32), pattern.astype(np.float32), cv2.TM_CCORR)).astype(int)


def _digits(ink, black):
    """[(x, y, width, digit)] for every digit found. Looks at one marked spot at a time, as most of
    the screen has no ink at all."""
    found = []
    spots = cv2.dilate(ink.astype(np.uint8), np.ones((5, 9), np.uint8))
    n, _, stats, _ = cv2.connectedComponentsWithStats(spots, connectivity=8)
    for left, top, w, h, _ in stats[1:n]:
        if w < 12 or h < 12:                                   # smaller than a digit with that margin
            continue
        part = np.s_[top:top + h, left:left + w]
        found += [(left + x, top + y, width, digit) for x, y, width, digit in _digits_in(ink[part], black[part])]
    return sorted(set(found))                                  # a tile's outline and the number in it can be two spots


def _digits_in(ink, black):
    """The same for one spot, best ones first where two overlap."""
    found = []
    ink, black = np.pad(ink, 1), np.pad(black, 1)
    for digit in '0123456789':
        glyph = np.pad(font('stack')[digit], 1)                 # with the empty pixels around it
        shadow = np.roll(glyph, (1, 1), axis=(0, 1)) & ~glyph
        odd = _count(ink, ~glyph) + shadow.sum() - _count(black, shadow)
        for y, x in zip(*np.where((_count(ink, glyph) == glyph.sum()) & (odd <= MAX_ODD))):
            found.append((odd[y, x], -glyph.sum(), x, y, glyph.shape[1] - 2, digit))
    taken = []
    for _, _, x, y, width, digit in sorted(found):
        if all(x >= x2 + w2 or x2 >= x + width or abs(y - y2) >= 8 for x2, y2, w2, _ in taken):
            taken.append((x, y, width, digit))
    return taken


def read_numbers(view, color, corner=GAME_VIEW[:2], tints=()):
    """The numbers written in this color, [Label], lowest first. view: RGB array of the game view.
    A number that is partly covered is left out, never guessed. tints: colors of highlights that can
    lie over a number, filled in for a fifth, as RuneLite's Agility plugin does."""
    ink, black = ink_of(view, color), cv2.inRange(np.ascontiguousarray(view), (0, 0, 0), (11, 11, 11)) > 0
    for tint in tints:
        over = np.array(tint) * TINT
        ink |= ink_of(view, np.array(color) * (1 - TINT) + over)
        black |= ink_of(view, over)
    if not ink.any():
        return []
    rows = collections.defaultdict(list)
    for x, y, width, digit in _digits(ink, black):
        rows[y].append((x, width, digit))
    labels = []
    for y, digits in rows.items():
        text, left, end = '', 0, None
        for x, width, digit in sorted(digits) + [(10 ** 6, 0, '')]:
            if end is not None and x - end not in (1, 2):       # the gap between two digits
                line = ink[y:y + 8]
                if not line[:, max(0, left - BESIDE):left].any() and not line[:, end:end + BESIDE].any():
                    labels.append(Label(int(text), corner[0] + (left + end) // 2, corner[1] + y + 8))
                text, end = '', None
            if end is None:
                left = x
            text, end = text + digit, x + width
    return sorted(labels)


def tiles_without_number(view, color, labels, corner=GAME_VIEW[:2]):
    """Middles of marked tiles that are fully in view but have no number that can be read."""
    n, _, stats, _ = cv2.connectedComponentsWithStats(ink_of(view, color).astype(np.uint8), connectivity=8)
    height, width = view.shape[:2]
    out = []
    for x, y, w, h, _ in stats[1:n]:
        inside = x > 0 and y > 0 and x + w < width and y + h < height
        if w >= MIN_TILE and h >= MIN_TILE and inside and not any(
                x <= label.x - corner[0] <= x + w and y <= label.y - corner[1] <= y + h + 1 for label in labels):
            out.append((corner[0] + x + w // 2, corner[1] + y + h // 2))
    return out


def look(shot):
    """{color: (labels, tiles without a number)} for the routes in a full-screen RGB array."""
    left, top, right, bottom = GAME_VIEW
    view = shot[top:bottom, left:right]
    out = {}
    for name, color in ROUTE_COLORS.items():
        labels = read_numbers(view, color)
        unread = tiles_without_number(view, color, labels)
        if labels or unread:
            out[name] = labels, unread
    return out


def describe(seen):
    parts = []
    for name, (labels, unread) in seen.items():
        text = f"{name}: {', '.join(str(x.number) for x in labels) or '-'}"
        parts.append(text + (f' (+{len(unread)} tile(s) without a number I can read)' if unread else ''))
    return ' | '.join(parts) or 'no path tiles in view'


def watch():
    """Print what it reads whenever that changes; a summary at the end."""
    import pyautogui
    print('Watching the game view. Walk along the route by hand and try your usual zoom levels.\n'
          'Keep this window off the game. Ctrl+C to finish.\n')
    seen_numbers = collections.defaultdict(set)
    last, unread_before, pictures, slowest = None, set(), [], 0.0
    try:
        while True:
            started = time.time()
            shot = np.array(pyautogui.screenshot(region=(0, 0, 865, 830)).convert('RGB'))
            seen = look(shot)
            slowest = max(slowest, time.time() - started)
            for name, (labels, _) in seen.items():
                seen_numbers[name].update(x.number for x in labels)
            text = describe(seen)
            if text != last:
                print(f"[{time.strftime('%H:%M:%S')}] {text}")
                last = text
            # twice in a row, so not just a blink while the camera moved
            unread = {name for name, (_, tiles) in seen.items() if tiles}
            if unread & unread_before and len(pictures) < MAX_PICTURES:
                os.makedirs(os.path.join(HERE, 'logs'), exist_ok=True)
                path = os.path.join(HERE, 'logs', f"path_tiles_{time.strftime('%Y%m%d_%H%M%S')}.png")
                cv2.imwrite(path, cv2.cvtColor(shot, cv2.COLOR_RGB2BGR))
                pictures.append(path)
                unread = set()                  # not the same view again right away
            unread_before = unread
            time.sleep(0.4)
    except KeyboardInterrupt:
        pass
    print('\n=== Read in this test ===')
    for name, numbers in seen_numbers.items():
        missing = sorted(set(range(1, max(numbers) + 1)) - numbers) if numbers else []
        print(f"{name}: {', '.join(map(str, sorted(numbers))) or 'no number'}"
              + (f"  (never read: {', '.join(map(str, missing))})" if missing else ''))
    if not seen_numbers:
        print('nothing')
    print(f'Slowest look: {slowest:.2f}s')
    if pictures:
        print('Pictures of tiles it could not read:\n  ' + '\n  '.join(pictures))


def copy_route(path=TEST_ROUTE):
    import tkinter as tk
    with open(path, encoding='utf-8') as f:
        text = f.read()
    window = tk.Tk()
    window.withdraw()
    window.clipboard_clear()
    window.clipboard_append(text)
    window.update()
    input('The route is on the clipboard. In the game: right-click the world map orb by the minimap,\n'
          'Import Ground Markers, Yes. Then press Enter here. ')
    window.destroy()


def main():
    if sys.argv[1:] == ['copy']:
        copy_route()
    elif len(sys.argv) > 1:
        print(describe(look(cv2.cvtColor(cv2.imread(sys.argv[1]), cv2.COLOR_BGR2RGB))))
    else:
        watch()


if __name__ == '__main__':
    main()
