import pyautogui
import win32gui
import time
import yaml
import core
import functions2 as f2
import random
import processing_box as m   # shows the settings window when imported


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

try:
    x_win, y_win, w_win, h_win = core.getWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()

s = m.settings
f2.CAMERA_ZOOM = s['camera_zoom']
PROCESSOR_BGR = getattr(f2, f"{s['processor_color']}_BGR")
SAFETY_BGR = getattr(f2, f"{s['safety_color']}_BGR") if s['safety_color'] else None
f2.set_ge_color(s['ge_color'])           # GE checks during breaks (None = off)
CLOSE_HABIT_RATE = 0.2   # chance of using this session's habit to close the bank (AIO uses 0.8)


def interact_processor(walk_ticks, actions, ticks_per_action, done_check=None):
    # Extra habit clicks only when we didn't select an item first: with an item selected,
    # a 2nd click would trigger the processor's own left-click option instead.
    f2.click_object(PROCESSOR_BGR, spam=not s['use_inv_slot'], label='processor')

    f2.jitter_sleep(walk_ticks * f2.TICK, rel=0.1)  # walk to the processor
    f2.hwait(0.55, 0.4, lo=0.2, hi=2.5)             # notice the prompt
    f2.press_space()

    return f2.wait_processing(actions * ticks_per_action * f2.TICK, done_check=done_check,
                       drift_bgr=f2.PINK_BGR, slack=2, resume=resume_processing,
                       finish_slot=len(f2.inventory_spots) - 1 if s['finish_early'] else None,
                       start_slots=[0, 1, 2, 3], restart=resume_processing,
                       action_secs=ticks_per_action * f2.TICK)


def resume_processing():
    """After a level-up: use the last inventory item (if needed) on the processor and press space.
    The game works through items in inventory order, so the last slot is still unprocessed."""
    if s['use_inv_slot']:
        f2.select_inv_item([len(f2.inventory_spots) - 1], 'inv (last slot)')   # slot 28
        f2.hwait(0.35, 0.35, lo=0.15, hi=1.2)
    f2.click_object(PROCESSOR_BGR, label='processor (resume)')
    f2.hwait(1.0, 0.3, lo=0.6, hi=2.5)               # already next to it; wait for the prompt
    f2.press_space()


def banking():
    """Returns None if banking went fine, otherwise what went wrong."""
    if not f2.open_bank(f2.PINK_BGR):
        return 'bank did not open'
    if not f2.deposit_all():
        return 'could not empty the inventory'
    return f2.withdraw_and_close([s['bank_slot']], f2.PINK_BGR, habit_rate=CLOSE_HABIT_RATE)


if __name__ == "__main__":
    done_check = None          # batches end early via the last-slot watch (finish_early)

    log = f2.start_session_log('AIO_processing')
    if f2.CAMERA_ZOOM is not None and f2.in_game():
        f2.reset_camera()                     # north, top-down, set zoom
    print(f"Running for {s['run_hours']} hours, {s['total_actions']} actions this run")
    print(f"This session's habits: {f2.describe_habits()}")
    if SAFETY_BGR is None:
        print('No safety tile set: the script cannot tell if your character wanders off.')
    log.event('settings', detail=f"run_hours={s['run_hours']} habits: {f2.describe_habits()}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler(s['long_break_every'], s['long_break_length'])
    stuck = 0
    count = 0
    failed_trips = 0
    reason = 'finished'
    try:
        while True:
            paused = f2.pause_point()            # Ctrl+Shift+P: you take over for a while
            if paused:
                t_end += paused
            if time.time() >= t_end:
                reason = 'run time reached'
                break
            if f2.real_time_up():
                reason = f'real-time limit ({f2.MAX_REAL_HOURS}h incl. breaks) reached'
                break
            if count >= s['total_actions']:
                reason = 'all actions done'
                break
            if stuck > 6:
                reason = 'bank did not open'
                break
            problem = f2.ensure_logged_in()        # logged out / disconnected: get back in
            if problem:
                reason = problem
                break
            # Once per trip, before banking: the bank is closed here, so the tile is visible
            if SAFETY_BGR is not None and not f2.safety_tile_ok(SAFETY_BGR):
                if not f2.in_game():
                    continue                     # logged out: the top of the loop logs back in
                reason = 'safety tile missing (moved away?)'
                break

            log.start_trip()
            problem = banking()
            if problem and not f2.in_game():
                continue                         # logged out: the top of the loop logs back in
            if problem == 'bank did not open':
                stuck += 1
                continue
            if problem:
                reason = problem               # out of materials / can't empty: stop
                break
            stuck = 0
            f2.random_afk_roll(s['break_every'])
            f2.hwait(0.5, 0.4, lo=0.2, hi=2.5)      # between bank and next action

            if s['use_inv_slot']:
                slot = f2.select_inv_item(s['inv_slots'], 'inv')
                f2.say(f'Selected inventory slot {slot}' if slot is not None
                       else 'Could not select an inventory item - the start check will redo it')
                f2.hwait(0.35, 0.35, lo=0.15, hi=1.2)
            result = interact_processor(s['walk_ticks'], s['actions_per_trip'],
                                        s['ticks_per_action'], done_check)
            if result == 'not_started' and not f2.in_game():
                continue
            if result == 'not_started':
                failed_trips += 1
                f2.say('Processing never started this trip')
                if failed_trips >= 3:
                    reason = '3 trips in a row where processing never started'
                    break
            else:
                failed_trips = 0
                count += s['actions_per_trip']
            log.end_trip()
            f2.say(f"{count}/{s['total_actions']} actions done")

            f2.random_afk_roll(s['break_every'])
            # Natural stopping point: a batch just finished
            t_end += long_breaks.maybe_break()   # run time counts active time only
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