"""High or low alch a stack of items, cast a teleport over and over, or both for the most
Magic XP (standard spellbook).

Before you press Start:
  - the items to alch are in the inventory slot(s) you set (noted is fine)
  - nature runes in the inventory or a rune pouch, fire runes or a fire staff
  - for teleports: law runes and the runes for that teleport
  - no banker or bank needed

With the item in the slot right under the spell (slot 11 for high alch, 4 for low alch)
the mouse stays put and clicks the spell and the item from the same spot.

Each cast is checked: the inventory must open after clicking the spell, the slot must
still show the item it held at the start, and the spellbook must come back after clicking it.

Alch + teleport: alch, then the teleport as soon as the spellbook is back. The teleport
overlaps the alch, so both together take about as long as a high alch alone.
"""
import random
import time

import cv2
import numpy as np
import pyautogui
import win32gui
import yaml

import alch_box as m   # shows the settings window when imported
import core
import functions2 as f2

LAPSE_CHANCE = 1 / 150        # per cast: about 8 an hour, like the other scripts


def gfindWindow(data):  # find window name returns PID of the window
    global hwnd
    hwnd = f2.client_window()      # the window the rotation runner picked, else by title
    win32gui.SetActiveWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)


with open("pybot-config.yaml", "r") as yamlfile:
    data = yaml.load(yamlfile, Loader=yaml.FullLoader)

try:
    gfindWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()

s = m.settings
f2.set_ge_color(s['ge_color'])           # GE checks during breaks (None = off)

# image: the spell's icon when it can be cast. ticks: how long one cast takes.
# slot: the inventory slot that sits under the icon.
SPELLS = {
    'High alch': {'image': 'high_alch_spell.png', 'ticks': 5, 'slot': 11},
    'Low alch': {'image': 'low_alch.png', 'ticks': 3, 'slot': 4},
}
SPELL = SPELLS[s['spell']]
CAST_SECS = SPELL['ticks'] * f2.TICK
ALCHING = s['mode'] != 'Teleport'
TELEPORTING = s['mode'] != 'Alch'
TELEPORT = s['teleport']
TELEPORT_IMAGE = f'tele_{TELEPORT.lower()}.png'
SLOTS = s['item_slots'] or [SPELL['slot']]

# After a teleport the next alch has to wait too: this many ticks to start with. If the
# game ignores that alch, the script waits a tick longer from then on.
TELEPORT_WAIT_TICKS = 3
TELEPORT_WAIT_MAX = 10 if TELEPORT == 'House' else 6      # the house has to load
# Teleport icons differ only in the white letter (by 6 pixels or more) or the house (by 41 or more)
LETTER_PIXELS = 15 if TELEPORT == 'House' else 3

MAX_FAILS = 4            # casts in a row that didn't work before giving up
MAX_UNCHANGED = 5        # casts in a row that changed nothing in the inventory
PANEL_RGB = (62, 53, 41)  # inventory background
ITEM_CHANGE_PIXEL = 20   # how much a pixel of the item must change (0-255) to count
ITEM_CHANGE_SHARE = 0.25 # share of the item's pixels that must change: it's no longer that item
COUNT_ROWS = 10          # top of a slot, where the stack size is drawn (it changes every cast)

run = {'casts': 0, 'teleports': 0, 'tele_box': None, 'last_teleport': 0.0,
       'tele_wait': TELEPORT_WAIT_TICKS, 'items': {}, 'box': None, 'recheck': 0, 'last_item_click': 0.0,
       'last_view': None, 'unchanged': 0}


# ---------------------------------------------------------------- what's in the slots
def inventory_view():
    """The inventory picture and a mask of the pixels the mouse pointer isn't covering."""
    img, left, top = f2._inventory_shot()
    seen = np.ones(img.shape[:2], bool)
    mx, my = pyautogui.position()
    px, py = int(mx) - left, int(my) - top
    seen[max(py - 2, 0):max(py + 24, 0), max(px - 2, 0):max(px + 16, 0)] = False
    return img.astype(np.int16), seen, left, top


def slot_box(slot):
    """The whole slot (x1, x2, y1, y2), measured on Zac's screenshots. It reaches lower than
    f2.inventory_spots, which cover its upper part; here the exact edge matters."""
    x, _, y, _ = f2.inventory_spots[slot]
    return x - 5, x + 31, y + 3, y + 35


def slot_part(picture, slot, left, top):
    """The slot without the stack size."""
    x1, x2, y1, y2 = slot_box(slot)
    return picture[y1 + COUNT_ROWS - top:y2 - top, x1 + 2 - left:x2 - 2 - left]


def pointer_off_panel():
    left, top, right, bottom = f2.SPELLBOOK_AREA
    x, y = pyautogui.position()
    if left - 20 <= x <= right + 10 and top - 30 <= y <= bottom + 10:
        f2.human_move(random.uniform(160, 420), random.uniform(200, 460), .25, .6)


def remember_items():
    """Picture of the item in each slot, so nothing else is ever alched."""
    pointer_off_panel()
    if not f2.ensure_inventory():
        return 'could not open the inventory'
    f2.hwait(0.4, 0.3, lo=0.25, hi=1.0)
    full = f2.occupied_slots()
    img, _, left, top = inventory_view()
    run['items'] = {x: slot_part(img, x, left, top).copy() for x in SLOTS if x in full}
    if not run['items']:
        return f'no items in slot(s) {SLOTS}'
    return None


def same_item(slot, view):
    """True if the slot still shows the item it held at the start. An emptied slot, or
    coins that landed in it, looks different."""
    img, seen, left, top = view
    then = run['items'][slot]
    # Only the item's own pixels count: the empty part of a slot looks the same either way
    item = (np.abs(then - PANEL_RGB).max(axis=2) > 25) & slot_part(seen, slot, left, top)
    if item.sum() < 30:
        return False                                 # pointer in the way: caller looks again
    changed = np.abs(slot_part(img, slot, left, top) - then).max(axis=2) > ITEM_CHANGE_PIXEL
    return changed[item].mean() < ITEM_CHANGE_SHARE


def next_slot():
    """Inventory showing: the slot to alch now, or None when every item is gone."""
    for slot in list(run['items']):
        if same_item(slot, inventory_view()):
            return slot
        pointer_off_panel()                          # look again with nothing in the way
        if f2.wait_for(lambda: same_item(slot, inventory_view()), timeout=0.8):
            return slot
        f2.say(f'Slot {slot} is done')
        f2.log_event('slot_done', slot)
        del run['items'][slot]
    return None


def inventory_unchanged():
    """Counts casts in a row that left the inventory exactly the same (item can't be
    alched, for one). Every real cast changes a stack size."""
    img, seen, _, _ = view = inventory_view()
    if run['last_view'] is not None:
        old, old_seen = run['last_view'][:2]
        both = seen & old_seen
        changed = int((np.abs(img - old).max(axis=2) > f2.SLOT_CHANGE_PIXEL)[both].sum())
        run['unchanged'] = 0 if changed >= 3 else run['unchanged'] + 1
    run['last_view'] = view
    return run['unchanged'] >= MAX_UNCHANGED


# ---------------------------------------------------------------- clicking
def shared_spot(slot):
    """(x1, x2, y1, y2) that is on both the spell icon and this slot, or None."""
    a1, a2, b1, b2 = run['box']
    x1, x2, y1, y2 = slot_box(slot)
    x1, x2 = max(a1 + 2, x1 + 2), min(a2 - 2, x2 - 2)
    y1, y2 = max(b1 + 2, y1 + 2), min(b2 - 2, y2 - 2)
    return (x1, x2, y1, y2) if x2 - x1 >= 4 and y2 - y1 >= 4 else None


def on(area):
    x, y = pyautogui.position()
    return area[0] <= x <= area[1] and area[2] <= y <= area[3]


def click_area(area):
    """Click inside the area; the mouse only moves if it isn't there already."""
    if not on(area):
        f2.move_mouse(*area)
    f2.human_click()


def find_the_spell():
    """Show the spellbook and find the spell. None, or the reason to stop."""
    run['box'] = f2.find_spell(SPELL['image'])
    if run['box'] is None:
        if not f2.in_game():
            return 'logged out'
        path = f2._save_unknown_screen('no_alch')
        return f"{s['spell']} is not castable (out of runes, or not on the standard spellbook?) - see {path}"
    if TELEPORTING:
        problem = find_the_teleport()
        if problem:
            return problem
    run['recheck'] = random.randint(40, 80)          # look at the icon again after this many casts
    return None


def right_letter(box):
    """True if the icon in this box carries this teleport's letter. The icons are so alike
    that with this one greyed out, the best match is another teleport."""
    x1, x2, y1, y2 = box
    shot = np.array(pyautogui.screenshot(region=(x1, y1, x2 - x1, y2 - y1)).convert('RGB'))
    icon = cv2.imread('images/' + TELEPORT_IMAGE)
    return int(((shot.min(axis=2) > 200) != (icon.min(axis=2) > 200)).sum()) < LETTER_PIXELS


def find_the_teleport():
    """Show the spellbook and find the teleport. None, or the reason to stop."""
    box = f2.find_spell(TELEPORT_IMAGE)
    if box is None or not right_letter(box):
        if not f2.in_game():
            return 'logged out'
        path = f2._save_unknown_screen('no_teleport')
        return f'{TELEPORT} teleport is not castable (out of runes, or not on the standard spellbook?) - see {path}'
    run['tele_box'] = box
    return None


def click_teleport():
    x1, x2, y1, y2 = run['tele_box']
    click_area((x1 + 4, x2 - 4, y1 + 4, y2 - 4))
    run['last_teleport'] = time.time()


def teleport_once():
    """Teleport-only mode: one teleport. Same results as cast_once()."""
    if run['tele_box'] is None or run['recheck'] <= 0:
        problem = find_the_teleport()
        if problem:
            return problem
        run['recheck'] = random.randint(15, 30)      # the mouse covers the icon: look again now and then
    run['recheck'] -= 1
    time.sleep(max(0.0, run['last_teleport'] + s['teleport_ticks'] * f2.TICK - time.time())
               + f2.human_wait(0.12, 0.4, lo=0.05, hi=0.5))
    click_teleport()
    run['teleports'] += 1
    return 'ok'


def teleport_after_alch():
    """The alch is under way and the spellbook is back: add the teleport."""
    # The mouse is on the alch icon, so the teleport's icon is in plain sight
    if f2.spell_box(TELEPORT_IMAGE) != run['tele_box'] or not right_letter(run['tele_box']):
        problem = find_the_teleport()                # moves the mouse off and looks properly
        if problem:
            return problem
    click_teleport()
    run['teleports'] += 1
    return 'ok'


def cast_once():
    """One alch, with a teleport after it if that's switched on. Returns 'ok', 'failed' (try again), 'empty' (no items left), or a reason to stop."""
    if run['box'] is None or run['recheck'] <= 0 or f2.inventory_tab_open():
        problem = find_the_spell()
        if problem:
            return problem
    run['recheck'] -= 1

    slot = next(iter(run['items']))
    x1, x2, y1, y2 = run['box']
    click_area(shared_spot(slot) or (x1 + 4, x2 - 4, y1 + 4, y2 - 4))
    if not f2.wait_for(f2.inventory_tab_open, timeout=1.5, poll=(0.04, 0.09)):
        run['box'] = None                            # missed, or out of runes: look at the icon
        return 'failed'

    if inventory_unchanged():
        path = f2._save_unknown_screen('alch_nothing_changes')
        return f'{MAX_UNCHANGED} casts changed nothing (can this item be alched?) - see {path}'
    slot = next_slot()
    if slot is None:
        return 'empty'

    # The game ignores the item click until the previous cast is over
    ready = max(run['last_item_click'] + CAST_SECS, run['last_teleport'] + run['tele_wait'] * f2.TICK)
    after_teleport = run['last_teleport'] > run['last_item_click']
    time.sleep(max(0.0, ready - time.time()) + f2.human_wait(0.12, 0.4, lo=0.05, hi=0.5))
    area = shared_spot(slot)
    x1, x2, y1, y2 = slot_box(slot)
    click_area(area if area and on(area) else (x1 + 6, x2 - 6, y1 + 6, y2 - 6))
    run['last_item_click'] = time.time()

    if s['item_warning']:                            # "are you sure" box on valuable items
        time.sleep(random.uniform(0.8, 1.2))
        pyautogui.press('space')
        time.sleep(random.uniform(0.8, 1.2))
        pyautogui.press('1')
        run['last_item_click'] = time.time()         # the cast only starts now
    if not f2.wait_for(lambda: not f2.inventory_tab_open(), timeout=2.5, poll=(0.05, 0.12)):
        run['box'] = None
        if after_teleport and run['tele_wait'] < TELEPORT_WAIT_MAX:
            run['tele_wait'] += 1
            f2.say(f"Alch ignored after a teleport - waiting {run['tele_wait']} ticks from now on")
            f2.log_event('teleport_wait', run['tele_wait'])
        return 'failed'
    if TELEPORTING:
        run['casts'] += 1                            # the alch went through, whatever the teleport does
        return teleport_after_alch()
    run['casts'] += 1
    # Click the spell again just before the cast is over
    time.sleep(max(0.0, run['last_item_click'] + CAST_SECS - 0.6 - time.time()))
    f2.hwait(0.15, 0.4, lo=0.05, hi=0.8)
    return 'ok'


def fresh_look():
    """After a break or a pause anything may have moved: find the spell again."""
    run['box'] = None
    run['tele_box'] = None
    run['last_view'] = None
    run['unchanged'] = 0


def describe():
    parts = [f"{s['spell']}, slot(s) {SLOTS}"] if ALCHING else []
    return ' + '.join(parts + ([f'{TELEPORT} teleport'] if TELEPORTING else []))


def casts_done():
    return run['casts'] if ALCHING else run['teleports']


if __name__ == "__main__":
    log = f2.start_session_log('alch')
    total = s['total_casts']
    print(f"{describe()}, {total or 'no limit on'} casts, running for {s['run_hours']} hours")
    log.event('settings', detail=f"mode={s['mode']} spell={s['spell']} teleport={TELEPORT} slots={SLOTS} total={total} run_hours={s['run_hours']} "
                                 f"item_warning={s['item_warning']}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler.from_settings(s)
    f2.PROGRESS.begin(total, t_end, 'casts')
    reason = 'finished'
    fails = 0
    try:
        while True:
            paused = f2.pause_point()            # Ctrl+Shift+P: you take over for a while
            if paused:
                t_end += paused
                run['items'] = {}                # you may have moved things
                fresh_look()
            if total and casts_done() >= total:
                reason = 'all casts done'
                break
            if time.time() >= t_end:
                reason = 'run time reached'
                break
            if f2.real_time_up():
                reason = f2.time_up_reason()
                break
            if (run['box'] if ALCHING else run['tele_box']) is None:   # at the start and whenever something is off
                problem = f2.ensure_logged_in()        # logged out / disconnected: get back in
                if problem:
                    reason = problem
                    break
            if ALCHING and not run['items']:
                problem = remember_items()
                if problem:
                    if not f2.in_game():
                        continue
                    reason = problem
                    break

            result = cast_once() if ALCHING else teleport_once()
            if result == 'empty':
                reason = 'all items alched'
                break
            if result == 'failed':
                fails += 1
                f2.log_event('cast_failed', fails)
                if not f2.in_game():
                    fresh_look()
                    continue                     # logged out: the top of the loop logs back in
                if fails >= MAX_FAILS:
                    path = f2._save_unknown_screen('alch_failed')
                    reason = f'{MAX_FAILS} casts in a row did not work - see {path}'
                    break
                f2.say('That cast did not go through - trying again')
                continue
            if result != 'ok':
                if not f2.in_game():
                    fresh_look()
                    continue
                reason = result
                break

            fails = 0
            f2.PROGRESS.update(casts_done(), t_end)
            if casts_done() % 25 == 0:
                f2.say(f"{casts_done()}{f'/{total}' if total else ''} casts")

            before = time.time()
            t_end += long_breaks.maybe_break()   # run time counts active time only
            f2.lapse(LAPSE_CHANCE)
            if time.time() - before > 5:
                fresh_look()
    except KeyboardInterrupt:
        reason = f2.end_run.reason()
    except Exception as error:
        reason = f'error: {error!r}'
        raise
    finally:
        f2.picture_of_stop(reason)
        if f2.LOGOUT_WHEN_DONE and not reason.startswith('stopped by you'):
            try:
                if f2.in_game():
                    f2.logout()
            except Exception as error:
                print(f'Could not log out: {error!r}')
        if ALCHING:
            log.event('total', run['casts'], f"{s['spell']} casts")
        if TELEPORTING:
            log.event('total', run['teleports'], f'{TELEPORT} teleports')
        print(f"Alchs: {run['casts']}, teleports: {run['teleports']}")
        log.close(reason)
