"""One herb cleaning trip: withdraw grimy herbs, clean them, deposit. Cleaning is either the
Degrime spell (Arceuus spellbook) or clicking every herb."""
import random

import numpy as np

import functions2 as f2
import travel
from activity import Activity, Stop, UsedUp, WrongSpellbook

SPELL_IMAGE = 'degrime.PNG'
CAST_SECS = 8 * f2.TICK                  # the spell takes 8 ticks
MAX_CASTS = 3                            # casts per inventory before giving up
MAX_PASSES = 3                           # the same by hand: times it goes over the herbs left
NOTICE_AFTER = 12                        # clicks before it notices that the herbs stay grimy
# Grimy and clean herbs look alike: across all 14 herbs only 10-13% of a slot's pixels
# change, some by no more than 20 (of 255).
HERB_CHANGE_PIXEL = 15
HERB_CHANGE_SHARE = 0.04


class HerbCleaning(Activity):
    name = 'Herb cleaning'
    unit = 'herbs cleaned'
    break_places = f2.BREAK_PLACES

    def __init__(self, settings, keep=None):
        super().__init__(settings, 'PINK', settings['keep_slots'] if keep is None else keep)
        self.before = None          # the inventory with the grimy herbs
        self.slots = []             # where they are
        self.withdrawn = None       # (inventory_pictures(), slots) just after this trip's withdraw,
        self.worked = None          # and that of the last trip that got cleaned
        self.new_item = False       # the herbs ran out, and the next item moved into the bank slot
        self.by_hand = settings['by_hand']      # click the herbs instead of casting Degrime

    def not_ready(self):
        if self.by_hand:
            return None                         # any spellbook will do
        if not travel.leave_bank():             # the bank covers the spellbook
            return None                         # not known: the first cast will tell
        found = f2.on_arceuus()
        f2.ensure_inventory()
        return None if found else 'not on the Arceuus spellbook'

    def remember_herbs(self):
        """Bank still open, herbs withdrawn: keep a picture to compare with after the cast."""
        self.slots = [x for x in f2.occupied_slots() if x not in self.keep]
        self.before = f2._inventory_shot()[0]
        self.withdrawn = f2.inventory_pictures(), self.slots
        self.new_item = bool(self.worked and self.slots
                             and not f2.same_items(*self.worked, *self.withdrawn))
        if self.new_item:
            f2.say('The next item has moved into the bank slot - trying that one')
            f2.log_event('next_item')

    def still_grimy(self, why):
        """Give up: nothing changed. An item that isn't a herb goes back into the bank."""
        if self.new_item:
            self.give_up(True, f"bank slot {self.settings['bank_slot']} now gives an item that can't be cleaned")
            raise Stop('logged out')                     # trip() just tries again after that
        path = f2._save_unknown_screen('still_grimy')
        raise UsedUp(f'{why} (Herblore level, wrong item?) - see {path}')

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

    def grimy(self):
        """The slots whose herb still looks as it did when the clicking began."""
        changed = f2.changed_slots(self.before, pixel=HERB_CHANGE_PIXEL, share=HERB_CHANGE_SHARE)
        return [x for x in self.slots if x not in changed]

    def steady_picture(self):
        """The inventory once it has stopped changing: just after the bank closes it may still be
        redrawn, and then every herb would look changed."""
        shots = [f2.inventory_pictures()]

        def steady():
            shots.append(f2.inventory_pictures())
            return not f2.changed_slots(shots[-2], shots[-1], pixel=HERB_CHANGE_PIXEL, share=0.01)

        f2.wait_for(steady, timeout=2.0, poll=(0.08, 0.15))
        return shots[-1]

    def no_use(self, clicked):
        """Clicking on makes no sense: nothing gets cleaned, or the game logged out."""
        if clicked == 0 or clicked % NOTICE_AFTER:
            return False
        changed = len(self.slots) - len(self.grimy())        # a few may just be under RuneLite's text
        return changed < clicked / 2 or not f2.in_game()

    def try_two(self):
        """Another item than before: click only two, as it may be food, say. Returns the slots still to
        clean if it's a herb, else gives up."""
        f2.click_slots(self.slots[:2])
        f2.drift_toward_color(self.bank_bgr)
        f2.wait_for(lambda: len(self.grimy()) < len(self.slots), timeout=2.5, poll=(0.2, 0.4))
        if not f2.in_game():
            raise Stop('logged out')                     # trip() just tries again after that
        f2.clear_selection()
        left = self.grimy()
        if len(left) == len(self.slots) or set(self.slots) - set(f2.occupied_slots()):     # nothing, or eaten
            self.still_grimy('not a herb')
        return left

    def clean_by_hand(self):
        """Click the herbs until they are clean, ending with the bank open. Returns how many are.
        It clicks all of them and only then looks which ones it missed: during the clicking, the
        text RuneLite shows at the pointer covers other herbs, which then look changed. (Looking
        before each click skipped whole rows.) The game cleans the others by itself too, a herb
        per 2 ticks, but only once the clicking stops for that long."""
        if not f2.ensure_inventory():
            raise Stop('the inventory did not open')
        self.before = self.steady_picture()
        left = self.slots
        if self.new_item:
            left = self.try_two()
        if self.break_due('batch start'):
            left = self.break_partway()
        for attempt in range(MAX_PASSES):
            if not left:
                break
            f2.click_slots(left, give_up=self.no_use)
            f2.drift_toward_color(self.bank_bgr)         # off the herbs, or the pointer hides some
            f2.wait_for(lambda: not self.grimy(), timeout=2.0, poll=(0.2, 0.4))
            if not f2.in_game():
                raise Stop('logged out')                 # trip() just tries again after that
            f2.clear_selection()                         # or the banker gets the herb
            left = self.grimy()
            if left:
                f2.say(f'Still grimy: {len(left)} of {len(self.slots)} herbs')
                f2.log_event('still_grimy', len(left), f'pass {attempt + 1}')
                f2.hwait(0.6, 0.35, lo=0.3, hi=1.5)
        cleaned = len(self.slots) - len(left)
        if cleaned <= len(self.slots) / 2:
            self.still_grimy(f'{len(left)} of {len(self.slots)} herbs still grimy after clicking them '
                             f'{MAX_PASSES} times')
        if not f2.lapse(typical=6, hi=20):
            f2.hwait(0.45, 0.4, lo=0.2, hi=1.5)
        self.break_at('batch end')
        if not f2.open_bank(self.bank_bgr):
            raise Stop('bank did not open')
        return cleaned

    def break_partway(self):
        """Click some of the herbs, then take the break. Returns the slots that are still grimy
        after it: the game goes on cleaning by itself, unless it logged out."""
        some = random.randint(1, max(1, len(self.slots) - 1))
        f2.click_slots(self.slots, give_up=lambda clicked: clicked >= some)
        self.break_at('batch start')
        if not f2.ensure_inventory():
            raise Stop('the inventory did not open')
        f2.drift_toward_color(self.bank_bgr)             # off the herbs, or the pointer hides some
        f2.clear_selection()
        return self.grimy()

    def clean_by_spell(self):
        """Cast until the herbs are clean, ending with the bank open. Returns how many are."""
        for attempt in range(MAX_CASTS):
            if not f2.cast_spell(SPELL_IMAGE, 'Degrime'):
                if not f2.in_game():
                    raise Stop('logged out')             # trip() just tries again after that
                path = f2._save_unknown_screen('no_degrime')
                problem = self.not_ready()
                if problem:
                    raise WrongSpellbook(f'{problem} - see {path}')
                raise UsedUp(f"Degrime can't be cast: out of runes, or Magic below 70 - see {path}")
            f2.wait_processing(CAST_SECS, drift_bgr=self.bank_bgr, slack=0.8,
                               on_start=lambda: self.break_at('batch start'))
            self.break_at('batch end')
            if not f2.open_bank(self.bank_bgr):
                raise Stop('bank did not open')
            if f2.wait_for(self.herbs_cleaned, timeout=2.0, poll=(0.25, 0.45)):
                return len(self.slots)
            f2.say('The herbs are still grimy - casting again')
            f2.log_event('recast', attempt + 1)
            if attempt < MAX_CASTS - 1:
                f2.close_bank()
                f2.hwait(0.6, 0.35, lo=0.3, hi=1.5)
        self.still_grimy(f'herbs still grimy after {MAX_CASTS} casts')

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
            raise (UsedUp if f2.only_this_activity(problem) else Stop)(problem)
        if self.break_at('withdrawn') and not f2.in_game():
            return None
        if not self.check_safety_tile():
            return None
        self.made += self.clean_by_hand() if self.by_hand else self.clean_by_spell()
        self.worked = self.withdrawn
        self.empty_inventory()
        self.break_at('bank')
        return True
