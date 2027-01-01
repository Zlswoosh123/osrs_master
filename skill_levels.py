"""
Read your skill levels off the skills tab (F2).

    python skill_levels.py             # what does it read on the screen right now? (skills tab open)
    python skill_levels.py shot.png    # ...or on a full-screen screenshot

The levels are drawn with the same pixel font as the numbers on item stacks, always at the same
place, and are compared with it pixel by pixel. Each skill shows two numbers: the level now, which
potions and damage change, and below it the real one. The real ones are read, and they have to add
up to the "Total level" at the bottom: otherwise nothing is reported, so a wrong level can't get through.
functions2.check_skills() opens the tab now and then and sends the levels to the dashboard.
"""
import sys

import cv2
import numpy as np

from bank_counts import digits
from run_report import SKILLS           # in the order of the tab: left to right, top to bottom

PANEL = (618, 460, 824, 747)            # the whole side panel, also when it sits higher: left, top, right, bottom
TAB_BUTTON = (625, 739, 654, 776)       # the skills button below it
TAB_RED = 200                           # dark red pixels on it: 432 when open, 43 when not
# The RuneLite window isn't always equally tall: the panel was 8 pixels higher on 15 of 112 screenshots, and
# once 2 lower and 1 to the right. So look around the usual place, the nearest first.
MOVED = sorted(((x, y) for x in (0, 1, -1) for y in range(-11, 5)), key=lambda m: (abs(m[0]), abs(m[1])))
LEVELS = (666, 495, 20, 10)             # the real level of the first skill: left, top, width, height
PITCH = (63, 30)                        # from one skill to the next
TOTAL = (626, 724, 814, 734)


def _yellow(shot, box):
    left, top, right, bottom = box
    part = shot[top:bottom, left:right].astype(int)
    return (part[..., 0] > 240) & (part[..., 1] > 240) & (part[..., 2] < 40)


def _number(ink):
    """The number in ink, or None if anything else is there too."""
    rows, columns = np.flatnonzero(ink.any(axis=1)), np.flatnonzero(ink.any(axis=0))
    if not len(rows) or rows[-1] - rows[0] != 7:
        return None
    text = digits(np.pad(ink[rows[0]:rows[-1] + 1, columns[0]:], ((0, 0), (0, 2))))
    return int(text) if text and text.isdigit() else None


def _total(shot, dx, dy):
    """The number after "Total level:"."""
    left, top, right, bottom = TOTAL
    ink = _yellow(shot, (left + dx, top + dy, right + dx, bottom + dy))
    columns = np.flatnonzero(ink.any(axis=0))
    spaces = [b for a, b in zip(columns, columns[1:]) if b - a > 3]     # where a word starts
    return _number(ink[:, spaces[-1]:]) if spaces else None


def tab_open(shot):
    """Is the skills tab showing? Its button turns dark red. shot: the whole screen (RGB array)."""
    left, top, right, bottom = TAB_BUTTON
    r, g, b = (shot[top:bottom, left:right, i].astype(int) for i in range(3))
    return int(((r >= 50) & (r > 2 * g) & (r > 2 * b) & (g < 55)).sum()) >= TAB_RED


def read(shot):
    """{skill: level} from a screenshot with the skills tab open (RGB array), or None."""
    return next((levels for levels in (_read_at(shot, *moved) for moved in MOVED) if levels), None)


def _read_at(shot, dx, dy):
    left, top, width, height = LEVELS
    levels = {}
    for i, skill in enumerate(SKILLS):
        x, y = left + dx + PITCH[0] * (i % 3), top + dy + PITCH[1] * (i // 3)
        levels[skill] = _number(_yellow(shot, (x, y, x + width, y + height)))
        if levels[skill] is None:
            return None
    if sum(levels.values()) != _total(shot, dx, dy):
        return None
    return levels


def main():
    if len(sys.argv) > 1:
        shot = cv2.cvtColor(cv2.imread(sys.argv[1]), cv2.COLOR_BGR2RGB)
    else:
        import pyautogui
        shot = np.array(pyautogui.screenshot().convert('RGB'))
    if not tab_open(shot):
        print('The skills tab is not open')
    levels = read(shot)
    if not levels:
        sys.exit("Can't read the levels (is the mouse over them?)")
    for skill, level in levels.items():
        print(f'{skill:13}{level:3}')
    print(f"{'Total':12}{sum(levels.values()):4}")


if __name__ == '__main__':
    main()
