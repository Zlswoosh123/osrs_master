"""What the newer scripts share: putting the game window in place, the main loop (login,
breaks, pause, run time, session log) and a few ways of looking at the game.

A script hands run() a step function that plays a short stretch and returns None to carry on
or the reason to stop. Used by ardy_knight, blisterwood_trees, MM_Main_Game, Blast_Furnace,
Giants_Foundry and gem_crab.
"""
import random
import time

import numpy as np
import pyautogui
import win32gui
import yaml

import core
import functions2 as f2
import name_reader

VIEW = [0, 0, 600, 615]          # game view above the chat box, left of the inventory (client)
HP_AREA = (612, 84, 638, 110)    # the number beside the heart (screen: left, top, right, bottom)
SPEC_AREA = (640, 174, 666, 198) # the number beside the special attack orb
FINISH_GRACE = 15 * 60           # past the run time, wait this long for a good moment to stop


def place_window():
    """Pin the game window at 0,0 in the size every script expects."""
    with open('pybot-config.yaml', 'r') as yamlfile:
        title = yaml.load(yamlfile, Loader=yaml.FullLoader)[0]['Config']['client_title']
    try:
        hwnd = f2.client_window()      # the window the rotation runner picked, else by title
        win32gui.SetActiveWindow(hwnd)
        win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)
    except BaseException:
        print('Unable to find window:', title, '| Please see list of window names below:')
        core.printWindows()


# ------------------------------------------------------------------ looking at the game
def see(bgr, region=VIEW, dark_ok=False):
    """The biggest highlight of this colour: its box on the screen (x1, x2, y1, y2), or None.
    One look, no clicking."""
    ok, info = f2.click_color_bgr_in_region(target_bgr=bgr, region=region, click=False, max_tries=1, dark_ok=dark_ok)
    if not ok or 'bbox' not in info:
        return None
    x0, y0 = f2.get_client_origin()
    x, y, w, h = info['bbox']
    left, top = x0 + region[0] + x, y0 + region[1] + y
    return left, left + w, top, top + h


def click(bgr, label, region=VIEW, **options):
    """Click the highlight. False if it isn't on screen."""
    return f2.click_object(bgr, region=region, label=label, **options)


def hitpoints():
    """Your hitpoints from the orb by the minimap, or None if they can't be read."""
    return _orb(HP_AREA)


def special_energy():
    """Special attack energy (0-100) from its orb, or None if it can't be read."""
    return _orb(SPEC_AREA)


def _orb(area):
    left, top, right, bottom = area
    shot = np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB')).astype(int)
    # The number goes from green through yellow to red as it drops
    ink = (shot[..., :2].max(axis=2) > 140) & (shot[..., 2] < 60)
    if not 5 <= ink.sum() <= 80:
        return None
    found = name_reader.decode(ink, name_reader.font('orb'))
    if not found or found[1] > 0.05 or not found[0].isdigit():
        return None
    return int(found[0])


def slot_picture(slot):
    x1, x2, y1, y2 = f2.inventory_spots[slot]
    return np.array(pyautogui.screenshot(region=(x1, y1, x2 - x1, y2 - y1)).convert('RGB')).astype(np.int16)


def looks_different(a, b):
    """True if two slot_picture()s show different items (the pointer must be off the slot)."""
    return (np.abs(a - b).max(axis=2) > f2.SLOT_CHANGE_PIXEL).mean() > f2.SLOT_CHANGE_SHARE


def items(keep=()):
    """Inventory slots holding something, not counting the ones in keep."""
    return [slot for slot in f2.occupied_slots() if slot not in keep]


def click_slot(slot, label):
    """Left-click an inventory slot. False if the inventory won't open."""
    if not f2.ensure_inventory():
        return False
    f2.move_mouse(*f2.inventory_spots[slot], click=True)
    f2.say(f'Clicked {label} (slot {slot})')
    return True


def withdraw(bank_slots, bank_bgr, region=VIEW, **options):
    """f2.withdraw_and_close(), plus a second visit if nothing came out at all, and a check
    that the bank really closed. None if all went well, else the reason to stop."""
    problem = f2.withdraw_and_close(bank_slots, bank_bgr, bank_region=region, **options)
    if problem and problem.startswith('inventory empty'):
        f2.say('Nothing came out - one more try before calling it out of materials')
        f2.log_event('withdraw_second_visit')
        if not f2.open_bank(bank_bgr, region=region):
            return 'bank did not open'
        problem = f2.withdraw_and_close(bank_slots, bank_bgr, bank_region=region, **options)
    for _ in range(3):
        if problem or f2.wait_for(lambda: not f2.bank_is_open(), timeout=1.5):
            break
        f2.log_event('bank_still_open')
        f2.close_bank()
        f2.hwait(0.5, 0.35, lo=0.2, hi=1.5)
    return problem


def eat():
    """Click the item tagged green in the inventory. False if there is none left."""
    if not f2.ensure_inventory():
        return False
    ok = f2.click_object(f2.GREEN_BGR, region=f2.inv_region, label='the green-tagged item')
    if ok:
        f2.log_event('green_item')
        f2.hwait(0.9, 0.3, lo=0.5, hi=2.0)
    return ok


# ------------------------------------------------------------------ acting like a person
def react():
    """The pause before noticing something: quick when focused, slower when not."""
    if random.random() < 0.04:
        f2.log_event('distracted', round(f2.hwait(8, 0.5, lo=3, hi=30), 1))
    elif f2.attention() == 'focused':
        f2.hwait(0.6, 0.45, lo=0.25, hi=2.0)
    else:
        f2.hwait(2.5, 0.55, lo=0.8, hi=10)


def idle(seconds, done):
    """Wait while the character is busy, with the hand doing what it does in the other
    scripts. Ends early, returning True, as soon as done() is true."""
    end = time.time() + seconds
    while time.time() < end:
        moods = f2.IDLE_MOODS[f2.attention()]
        mood = random.choices(list(moods), weights=list(moods.values()))[0]
        span = min(f2.human_wait(12, 0.5, lo=4, hi=40, mood=False), max(0.1, end - time.time()))
        if mood == 'away':
            f2._move_off_client()
            f2.log_event('away')
        if f2.idle_wait(span, done_check=done, mode=mood):
            return True
        if mood == 'away':
            f2._wander()
    return False


# ------------------------------------------------------------------ the main loop
def run(script, s, step, totals, begin=None, fresh=None, resting=lambda: True, finished=None, about=''):
    """Play until the run time is up, something is finished or something is wrong.

    step():     plays a short stretch. None = carry on, else the reason to stop.
    totals():   [(number, 'what was made'), ...] for the log and the dashboard.
    begin():    once at the start, logged in. None or a reason to stop.
    fresh():    after a break, a pause or logging back in: forget what was on screen.
    resting():  True at a good moment for a break or for ending the run.
    finished(): a reason to stop that isn't a problem ('all ...'), or None."""
    fresh = fresh or (lambda: None)
    f2.CAMERA_ZOOM = s['camera_zoom']
    f2.set_ge_color(None)                    # none of these places has a Grand Exchange
    log = f2.start_session_log(script)
    print(f"{about}\nRunning for {s['run_hours']} hours")
    print(f"This session's habits: {f2.describe_habits()}")
    log.event('settings', detail=f"{about} run_hours={s['run_hours']} habits: {f2.describe_habits()}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler(s['long_break_every'], s['long_break_length'])
    started = False
    reason = 'finished'
    try:
        while True:
            paused = f2.pause_point()        # Ctrl+Shift+P: you take over for a while
            if paused:
                t_end += paused
                fresh()
            done = finished() if finished else None
            if done:
                reason = done
                break
            if time.time() >= t_end + (0 if resting() else FINISH_GRACE):
                reason = 'run time reached'
                break
            if f2.real_time_up():
                reason = f'real-time limit ({f2.MAX_REAL_HOURS}h incl. breaks) reached'
                break
            if not f2.in_game():
                problem = f2.ensure_logged_in()      # logged out / disconnected: get back in
                if problem:
                    reason = problem
                    break
                fresh()
            if not started:
                f2.ensure_logged_in()                # already in: notes which account this is
                f2.ensure_inventory()
                f2.reset_camera()                    # north, top-down, set zoom (if one is set)
                problem = begin() if begin else None
                started = True
            else:
                problem = step()
            if problem:
                if not f2.in_game():
                    continue                         # logged out: the top of the loop logs back in
                reason = problem
                break
            if resting():
                before = time.time()
                t_end += long_breaks.maybe_break()   # run time counts active time only
                f2.random_afk_roll(s['break_every'])
                if time.time() - before > 5:
                    fresh()
    except KeyboardInterrupt:
        reason = 'stopped by you (Ctrl+C)'
    except Exception as error:
        reason = f'error: {error!r}'
        raise
    finally:
        if f2.LOGOUT_WHEN_DONE and not reason.startswith('stopped by you'):
            try:
                if f2.in_game():
                    f2.logout()
            except Exception as error:
                print(f'Could not log out: {error!r}')
        for number, what in totals():
            log.event('total', number, what)
        log.close(reason)
