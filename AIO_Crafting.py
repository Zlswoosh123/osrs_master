import math
import time
import pyautogui
import win32gui
import core
import yaml
global hwnd
import functions2 as f2
import runtime_vars as v
import message_box
from activity import Stop
from crafting_activity import Crafting

s = message_box.ask()            # the settings window
f2.CAMERA_ZOOM = s['camera_zoom']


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


f2.set_ge_color(s['ge_color'])           # GE checks during breaks (None = off)
work = Crafting(s)                       # does the trips


if __name__ == "__main__":
    missing = [slot for slot in s['bank_slots'] if slot >= len(f2.bank_spots)]
    if missing:
        print(f"Bank slot(s) {missing} have no coordinates yet. functions2.bank_spots "
              f"defines {len(f2.bank_spots)} spots (0-{len(f2.bank_spots) - 1}). Add them and rerun.")
        raise SystemExit(1)

    if s['banking']:
        print('Startup: start with the bank OPEN, banker highlighted, items in the bank slots you set.')
    else:
        print('Startup: banking is off, so start with the bank closed and your inventory loaded.')
    print(f"Running for {s['run_hours']} hours, {s['object_count']} objects this run")
    print(f"This session's habits: {f2.describe_habits()}")
    if work.safety_bgr is None:
        print('No safety tile set: the script cannot tell if your character wanders off.')
    for i, step in enumerate(s['steps'], start=1):
        print(f"Step {i}: {step['a']} on {step['b']}, {step['actions']} x {step['ticks']} ticks")

    log = f2.start_session_log('AIO_Crafting')
    if f2.CAMERA_ZOOM is not None and f2.in_game():
        f2.reset_camera()                     # north, top-down, set zoom
    log.event('settings', detail=f"run_hours={s['run_hours']} steps={len(s['steps'])} "
                                 f"bank_slots={s['bank_slots']} keep={sorted(work.keep)} "
                                 f"habits: {f2.describe_habits()}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler(s['long_break_every'], s['long_break_length'])
    f2.PROGRESS.begin(s['object_count'], t_end)
    trips = math.ceil(s['object_count'] / work.per_trip)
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

            trip_ok = work.trip(log)
            if trip_ok is None:
                continue                           # logged out: the top of the loop logs back in
            if trip_ok:
                trips -= 1
            log.end_trip()
            f2.PROGRESS.update(work.made, t_end)
            f2.say(f'{trips} trips remaining')

            # Natural stopping point: end of a trip (at the bank, if banking)
            t_end += long_breaks.maybe_break()   # run time counts active time only

            if v.breaks:
                f2.random_afk_roll(s['break_every'])
    except Stop as stop:
        reason = str(stop)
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
        log.close(reason)
