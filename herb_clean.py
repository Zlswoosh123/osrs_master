"""Clean grimy herbs with the Degrime spell (Arceuus spellbook, 70 Magic).

Before you press Start:
  - bank open on the tab with the grimy herbs, herbs in the bank slot you set
  - withdraw quantity set to All, banker highlighted pink
  - runes for the spell where deposit-all can't bank them: worn, or in a locked
    inventory slot listed under "Locked slots"

Each trip: withdraw, close the bank, cast, wait, open the bank, check the herbs really
changed (recasting if not), deposit.
"""
import time

import numpy as np
import pyautogui
import win32gui
import yaml

import core
import functions2 as f2
import herb_clean_box as m   # shows the settings window when imported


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
KEEP = set(s['keep_slots'])
SAFETY_BGR = getattr(f2, f"{s['safety_color']}_BGR") if s['safety_color'] else None
f2.CAMERA_ZOOM = s['camera_zoom']
f2.set_ge_color(s['ge_color'])           # GE checks during breaks (None = off)
# That idle click lands in the gaps between inventory items, but here the spellbook is
# showing in the same place and it could cast something.
f2.REFOCUS_CLICK_CHANCE = 0

SPELL_IMAGE = 'degrime.PNG'
CAST_SECS = 8 * f2.TICK                  # the spell takes 8 ticks
MAX_CASTS = 3                            # casts per inventory before giving up
# Grimy and clean herbs look alike: across all 14 herbs only 10-13% of a slot's pixels
# change, some by no more than 20 (of 255). Too little for f2.slot_watch.
HERB_CHANGE_PIXEL = 15
HERB_CHANGE_SHARE = 0.04

run = {'herbs': 0, 'before': None, 'slots': []}


def remember_herbs():
    """Bank still open, herbs withdrawn: keep a picture to compare with after the cast."""
    run['slots'] = [x for x in f2.occupied_slots() if x not in KEEP]
    run['before'] = f2._inventory_shot()[0]


def herbs_cleaned():
    """True if the herbs look different from when they were withdrawn. The spell cleans
    all of them at once, so most slots must have changed; the slot or two that the
    mouse pointer may cover in one of the pictures can't decide it."""
    now, left, top = f2._inventory_shot()
    diff = np.abs(now.astype(np.int16) - run['before'].astype(np.int16)).max(axis=2) > HERB_CHANGE_PIXEL
    changed = 0
    for slot in run['slots']:
        x1, x2, y1, y2 = f2.inventory_spots[slot]
        if diff[y1 - top:y2 - top, x1 - left:x2 - left].mean() > HERB_CHANGE_SHARE:
            changed += 1
    return changed > len(run['slots']) / 2


def clean_inventory():
    """Cast until the herbs are clean, ending with the bank open.
    Returns None if that worked, otherwise the reason to stop."""
    for attempt in range(MAX_CASTS):
        if not f2.cast_spell(SPELL_IMAGE, 'Degrime'):
            path = f2._save_unknown_screen('no_degrime')
            return f'Degrime is not castable (out of runes, or not on Arceuus?) - see {path}'
        f2.wait_processing(CAST_SECS, drift_bgr=f2.PINK_BGR, slack=0.8)
        f2.random_afk_roll(s['break_every'])
        if not f2.open_bank(f2.PINK_BGR):
            return 'bank did not open'
        if f2.wait_for(herbs_cleaned, timeout=2.0, poll=(0.25, 0.45)):
            return None
        f2.say('The herbs are still grimy - casting again')
        f2.log_event('recast', attempt + 1)
        if attempt < MAX_CASTS - 1:
            f2.close_bank()
            f2.hwait(0.6, 0.35, lo=0.3, hi=1.5)
    path = f2._save_unknown_screen('still_grimy')
    return f'herbs still grimy after {MAX_CASTS} casts (Herblore level, wrong item?) - see {path}'


def empty_inventory():
    """Bank open: deposit everything but the locked slots. None, or what went wrong."""
    if f2.deposit_all(keep=KEEP):
        return None
    left = [x for x in f2.occupied_slots() if x not in KEEP]
    return f'could not empty the inventory: slot(s) {left} stay full (locked? add them to Locked slots)'


def do_trip():
    """One inventory of herbs. Returns None if it went fine, otherwise the reason to stop."""
    if not f2.open_bank(f2.PINK_BGR):                # normally already open
        return 'bank did not open'
    if [x for x in f2.occupied_slots() if x not in KEEP]:
        f2.say('Items already in the inventory - depositing first')
        problem = empty_inventory()
        if problem:
            return problem
    problem = f2.withdraw_and_close([s['bank_slot']], f2.PINK_BGR, keep=KEEP, before_close=remember_herbs)
    if problem:
        return problem
    # Once per trip, with the bank closed (the bank window covers the tile)
    if SAFETY_BGR is not None and not f2.safety_tile_ok(SAFETY_BGR):
        return 'safety tile missing (moved away?)'
    problem = clean_inventory()
    if problem:
        return problem
    run['herbs'] += len(run['slots'])
    return empty_inventory()


if __name__ == "__main__":
    log = f2.start_session_log('herb_clean')
    if f2.CAMERA_ZOOM is not None and f2.in_game():
        f2.reset_camera()                     # north, top-down, set zoom
    print(f"Running for {s['run_hours']} hours, {s['total_herbs']} herbs this run")
    print(f"This session's habits: {f2.describe_habits()}")
    if SAFETY_BGR is None:
        print('No safety tile set: the script cannot tell if your character wanders off.')
    log.event('settings', detail=f"run_hours={s['run_hours']} bank_slot={s['bank_slot']} "
                                 f"keep={sorted(KEEP)} habits: {f2.describe_habits()}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler(s['long_break_every'], s['long_break_length'])
    f2.PROGRESS.begin(s['total_herbs'], t_end, 'herbs cleaned')
    reason = 'finished'
    try:
        while True:
            t_end += f2.pause_point()            # Ctrl+Shift+P: you take over for a while
            if run['herbs'] >= s['total_herbs']:
                reason = 'all herbs done'
                break
            if time.time() >= t_end:
                reason = 'run time reached'
                break
            if f2.real_time_up():
                reason = f'real-time limit ({f2.MAX_REAL_HOURS}h incl. breaks) reached'
                break
            problem = f2.ensure_logged_in()        # logged out / disconnected: get back in
            if problem:
                reason = problem
                break

            log.start_trip()
            problem = do_trip()
            if problem:
                if not f2.in_game():
                    continue                     # logged out: the top of the loop logs back in
                reason = problem
                break
            log.end_trip()
            f2.PROGRESS.update(run['herbs'], t_end)
            f2.say(f"{run['herbs']}/{s['total_herbs']} herbs cleaned")

            # Natural stopping point: end of a trip, at the bank
            t_end += long_breaks.maybe_break()   # run time counts active time only
            f2.random_afk_roll(s['break_every'])
    except KeyboardInterrupt:
        reason = 'stopped by you (Ctrl+C)'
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
        log.event('total', run['herbs'], 'herbs cleaned')
        log.close(reason)
