"""One processing trip: withdraw, use the processor (anvil, range, furnace...)."""
import functions2 as f2
from activity import Activity, Stop, UsedUp

CLOSE_HABIT_RATE = 0.2   # chance of using this session's habit to close the bank (crafting uses 0.8)


class Processing(Activity):
    name = 'Processing'
    break_places = f2.BREAK_PLACES

    def __init__(self, settings, keep=()):
        super().__init__(settings, 'PINK', keep)
        self.processor_bgr = getattr(f2, f"{settings['processor_color']}_BGR")
        self.per_trip = settings['actions_per_trip']
        self.bank_stuck = 0
        self.before = None          # the inventory before processing: this trip's,
        self.worked = None          # and that of the last trip that got made, with its slots
        self.actions = self.per_trip            # how many this trip makes

    def materials(self):
        """Inventory slots that still hold a material (not a locked tool, not made yet)."""
        made = f2.changed_slots(self.before)
        return [x for x in f2.occupied_slots() if x not in self.keep and x not in made]

    def left(self):
        """How many are still to be made, or None if it takes several materials for one."""
        return len(self.materials()) if len(self.slots) == self.actions else None

    def process(self):
        s = self.settings
        # Extra habit clicks only when we didn't select an item first: with an item selected,
        # a 2nd click would trigger the processor's own left-click option instead.
        f2.click_object(self.processor_bgr, spam=not s['use_inv_slot'], label='processor')

        f2.answer_make_menu(s['walk_ticks'] * f2.TICK)       # it opens after the walk to the processor

        # batches end early via the last-slot watch (finish_early)
        last = self.slots[-1]
        return f2.wait_processing(self.actions * s['ticks_per_action'] * f2.TICK,
                                  drift_bgr=self.bank_bgr, slack=2, resume=self.resume,
                                  finish_slot=last if s['finish_early'] else None,
                                  start_slots=[0, 1, 2, 3], restart=self.resume,
                                  action_secs=s['ticks_per_action'] * f2.TICK, left=self.left,
                                  on_start=lambda: self.break_at('batch start'))

    def resume(self):
        """After a level-up: use the last material left (if needed) on the processor and press space.
        The game works through items in inventory order, so the last one is still unprocessed."""
        if self.settings['use_inv_slot']:
            slot = (self.materials() or self.slots)[-1]
            f2.select_inv_item([slot], 'inv (last item)')
            f2.hwait(0.35, 0.35, lo=0.15, hi=1.2)
        f2.click_object(self.processor_bgr, label='processor (resume)')
        f2.answer_make_menu(0.7)                         # already next to it

    def other_item(self):
        """True if this trip's items look different from those of the last trip that worked.
        When a stack runs out, the next item in the bank can move into its place."""
        return self.worked is not None and not f2.same_items(*self.worked, self.before, self.slots)

    def count_actions(self):
        """How many can be made of what's in the inventory: fewer than usual with the last materials."""
        room = len(f2.inventory_spots) - len(self.keep)
        each = max(1, room // self.per_trip)                # materials for one
        if len(self.slots) >= each * self.per_trip or not (f2.SHORT or len(self.slots) > 1):
            return self.per_trip                            # (one slot: a stack, or no way to tell)
        return max(1, len(self.slots) // each)

    def withdraw(self):
        """Returns None if banking went fine, otherwise what went wrong."""
        if not f2.open_bank(self.bank_bgr):
            return 'bank did not open'
        if not f2.deposit_all(keep=self.keep, bank_bgr=self.bank_bgr):
            return 'could not empty the inventory'
        if self.break_at('bank') and not f2.open_bank(self.bank_bgr):
            return 'bank did not open'
        return f2.withdraw_and_close([self.settings['bank_slot']], self.bank_bgr,
                                     habit_rate=CLOSE_HABIT_RATE, keep=self.keep)

    def trip(self, log):
        s = self.settings
        # Before banking: the bank is closed here, so the tile is visible
        if not self.check_safety_tile():
            return None
        log.start_trip()
        problem = self.withdraw()
        if problem and not f2.in_game():
            return None
        if problem == 'bank did not open':
            self.bank_stuck += 1
            if self.bank_stuck > 6:
                raise Stop(problem)
            return None                                  # try again
        if problem:                                      # out of materials / can't empty
            raise (UsedUp if f2.only_this_activity(problem) else Stop)(problem)
        self.bank_stuck = 0
        if self.break_at('withdrawn') and not f2.in_game():
            return None
        f2.hwait(0.5, 0.4, lo=0.2, hi=2.5)               # between bank and next action

        f2.ensure_inventory()                            # closed after a login: no items to watch
        self.before = f2.inventory_pictures()
        self.slots = ([x for x in f2.occupied_slots() if x not in self.keep]
                      or [len(f2.inventory_spots) - 1])
        self.actions = self.count_actions()
        new_item = self.other_item()
        if new_item:
            f2.say('The next item has moved into the bank slot - trying that one')
            f2.log_event('next_item')
        if s['use_inv_slot']:
            slot = f2.select_inv_item([x for x in s['inv_slots'] if x in self.slots] or self.slots, 'inv')
            f2.say(f'Selected inventory slot {slot}' if slot is not None
                   else 'Could not select an inventory item - the start check will redo it')
            f2.hwait(0.35, 0.35, lo=0.15, hi=1.2)
        ok = self.process() != 'not_started'
        if not f2.in_game():
            return None          # logged out: not a failed trip, and not a whole batch either
        if ok and new_item and self.nothing_made(self.before, len(self.slots)):
            ok = False
        if not ok:
            f2.say('Processing never started this trip')
            if new_item or f2.SHORT:
                return self.give_up(new_item, f"bank slot {s['bank_slot']} now gives an item that can't be processed"
                                    if new_item else f'nothing can be made of the last {len(self.slots)} items')
        else:
            self.worked = self.before, self.slots
        self.count_trip(ok, 'processing', self.actions)
        self.break_at('batch end')
        return ok
