"""One processing trip: withdraw, use the processor (anvil, range, furnace...)."""
import functions2 as f2
from activity import Activity, Stop, UsedUp

CLOSE_HABIT_RATE = 0.2   # chance of using this session's habit to close the bank (crafting uses 0.8)


class Processing(Activity):
    name = 'Processing'

    def __init__(self, settings, keep=(), take_all=False):
        """take_all: set the bank's quantity to All before withdrawing. Off: use whatever it
        is set to."""
        super().__init__(settings, 'PINK', keep)
        self.take_all = take_all
        self.processor_bgr = getattr(f2, f"{settings['processor_color']}_BGR")
        self.per_trip = settings['actions_per_trip']
        self.bank_stuck = 0

    def process(self):
        s = self.settings
        # Extra habit clicks only when we didn't select an item first: with an item selected,
        # a 2nd click would trigger the processor's own left-click option instead.
        f2.click_object(self.processor_bgr, spam=not s['use_inv_slot'], label='processor')

        f2.jitter_sleep(s['walk_ticks'] * f2.TICK, rel=0.1)  # walk to the processor
        f2.hwait(0.55, 0.4, lo=0.2, hi=2.5)                  # notice the prompt
        f2.press_space()

        # batches end early via the last-slot watch (finish_early)
        return f2.wait_processing(s['actions_per_trip'] * s['ticks_per_action'] * f2.TICK,
                                  drift_bgr=self.bank_bgr, slack=2, resume=self.resume,
                                  finish_slot=len(f2.inventory_spots) - 1 if s['finish_early'] else None,
                                  start_slots=[0, 1, 2, 3], restart=self.resume,
                                  action_secs=s['ticks_per_action'] * f2.TICK)

    def resume(self):
        """After a level-up: use the last inventory item (if needed) on the processor and press space.
        The game works through items in inventory order, so the last slot is still unprocessed."""
        if self.settings['use_inv_slot']:
            f2.select_inv_item([len(f2.inventory_spots) - 1], 'inv (last slot)')   # slot 28
            f2.hwait(0.35, 0.35, lo=0.15, hi=1.2)
        f2.click_object(self.processor_bgr, label='processor (resume)')
        f2.hwait(1.0, 0.3, lo=0.6, hi=2.5)               # already next to it; wait for the prompt
        f2.press_space()

    def withdraw(self):
        """Returns None if banking went fine, otherwise what went wrong."""
        if not f2.open_bank(self.bank_bgr):
            return 'bank did not open'
        if not f2.deposit_all(keep=self.keep):
            return 'could not empty the inventory'
        return f2.withdraw_and_close([self.settings['bank_slot']], self.bank_bgr,
                                     habit_rate=CLOSE_HABIT_RATE, keep=self.keep,
                                     take_all=self.take_all)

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
            raise (UsedUp if f2.ran_out(problem) else Stop)(problem)
        self.bank_stuck = 0
        f2.random_afk_roll(s['break_every'])
        f2.hwait(0.5, 0.4, lo=0.2, hi=2.5)               # between bank and next action

        if s['use_inv_slot']:
            slot = f2.select_inv_item(s['inv_slots'], 'inv')
            f2.say(f'Selected inventory slot {slot}' if slot is not None
                   else 'Could not select an inventory item - the start check will redo it')
            f2.hwait(0.35, 0.35, lo=0.15, hi=1.2)
        ok = self.process() != 'not_started'
        if not ok and not f2.in_game():
            return None
        if not ok:
            f2.say('Processing never started this trip')
        self.count_trip(ok, 'processing')
        return ok
