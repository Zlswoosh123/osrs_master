"""
What the activities (crafting_activity.py, processing_activity.py, herb_activity.py,
gathering_activity.py, fruit_activity.py, alch_activity.py, teleport_activity.py) have in common. An activity knows how to do one trip: AIO_Crafting.py,
AIO_Processing.py, herb_clean.py and AIO_Gathering.py repeat one of them, routine.py goes
through several.

    begin()     its turn starts (again)
    trip(log)   do one trip, bank to bank. True: made. False: the batch never started.
                None: not done yet, just call it again (the game logged out: log back in first).
                Raises Stop when it can't go on.
    finish()    its turn is over and it is still at its spot
    breaks      the run's f2.BreakScheduler, set by the script that runs it. trip() takes the breaks,
                at the places in break_places. No places: the script takes them between trips.
    made        items / actions done so far
    per_trip    how many one trip makes
"""
import time

import functions2 as f2


class Stop(Exception):
    """Why the activity can't go on."""


class UsedUp(Stop):
    """Only this activity can't go on (out of materials, or it never starts): others still can."""


class ToolGone(UsedUp):
    """A tool or bait that stays in the inventory is gone: it has to come out of the bank again."""


class WrongSpellbook(UsedUp):
    """Its spell isn't in the spellbook the account is on: trying again won't help."""


class NextItemNoGood(UsedUp):
    """The material ran out and the item that moved into its bank slot can't be used: trying again
    won't help."""


class Activity:
    name = ''
    unit = 'made'
    per_trip = 0
    tab = None                  # the bank tab its materials are in, set by routine.py
    at_bank = True              # False: it has its own spot, away from the bank
    away = False                # at_bank, but it teleported away: give_back() gets it back
    break_places = {}           # see f2.BREAK_PLACES
    MAX_FAILED = 3              # trips in a row where nothing got made

    def __init__(self, settings, bank_color, keep):
        self.settings = settings
        self.bank_color = bank_color
        self.bank_bgr = getattr(f2, f'{bank_color}_BGR')
        self.keep = set(keep)       # locked slots (knife, chisel): stay in the inventory
        safety = settings.get('safety_color')
        self.safety_bgr = getattr(f2, f'{safety}_BGR') if safety else None
        self.made = 0
        self.failed = 0
        self.waited = 0.0           # seconds spent waiting for you, or on long breaks
        self.breaks = None

    def begin(self):
        pass

    def finish(self):
        pass

    def before_logout(self):
        """The run is over: get to where logging out works."""

    def give_back(self):
        """Its turn in a routine is over, still at the bank: undo what banking the inventory wouldn't
        (a weapon it changed). False if the game logged out."""
        return True

    def check_tools(self, tools):
        """Bank open, before its tools ({inventory slot: (bank tab, bank slot, quantity)}) are taken out.
        May change where they are. Returns None, or what's wrong."""
        return None

    def not_ready(self):
        """Something about the account that makes this activity impossible, or None. Checked when a
        run starts and after a pause, with the bank closed."""
        return None

    def after_pause(self):
        """You had the game for a while and may have changed things."""

    def take_waited(self):
        """Seconds spent waiting for you, or on long breaks, since the last call: they don't
        count as run time."""
        waited, self.waited = self.waited, 0.0
        return waited

    def break_due(self, place):
        return self.breaks is not None and self.breaks.due_at(place, self.break_places)

    def break_at(self, place):
        """trip() calls this at each of its break_places. True if it took a break there: the bank
        may be closed now, and the game logged out."""
        if not self.break_due(place):
            return False
        start = time.time()
        self.waited += self.breaks.break_at(place)
        return time.time() - start > 1

    def check_safety_tile(self):
        """Once per trip, with the bank closed (the bank window covers the tile).
        False if the game logged out."""
        if self.safety_bgr is not None and not f2.safety_tile_ok(self.safety_bgr):
            if not f2.in_game():
                return False
            raise Stop('safety tile missing (moved away?)')
        return True

    def count_trip(self, ok, what, made=None):
        """made: how many this trip made, if not per_trip."""
        self.failed = 0 if ok else self.failed + 1
        if self.failed >= self.MAX_FAILED:
            banked = (f' (the locked item in slot(s) {sorted(f2.UNLOCKED)} went into the bank, because the preset has no '
                      f'Locked slot there - was it the tool for this?)') if f2.UNLOCKED else ''
            raise UsedUp(f'{self.MAX_FAILED} trips in a row where {what} never started{banked}')
        if ok:
            self.made += self.per_trip if made is None else made

    def give_up(self, new_item, why):
        """Nothing got made of the last few materials, or of the item that took their place in the
        bank: put it back and stop, instead of trying it over and over."""
        path = f2._save_unknown_screen('cannot_use')
        if f2.open_bank(self.bank_bgr):
            f2.deposit_all(keep=self.keep, bank_bgr=self.bank_bgr)
        if not f2.in_game():
            return                          # trip() just tries again after that
        raise (NextItemNoGood if new_item else UsedUp)(f'out of supplies: {why} - see {path}')

    @staticmethod
    def nothing_made(before, n):
        """After a batch of n: True if the inventory still looks as it did before (one or two slots
        can be a selected item)."""
        return n > 2 and len(f2.changed_slots(before)) <= 2

    def not_emptied(self):
        """Why the run stops when deposit-all leaves items behind."""
        left = [x for x in f2.occupied_slots() if x not in self.keep]
        return (f'could not empty the inventory: slot(s) {left} stay full '
                f'(locked? add them to Locked slots)')
