"""
What a bank activity (crafting_activity.py, processing_activity.py) has in common. An activity
knows how to do one trip: AIO_Crafting.py and AIO_Processing.py repeat one of them, routine.py
goes through several.

    trip(log)   do one trip, bank to bank. True: made. False: the batch never started.
                None: the game logged out, just call it again once logged back in.
                Raises Stop when it can't go on.
    made        items / actions done so far
    per_trip    how many one trip makes
"""
import functions2 as f2


class Stop(Exception):
    """Why the activity can't go on."""


class UsedUp(Stop):
    """Only this activity can't go on (out of materials, or it never starts): others still can."""


class Activity:
    name = ''
    per_trip = 0
    MAX_FAILED = 3              # trips in a row where nothing got made

    def __init__(self, settings, bank_color, keep):
        self.settings = settings
        self.bank_color = bank_color
        self.bank_bgr = getattr(f2, f'{bank_color}_BGR')
        self.keep = set(keep)       # locked slots (knife, chisel): stay in the inventory
        safety = settings['safety_color']
        self.safety_bgr = getattr(f2, f'{safety}_BGR') if safety else None
        self.made = 0
        self.failed = 0

    def check_safety_tile(self):
        """Once per trip, with the bank closed (the bank window covers the tile).
        False if the game logged out."""
        if self.safety_bgr is not None and not f2.safety_tile_ok(self.safety_bgr):
            if not f2.in_game():
                return False
            raise Stop('safety tile missing (moved away?)')
        return True

    def count_trip(self, ok, what):
        self.failed = 0 if ok else self.failed + 1
        if self.failed >= self.MAX_FAILED:
            raise UsedUp(f'{self.MAX_FAILED} trips in a row where {what} never started')
        if ok:
            self.made += self.per_trip

    def not_emptied(self):
        """Why the run stops when deposit-all leaves items behind."""
        left = [x for x in f2.occupied_slots() if x not in self.keep]
        return (f'could not empty the inventory: slot(s) {left} stay full '
                f'(locked? add them to Locked slots)')
