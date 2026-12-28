"""
Go through several crafting and processing presets in one run, at one bank.

Each step is a preset saved in AIO_Crafting or AIO_Processing, the bank tab its materials are
in, and how long to do it (minutes, an amount, or until the materials run out). The steps
repeat in order until the run time is up. When a step runs out of materials, or won't start
3 trips in a row, the next one goes on; if it fails again on its next turn it's left out.

Tools: a step whose preset has locked slots (a knife, say) can name the place of its tool in
the bank. The script then takes the tool out and locks it when that step starts, and unlocks
and banks it when the next step doesn't use it. Without such a place, a tool you locked
yourself stays in the inventory during all steps.

Start at the bank with everything highlighted that the presets need.
"""
import random
import time

import functions2 as f2
import routine_box
import runtime_vars as v
from activity import Stop, UsedUp
from crafting_activity import Crafting
from processing_activity import Processing
from ui_common import parse_count


class Step:
    MAX_FAILED_TURNS = 2                # once can be a click that didn't take

    def __init__(self, number, settings, keep):
        self.label = f"step {number}, {settings['preset']}"
        self.settings = settings
        self.tab = settings['tab']
        self.tools = settings['tools']  # {inventory slot: (bank tab, bank slot)}
        if settings['kind'] == 'Crafting':
            self.work = Crafting(settings['settings'], keep=keep)
        else:
            self.work = Processing(settings['settings'], keep=keep)
        self.expected_items = None      # how many slots a withdraw fills, learned on its first trip
        self.failed_turns = 0           # in a row, without anything made in between
        self.used_up = None             # why it's left out from now on
        self.new_limits()

    def new_limits(self):
        self.turn_failed = False
        minutes, count = self.settings['minutes'], self.settings['count']
        self.ends_at = time.time() + 60 * random.uniform(*minutes) if minutes else None
        self.made_before = self.work.made
        self.target = parse_count(count, self.label) if count else None

    def begin(self):
        """Its turn starts: from here on the bank and the settings are this step's. (Walking to
        another place would go here.)"""
        self.new_limits()
        f2.use_bank_tab(self.tab, self.expected_items)
        f2.MAKE_MEMORY[0] += 1          # another step may have made something else since
        s = self.work.settings
        f2.set_ge_color(s['ge_color'])
        zoom = s['camera_zoom']
        if zoom is not None and zoom != f2.CAMERA_ZOOM:
            f2.CAMERA_ZOOM = zoom
            if f2.in_game():
                f2.reset_camera()
        ends = [f'{(self.ends_at - time.time()) / 60:.0f} min'] if self.ends_at else []
        ends += [f'{self.target} made'] if self.target else []
        f2.say(f"=== Now {self.label}, {f2.bank_tab_name(self.tab)}, until {' or '.join(ends) or 'it runs out'} ===")
        f2.log_event('routine_step', self.label, f"{f2.bank_tab_name(self.tab)}, until {' or '.join(ends) or 'used up'}")

    def end(self):
        # it never started: maybe only half the materials came along, so learn that anew
        self.expected_items = None if self.work.failed else f2.EXPECTED_ITEMS
        self.work.failed = 0
        made = self.work.made - self.made_before
        f2.say(f'=== Done with {self.label}: {made} made ===')
        f2.log_event('routine_step_end', made, self.label)

    def cannot_go_on(self, why):
        self.turn_failed = True
        self.failed_turns += 1
        if self.failed_turns >= self.MAX_FAILED_TURNS:
            self.used_up = why
            f2.PROGRESS.left_out.append(self.label)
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
            f2.use_bank_tab(step.tab, step.expected_items)      # back to the materials
            return True
        if not f2.in_game():
            return False
        raise UsedUp(problem)

    @staticmethod
    def _change(step):
        if not f2.open_bank(step.work.bank_bgr):
            return 'bank did not open'
        for slot in f2.locked_slots():
            if not f2.set_slot_lock(slot, False):
                return f'could not unlock inventory slot {slot}'
        if f2.occupied_slots() and not f2.deposit_all():
            return 'could not empty the inventory'
        for slot, (tab, bank_slot) in sorted(step.tools.items()):
            problem = f2.take_tool(tab, bank_slot, slot)
            if problem:
                return problem
        return None


def put_away(work):
    """Bank what's left of a step before the next one starts. False if the game logged out."""
    if not [x for x in f2.occupied_slots() if x not in work.keep]:
        return True
    if not f2.open_bank(work.bank_bgr):
        problem = 'bank did not open'
    elif not f2.deposit_all(keep=work.keep):
        problem = work.not_emptied()
    else:
        return True
    if not f2.in_game():
        return False
    raise Stop(problem)


def run(steps, tools, settings, log):
    """Returns why it stopped."""
    t_end = time.time() + 60 * 60 * settings['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler(settings['long_break_every'], settings['long_break_length'])
    step = steps[0]
    begun = False

    def step_ends_at():
        return min(step.ends_at or t_end, t_end)

    def show_step():
        """The dashboard shows the current step, and when the whole run ends."""
        f2.PROGRESS.begin(step.target, step_ends_at(), step=step.label, run_ends_at=t_end)

    while True:
        paused = f2.pause_point()            # Ctrl+Shift+P: you take over for a while
        t_end += paused
        step.add_time(paused)
        if time.time() >= t_end:
            return 'run time reached'
        if f2.real_time_up():
            return f'real-time limit ({f2.MAX_REAL_HOURS}h incl. breaks) reached'
        problem = f2.ensure_logged_in()      # logged out / disconnected: get back in
        if problem:
            return problem

        if not begun:
            step.begin()
            begun = True
            show_step()
        elif step.over():
            if not put_away(step.work):
                continue                     # logged out: the top of the loop logs back in
            step.end()
            step = next_step(steps, step)
            if step is None:
                return 'no step can go on: ' + '; '.join(f'{s.label}: {s.used_up}' for s in steps)
            step.begin()
            show_step()

        try:
            made = step.work.trip(log) if tools.fetch(step) else None
        except UsedUp as why:
            step.cannot_go_on(str(why))
            continue
        if made is None:
            continue                         # logged out: the top of the loop logs back in
        if made:
            step.failed_turns = 0
        log.end_trip()
        f2.PROGRESS.update(step.work.made - step.made_before, step_ends_at(), t_end)
        f2.say(f'{step.label}: {step.work.made - step.made_before}'
               + (f'/{step.target}' if step.target else '') + ' made')

        # Natural stopping point: end of a trip
        rest = long_breaks.maybe_break()     # run time counts active time only
        t_end += rest
        step.add_time(rest)
        if v.breaks:
            f2.random_afk_roll(step.work.settings['break_every'])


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
        if step.work.safety_bgr is None:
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
        for step in steps:
            print(f'{step.label}: {step.work.made} made' + (f' (left out: {step.used_up})' if step.used_up else ''))
        log.close(reason)


if __name__ == '__main__':
    main()
