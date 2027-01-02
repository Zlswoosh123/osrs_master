"""Offer everything in your inventory in a trade.

Open the trade, then run:  python trade_all.py
(or run it first: it waits up to two minutes for the trade window)

It right-clicks each item, row by row from the top left, and picks Offer-All until the
inventory is empty, full or partial. Offer-All takes every copy of an item, so one click can clear many slots.
It never presses Accept: check the trade and accept it yourself.
Ctrl+C in the terminal stops it.

Works with RuneLite's stretched mode too: the size of the game's interface and the
inventory slots are measured from the open trade screen.
"""
import random
import sys
import time

import cv2
import numpy as np
import pyautogui
import win32gui

import core
import functions2 as f2

WAIT_FOR_TRADE = 120                     # seconds to wait for the trade window
TRIES = 3                                # rounds: what's still there is offered again
SETTLE = 0.03                            # seconds: mouse arrives, then the click
HOLD = 0.03                              # seconds a mouse button is held
MENU_WAIT = 0.5                          # longest wait for the right-click menu
COPY_WAIT = 1.0                          # longest wait for copies of an offered item to leave
LAST_WAIT = 1.5                          # and for the last items
SAME_ITEM = 60                           # mean squared colour difference below this: same item
CLIENT_AREA = (0, 0, 865, 830)           # screen (left, top, right, bottom)
DECLINE_IMAGE = 'trade_decline.png'      # the Decline button
ACCEPT_IMAGE = 'trade_accept.png'        # the Accept button, straight above it
FRAME = 8                                # rows of its frame at the top and bottom, clear of the text
ACCEPT_ABOVE = 73                        # how far above, at interface size 1.0
TABS_IMAGE = 'trade_side_tabs.png'       # the blank tabs under the inventory during a trade
OFFER_ALL_IMAGE = 'menu_offer_all.png'   # the "Offer-All" menu text, as menu_text() sees it
MENU_MATCH = 0.87                        # Offer-All scores 0.93+, the next closest option 0.80
PANEL_RGB = (62, 53, 41)                 # inventory background
ITEM_PIXELS = 20                         # a slot with this many other pixels holds an item (empty 0-11, items 25+)
TABS_LEFT, TABS_TOP = 595, 749           # where the tabs are when f2.inventory_spots fits
# Interface sizes to look for: 1.0 on the VMs, about 1.06 on the main PC (stretched mode)
SCALES = [1.0] + [round(0.8 + 0.02 * i, 2) for i in range(41) if i != 10]
NORMAL_SPOTS = list(f2.inventory_spots)

screen = {'scale': None}                 # interface size, once a trade window was seen


def image(name):
    picture = cv2.imread('images/' + name, cv2.IMREAD_GRAYSCALE)
    if picture is None:
        raise FileNotFoundError(f'images/{name}')
    return picture


def client_shot():
    left, top, right, bottom = CLIENT_AREA
    return np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB'))


def best_match(picture, template, scales):
    """(score, scale, x, y) of the template's best match over these interface sizes."""
    best = (0, None, 0, 0)
    for scale in scales:
        sized = template if scale == 1 else cv2.resize(template, None, fx=scale, fy=scale)
        _, score, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(picture, sized, cv2.TM_CCOEFF_NORMED))
        if score > best[0]:
            best = (score, scale, x, y)
        if scale == 1 and score >= 0.97:          # exact size: no need to try the others
            break
    return best


def trade_open():
    """The first trade screen is showing: the Decline button with the frame of Accept straight
    above it. Only its frame, because it reads "Check offer! 3..." for 3 seconds after a change.
    Only the buttons are checked, because the headings change during a trade ("You offer:"
    becomes "Your offer:" once something is offered)."""
    gray = cv2.cvtColor(client_shot(), cv2.COLOR_RGB2GRAY)
    scales = [screen['scale']] if screen['scale'] else SCALES
    score, scale, x, y = best_match(gray, image(DECLINE_IMAGE), scales)
    if score < 0.9:
        return False
    top = y - ACCEPT_ABOVE * scale
    if top < 4 or x < 4:
        return False
    accept = image(ACCEPT_IMAGE)
    h, w = accept.shape
    for first in (0, h - FRAME):
        there = gray[int(top + first * scale) - 4:int(top + (first + FRAME) * scale) + 6, x - 4:int(x + w * scale) + 6]
        if best_match(there, accept[first:first + FRAME], [scale])[0] < 0.85:
            return False
    screen['scale'] = scale
    return True


def measure_inventory():
    """Trade open: work out the exact interface size and where the inventory slots are.
    False if the tabs under the inventory can't be found."""
    gray = cv2.cvtColor(client_shot(), cv2.COLOR_RGB2GRAY)
    near = [1.0] if screen['scale'] == 1 else [screen['scale'] + 0.0025 * i for i in range(-12, 13)]
    score, scale, x, y = best_match(gray, image(TABS_IMAGE), near)
    if score < 0.85:
        return False
    screen['scale'] = scale
    f2.inventory_spots = [(x + (x1 - TABS_LEFT) * scale, x + (x2 - TABS_LEFT) * scale,
                           y + (y1 - TABS_TOP) * scale, y + (y2 - TABS_TOP) * scale)
                          for x1, x2, y1, y2 in NORMAL_SPOTS]
    return True


def menu_text(shot):
    """White and yellow (the option under the mouse) look the same here; orange item names
    stay darker."""
    return np.minimum(shot[..., 0], shot[..., 1])


def offer_all_templates(scale):
    """The menu text at this size. Stretched mode blurs thin letters differently depending
    on where the menu falls between pixels, so also shifted by half a pixel each way."""
    if scale not in _templates:
        text = image(OFFER_ALL_IMAGE)
        h, w = text.shape
        size = int(w * scale) - 1, int(h * scale) - 1
        _templates[scale] = [text] if scale == 1 else [
            cv2.warpAffine(text, np.float32([[scale, 0, -dx], [0, scale, -dy]]), size, borderMode=cv2.BORDER_REPLICATE)
            for dx in (0, 0.5) for dy in (0, 0.5)]
    return _templates[scale]


_templates = {}


def offer_all_box():
    """Screen box (x1, x2, y1, y2) of "Offer-All" in the open right-click menu, or None."""
    scale = screen['scale']
    x, y = pyautogui.position()                   # the menu opens around the mouse
    left, top = max(CLIENT_AREA[0], int(x - 260 * scale)), max(CLIENT_AREA[1], int(y - 140 * scale))
    text = menu_text(client_shot()[top:int(y + 220 * scale), left:int(x + 200 * scale)])
    best, spot, size = 0, None, None
    for template in offer_all_templates(scale):
        if text.shape[0] < template.shape[0] or text.shape[1] < template.shape[1]:
            return None                           # you moved the mouse out of the game
        _, score, _, found = cv2.minMaxLoc(cv2.matchTemplate(text, template, cv2.TM_CCOEFF_NORMED))
        if score > best:
            best, spot, size = score, found, template.shape
    if best < MENU_MATCH:
        return None
    return left + spot[0], left + spot[0] + size[1], top + spot[1], top + spot[1] + size[0]


def filled_slots():
    """Slots holding an item: anything that isn't the plain inventory background. Unlike
    f2.occupied_slots() this doesn't need crisp black outlines, which stretched mode blurs.
    What's under the mouse pointer is ignored."""
    shot, scale, out = client_shot().astype(np.int16), screen['scale'], []
    other = np.abs(shot - PANEL_RGB).max(axis=2) > 30
    x, y = pyautogui.position()
    other[max(int(y) - 2, 0):max(int(y) + 24, 0), max(int(x) - 2, 0):max(int(x) + 16, 0)] = False
    for slot, (x1, _, y1, _) in enumerate(f2.inventory_spots):
        left, top = round(x1 - 2 * scale), round(y1 + 8 * scale)     # clear of the slot above
        if other[top:top + round(23 * scale), left:left + round(29 * scale)].sum() >= ITEM_PIXELS:
            out.append(slot)
    return out


def glide(x, y):
    """Straight to the spot: this script is about speed, so no human-like mouse path."""
    pyautogui.moveTo(round(x), round(y), _pause=False)
    time.sleep(SETTLE)


def click(button='left'):
    pyautogui.mouseDown(button=button, _pause=False)
    time.sleep(HOLD)
    pyautogui.mouseUp(button=button, _pause=False)


def uncover():
    """Mouse just left of the inventory, if it's in the way: the pointer hides items, and
    moving off an open menu closes it."""
    x, y = pyautogui.position()
    left, right = f2.inventory_spots[0][0] - 45 * screen['scale'], f2.inventory_spots[3][1] + 15
    top, bottom = f2.inventory_spots[0][2] - 35, f2.inventory_spots[-1][3] + 15
    if left < x < right and top < y < bottom:
        glide(left - random.uniform(0, 8), random.uniform(top + 60, bottom - 60))


def slot_pictures(slots):
    """{slot: (picture, has a stack size)}. Pictures are blurred a little, since stretched
    mode draws the same item slightly differently from slot to slot."""
    shot, scale, out = client_shot(), screen['scale'], {}
    for slot in slots:
        x1, x2, y1, y2 = f2.inventory_spots[slot]
        left, top = round(x1 - 5 * scale), round(y1 + 3 * scale)
        picture = shot[top:top + round(32 * scale), left:left + round(36 * scale)]
        count = picture[:round(9 * scale), :round(20 * scale)].astype(int)
        yellow = (count[..., 0] > 170) & (count[..., 1] > 170) & (count[..., 2] < 90)
        out[slot] = cv2.GaussianBlur(picture, (5, 5), 0), yellow.sum() >= 6
    return out


def same_item(one, other):
    """Could these two slots hold copies of one item? Stacks never have a second slot. A
    wrong yes costs a short wait, a wrong no a wasted right-click."""
    if one[1] or other[1]:
        return False
    a, b = one[0], other[0]
    distance = cv2.matchTemplate(a, b[2:-2, 2:-2], cv2.TM_SQDIFF).min()
    return distance / b[2:-2, 2:-2].size < SAME_ITEM


def offer_slot(slot, last):
    """Right-click the slot and pick Offer-All. Returns where that was, or None if the
    menu didn't show. last: the previous one, in case that menu is still on the screen."""
    x1, x2, y1, y2 = f2.inventory_spots[slot]
    # the measured spots start a few pixels above the real slot, in the gap between rows
    down = 6 * screen['scale']
    glide(random.uniform(x1 + 3, x2 - 3), random.uniform(y1 + 3, y2 - 3) + down)
    click('right')
    end = time.time() + MENU_WAIT
    while time.time() < end:
        time.sleep(0.02)
        option = offer_all_box()
        if option and option != last:
            glide(random.uniform(option[0] + 6, option[1] - 6), random.uniform(option[2] + 3, option[3] - 3))
            click()
            return option
    return None


def offer_everything(slots, keep=()):
    """Offers slot by slot, row by row from the top left: the trade window lists items in
    the order they're offered. Doesn't wait for one item to leave before the next, unless
    the next one looks like a copy that is about to leave too. Then anything still there is
    tried again. keep: slots never to offer. Returns (reason it ended, slots still holding an item)."""
    last = None
    for _ in range(TRIES):
        pictures, offered = slot_pictures(slots), {}
        for slot in slots:
            copies = [offered[other] for other in offered if same_item(pictures[slot], pictures[other])]
            if copies:
                uncover()
                end = max(copies) + COPY_WAIT     # its copy was offered then: gone within a tick
                while slot in filled_slots() and time.time() < end:
                    time.sleep(0.03)
                if slot not in filled_slots():
                    continue
            for _ in range(2):
                option = offer_slot(slot, last)
                if option:
                    last, offered[slot] = option, time.time()
                    break
                uncover()                         # no menu: empty by now, a missed click, or no trade
                if not trade_open() and not f2.wait_for(trade_open, timeout=1.5):
                    return 'the trade window closed', []
                if slot not in filled_slots():
                    break
        uncover()
        f2.wait_for(lambda: not set(filled_slots()) - set(keep), timeout=LAST_WAIT, poll=(0.05, 0.08))
        if not trade_open() and not f2.wait_for(trade_open, timeout=1.5):   # not just a redraw
            return 'the trade window closed', []
        slots = [slot for slot in filled_slots() if slot not in keep]
        if not slots:
            break
    return 'done', slots


def main():
    hwnd = f2.client_window()
    if not hwnd:
        print('RuneLite window not found. Open windows:')
        core.printWindows()
        sys.exit(1)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)
    f2.ensure_client_foreground()
    time.sleep(0.3)                               # let the game redraw

    if not trade_open():
        print('Waiting for the trade window...')
        if not f2.wait_for(trade_open, timeout=WAIT_FOR_TRADE):
            print('No trade window opened - nothing was offered.')
            return
        time.sleep(0.2)

    if not measure_inventory():
        path = f2._save_unknown_screen('trade_layout')
        print(f'The trade is open, but the inventory was not found - nothing was offered. See {path}')
        return
    uncover()
    slots = filled_slots()
    if not slots:
        print('Your inventory is empty (or not showing) - nothing to offer.')
        return
    reason, left = offer_everything(slots)
    if reason != 'done':
        print(f'Stopped: {reason}.')
    elif left:
        print(f"Offered what it could. Still in your inventory: slot(s) {', '.join(str(s + 1) for s in left)}"
              ' (probably untradeable).')
    else:
        print('Everything is offered. Check the trade, then accept it yourself.')


if __name__ == '__main__':
    try:
        main()
    except KeyboardInterrupt:
        print('Stopped by you.')
