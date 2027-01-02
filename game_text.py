"""
Reads and finds text on the game screen: right-click menus, chat lines, the trade screens. Like
name_reader.py it compares with the game's own pixel fonts (name_fonts.json), so no OCR program
is needed, and it only works at the normal size (RuneLite's stretched mode off).

Pictures are RGB arrays; "ink" is a picture of True where the text is.

    python game_text.py shot.png    # which menu lines are on this full-screen screenshot?
"""
import functools
import re
import sys

import cv2
import numpy as np

import name_reader

MENU_BROWN = (93, 84, 71)               # background of a right-click menu
ROW = 15                                # pixels from one menu line to the next
FIRST_ROW = 17                          # from the top of "Choose Option" to the first line
# Two empty columns between letters, but one less after and before some of them
CLOSE_AFTER = {'bold': 'fkEFJKL+&', 'plain': 'fkEFIJKLT14(+&'}
CLOSE_BEFORE = 'IT'
BESIDE = 9                              # a space is at most 6 empty columns
BRIGHT = 150                            # a letter has a channel over this, its surroundings don't
MAX_BAD = 0.08                          # share of wrong pixels when reading (some signs are a guess)


@functools.lru_cache(None)
def letters(font):
    """'bold' (menus, window titles) or 'plain' (chat box, buttons), with signs such as ( and '."""
    out = dict(name_reader.font({'bold': 'login', 'plain': 'chat'}[font]))
    out.update(name_reader.font('signs_' + font))
    return out


def bright(shot):
    return shot.max(axis=2) > BRIGHT


def white(shot):
    return shot.min(axis=2) > 200


def purple(shot):
    """Trade requests in the chat box."""
    r, g, b = (shot[..., i].astype(int) for i in range(3))
    return (r > 90) & (r < 170) & (b > 90) & (b < 170) & (g < 60)


@functools.lru_cache(200)
def render(text, font):
    """How the game draws this text, as ink. For text without signs that are a guess."""
    pieces = []
    for c, after in zip(text, text[1:] + ' '):
        if c == ' ':
            pieces.append(np.zeros((15, {'bold': 4, 'plain': 3}[font]), bool))
        else:
            gap = 2 - (c in CLOSE_AFTER[font]) - (after in CLOSE_BEFORE)
            pieces += [letters(font)[c], np.zeros((15, gap), bool)]
    drawn = np.hstack(pieces)
    return drawn[:, :np.flatnonzero(drawn.any(axis=0))[-1] + 1]


def find(ink, text, font, score=0.9, alone=False):
    """[(x, y)] of everywhere this text is, its top left corner, from top to bottom. alone: with no
    other word right before or after it."""
    drawn = render(text, font)
    drawn = np.pad(drawn[:np.flatnonzero(drawn.any(axis=1))[-1] + 1], ((0, 0), (1, 1))).astype(np.uint8) * 255
    area = np.pad(ink, ((0, 0), (1, 1))).astype(np.uint8) * 255
    beside = np.pad(ink, ((0, 0), (BESIDE, BESIDE)))
    height, width = drawn.shape[0], drawn.shape[1] - 2
    if area.shape[0] < drawn.shape[0] or area.shape[1] < drawn.shape[1]:
        return []
    found = cv2.matchTemplate(area, drawn, cv2.TM_CCOEFF_NORMED)
    out = []
    while True:
        _, best, _, (x, y) = cv2.minMaxLoc(found)
        if best < score:
            return sorted(out, key=lambda at: at[1])
        if not alone or not (beside[y:y + height, x:x + BESIDE].any()
                             or beside[y:y + height, x + BESIDE + width:x + 2 * BESIDE + width].any()):
            out.append((x, y))
        found[max(0, y - 6):y + 7, max(0, x - 20):x + 21] = -1


def read(ink, font):
    """One line of text, or None if it doesn't fit the letters."""
    found = name_reader.decode(ink, letters(font))
    return found[0].strip() if found and found[1] <= MAX_BAD else None


def same(one, other):
    """The same words? Capitals don't count, nor what the fonts draw (nearly) alike: 0 and O, I and l."""
    def key(text):
        return re.sub(r'\s+', '', text).lower().replace('0', 'o').replace('|', 'l').replace('i', 'l')
    return bool(one and other) and key(one) == key(other)


def menu_lines(shot):
    """The open right-click menu: [(text, (x1, x2, y1, y2))] from top to bottom. Empty if no menu is
    open. A line that can't be read has the text ''."""
    # "Choose Option" (the p touches the frame, so look for the first word) is drawn on black in the colour the lines below have as background
    brown = np.abs(shot.astype(int) - MENU_BROWN).max(axis=2) <= 3
    title = find(brown, 'Choose', 'bold')
    if not title:
        return []
    left, top = title[0]
    ink, out = bright(shot), []
    y = top + FIRST_ROW
    while y + ROW <= shot.shape[0]:
        inside = np.flatnonzero(brown[y:y + ROW - 1, left:].sum(axis=0) >= 2)
        if not len(inside) or inside[0] > 12 or brown[y:y + ROW - 1, left:left + 30].mean() < 0.25:
            break                                   # below the last line
        # its right edge: there the background ends for good
        gaps = np.flatnonzero(np.diff(inside) > 12)
        right = left + int(inside[gaps[0]] if len(gaps) else inside[-1]) + 1
        out.append((read(ink[y:y + ROW, left - 1:right], 'bold') or '', (left, right, y, y + ROW)))
        y += ROW
    return out


def main():
    shot = cv2.cvtColor(cv2.imread(sys.argv[1]), cv2.COLOR_BGR2RGB)
    for text, box in menu_lines(shot):
        print(box, text or '(not readable)')


if __name__ == '__main__':
    main()
