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

PANEL = (618, 470, 824, 745)            # the whole side panel: left, top, right, bottom on the screen
TAB_BUTTON = (625, 747, 654, 776)       # the skills button below it
TAB_RED = 200                           # dark red pixels on it: 432 when open, 43 when not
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


def _total(shot):
    """The number after "Total level:"."""
    ink = _yellow(shot, TOTAL)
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
    left, top, width, height = LEVELS
    levels = {}
    for i, skill in enumerate(SKILLS):
        x, y = left + PITCH[0] * (i % 3), top + PITCH[1] * (i // 3)
        levels[skill] = _number(_yellow(shot, (x, y, x + width, y + height)))
    if None in levels.values() or sum(levels.values()) != _total(shot):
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
