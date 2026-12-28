"""One herb cleaning trip: withdraw grimy herbs, cast Degrime (Arceuus spellbook), deposit."""
import numpy as np

import functions2 as f2
import travel
from activity import Activity, Stop, UsedUp, WrongSpellbook

SPELL_IMAGE = 'degrime.PNG'
CAST_SECS = 8 * f2.TICK                  # the spell takes 8 ticks
MAX_CASTS = 3                            # casts per inventory before giving up
# Grimy and clean herbs look alike: across all 14 herbs only 10-13% of a slot's pixels
# change, some by no more than 20 (of 255).
HERB_CHANGE_PIXEL = 15
HERB_CHANGE_SHARE = 0.04


class HerbCleaning(Activity):
    name = 'Herb cleaning'
    unit = 'herbs cleaned'

    def __init__(self, settings, keep=None):
        super().__init__(settings, 'PINK', settings['keep_slots'] if keep is None else keep)
        self.before = None          # the inventory with the grimy herbs
        self.slots = []             # where they are

    def not_ready(self):
        if not travel.leave_bank():             # the bank covers the spellbook
            return None                         # not known: the first cast will tell
        found = f2.on_arceuus()
        f2.ensure_inventory()
        return None if found else 'not on the Arceuus spellbook'

    def remember_herbs(self):
        """Bank still open, herbs withdrawn: keep a picture to compare with after the cast."""
        self.slots = [x for x in f2.occupied_slots() if x not in self.keep]
        self.before = f2._inventory_shot()[0]

    def herbs_cleaned(self):
        """True if the herbs look different from when they were withdrawn. The spell cleans
        all of them at once, so most slots must have changed; the slot or two that the
        mouse pointer may cover in one of the pictures can't decide it."""
        now, left, top = f2._inventory_shot()
        diff = np.abs(now.astype(np.int16) - self.before.astype(np.int16)).max(axis=2) > HERB_CHANGE_PIXEL
        changed = 0
        for slot in self.slots:
            x1, x2, y1, y2 = f2.inventory_spots[slot]
            if diff[y1 - top:y2 - top, x1 - left:x2 - left].mean() > HERB_CHANGE_SHARE:
                changed += 1
        return changed > len(self.slots) / 2

    def clean(self):
        """Cast until the herbs are clean, ending with the bank open."""
        for attempt in range(MAX_CASTS):
            if not f2.cast_spell(SPELL_IMAGE, 'Degrime'):
                if not f2.in_game():
                    raise Stop('logged out')             # trip() just tries again after that
                path = f2._save_unknown_screen('no_degrime')
                problem = self.not_ready()
                if problem:
                    raise WrongSpellbook(f'{problem} - see {path}')
                raise UsedUp(f"Degrime can't be cast: out of runes, or Magic below 70 - see {path}")
            f2.wait_processing(CAST_SECS, drift_bgr=self.bank_bgr, slack=0.8)
            f2.random_afk_roll(self.settings['break_every'])
            if not f2.open_bank(self.bank_bgr):
                raise Stop('bank did not open')
            if f2.wait_for(self.herbs_cleaned, timeout=2.0, poll=(0.25, 0.45)):
                return
            f2.say('The herbs are still grimy - casting again')
            f2.log_event('recast', attempt + 1)
            if attempt < MAX_CASTS - 1:
                f2.close_bank()
                f2.hwait(0.6, 0.35, lo=0.3, hi=1.5)
        path = f2._save_unknown_screen('still_grimy')
        raise UsedUp(f'herbs still grimy after {MAX_CASTS} casts (Herblore level, wrong item?) - see {path}')

    def empty_inventory(self):
        """Bank open: deposit everything but the locked slots."""
        if not f2.deposit_all(keep=self.keep, bank_bgr=self.bank_bgr):
            raise Stop(self.not_emptied())

    def trip(self, log):
        log.start_trip()
        try:
            return self.do_trip()
        except Stop:
            if not f2.in_game():        # it was a logout
                return None
            raise

    def do_trip(self):
        if not f2.open_bank(self.bank_bgr):              # normally already open
            raise Stop('bank did not open')
        if [x for x in f2.occupied_slots() if x not in self.keep]:
            f2.say('Items already in the inventory - depositing first')
            self.empty_inventory()
        problem = f2.withdraw_and_close([self.settings['bank_slot']], self.bank_bgr, keep=self.keep,
                                        before_close=self.remember_herbs)
        if problem:
            raise (UsedUp if f2.ran_out(problem) else Stop)(problem)
        if not self.check_safety_tile():
            return None
        self.clean()
        self.made += len(self.slots)
        self.empty_inventory()
        return True
