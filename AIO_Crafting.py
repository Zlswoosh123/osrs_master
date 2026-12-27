import math
import random
import time
import pyautogui
import win32gui
import core
import yaml
global hwnd
import functions2 as f2
import runtime_vars as v
import message_box as m
f2.CAMERA_ZOOM = m.camera_zoom


def gfindWindow(data):  # find window name returns PID of the window
    global hwnd
    hwnd = f2.client_window()      # the window the rotation runner picked, else by title
    # hwnd = win32gui.GetForegroundWindow()860
    # print('findWindow:', hwnd)
    win32gui.SetActiveWindow(hwnd)
    # win32gui.ShowWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)


with open("pybot-config.yaml", "r") as yamlfile:
    data = yaml.load(yamlfile, Loader=yaml.FullLoader)

try:
    gfindWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()
    pass

try:
    x_win, y_win, w_win, h_win = core.getWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()
    pass


BANK_BGR = getattr(f2, f"{m.bank_color}_BGR")
KEEP = set(m.keep_slots)                  # locked slots (knife, chisel): stay in the inventory
SAFETY_BGR = getattr(f2, f"{m.safety_color}_BGR") if m.safety_color else None
f2.set_ge_color(m.ge_color)              # GE checks during breaks (None = off)


def not_emptied():
    """Why the run stops when deposit-all leaves items behind."""
    left = [x for x in f2.occupied_slots() if x not in KEEP]
    return f'could not empty the inventory: slot(s) {left} stay full (locked? add them to Locked slots)'


def finish_slot(step):
    """Which inventory slot to watch for 'batch finished' (it's processed last)."""
    if m.finish_watch == 'last':
        return len(f2.inventory_spots) - 1          # slot 28 (index 27)
    if m.finish_watch == 'slot_b':
        return max(step['b'])
    return None


def run_step(step, number, drift):
    """Use slot A on slot B, press space, then wait out the processing like a person.
    Returns 'done', or 'not_started' if the step never got going (even after redos)."""
    if f2.use_item_on_item(step['a'], step['b'], f'step{number}'):
        f2.hwait(1.0, 0.3, lo=0.6, hi=2.5)           # wait for the make prompt, then react
        f2.press_space()

    def resume():
        """After a level-up: the game works through items in inventory order, so the
        highest slot in each range is still unprocessed. Use those."""
        f2.move_mouse(*f2.inventory_spots[max(step['a'])], click=True)
        f2.hwait(0.12, 0.4, lo=0.05, hi=0.6)
        f2.move_mouse(*f2.inventory_spots[max(step['b'])], click=True)
        f2.hwait(1.0, 0.3, lo=0.6, hi=2.5)
        f2.press_space()

    def restart():
        """Nothing started (a click didn't take): do the combine again."""
        if f2.use_item_on_item(step['a'], step['b'], f'step{number} again'):
            f2.hwait(1.0, 0.3, lo=0.6, hi=2.5)
            f2.press_space()

    # The first items of the batch are in the lowest slots of each range: if none of
    # them changes within about two actions, nothing is being made.
    first_slots = [min(step['a']), min(step['a']) + 1,
                   min(step['b']), min(step['b']) + 1, min(step['b']) + 2]
    return f2.wait_processing(step['actions'] * step['ticks'] * f2.TICK,
                       drift_bgr=BANK_BGR if drift else None, resume=resume,
                       finish_slot=finish_slot(step),
                       start_slots=first_slots, restart=restart,
                       action_secs=step['ticks'] * f2.TICK)


if __name__ == "__main__":
    missing = [slot for slot in m.bank_slots if slot >= len(f2.bank_spots)]
    if missing:
        print(f"Bank slot(s) {missing} have no coordinates yet. functions2.bank_spots "
              f"defines {len(f2.bank_spots)} spots (0-{len(f2.bank_spots) - 1}). Add them and rerun.")
        raise SystemExit(1)

    if m.banking:
        print('Startup: start with the bank OPEN, banker highlighted, items in the bank slots you set.')
    else:
        print('Startup: banking is off, so start with the bank closed and your inventory loaded.')
    print(f"Running for {m.run_hours} hours, {m.object_count} objects this run")
    print(f"This session's habits: {f2.describe_habits()}")
    if SAFETY_BGR is None:
        print('No safety tile set: the script cannot tell if your character wanders off.')
    for i, step in enumerate(m.steps, start=1):
        print(f"Step {i}: {step['a']} on {step['b']}, {step['actions']} x {step['ticks']} ticks")

    log = f2.start_session_log('AIO_Crafting')
    if f2.CAMERA_ZOOM is not None and f2.in_game():
        f2.reset_camera()                     # north, top-down, set zoom
    log.event('settings', detail=f"run_hours={m.run_hours} steps={len(m.steps)} "
                                 f"bank_slots={m.bank_slots} keep={sorted(KEEP)} "
                                 f"habits: {f2.describe_habits()}")

    t_end = time.time() + 60 * 60 * m.run_hours
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler(m.long_break_every, m.long_break_length)
    trips = math.ceil(m.object_count / m.steps[0]['actions'])
    failed_trips = 0
    reason = 'finished'

    try:
        while True:
            paused = f2.pause_point()            # Ctrl+Shift+P: you take over for a while
            if paused:
                t_end += paused
            if trips <= 0:
                reason = 'all trips done'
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
            if m.banking:
                if not f2.open_bank(BANK_BGR):       # normally already open
                    if not f2.in_game():
                        continue                     # logged out: the top of the loop logs back in
                    reason = 'bank did not open'
                    break
                # Leftovers (e.g. starting from the login screen after an earlier run, or a
                # trip that ended early): put them back first, like every trip's end does
                leftovers = [x for x in f2.occupied_slots() if x not in KEEP]
                if leftovers:
                    f2.say(f'{len(leftovers)} item(s) already in the inventory - depositing first')
                    f2.log_event('leftovers', len(leftovers))
                    if not f2.deposit_all(keep=KEEP):
                        if not f2.in_game():
                            continue
                        reason = not_emptied()
                        break
                problem = f2.withdraw_and_close(m.bank_slots, BANK_BGR,
                                                x_amount=m.steps[0]['actions'],   # X = items per slot
                                                keep=KEEP)
                if problem:
                    if not f2.in_game():
                        continue
                    reason = problem
                    break

            # Once per trip, with the bank closed (the bank window covers the tile)
            if SAFETY_BGR is not None and not f2.safety_tile_ok(SAFETY_BGR):
                if not f2.in_game():
                    continue
                reason = 'safety tile missing (moved away?)'
                break

            trip_ok = True
            for i, step in enumerate(m.steps, start=1):
                if run_step(step, i, drift=m.banking and i == len(m.steps)) == 'not_started':
                    # later steps need this one's result, so don't try them: bank and start over
                    f2.say(f'Step {i} never started - skipping the rest of this trip')
                    trip_ok = False
                    break
            if not trip_ok and not f2.in_game():
                continue                             # it was a logout, not a failed step
            failed_trips = 0 if trip_ok else failed_trips + 1
            if failed_trips >= 3:
                reason = '3 trips in a row where a step never started'
                break

            if v.breaks:
                f2.random_afk_roll(m.break_every)

            if m.banking:
                if not f2.open_bank(BANK_BGR):
                    if not f2.in_game():
                        continue
                    reason = 'bank did not open'
                    break
                if not f2.deposit_all(keep=KEEP):
                    if not f2.in_game():
                        continue
                    reason = not_emptied()
                    break

            if trip_ok:
                trips -= 1
            log.end_trip()
            f2.say(f'{trips} trips remaining')

            # Natural stopping point: end of a trip (at the bank, if banking)
            t_end += long_breaks.maybe_break()   # run time counts active time only

            if v.breaks:
                f2.random_afk_roll(m.break_every)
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
        log.close(reason)