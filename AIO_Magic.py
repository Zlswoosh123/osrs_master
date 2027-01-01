"""High or low alch a stack of items, cast a teleport over and over, both, or both with a curse
before each alch (standard spellbook).

It starts by taking everything out of the bank: the runes (or the rune pouch), a staff to wield and
the items to alch, as notes. The settings say where they are. For this:
  - stand at a bank with the banker highlighted pink
  - alch alone stays at the bank: one item after the other comes out, and everything goes back at the end
  - a teleport leaves the bank, so all runes and items come along at once. It ends when they're used up

With "Take everything out of the bank first" off there is no bank. Before you press Start:
  - the items to alch are in the inventory slot(s) you set (noted is fine)
  - nature runes in the inventory or a rune pouch, fire runes or a fire staff
  - for teleports: law runes and the runes for that teleport

With the item in the slot right under the spell (slot 11 for high alch, 4 for low alch)
the mouse stays put and clicks the spell and the item from the same spot.

Each cast is checked: the inventory must open after clicking the spell, the slot must
still show the item it held at the start, and the spellbook must come back after clicking it.

Alch + teleport: alch, then the teleport as soon as the spellbook is back. The teleport
overlaps the alch, so both together take about as long as a high alch alone.

Curse + alch + teleport: also curses a tagged monster each time, like the guards by the Falador
or Varrock teleport. For this:
  - the guards tagged in the color you pick (RuneLite's NPC Indicators). Not pink if it starts at the
    bank: pink is the banker
  - a magic attack bonus of -64 or lower (metal armour, d'hide vambraces...), so the curse always
    misses. That gives the same XP, and a guard whose stats are lowered can't be cursed again
  - runes for the curse, auto retaliate off, the XP counter showing (the XP button by the minimap)
  - combat spells not filtered out of the spellbook
The curse makes the loop longer, so it has to be worth it: in the simulator Curse (29 XP) comes out
just below alch + teleport, Stun (90 XP, level 80, members) about a quarter ahead.
Without a guard in sight (at the bank, say) it goes on with the alch and the teleport, and stops
after 80 alchs (about 5 minutes) without a curse that worked.
"""
import random
import time
import types

import win32gui
import yaml

import alch_box as m
import core
import functions2 as f2
from activity import Stop
from alch_activity import Alching
from alching import LAPSE_CHANCE, MAX_FAILS, MAX_UNCHANGED, Caster
from bot_run import hitpoints
from cursing import PACE, Curser
from routine import Tools

CALM_SECS = (11, 14)                    # the game wants 10 seconds without a fight before a logout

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
work = Alching(s) if s['from_bank'] else None             # does everything at the bank
if work:
    work.tab = s['tab']
AT_BANK = work is not None and not TELEPORT              # stays there, else it only starts there
caster = work.caster if AT_BANK else Caster(s['spell'], s['item_slots'], s['item_warning'], TELEPORT, s['teleport_ticks'])
curser = Curser(s['curse'], s['target_color']) if s['mode'] == m.CURSE_MODE else None
if curser:
    caster.before_item, caster.pace = curser.landed, PACE


def describe():
    parts = [f"{s['curse']} on {s['target_color']}"] if curser else []
    parts += [f"{s['spell']}, slot(s) {caster.slots}"] if ALCHING else []
    return ' + '.join(parts + ([f'{TELEPORT} teleport'] if TELEPORT else []))


def casts_done():
    return caster.casts if ALCHING else caster.teleports


def fresh_look():
    caster.fresh_look()
    if curser:
        curser.fresh_look()


# ---------------------------------------------------------------- the guards hit back
def low_health():
    """The reason to stop, or None."""
    limit = s['stop_hp'] if curser else None
    hp = hitpoints() if limit else None
    if hp is None or hp >= limit:
        return None
    time.sleep(0.3)                          # look twice, something may have been in front of it
    hp = hitpoints()
    return f'low on hitpoints ({hp})' if hp is not None and hp < limit else None


def watch(seconds):
    """Wait, for a break, but not longer than your health allows."""
    end = time.time() + seconds
    while time.time() < end and not (f2.in_game() and low_health()):
        time.sleep(min(random.uniform(4, 8), max(0.01, end - time.time())))


def calm_down():
    """Get away from a guard that is hitting you and wait until the game lets you log out."""
    if curser and f2.in_game():
        caster.cancel_spell()                # when it ended with the alch selected
        caster.fresh_look()
        caster.teleport_once()
        time.sleep(random.uniform(*CALM_SECS))


# ---------------------------------------------------------------- at the bank
def take_everything():
    """For the teleport modes: runes, staff and items out of the bank. None, or why it stops."""
    while True:
        problem = f2.ensure_logged_in()
        if problem:
            return problem
        try:
            places = work.take_everything(s['tools'], ALCHING)
        except Stop as stop:
            if not f2.in_game():
                continue
            return str(stop)
        if ALCHING:
            caster.slots = places
        return None


def alch_at_bank(t_end, long_breaks, log):
    """Alch the items of the list, one after the other. Returns why it stopped."""
    total = s['total_casts']
    work.most = total
    tools = Tools(True)
    step = types.SimpleNamespace(work=work, tools=s['tools'], use_bank_tab=lambda: f2.use_bank_tab(s['tab']))
    while True:
        paused = f2.pause_point()            # Ctrl+Shift+P: you take over for a while
        if paused:
            t_end += paused
            work.after_pause()
        if total and work.made >= total:
            return 'all casts done'
        if time.time() >= t_end:
            return 'run time reached'
        if f2.real_time_up():
            return f2.time_up_reason()
        problem = f2.ensure_logged_in()      # logged out / disconnected: get back in
        if problem:
            return problem
        made = work.trip(log) if tools.fetch(step) else None
        if made is None:                     # not done yet, or logged out: the top logs back in
            if f2.in_game():
                long_breaks.maybe_short_break()
            continue
        log.end_trip()
        f2.PROGRESS.update(work.made, t_end)
        f2.say(f"{work.made}{f'/{total}' if total else ''} casts")
        t_end += long_breaks.maybe_break()   # run time counts active time only


def put_everything_back():
    """The run is over, still at the bank: old weapon back on, everything else into the bank."""
    try:
        if f2.in_game() and not f2.bank_is_open():
            work.caster.cancel_spell()
        if not f2.in_game() or not work.give_back() or not f2.open_bank(work.bank_bgr):
            return
        for slot in set(f2.locked_slots()) & set(f2.occupied_slots()):
            f2.set_slot_lock(slot, False)
        f2.deposit_all(bank_bgr=work.bank_bgr)
    except Stop as stop:
        print(f'Could not put everything back: {stop}')


def cast_from_inventory(t_end, long_breaks):
    """Cast with what's in the inventory. Returns why it stopped."""
    total = s['total_casts']
    fails = 0
    item, casts_before = None, 0             # the slot being alched, and the casts before it
    while True:
        paused = f2.pause_point()            # Ctrl+Shift+P: you take over for a while
        if paused:
            t_end += paused
            caster.items = {}                # you may have moved things
            fresh_look()
            if curser:
                curser.without = 0
        if total and casts_done() >= total:
            return 'all casts done'
        if time.time() >= t_end:
            return 'run time reached'
        if f2.real_time_up():
            return f2.time_up_reason()
        if (caster.box if ALCHING else caster.tele_box) is None:   # at the start and whenever something is off
            problem = f2.ensure_logged_in()        # logged out / disconnected: get back in
            if problem:
                return problem
        if ALCHING and not caster.items:
            problem = caster.remember_items()
            if problem:
                if not f2.in_game():
                    continue
                return problem

        if ALCHING and next(iter(caster.items)) != item:
            item, casts_before = next(iter(caster.items)), caster.casts
        result = low_health()
        if curser and not result and not fails:      # a failed alch is tried again without another curse
            result = curser.curse(caster.last_teleport)
        result = result or (caster.cast_once() if ALCHING else caster.teleport_once())
        if result == 'empty':
            return 'all items alched'
        if result == 'failed':
            fails += 1
            f2.log_event('cast_failed', fails)
            if not f2.in_game():
                fresh_look()
                continue                     # logged out: the top of the loop logs back in
            if fails >= MAX_FAILS and ALCHING and caster.casts == casts_before and caster.leave_out_item():
                fails = 0
                continue
            if fails >= MAX_FAILS:
                path = f2._save_unknown_screen('alch_failed')
                return f'{MAX_FAILS} casts in a row did not work - see {path}'
            f2.say('That cast did not go through - trying again')
            continue
        if result != 'ok':
            if not f2.in_game():
                fresh_look()
                continue
            if ALCHING and caster.unchanged >= MAX_UNCHANGED and caster.leave_out_item():
                continue
            return result

        fails = 0
        f2.PROGRESS.update(casts_done(), t_end)
        if casts_done() % 25 == 0:
            f2.say(f"{casts_done()}{f'/{total}' if total else ''} casts")

        before = time.time()
        if long_breaks.due():
            calm_down()
        t_end += long_breaks.maybe_break(watch if curser else None)   # run time counts active time only
        f2.lapse(LAPSE_CHANCE)
        if time.time() - before > 5:
            fresh_look()


if __name__ == "__main__":
    log = f2.start_session_log('AIO_Magic')
    total = s['total_casts']
    print(f"{describe()}, {total or 'no limit on'} casts, running for {s['run_hours']} hours")
    log.event('settings', detail=f"mode={s['mode']} spell={s['spell']} teleport={TELEPORT} slots={caster.slots} total={total} run_hours={s['run_hours']} "
                                 f"item_warning={s['item_warning']}"
                                 + (f" curse={s['curse']} on={s['target_color']} stop_hp={s['stop_hp']}" if curser else ''))

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler.from_settings(s)
    f2.PROGRESS.begin(total, t_end, 'casts')
    reason = 'finished'
    try:
        if AT_BANK:
            reason = alch_at_bank(t_end, long_breaks, log)
        else:
            reason = (take_everything() if work else None) or cast_from_inventory(t_end, long_breaks)
    except Stop as stop:
        reason = str(stop)
    except KeyboardInterrupt:
        reason = f2.end_run.reason()
    except Exception as error:
        reason = f'error: {error!r}'
        raise
    finally:
        f2.picture_of_stop(reason)
        if AT_BANK and not reason.startswith(('stopped by you', 'error')):
            put_everything_back()
        if f2.LOGOUT_WHEN_DONE and not reason.startswith('stopped by you'):
            try:
                for _ in range(4 if curser else 1):      # refused while a guard is hitting you
                    if not f2.in_game():
                        break
                    calm_down()
                    f2.logout()
            except Exception as error:
                print(f'Could not log out: {error!r}')
        if ALCHING:
            log.event('total', caster.casts, f"{s['spell']} casts")
        if TELEPORT:
            log.event('total', caster.teleports, f'{TELEPORT} teleports')
        if curser:
            log.event('total', curser.casts, f"{s['curse']} casts ({curser.failed} gave no XP)")
            log.event('landings', detail=curser.describe_landings())
            print(f"Curses: {curser.casts}, without XP: {curser.failed}; {curser.describe_landings()}")
        print(f"Alchs: {caster.casts}, teleports: {caster.teleports}")
        log.close(reason)
