"""
AIO gathering: woodcutting, mining, fishing, amethyst... one script, one settings window.

Loop: click the highlighted resource, wait like a person while it gathers (the RuneLite
skill box says green = gathering / red = stopped; the inventory filling is the backup),
and when the inventory is full do the chosen action: drop, bank nearby, teleport to a
bank and back, or process in the inventory (chisel, hammer...). No resource in sight:
wait for a respawn, then hop.

The gathering itself is in gathering_activity.py, which routine.py uses too.
"""
import time

import win32gui
import yaml

import core
import functions2 as f2
import gathering_box
from activity import Stop
from gathering_activity import Gathering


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

s = gathering_box.ask()                  # the settings window
f2.CAMERA_ZOOM = s['camera_zoom']
f2.set_ge_color(None)
work = Gathering(s)                      # does the gathering


if __name__ == "__main__":
    log = f2.start_session_log('AIO_Gathering')
    total = s['total_items']
    print(f"Running for {s['run_hours']} hours" + (f", {total} items this run" if total else ''))
    print(f"Full inventory: {s['full_action']}; keep slots {sorted(work.keep)}")
    print(f"This session's habits: {f2.describe_habits()}")
    log.event('settings', detail=f"run_hours={s['run_hours']} action={s['full_action']} keep={sorted(work.keep)} "
                                 f"habits: {f2.describe_habits()}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()
    long_breaks = f2.BreakScheduler.from_settings(s)
    f2.PROGRESS.begin(total, t_end, work.unit)
    reason = 'finished'
    try:
        if f2.in_game():
            f2.open_inventory()
            f2.reset_camera()                     # north, top-down, set zoom (if set)
        while True:
            paused = f2.pause_point()            # Ctrl+Shift+P: you take over for a while
            if paused:
                t_end += paused
                work.after_pause()
            if time.time() >= t_end:
                reason = 'run time reached'
                break
            if f2.real_time_up():
                reason = f'real-time limit ({f2.MAX_REAL_HOURS}h incl. breaks) reached'
                break
            if total and work.made >= total:
                reason = 'all items gathered'
                break
            problem = f2.ensure_logged_in()        # logged out / disconnected: get back in
            if problem:
                reason = problem
                break

            made = work.trip(log)
            t_end += work.take_waited()
            if made is None:                     # inventory not full yet (or logged out)
                if long_breaks.short_due() and f2.in_game():
                    long_breaks.maybe_short_break()
                continue
            log.end_trip()
            f2.PROGRESS.update(work.made, t_end)
            f2.say(f'{work.made} items gathered' + (f'/{total}' if total else ''))
            t_end += long_breaks.maybe_break()   # run time counts active time only
    except Stop as stop:
        reason = str(stop)
    except KeyboardInterrupt:
        reason = 'stopped by you (Ctrl+C)'
    except Exception as error:
        reason = f'error: {error!r}'
        raise
    finally:
        f2.picture_of_stop(reason)
        try:
            f2.pyautogui.keyUp('shift')
        except Exception:
            pass
        if f2.LOGOUT_WHEN_DONE and not reason.startswith('stopped by you'):
            try:
                if f2.in_game():
                    f2.logout()
            except Exception as error:
                print(f'Could not log out: {error!r}')
        log.event('total', work.made, work.unit)
        log.close(reason)
