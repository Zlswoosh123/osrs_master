"""Clean grimy herbs, either with the Degrime spell (Arceuus spellbook, 70 Magic) or by clicking
each herb (any spellbook, no runes). Both need the Herblore level for the herb.

Before you press Start:
  - bank open, herbs in the bank tab and slot you set (no tab set: bank open on the right one)
  - withdraw quantity set to All, banker highlighted pink
  - Degrime only: runes for the spell where deposit-all can't bank them: worn, or in a
    locked inventory slot listed under "Locked slots"

Each trip: withdraw, close the bank, cast or click, check the herbs really changed (once
more if not), deposit.
"""
import time

import win32gui
import yaml

import core
import functions2 as f2
import herb_clean_box
from activity import Stop
from herb_activity import HerbCleaning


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

s = herb_clean_box.ask()                 # the settings window
f2.CAMERA_ZOOM = s['camera_zoom']
f2.set_ge_color(s['ge_color'])           # GE checks during breaks (None = off)
f2.use_bank_tab(s['bank_tab'])           # None = the tab that is open at the start
work = HerbCleaning(s)                   # does the trips


if __name__ == "__main__":
    log = f2.start_session_log('herb_clean')
    if f2.CAMERA_ZOOM is not None and f2.in_game():
        f2.reset_camera()                     # north, top-down, set zoom
    print(f"Running for {s['run_hours']} hours, {s['total_herbs']} herbs this run")
    print(f"This session's habits: {f2.describe_habits()}")
    if work.safety_bgr is None:
        print('No safety tile set: the script cannot tell if your character wanders off.')
    log.event('settings', detail=f"run_hours={s['run_hours']} by_hand={s['by_hand']} bank_slot={s['bank_slot']} "
                                 f"keep={sorted(work.keep)} habits: {f2.describe_habits()}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    work.breaks = f2.BreakScheduler.from_settings(s)       # the trips take them, at different places
    f2.PROGRESS.begin(s['total_herbs'], t_end, 'herbs cleaned')
    reason = 'finished'
    try:
        while True:
            t_end += f2.pause_point()            # Ctrl+Shift+P: you take over for a while
            if work.made >= s['total_herbs']:
                reason = 'all herbs done'
                break
            if time.time() >= t_end:
                reason = 'run time reached'
                break
            if f2.real_time_up():
                reason = f2.time_up_reason()
                break
            problem = f2.ensure_logged_in()        # logged out / disconnected: get back in
            if problem:
                reason = problem
                break

            made = work.trip(log)
            t_end += work.take_waited()          # run time counts active time only
            if made is None:
                continue                         # logged out: the top of the loop logs back in
            log.end_trip()
            f2.PROGRESS.update(work.made, t_end)
            f2.say(f"{work.made}/{s['total_herbs']} herbs cleaned")
    except Stop as stop:
        reason = str(stop)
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
        log.event('total', work.made, 'herbs cleaned')
        log.close(reason)
