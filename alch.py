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
import time

import win32gui
import yaml

import alch_box as m
import core
import functions2 as f2
from alching import LAPSE_CHANCE, MAX_FAILS, Caster

s = m.ask()                             # the settings window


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

f2.set_ge_color(s['ge_color'])           # GE checks during breaks (None = off)
ALCHING = s['mode'] != 'Teleport'
TELEPORT = s['teleport'] if s['mode'] != 'Alch' else None
caster = Caster(s['spell'], s['item_slots'], s['item_warning'], TELEPORT, s['teleport_ticks'])


def describe():
    parts = [f"{s['spell']}, slot(s) {caster.slots}"] if ALCHING else []
    return ' + '.join(parts + ([f'{TELEPORT} teleport'] if TELEPORT else []))


def casts_done():
    return caster.casts if ALCHING else caster.teleports


if __name__ == "__main__":
    log = f2.start_session_log('alch')
    total = s['total_casts']
    print(f"{describe()}, {total or 'no limit on'} casts, running for {s['run_hours']} hours")
    log.event('settings', detail=f"mode={s['mode']} spell={s['spell']} teleport={TELEPORT} slots={caster.slots} total={total} run_hours={s['run_hours']} "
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
                caster.items = {}                # you may have moved things
                caster.fresh_look()
            if total and casts_done() >= total:
                reason = 'all casts done'
                break
            if time.time() >= t_end:
                reason = 'run time reached'
                break
            if f2.real_time_up():
                reason = f2.time_up_reason()
                break
            if (caster.box if ALCHING else caster.tele_box) is None:   # at the start and whenever something is off
                problem = f2.ensure_logged_in()        # logged out / disconnected: get back in
                if problem:
                    reason = problem
                    break
            if ALCHING and not caster.items:
                problem = caster.remember_items()
                if problem:
                    if not f2.in_game():
                        continue
                    reason = problem
                    break

            result = caster.cast_once() if ALCHING else caster.teleport_once()
            if result == 'empty':
                reason = 'all items alched'
                break
            if result == 'failed':
                fails += 1
                f2.log_event('cast_failed', fails)
                if not f2.in_game():
                    caster.fresh_look()
                    continue                     # logged out: the top of the loop logs back in
                if fails >= MAX_FAILS:
                    path = f2._save_unknown_screen('alch_failed')
                    reason = f'{MAX_FAILS} casts in a row did not work - see {path}'
                    break
                f2.say('That cast did not go through - trying again')
                continue
            if result != 'ok':
                if not f2.in_game():
                    caster.fresh_look()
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
                caster.fresh_look()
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
            log.event('total', caster.casts, f"{s['spell']} casts")
        if TELEPORT:
            log.event('total', caster.teleports, f'{TELEPORT} teleports')
        print(f"Alchs: {caster.casts}, teleports: {caster.teleports}")
        log.close(reason)
