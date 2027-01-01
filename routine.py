"""
Go through several crafting, processing, herb cleaning, magic, fruit basket and gathering presets in
one run, from one bank.

Each step is a preset saved in AIO_Crafting, AIO_Processing, herb_clean, AIO_Magic, fruit_basket or
AIO_Gathering, the bank tab its materials are in, and how long to do it (minutes, an amount, or until the
materials run out). The steps repeat in order until the run time is up. When a step runs out of materials, or won't start
3 trips in a row, the next one goes on; if it fails again on its next turn it's left out.

Tools: a step whose preset has locked slots (a knife, say) can name the place of its tool in
the bank. The script then takes the tool out and locks it when that step starts, and unlocks
and banks it when the next step doesn't use it. Without such a place, a tool you locked
yourself stays in the inventory during all steps.

Gathering steps (fishing, say) take their tools and bait out of the bank first, then the
account goes to the spot, and back to the bank when the step ends (see travel.py).

Herb cleaning with Degrime needs the Arceuus spellbook. On another one those steps are left out,
and the dashboard says so. Changed it during a pause (Ctrl+Shift+P)? Then they're back in. A
preset set to "Click the herbs" works on any spellbook.

Magic steps need the standard spellbook, so they're left out on Arceuus. Alch takes the items out as
notes, one after the other, and puts each in the inventory slot under the spell (see alch_activity.py).
The modes with a teleport take all runes and items along and leave the bank. Afterwards the script goes
back by itself if it sees the banker where the teleport lands. Else a popup asks you to walk there, and
without an answer it goes on with that step (see teleport_activity.py).

Before the first step, what the Grand Exchange has ready goes into the bank (ge_collect.py): once per
run, and the run goes on without it if that doesn't work.

Start at the bank with everything highlighted that the presets need.
"""
import random
import time
import traceback

import pyautogui

import functions2 as f2
import ge_collect
import routine_box
import travel
from activity import NextItemNoGood, Stop, ToolGone, UsedUp, WrongSpellbook
from alch_activity import Alching
from crafting_activity import Crafting
from fruit_activity import FruitBaskets
from gathering_activity import Gathering, visible
from herb_activity import HerbCleaning
from processing_activity import Processing
from teleport_activity import Teleporting
from ui_common import parse_count


def magic(settings, keep):
    """What does this AIO_Magic preset, depending on its mode."""
    return (Alching if settings['mode'] == 'Alch' else Teleporting)(settings, keep)


KINDS = {'Crafting': Crafting, 'Processing': Processing, 'Herb cleaning': HerbCleaning, 'Magic': magic,
         'Fruit baskets': FruitBaskets, 'Gathering': Gathering}


COLLECT_TRIES = 2                       # a login in the middle of collecting allows another
NOTHING_MINUTES = 30                    # of playing without anything made: something is wrong, stop


class Step:
    MAX_FAILED_TURNS = 2                # once can be a click that didn't take

    def __init__(self, number, settings, keep):
        self.label = f"step {number}, {settings['preset']}"
        self.settings = settings
        self.tab = settings['tab']
        self.tools = settings['tools']  # {inventory slot: (bank tab, bank slot, quantity)}
        self.work = KINDS[settings['kind']](settings['settings'], keep=keep)
        self.work.tab = self.tab
        self.there = self.work.at_bank  # at the place where it's done
        self.expected_items = None      # how many slots a withdraw fills, learned on its first trip
        self.failed_turns = 0           # in a row, without anything made in between
        self.used_up = None             # why it's left out from now on
        self.not_ready = False          # left out because of the account, like its spellbook
        self.new_limits()

    def new_limits(self):
        self.turn_failed = False
        minutes, count = self.settings['minutes'], self.settings['count']
        self.ends_at = time.time() + 60 * random.uniform(*minutes) if minutes else None
        self.made_before = self.work.made
        self.target = parse_count(count, self.label) if count else None

    def begin(self):
        """Its turn starts: from here on the bank and the settings are this step's."""
        self.new_limits()
        self.work.begin()
        self.use_bank_tab()
        f2.MAKE_MEMORY[0] += 1          # another step may have made something else since
        s = self.work.settings
        f2.set_ge_color(s.get('ge_color'))
        zoom = s.get('camera_zoom')
        if zoom is not None and zoom != f2.CAMERA_ZOOM:
            f2.CAMERA_ZOOM = zoom
            if f2.in_game():
                f2.reset_camera()
        ends = [f'{(self.ends_at - time.time()) / 60:.0f} min'] if self.ends_at else []
        ends += [f'{self.target} made'] if self.target else []
        where = f', {f2.bank_tab_name(self.tab)}' if self.tab else ''
        f2.say(f"=== Now {self.label}{where}, until {' or '.join(ends) or 'it runs out'} ===")
        f2.log_event('routine_step', self.label, f"{where[2:]} until {' or '.join(ends) or 'used up'}".strip())

    def use_bank_tab(self):
        if self.tab:                    # gathering doesn't need one
            f2.use_bank_tab(self.tab, self.expected_items)

    def arrive(self):
        """Be at the place where it's done. False if the game logged out."""
        if self.there:
            return True
        if not travel.leave_bank():
            if not f2.in_game():
                return False
            raise Stop('bank would not close')
        waited = travel.go(self.work.arrived, 'the gathering spot', self.settings['settings']['resource_color'])
        if waited is None:
            return False
        self.work.waited += waited
        self.there = True
        return True

    def leave(self):
        """Go back to the bank, if it's done elsewhere. False if the game logged out."""
        if self.work.at_bank:
            return self.work.give_back()
        if not self.there:
            return True
        self.work.finish()
        waited = travel.go(lambda: visible(self.work.bank_bgr), 'the bank', self.work.bank_color)
        if waited is None:
            return False
        self.work.waited += waited
        self.there = False
        return True

    def carry_on(self, for_good=False):
        """Another turn right away, from where it is now. for_good: until it's used up."""
        self.end()
        self.new_limits()
        if for_good:
            self.ends_at = self.target = None

    def end(self):
        # it never started: maybe only half the materials came along, so learn that anew
        self.expected_items = None if self.work.failed else f2.EXPECTED_ITEMS
        self.work.failed = 0
        made = self.work.made - self.made_before
        f2.say(f'=== Done with {self.label}: {made} {self.work.unit} ===')
        f2.log_event('routine_step_end', made, self.label)

    def check_ready(self):
        """Leave it out if the account can't do it at all, or take it back in if it can now.
        False if the game logged out."""
        problem = self.work.not_ready()
        if problem and not f2.in_game():
            return False
        if problem and not self.used_up:
            self.cannot_go_on(problem, for_good=True)
            self.not_ready = True
        elif self.not_ready and not problem:
            self.used_up, self.not_ready, self.failed_turns = None, False, 0
            f2.PROGRESS.left_out = [x for x in f2.PROGRESS.left_out if not x.startswith(self.label + ': ')]
            f2.say(f'{self.label} can be done now')
        return True

    def cannot_go_on(self, why, for_good=False):
        self.turn_failed = True
        self.problem = why
        self.failed_turns += 1
        if for_good or self.failed_turns >= self.MAX_FAILED_TURNS:
            self.used_up = why
            f2.PROGRESS.left_out.append(f"{self.label}: {why.split(' - see ')[0]}")
        f2.say(f"{self.label} can't go on: {why} - "
               + ('leaving it out from now on' if self.used_up else 'trying once more on its next turn'))
        f2.log_event('routine_step_failed', self.label, why)

    def over(self):
        return bool(self.turn_failed
                    or (self.ends_at and time.time() >= self.ends_at)
                    or (self.target and self.work.made - self.made_before >= self.target))

    def add_time(self, seconds):
        """Breaks and pauses don't count."""
        if self.ends_at:
            self.ends_at += seconds


def next_step(steps, current):
    """The step after `current` that can still go on, or None. Decides the order."""
    at = steps.index(current)
    return next((s for s in steps[at + 1:] + steps[:at + 1] if not s.used_up), None)


class Tools:
    """The locked tools in the inventory: changes them when a step needs others."""

    def __init__(self, swap):
        self.swap = swap
        self.held = None                # like Step.tools; None = not known

    def fetch(self, step):
        """Have this step's tools in the inventory, and no others. False if the game logged out."""
        if not self.swap or self.held == step.tools:
            return True
        self.held = None
        problem = self._change(step)
        if problem is None:
            self.held = step.tools
            step.use_bank_tab()                 # back to the materials
            return True
        if not f2.in_game():
            return False
        raise UsedUp(problem)

    @staticmethod
    def _change(step):
        if not f2.open_bank(step.work.bank_bgr):
            return 'bank did not open'
        locked, items = f2.locked_slots(), f2.occupied_slots()
        f2.EMPTY_LOCKS.clear()
        f2.EMPTY_LOCKS.update(set(locked) - set(items) - set(step.tools))
        for slot in locked:
            if slot in items and not f2.set_slot_lock(slot, False):
                return f'could not unlock inventory slot {slot}'
        if f2.occupied_slots() and not f2.deposit_all(bank_bgr=step.work.bank_bgr):
            return 'could not empty the inventory'
        problem = step.work.check_tools(step.tools)
        if problem:
            return problem
        have = set()
        for slot, (tab, bank_slot, quantity) in sorted(step.tools.items()):
            problem = f2.take_tool(tab, bank_slot, slot, quantity)
            if problem:
                return problem
            have.add(slot)
            if set(f2.occupied_slots()) - have:
                return (f'{f2.bank_tab_name(tab)}, bank slot {bank_slot} should be one stack (runes), but it filled '
                        'several inventory slots - is another item there?')
        return None


def put_away(work):
    """Bank what's left of a step before the next one starts. False if the game logged out."""
    if not [x for x in f2.occupied_slots() if x not in work.keep]:
        return True
    if not f2.open_bank(work.bank_bgr):
        problem = 'bank did not open'
    elif not f2.deposit_all(keep=work.keep, bank_bgr=work.bank_bgr):
        problem = work.not_emptied()
    else:
        return True
    if not f2.in_game():
        return False
    raise Stop(problem)


def collect_from_ge(bank_bgr):
    """Supplies bought on the Grand Exchange go into the bank. Only an extra: nothing that goes wrong here
    stops the run. False if the game logged out."""
    try:
        ge_collect.collect_to_bank(bank_bgr)
    except pyautogui.FailSafeException:      # the mouse in the top left corner is how you stop it
        raise
    except Exception:
        print(traceback.format_exc(), flush=True)
    return f2.in_game()


def run(steps, tools, settings, log):
    """Returns why it stopped."""
    t_end = time.time() + 60 * 60 * settings['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler.from_settings(settings)
    for each in steps:
        each.work.breaks = long_breaks
    step = steps[0]
    begun = False
    last_made = time.time()                  # when something got made, not counting breaks and waiting for you
    collects_left = COLLECT_TRIES
    check_account = True                     # at the start, and when you may have changed something

    def none_left():
        return 'no step can go on: ' + '; '.join(f'{s.label}: {s.used_up}' for s in steps)

    def step_ends_at():
        return min(step.ends_at or t_end, t_end)

    def show_step():
        """The dashboard shows the current step, and when the whole run ends."""
        f2.PROGRESS.begin(step.target, step_ends_at(), step.work.unit, step.label, run_ends_at=t_end)

    def time_up(reason):
        if begun and step.work.at_bank and not step.work.away and f2.in_game():
            step.work.give_back()
        return reason

    def add_time(seconds):
        """Breaks and waiting for you don't count."""
        nonlocal t_end, last_made
        t_end += seconds
        last_made += seconds
        step.add_time(seconds)

    while True:
        paused = f2.pause_point()            # Ctrl+Shift+P: you take over for a while
        if paused:
            add_time(paused)
            step.work.after_pause()
            check_account = True
        if time.time() >= t_end:
            return time_up('run time reached')
        if f2.real_time_up():
            return time_up(f2.time_up_reason())
        if step.work.at_bank and time.time() - last_made > 60 * NOTHING_MINUTES:
            path = f2._save_unknown_screen('nothing_made')       # logged out again and again, say
            return f'nothing got made for {NOTHING_MINUTES} min, last in {step.label} - see {path}'
        problem = f2.ensure_logged_in()      # logged out / disconnected: get back in
        if problem:
            return problem

        if check_account:
            if not all(s.check_ready() for s in steps):
                continue                     # logged out: the top of the loop logs back in
            check_account = False
        if collects_left:
            collects_left = 0 if collect_from_ge(steps[0].work.bank_bgr) else collects_left - 1
            continue                         # the top of the loop logs back in if needed
        if not begun:
            if step.used_up:
                step = next_step(steps, step)
                if step is None:
                    return none_left()
            step.begin()
            begun = True
            show_step()
        elif step.over():
            following = next_step(steps, step)
            if step.work.away and following in (None, step):     # no need to go back to the bank
                add_time(step.work.take_waited())
                if step.turn_failed:
                    step.used_up = step.used_up or step.problem
                    return none_left()
                step.carry_on()
                show_step()
                continue
            try:
                left = step.leave()
            except travel.NobodyAnswered:
                if step.turn_failed:
                    raise
                add_time(step.work.take_waited())
                f2.say(f'Nobody there to walk to the bank - going on with {step.label} until it runs out')
                step.carry_on(for_good=True)
                show_step()
                continue
            if not left or not put_away(step.work):
                continue                     # logged out: the top of the loop logs back in
            add_time(step.work.take_waited())
            step.end()
            step = next_step(steps, step)
            if step is None:
                return none_left()
            step.begin()
            show_step()

        try:
            made = step.work.trip(log) if tools.fetch(step) and step.arrive() else None
        except UsedUp as why:
            add_time(step.work.take_waited())
            if isinstance(why, ToolGone):
                tools.held = None
            step.not_ready = isinstance(why, WrongSpellbook)
            step.cannot_go_on(str(why), for_good=isinstance(why, (WrongSpellbook, NextItemNoGood)))
            continue
        except (Stop, pyautogui.FailSafeException):      # the mouse in the top left corner is how you stop it
            raise
        except Exception as error:           # a mistake in this step's script: the others may still work
            add_time(step.work.take_waited())
            if not f2.in_game():
                continue
            print(traceback.format_exc(), flush=True)
            path = f2._save_unknown_screen('step_error')
            tools.held = None
            step.cannot_go_on(f'error: {error!r} - see {path}')
            continue
        add_time(step.work.take_waited())
        if made or not step.work.at_bank:
            last_made = time.time()
        if made is None:                     # not done yet, or logged out: the top logs back in
            if not step.work.break_places and long_breaks.short_due() and f2.in_game():
                long_breaks.maybe_short_break()
            continue
        if made:
            step.failed_turns = 0
        log.end_trip()
        f2.PROGRESS.update(step.work.made - step.made_before, step_ends_at(), t_end)
        f2.say(f'{step.label}: {step.work.made - step.made_before}'
               + (f'/{step.target}' if step.target else '') + f' {step.work.unit}')

        # Natural stopping point: end of a trip. Trips to the bank take their breaks themselves.
        if not step.work.break_places:
            add_time(long_breaks.maybe_break())  # run time counts active time only


def main():
    settings = routine_box.ask()             # the settings window
    locked = [set(s['settings'].get('keep_slots', ())) for s in settings['steps']]
    if not settings['swap_tools']:           # a tool locked for one step stays there during the others
        locked = [set().union(*locked)] * len(locked)
    steps = [Step(i, s, keep) for i, (s, keep) in enumerate(zip(settings['steps'], locked), start=1)]
    tools = Tools(settings['swap_tools'])

    print('Startup: start next to the bank, with the banker and the processor highlighted.')
    print(f"Running for {settings['run_hours']} hours")
    print(f"This session's habits: {f2.describe_habits()}")
    for step in steps:
        if step.work.at_bank and step.work.safety_bgr is None:
            print(f'No safety tile set in {step.label}: '
                  f'the script cannot tell if your character wanders off during it.')
    log = f2.start_session_log('routine')
    log.event('settings', detail=f"run_hours={settings['run_hours']} swap_tools={settings['swap_tools']} "
                                 f"steps: {'; '.join(s.label for s in steps)} habits: {f2.describe_habits()}")
    reason = 'finished'
    try:
        reason = run(steps, tools, settings, log)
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
                for step in steps:
                    step.work.before_logout()
                if f2.in_game():
                    f2.logout()
            except Exception as error:
                print(f'Could not log out: {error!r}')
        for step in steps:
            print(f'{step.label}: {step.work.made} {step.work.unit}' + (f' (left out: {step.used_up})' if step.used_up else ''))
        log.close(reason)


if __name__ == '__main__':
    main()
