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

import cv2
import numpy as np
import pyautogui
import win32gui

import core
import functions2 as f2

WAIT_FOR_TRADE = 120                     # seconds to wait for the trade window
TRIES = 3                                # clicks on one item before leaving it
CLIENT_AREA = (0, 0, 865, 830)           # screen (left, top, right, bottom)
DECLINE_IMAGE = 'trade_decline.png'      # the Decline button
ACCEPT_IMAGE = 'trade_accept.png'        # the Accept button, straight above it
ACCEPT_ABOVE = 73                        # how far above, at interface size 1.0
TABS_IMAGE = 'trade_side_tabs.png'       # the blank tabs under the inventory during a trade
OFFER_ALL_IMAGE = 'menu_offer_all.png'   # mask of the "Offer-All" menu text
TEXT_BRIGHT = 150                        # red and green of menu text above this: not an item name
MENU_MATCH = 0.85                        # Offer-All scores 0.98+, the next closest option 0.74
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
    """The first trade screen is showing: the Decline button with Accept straight above it.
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
    there = gray[int(top) - 4:int(top + h * scale) + 6, x - 4:int(x + w * scale) + 6]
    if best_match(there, accept, [scale])[0] < 0.8:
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


def offer_all_box():
    """Screen box (x1, x2, y1, y2) of "Offer-All" in the open right-click menu, or None.
    The option is white, or yellow under the mouse; item names are orange."""
    template, scale, shot = image(OFFER_ALL_IMAGE), screen['scale'], client_shot()
    if scale != 1:
        shot = cv2.resize(shot, None, fx=1 / scale, fy=1 / scale, interpolation=cv2.INTER_LINEAR)
    text = ((shot[..., 0] > TEXT_BRIGHT) & (shot[..., 1] > TEXT_BRIGHT)).astype(np.uint8) * 255
    _, best, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(text, template, cv2.TM_CCOEFF_NORMED))
    if best < MENU_MATCH:
        return None
    h, w = template.shape
    left, top = CLIENT_AREA[:2]
    return left + x * scale, left + (x + w) * scale, top + y * scale, top + (y + h) * scale


def off_inventory():
    """Mouse away from the inventory: closes an open menu and uncovers every slot.
    Stays clear of the trade window's text and buttons, which trade_open() looks at."""
    f2.human_move(random.uniform(90, 220), random.uniform(255, 340), .1, .25)


def offer_slot(slot):
    """Offer-All the item in this slot. True once the slot is empty."""
    x1, x2, y1, y2 = f2.inventory_spots[slot]
    # the measured spots start a few pixels above the real slot, in the gap between rows
    down = 6 * screen['scale']
    f2.move_mouse(x1, x2, y1 + down, y2 + down, click=True, type='right', min_wait=.08, max_wait=.2)
    f2.wait_for(offer_all_box, timeout=1.2, poll=(0.06, 0.12))
    option = offer_all_box()
    if option:
        f2.move_mouse(option[0] + 4, option[1] - 4, option[2] + 2, option[3] - 2, min_wait=.08, max_wait=.2)
    # Look again before clicking: the menu closes if the mouse strays off it on the way
    if not option or offer_all_box() != option:
        off_inventory()
        return False
    f2.human_click()
    if slot in pointer_slots():
        off_inventory()                           # the pointer covers the slot we're about to check
    return f2.wait_for(lambda: slot not in f2.occupied_slots(), timeout=2.0, poll=(0.08, 0.15))


def pointer_slots():
    """Slots the mouse pointer may be hiding from f2.occupied_slots()."""
    x, y = pyautogui.position()
    return [slot for slot, (x1, x2, y1, y2) in enumerate(f2.inventory_spots)
            if x1 - 25 <= x <= x2 + 10 and y1 - 30 <= y <= y2 + 10]


def offer_everything():
    """Offers slot by slot, row by row from the top left: the trade window lists items in
    the order they're offered. Returns (reason it ended, slots still holding an item)."""
    tries = dict.fromkeys(range(len(f2.inventory_spots)), 0)

    def waiting():
        return [slot for slot in f2.occupied_slots() if tries[slot] < TRIES]

    while True:
        if not trade_open() and not f2.wait_for(trade_open, timeout=1.5):   # not just a redraw
            return 'the trade window closed', []
        todo = waiting()
        if not todo or any(slot < todo[0] for slot in pointer_slots()):
            off_inventory()                       # an earlier item may be under the pointer
            todo = waiting()
        if not todo:
            return 'done', f2.occupied_slots()
        tries[todo[0]] += 1
        offer_slot(todo[0])


def main():
    hwnd = f2.client_window()
    if not hwnd:
        print('RuneLite window not found. Open windows:')
        core.printWindows()
        sys.exit(1)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)
    f2.ensure_client_foreground()
    f2.hwait(0.5, 0.2, lo=0.3, hi=0.9)            # let the game redraw

    if not trade_open():
        print('Waiting for the trade window...')
        if not f2.wait_for(trade_open, timeout=WAIT_FOR_TRADE):
            print('No trade window opened - nothing was offered.')
            return
        f2.hwait(0.5, 0.3, lo=0.3, hi=1.0)

    if not measure_inventory():
        path = f2._save_unknown_screen('trade_layout')
        print(f'The trade is open, but the inventory was not found - nothing was offered. See {path}')
        return
    off_inventory()
    if not f2.occupied_slots():
        print('Your inventory is empty (or not showing) - nothing to offer.')
        return
    reason, left = offer_everything()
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
