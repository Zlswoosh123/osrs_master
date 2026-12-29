"""One crafting trip: withdraw, use items on each other step by step, deposit."""
import functions2 as f2
from activity import Activity, Stop, UsedUp

ORDER_TRIES = 3             # withdraws before giving up on items that keep coming out differently
MENU_SECS = 0.7             # the make menu usually opens this soon after using A on B


class Crafting(Activity):
    name = 'Crafting'

    def __init__(self, settings, keep=None):
        super().__init__(settings, settings['bank_color'],
                         settings['keep_slots'] if keep is None else keep)
        self.steps = settings['steps']
        self.per_trip = self.steps[0]['actions']
        self.break_places = {place: weight for place, weight in f2.BREAK_PLACES.items()
                             if settings['banking'] or place.startswith('batch')}
        self.worked = None          # what the inventory looked like before a trip that worked
        self.before = None          # and before this one
        self.chosen = {}            # combine step -> f2.MAKE_MEMORY when its option was last made

    def finish_slot(self, step):
        """Which inventory slot to watch for 'batch finished' (it's processed last)."""
        if self.settings['finish_watch'] == 'last':
            return len(f2.inventory_spots) - 1          # slot 28 (index 27)
        if self.settings['finish_watch'] == 'slot_b':
            return max(step['b'])
        return None

    def make(self, step, number):
        """Wait for the make menu and answer it: space makes what was made last. A step with an option number
        presses that key until the game is sure to remember it (after a login, a pause or
        another activity), and always if the trip has several combine steps."""
        if step['option'] and (len(self.steps) > 1 or self.chosen.get(number) != f2.MAKE_MEMORY[0]):
            f2.answer_make_menu(MENU_SECS, lambda: f2.press_option(step['option']))
        else:
            f2.answer_make_menu(MENU_SECS)

    def run_step(self, step, number, drift):
        """Use slot A on slot B, choose what to make, then wait out the processing like a person.
        Returns 'done', or 'not_started' if the step never got going (even after redos)."""
        f2.ensure_inventory()
        before = f2.inventory_pictures()

        def unused(slots):
            """Which of these slots still hold what was in them at the start."""
            made = f2.changed_slots(before)
            return [x for x in f2.occupied_slots() if x in slots and x not in made]

        def left():
            """How many are still to be made. None for stacks, where every slot changes each time."""
            if len(step['b']) != step['actions'] and len(step['a']) != step['actions']:
                return None
            return len(unused(step['b'] if len(step['b']) == step['actions'] else step['a']))

        if f2.use_item_on_item(step['a'], step['b'], f'step{number}'):
            self.make(step, number)

        def go_on():
            """After a level-up, or when nothing started: do the combine again with what's left. The
            game works through items in inventory order, so the last slots are used up last."""
            a, b = unused(step['a']) or step['a'], unused(step['b']) or step['b']
            if f2.use_item_on_item([max(a)], [max(b)], f'step{number} again'):
                self.make(step, number)

        # The first items of the batch are in the lowest slots of each range: if none of
        # them changes within about two actions, nothing is being made.
        first_slots = [min(step['a']), min(step['a']) + 1,
                       min(step['b']), min(step['b']) + 1, min(step['b']) + 2]
        result = f2.wait_processing(step['actions'] * step['ticks'] * f2.TICK,
                                    drift_bgr=self.bank_bgr if drift else None, resume=go_on,
                                    finish_slot=self.finish_slot(step),
                                    start_slots=first_slots, restart=go_on,
                                    action_secs=step['ticks'] * f2.TICK, left=left,
                                    on_start=lambda: self.break_at('batch start'))
        if result == 'done':
            self.chosen[number] = f2.MAKE_MEMORY[0]
        return result

    def full_trip(self):
        """How many slots a withdraw should fill, or None if the preset doesn't tell (stacks)."""
        used = {x for step in self.steps for x in step['a'] + step['b']} - self.keep
        count = self.per_trip * len(self.settings['bank_slots'])
        return count if count == len(used) else None

    def out_of_order(self):
        """True if the materials aren't where they were on the last trip that worked. A few slots
        may differ: the number on a stack changes every trip."""
        f2.ensure_inventory()
        self.before = f2.inventory_pictures()
        return self.worked is not None and len(f2.changed_slots(self.worked, self.before) - self.keep) > 4

    def withdraw(self):
        """Take the materials out, in the right order. False if the game logged out."""
        for attempt in range(ORDER_TRIES):
            if not self.withdraw_once():
                return False
            if not self.out_of_order():
                return True
            if not f2.in_game():
                return False
            f2.say('The items are in a different order than before - putting them back'
                   + (' and trying again' if attempt < ORDER_TRIES - 1 else ''))
            f2.log_event('wrong_order', attempt + 1)
        path = f2._save_unknown_screen('wrong_order')
        raise UsedUp(f"the bank gives other items than before, or in another order (did something run out "
                     f"or move in the bank?) - see {path}")

    def withdraw_once(self):
        if not f2.open_bank(self.bank_bgr):              # normally already open
            if not f2.in_game():
                return False
            raise Stop('bank did not open')
        # Leftovers (e.g. starting from the login screen after an earlier run, or a
        # trip that ended early): put them back first, like every trip's end does
        leftovers = [x for x in f2.occupied_slots() if x not in self.keep]
        if leftovers:
            f2.say(f'{len(leftovers)} item(s) already in the inventory - depositing first')
            f2.log_event('leftovers', len(leftovers))
            if not f2.deposit_all(keep=self.keep, bank_bgr=self.bank_bgr):
                if not f2.in_game():
                    return False
                raise Stop(self.not_emptied())
        if f2.EXPECTED_ITEMS is None:
            f2.EXPECTED_ITEMS = self.full_trip()         # so the first trip is checked too
        problem = f2.withdraw_and_close(self.settings['bank_slots'], self.bank_bgr,
                                        x_amount=self.per_trip,      # X = items per slot
                                        keep=self.keep)
        if problem:
            if not f2.in_game():
                return False
            raise (UsedUp if f2.only_this_activity(problem) else Stop)(problem)
        return True

    def deposit(self):
        """False if the game logged out."""
        if not f2.open_bank(self.bank_bgr):
            if not f2.in_game():
                return False
            raise Stop('bank did not open')
        if not f2.deposit_all(keep=self.keep, bank_bgr=self.bank_bgr):
            if not f2.in_game():
                return False
            raise Stop(self.not_emptied())
        return True

    def trip(self, log):
        banking = self.settings['banking']
        log.start_trip()
        if banking:
            if not self.withdraw():
                return None
            if self.break_at('withdrawn') and not f2.in_game():
                return None
        if not self.check_safety_tile():
            return None

        trip_ok = True
        for i, step in enumerate(self.steps, start=1):
            if self.run_step(step, i, drift=banking and i == len(self.steps)) == 'not_started':
                # later steps need this one's result, so don't try them: bank and start over
                f2.say(f'Step {i} never started - skipping the rest of this trip')
                trip_ok = False
                break
        if not f2.in_game():
            return None          # logged out: not a failed step, and not a whole batch either
        if trip_ok:
            self.worked = self.before
        self.count_trip(trip_ok, 'a step')

        self.break_at('batch end')
        if banking:
            if not self.deposit():
                return None
            self.break_at('bank')
        return trip_ok
