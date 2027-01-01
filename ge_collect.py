"""
Put what the Grand Exchange has ready (bought items, coins) into the bank, without going to a clerk:
right-click the banker, Collect, the Bank button of the Collection Box, Escape. routine.py does this
once at the start of a run.

Measured on your two screenshots. Everything in the window is found from its title, so it may move.
"""
import random
import time

import numpy as np
import pyautogui

import functions2 as f2

MENU_COLLECT_IMAGE = 'menu_collect.png'         # mask of "Collect" in the banker's right-click menu
TITLE_IMAGE = 'collection_box.png'              # the title "Collection Box"
TITLE_AREA = (40, 120, 600, 330)                # where to look for it (left, top, right, bottom)
TITLE_MATCH = 0.85
# From the top left corner of the title's picture
BANK_BUTTON = (65, 133, 209, 222)               # (x1, x2, y1, y2)
ITEM_LEFT, ITEM_TOP = -155, 68                  # the first item place
ITEM_SIZE = (38, 34)
OFFER_PITCH, PLACE_PITCH, ROW_PITCH = 110, 44, 84       # 4 offers a row, 2 places each, 2 rows
ITEM_PIXELS = 30                                # near-black ones: an empty place has 0, items 119-298

TRIES = 2                                       # to get the window open
BUTTON_TRIES = 3
OPEN_TIMEOUT = 12                               # seconds: the account may have to walk to the banker


def window_at():
    """Screen position of the Collection Box's title, or None if the window isn't open."""
    template = f2.cv2.imread('images/' + TITLE_IMAGE, f2.cv2.IMREAD_GRAYSCALE)
    if template is None:
        return None
    left, top, right, bottom = TITLE_AREA
    shot = np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB'))
    gray = f2.cv2.cvtColor(shot, f2.cv2.COLOR_RGB2GRAY)
    _, score, _, (x, y) = f2.cv2.minMaxLoc(f2.cv2.matchTemplate(gray, template, f2.cv2.TM_CCOEFF_NORMED))
    return (left + x, top + y) if score >= TITLE_MATCH else None


def items_waiting(title):
    """How many of the 16 places in the window hold something. The mouse should be off them: its
    pointer and hover text are drawn over the window."""
    x0, y0 = title[0] + ITEM_LEFT, title[1] + ITEM_TOP
    width, height = ITEM_SIZE
    shot = np.array(pyautogui.screenshot(region=(x0, y0, 3 * OFFER_PITCH + PLACE_PITCH + width,
                                                 ROW_PITCH + height)).convert('RGB'))
    dark = shot.max(axis=2) < 25                # every item has a black outline
    return sum(dark[y:y + height, x:x + width].sum() >= ITEM_PIXELS
               for y in (0, ROW_PITCH)
               for offer in range(4) for x in (offer * OFFER_PITCH, offer * OFFER_PITCH + PLACE_PITCH))


def _choose_collect(bank_bgr):
    """Right-click the banker and pick Collect. False if the banker or that line isn't found."""
    info = f2._find_highlight(bank_bgr, f2.SEARCH_REGION, False, 'banker')
    if info is None:
        f2.say('Banker not found on screen')
        return False
    x0, y0 = f2.get_client_origin()
    x, y = x0 + info['click_x'], y0 + info['click_y']
    f2._right_click(x, x, y, y)
    found = f2._find_menu_text(MENU_COLLECT_IMAGE, above=280)
    if found is None:
        f2.say('"Collect" not found in the banker\'s menu - moving off it')
        mx, my = pyautogui.position()
        aside = random.uniform(280, 330)
        f2.human_move(mx + aside if mx < 300 else mx - aside, my + random.uniform(-40, 40))      # closes it
        f2.hwait(0.5, 0.3, lo=0.3, hi=1.2)
        return False
    x, y, width, height = found
    f2.human_move(x + random.uniform(4, width - 4), y + height / 2 + random.uniform(-3, 3), .15, .35)
    f2.human_click()
    return True


def _open_window(bank_bgr):
    """False if it doesn't open."""
    for attempt in range(TRIES):
        if attempt:
            if not f2.in_game():
                return False
            f2.reset_camera()                   # maybe the view changed (zoom / angle)
        if not _choose_collect(bank_bgr):
            continue
        f2.wait_for(lambda: window_at() or f2.bank_pin_screen(), timeout=OPEN_TIMEOUT, poll=(0.3, 0.6))
        if f2.bank_pin_screen():                # nothing used the bank yet since logging in
            if not f2.enter_bank_pin():
                return False
            if not f2.wait_for(window_at, timeout=3, poll=(0.3, 0.6)):
                _choose_collect(bank_bgr)
                f2.wait_for(window_at, timeout=OPEN_TIMEOUT, poll=(0.3, 0.6))
        if window_at():
            return True
        f2.say("The Collection Box didn't open")
    return False


def _close_window():
    """Only while it's really open: Escape with no window open would close the inventory."""
    for _ in range(3):
        if not window_at():
            return
        f2.focus_game()
        pyautogui.press('escape')
        f2.wait_for(lambda: not window_at(), timeout=2.5, poll=(0.3, 0.5))


def collect_to_bank(bank_bgr):
    """Returns how many places of the Collection Box were emptied (0: nothing was ready), or None if it
    didn't work or the game logged out. Leaves the window closed either way."""
    f2.say('Collecting from the Grand Exchange into the bank')
    if f2.bank_is_open():
        f2.close_bank()                         # can't click past an open bank
        f2.hwait(0.6, 0.35, lo=0.3, hi=1.5)
    try:
        opened = _open_window(bank_bgr)
        waiting, left = _press_bank() if opened else (0, 0)
    finally:
        _close_window()
    if not opened:
        f2.say('Could not open the Collection Box - going on without it')
        f2.log_event('ge_collect_failed', detail='did not open')
        return None
    if not f2.in_game():
        return None
    if left:
        f2.say(f'{left} item(s) stayed in the Collection Box - is the bank full?')
    f2.say(f'Collected {waiting - left} item(s) from the Grand Exchange' if waiting else 'Nothing to collect')
    f2.log_event('ge_collect', waiting - left, f'{left} left' if left else '')
    return waiting - left


def _press_bank():
    """Window open: move everything into the bank. Returns (items that were waiting, items still there)."""
    f2.hwait(0.7, 0.4, lo=0.3, hi=2.0)          # take it in
    title = window_at()
    if title is None:
        return 0, 0
    x1, x2, y1, y2 = BANK_BUTTON
    button = title[0] + x1, title[0] + x2, title[1] + y1, title[1] + y2
    f2.move_mouse(*button)                      # before counting, so the mouse covers no items
    time.sleep(random.uniform(0.2, 0.4))
    waiting = left = items_waiting(title)
    for _ in range(BUTTON_TRIES):
        if not left:
            break
        f2.move_mouse(*button, click=True)
        f2.wait_for(lambda: not window_at() or not items_waiting(title), timeout=2.5, poll=(0.3, 0.5))
        left = items_waiting(title) if window_at() else 0
    f2.hwait(0.5, 0.35, lo=0.25, hi=1.5)
    return waiting, left
