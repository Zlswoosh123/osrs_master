"""Offer everything in your inventory in a trade.

Open the trade, then run:  python trade_all.py
(or run it first: it waits up to two minutes for the trade window)

It right-clicks each item and picks Offer-All until the inventory is empty, full or
partial. Offer-All takes every copy of an item, so one click can clear many slots.
It never presses Accept: check the trade and accept it yourself.
Ctrl+C in the terminal stops it.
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
TRIES = 2                                # clicks on one item before leaving it
CLIENT_AREA = (0, 0, 865, 830)           # screen (left, top, right, bottom)
TRADE_AREA = (40, 170, 570, 510)
TRADE_IMAGE = 'trade_you_offer.png'      # "You offer:" on the first trade screen
OFFER_ALL_IMAGE = 'menu_offer_all.png'   # mask of the "Offer-All" menu text


def trade_open():
    score = f2._template_score(TRADE_IMAGE, TRADE_AREA)
    if score is None:
        raise FileNotFoundError(f'images/{TRADE_IMAGE}')
    return score >= 0.9


def offer_all_box():
    """Screen box (x1, x2, y1, y2) of "Offer-All" in the open right-click menu, or None.
    The option is white, or yellow under the mouse; item names are orange."""
    text_image = cv2.imread('images/' + OFFER_ALL_IMAGE, cv2.IMREAD_GRAYSCALE)
    if text_image is None:
        raise FileNotFoundError(f'images/{OFFER_ALL_IMAGE}')
    left, top, right, bottom = CLIENT_AREA
    shot = np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB'))
    text = ((shot[..., 0] > 180) & (shot[..., 1] > 180)).astype(np.uint8) * 255
    _, best, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(text, text_image, cv2.TM_CCOEFF_NORMED))
    if best < 0.9:
        return None
    h, w = text_image.shape
    return left + x, left + x + w, top + y, top + y + h


def off_inventory():
    """Mouse away from the inventory: closes an open menu and uncovers every slot."""
    f2.human_move(random.uniform(160, 420), random.uniform(230, 460), .1, .25)


def offer_slot(slot):
    """Offer-All the item in this slot. True once the slot is empty."""
    x1, x2, y1, y2 = f2.inventory_spots[slot]
    # the measured spots start a few pixels above the real slot, in the gap between rows
    f2.move_mouse(x1, x2, y1 + 6, y2 + 6, click=True, type='right', min_wait=.08, max_wait=.2)
    f2.wait_for(offer_all_box, timeout=1.2, poll=(0.06, 0.12))
    option = offer_all_box()
    if option:
        f2.move_mouse(option[0] + 4, option[1] - 4, option[2] + 2, option[3] - 2, min_wait=.08, max_wait=.2)
    # Look again before clicking: the menu closes if the mouse strays off it on the way
    if not option or offer_all_box() != option:
        off_inventory()
        return False
    f2.human_click()
    x, y = pyautogui.position()
    if x1 - 25 <= x <= x2 + 10 and y1 - 30 <= y <= y2 + 10:
        off_inventory()                           # the pointer covers the slot we're about to check
    return f2.wait_for(lambda: slot not in f2.occupied_slots(), timeout=2.0, poll=(0.08, 0.15))


def offer_everything():
    """Returns (reason it ended, slots still holding an item)."""
    order = f2.DROP_ORDERS[f2._DROP_HABIT]
    tries = dict.fromkeys(order, 0)
    while True:
        if not trade_open():
            return 'the trade window closed', []
        full = f2.occupied_slots()
        todo = [slot for slot in order if slot in full and tries[slot] < TRIES]
        if not todo:                              # look again with nothing covered
            off_inventory()
            full = f2.occupied_slots()
            todo = [slot for slot in order if slot in full and tries[slot] < TRIES]
        if not todo:
            return 'done', full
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
