"""One fruit basket trip: withdraw 20 fruit and 8 baskets, fill 4 by clicking them, fetch 20 more fruit, fill
the other 4, deposit.

A click on a basket puts 5 fruit in it at once, so a trip is short and all clicking. A person doesn't
keep that up: besides the usual breaks there are AFK moments, in the middle of a trip too."""
import random
import time

import bot_run as b
import functions2 as f2
import travel
from activity import Activity, Stop, UsedUp

BASKET_IMAGE = 'basket.png'         # an empty basket in the inventory
PER_BASKET = 5
FRUIT_AT_ONCE = 20                  # the amount for Withdraw-X: 4 baskets' worth. 8 slots are left for baskets
ROUNDS = 2                          # times it fetches fruit per trip: the second time for the other 4
MAX_PASSES = 4                      # times it goes over the baskets that didn't fill
OTHER_BASKETS_CHANCE = 0.2          # share of trips where it doesn't fill the first ones in its order
# What the hand does during an AFK moment
AFK_MOODS = {'away': 45, 'still': 30, 'fidget': 15, 'wander': 10}
# Where in a trip they happen. Each is planned for one of these places.
# (the same four places as f2.BREAK_PLACES, where the usual breaks fall)
AFK_PLACES = {'before withdrawing': 3, 'before filling': 2, 'between two baskets': 2, 'before banking': 3}


BREAK_AT = {'before withdrawing': 'bank', 'before filling': 'withdrawn',
            'between two baskets': 'batch start', 'before banking': 'batch end'}


class AfkMoments:
    """Stop playing for a bit, every so many minutes, at any point of a trip.
    every: (low, high) minutes or None = off. length: (low, high) seconds."""

    def __init__(self, every, length):
        self.every, self.length = every, length
        self.plan()

    def plan(self):
        if self.every:
            lo, hi = self.every
            self.at = time.time() + 60 * f2.human_wait((lo * hi) ** 0.5, 0.45, lo=lo, hi=hi, mood=False)
            self.place = random.choices(list(AFK_PLACES), weights=list(AFK_PLACES.values()))[0]

    def maybe(self, place):
        """Call at each of AFK_PLACES. True if it was away."""
        if not self.every or time.time() < self.at or place != self.place or f2.real_minutes_left() < 2:
            return False
        lo, hi = self.length
        secs = f2.human_wait((lo * hi) ** 0.5, 0.55, lo=lo, hi=hi, mood=False)
        mood = random.choices(list(AFK_MOODS), weights=list(AFK_MOODS.values()))[0]
        f2.say(f'AFK {place} for {secs:.0f}s ({mood})')
        f2.log_event('afk', round(secs), place)
        if mood == 'away':
            f2._move_off_client()
        f2.idle_wait(secs, mode=mood)
        if mood == 'away':
            f2._wander()                    # back to the game
        self.plan()
        return True


class FruitBaskets(Activity):
    name = 'Fruit baskets'
    unit = 'baskets filled'
    break_places = f2.BREAK_PLACES
    empty = ()                  # inventory slots of the baskets that the last fill() left empty

    def __init__(self, settings, keep=None):
        super().__init__(settings, 'PINK', settings['keep_slots'] if keep is None else keep)
        self.afk = AfkMoments(settings['afk_every'], settings['afk_length'])

    def begin(self):
        self.afk.plan()                                 # not one that came due during another step

    def take_off(self, place):
        """Call at each of AFK_PLACES: takes the break or the AFK moment that is due there. True if it did."""
        if self.break_at(BREAK_AT[place]):
            self.afk.plan()
            if not f2.in_game():
                raise Stop('logged out')                # trip() just tries again after that
            return True
        return self.afk.maybe(place)

    def pause(self, place):
        """Between two parts of a trip: a break or an AFK moment if one is due, else the time to react."""
        if not self.take_off(place):
            b.react()

    def items(self):
        return b.items(self.keep)

    def withdraw(self):
        """Bank open, inventory empty. Fruit first: the baskets then fill the 8 slots that are left."""
        s = self.settings
        baskets = len(f2.inventory_spots) - len(self.keep) - FRUIT_AT_ONCE
        f2.EXPECTED_ITEMS = len(f2.inventory_spots) - len(self.keep)        # always a full inventory
        for attempt in range(2):
            problem = f2.withdraw_and_close(
                [s['fruit_slot'], s['basket_slot']], self.bank_bgr, x_amount=FRUIT_AT_ONCE, keep=self.keep,
                uses={s['fruit_slot']: baskets * PER_BASKET, s['basket_slot']: baskets})
            if not problem:
                return
            if not f2.ran_out(problem):
                raise (UsedUp if f2.only_this_activity(problem) else Stop)(problem)
            if attempt == 0:                # with this many trips, clicks that don't take do add up
                f2.say('Looking once more whether it really ran out')
                f2.log_event('ran_out_recheck')
                f2.NEED_WITHDRAW_X[0] = True            # or X isn't 20 after all
                if not f2.open_bank(self.bank_bgr):
                    raise Stop('bank did not open')
                if self.items():
                    self.empty_inventory()
        raise UsedUp(problem)

    def withdraw_more_fruit(self):
        """Bank open, full and empty baskets in the inventory: 20 more fruit in the slots that are free.
        False if there is none left. The next trip then finds out what to do about that."""
        s = self.settings
        f2.EXPECTED_ITEMS = FRUIT_AT_ONCE
        baskets = len(f2.inventory_spots) - len(self.keep) - FRUIT_AT_ONCE
        problem = f2.withdraw_and_close(
            [s['fruit_slot']], self.bank_bgr, x_amount=FRUIT_AT_ONCE, keep=self.keep | set(f2.occupied_slots()),
            uses={s['fruit_slot']: baskets * PER_BASKET, s['basket_slot']: baskets})
        if problem and not f2.ran_out(problem):
            raise (UsedUp if f2.only_this_activity(problem) else Stop)(problem)
        return not problem

    def choose(self, baskets, n):
        """Which n of the empty baskets to click, in this session's order through the inventory."""
        order = [x for x in f2.DROP_ORDERS[f2._DROP_HABIT] if x in baskets]
        start = random.randint(0, len(order) - n) if random.random() < OTHER_BASKETS_CHANCE else 0
        return order[start:start + n]

    def fill(self, had=()):
        """Click baskets until the fruit is used up. Returns how many got filled; self.empty says which
        didn't. had: the second time in a trip, the slots that were taken before the fruit came."""
        if not f2.ensure_inventory():
            raise Stop('the inventory did not open')
        # Only what looks like a basket gets clicked: a click on fruit eats it. Full baskets look much like
        # empty ones, so the second time it takes the ones it knows are empty.
        baskets = [x for x in f2.find_item_slots([BASKET_IMAGE])
                   if x not in self.keep and (not had or x in self.empty)]
        at_first = len(self.items())
        fruit = len([x for x in self.items() if x not in had and x not in baskets])
        fills = min(fruit // PER_BASKET, len(baskets))
        self.empty = []
        if not fills and had and f2.in_game():
            return 0                                    # bank the baskets of this trip first
        if not fills:
            if not f2.in_game():
                raise Stop('logged out')                # trip() just tries again after that
            path = f2._save_unknown_screen('no_baskets')
            raise UsedUp(f'nothing to fill: {len(baskets)} empty baskets and {fruit} other items in the '
                         f'inventory (out of supplies, or wrong bank slots?) - see {path}')
        if fruit != FRUIT_AT_ONCE:
            f2.NEED_WITHDRAW_X[0] = True                # X may be on another amount: set it again
        before = f2.inventory_pictures()

        def filled():
            return max(0, at_first - len(self.items())) // PER_BASKET

        done, clicked = 0, set()
        for attempt in range(MAX_PASSES):
            changed = f2.changed_slots(before)
            empty = [x for x in baskets if x not in changed]
            for i, slot in enumerate(self.choose(empty, min(fills - done, len(empty)))):
                if i:
                    if not self.take_off('between two baskets'):
                        f2.hwait(0.12 if f2.attention() == 'focused' else 0.3, 0.5, lo=0.04, hi=2.0)
                    elif not f2.ensure_inventory():     # it is closed after logging in again
                        raise Stop('the inventory did not open')
                f2.move_mouse(*f2.inventory_spots[slot], click=True, min_wait=.08, max_wait=.25)
                clicked.add(slot)
            f2.drift_toward_color(self.bank_bgr)        # off the baskets, or the pointer hides one
            f2.wait_for(lambda: filled() >= fills, timeout=2.0, poll=(0.2, 0.4))
            if not f2.in_game():
                raise Stop('logged out')
            done = min(filled(), fills)
            if done == fills:
                if fruit == FRUIT_AT_ONCE:              # else there is no more where that came from
                    changed = f2.changed_slots(before)
                    self.empty = [x for x in baskets if x not in changed]
                    if len(self.empty) > len(baskets) - done:       # the pointer hides a full one
                        self.empty = [x for x in baskets if x not in clicked]
                return done
            f2.say(f'{done} of {fills} baskets filled')
            f2.log_event('not_filled', fills - done, f'pass {attempt + 1}')
            f2.hwait(0.6, 0.35, lo=0.3, hi=1.5)
        if not done:
            path = f2._save_unknown_screen('not_filled')
            raise UsedUp(f'clicking the baskets does not fill them (out of fruit? else: is Fill their left-click option?) - see {path}')
        return done

    def trip(self, log):
        log.start_trip()
        try:
            return self.do_trip()
        except Stop:
            if not f2.in_game():                        # it was a logout
                return None
            raise

    def empty_inventory(self):
        if not f2.deposit_all(keep=self.keep, bank_bgr=self.bank_bgr):
            raise Stop(self.not_emptied())

    def do_trip(self):
        if not f2.open_bank(self.bank_bgr):             # normally already open
            raise Stop('bank did not open')
        if self.items():
            f2.say('Items already in the inventory - depositing first')
            self.empty_inventory()
        had = set()
        for _ in range(ROUNDS):
            self.pause('before withdrawing')
            if not had:
                self.withdraw()
            elif not self.withdraw_more_fruit():
                break
            if not travel.leave_bank():                 # closing it can fail: a click there deposits
                raise Stop('the bank did not close')
            if not self.check_safety_tile():
                return None
            self.pause('before filling')
            self.made += self.fill(had)
            self.pause('before banking')
            if not f2.open_bank(self.bank_bgr):
                raise Stop('bank did not open')
            if not self.empty:
                break
            had = set(f2.occupied_slots())
        if not f2.open_bank(self.bank_bgr):             # closed if there was no more fruit
            raise Stop('bank did not open')
        self.empty_inventory()
        return True
