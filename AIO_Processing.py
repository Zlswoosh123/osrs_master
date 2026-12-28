import pyautogui
import win32gui
import time
import yaml
import core
import functions2 as f2
import processing_box
from activity import Stop
from processing_activity import Processing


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

s = processing_box.ask()                 # the settings window
f2.CAMERA_ZOOM = s['camera_zoom']
f2.set_ge_color(s['ge_color'])           # GE checks during breaks (None = off)
work = Processing(s)                     # does the trips


if __name__ == "__main__":
    log = f2.start_session_log('AIO_processing')
    if f2.CAMERA_ZOOM is not None and f2.in_game():
        f2.reset_camera()                     # north, top-down, set zoom
    print(f"Running for {s['run_hours']} hours, {s['total_actions']} actions this run")
    print(f"This session's habits: {f2.describe_habits()}")
    if work.safety_bgr is None:
        print('No safety tile set: the script cannot tell if your character wanders off.')
    log.event('settings', detail=f"run_hours={s['run_hours']} habits: {f2.describe_habits()}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler(s['long_break_every'], s['long_break_length'])
    f2.PROGRESS.begin(s['total_actions'], t_end)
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
            if work.made >= s['total_actions']:
                reason = 'all actions done'
                break
            problem = f2.ensure_logged_in()        # logged out / disconnected: get back in
            if problem:
                reason = problem
                break

            if work.trip(log) is None:
                continue                         # logged out: the top of the loop logs back in
            log.end_trip()
            f2.PROGRESS.update(work.made, t_end)
            f2.say(f"{work.made}/{s['total_actions']} actions done")

            f2.random_afk_roll(s['break_every'])
            # Natural stopping point: a batch just finished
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
        if f2.LOGOUT_WHEN_DONE and not reason.startswith('stopped by you'):
            try:
                if f2.in_game():
                    f2.logout()
            except Exception as error:
                print(f'Could not log out: {error!r}')
        log.close(reason)
