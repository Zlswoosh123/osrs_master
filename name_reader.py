"""
Read the account name off the game screen, as text.

    python name_reader.py             # what does it read on the screen right now?
    python name_reader.py shot.png    # ...or on a full-screen screenshot

Two places show it: under "Play Now" on the login screen, and in the chat box while in the
game ("Name: *", hidden while a dialog or another menu covers the chat). The game draws both
with fixed pixel fonts, so letters are compared pixel by pixel with name_fonts.json; no OCR
program is needed. A name that doesn't fit the letters cleanly is not reported at all.
Needs the usual RuneLite position (window at 0,0, stretched mode off, chat box background on).
"""
import json
import os
import re
import sys

import cv2
import numpy as np

from run_report import name_key

HERE = os.path.dirname(os.path.abspath(__file__))
LOGIN_AREA = (312, 296, 520, 318)       # left, top, right, bottom on the screen
CHAT_AREA = (18, 750, 300, 796)        # taller than the line: it sits higher in some layouts
MAX_BAD = 0.05                          # share of the name's pixels allowed to be wrong
LETTER_COST = 0.5                       # so an exact wide letter beats two narrow ones
SPACE_GAP = 4                           # this many empty columns or more is a space
MAX_NAME = 12
HELMET_WIDTH = 18
FONTS = {}


def font(name):
    """{character: pixels} for 'login' (bold, yellow) or 'chat' (plain, black)."""
    if not FONTS:
        with open(os.path.join(HERE, 'name_fonts.json'), encoding='utf-8') as f:
            for key, letters in json.load(f).items():
                FONTS[key] = {c: np.array([[p == '#' for p in row] for row in rows])
                              for c, rows in letters.items()}
    return FONTS[name]


def decode(ink, letters):
    """Best reading of one line of text: (text, share of wrong pixels), or None. Tries every
    letter at every column and keeps the combination with the fewest wrong pixels."""
    columns = np.flatnonzero(ink.any(axis=0))
    if not len(columns):
        return None
    ink = ink[:, columns[0]:columns[-1] + 1]
    height, width = ink.shape
    widest = max(g.shape[1] for g in letters.values())
    padded = np.pad(ink, ((0, 0), (0, widest + 1)))
    column_ink = padded.sum(axis=0)
    best = None
    tall = next(iter(letters.values())).shape[0]
    for top in range(height - tall + 1):
        outside = ink[:top].sum() + ink[top + tall:].sum()
        line = padded[top:top + tall]
        cost = [float('inf')] * (width + widest + 2)
        back = [None] * len(cost)
        cost[0] = 0.0
        for x in range(width):
            if cost[x] == float('inf'):
                continue
            options = [(x + 1, column_ink[x], '')]
            for c, g in letters.items():
                w = g.shape[1]              # plus the empty column after every letter
                wrong = (line[:, x:x + w] != g).sum() + line[:, x + w].sum()
                options.append((x + w + 1, wrong + LETTER_COST, c))
            for end, extra, c in options:
                if cost[x] + extra < cost[end]:
                    cost[end], back[end] = cost[x] + extra, (x, c)
        end = min(range(width, len(cost)), key=cost.__getitem__)
        text, wrong, gap, at = [], cost[end], 0, end
        while at > 0:
            at, c = back[at]
            if c:
                if gap >= SPACE_GAP - 1 and text:
                    text.append(' ')
                text.append(c)
                wrong -= LETTER_COST
                gap = 0
            else:
                gap += 1
        bad = (wrong + outside) / max(1, ink.sum())
        if best is None or bad < best[1]:
            best = (''.join(reversed(text)), bad)
    return best


def tidy(text):
    """The name if it can be one, else None."""
    text = text.strip()
    ok = 1 <= len(text) <= MAX_NAME and re.fullmatch(r'[A-Za-z0-9 _-]+', text) and re.search('[A-Za-z0-9]', text)
    return text if ok else None


def read_login(crop):
    """The name under "Play Now". crop: LOGIN_AREA as an RGB array."""
    r, g, b = (crop[..., i].astype(int) for i in range(3))
    found = decode((r > 200) & (g > 200) & (b < 80), font('login'))
    return tidy(found[0]) if found and found[1] <= MAX_BAD else None


def read_chat(crop):
    """The name in the chat box. crop: CHAT_AREA as an RGB array."""
    crop = crop.astype(int)
    r, g, b = crop[..., 0], crop[..., 1], crop[..., 2]
    # The line goes on in blue with what you're typing and always ends in a *: that tells
    # which rows it is on. Older messages above it can have blue text too, so take the lowest.
    letters = dict(font('chat'))
    star = letters.pop('*')
    blue = (b > 180) & (r < 90) & (g < 90)
    rows = star.any(axis=1)
    tall, wide = star.shape
    top = next((y for y in range(crop.shape[0] - tall, -1, -1)
                if any((blue[y:y + tall, x:x + wide][rows] == star[rows]).all()
                       for x in np.flatnonzero(blue[y:y + tall].any(axis=0)) if x + wide <= crop.shape[1])), None)
    if top is None:
        return None
    end = np.flatnonzero(blue[top:top + tall].any(axis=0))[0]
    light = crop[top:top + tall, :end].max(axis=2)
    ink = light < 40
    # An ironman helmet can stand in front of the name. It has shades between the black of the
    # letters and the paper, so start after the last column that has them.
    helmet = light[:, :HELMET_WIDTH]
    odd = np.flatnonzero(((helmet >= 40) & (helmet < 110)).sum(axis=0) >= 2)
    if len(odd):
        ink = ink[:, odd[-1] + 1:]
    found = decode(ink, letters)
    if not found or found[1] > MAX_BAD or not found[0].endswith(':'):
        return None
    return tidy(found[0][:-1])


def area(shot, box):
    left, top, right, bottom = box
    return shot[top:bottom, left:right]


def match(name, known):
    """The spelling used in `known` for a name that was read, or None if it isn't there."""
    return next((k for k in known if name_key(k) == name_key(name)), None)


def main():
    if len(sys.argv) > 1:
        shot = cv2.cvtColor(cv2.imread(sys.argv[1]), cv2.COLOR_BGR2RGB)
    else:
        import pyautogui
        shot = np.array(pyautogui.screenshot().convert('RGB'))
    print('Login screen:', read_login(area(shot, LOGIN_AREA)) or 'no name')
    print('Chat box:    ', read_chat(area(shot, CHAT_AREA)) or 'no name')


if __name__ == '__main__':
    main()
