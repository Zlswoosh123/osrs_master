"""High or low alch from the bank, for routine.py and AIO_Magic.py: take one item out as notes, put it
right under the spell, alch until it's used up, go on with the next item. With a teleport in between
there's no going back to the bank: take_everything() gets it all at once.

The items are a list of bank slots, done in that order. An item that's used up either leaves a
placeholder, and the next slot is next, or it doesn't, and the next item moves up into its slot.
Either way the script takes the first slot of the list that holds something.

The coins go to the bank with the rest. If the bank has none yet, the game puts them into the tab
that is open, maybe among the items to alch; the script then tries them and leaves them alone.

The runes are the step's locked tools, which routine.Tools takes out and puts back. A fire staff
has to be worn, so that one is done here: it comes out of the bank if it's there (else it is worn
already) and is wielded. A weapon that comes off for it stays in the inventory, in a locked slot,
and goes back on when the step ends."""
import random
import time

import functions2 as f2
import travel
from activity import Activity, NextItemNoGood, Stop, ToolGone, UsedUp, WrongSpellbook
from alching import LAPSE_CHANCE, MAX_FAILS, MAX_UNCHANGED, Caster

CASTS_PER_TRIP = (15, 30)       # then the routine looks at the time and the breaks
EMPTY_LOADS = 3                 # items in a row that were gone before the first cast


class Alching(Activity):
    name = 'Alching'
    unit = 'casts'                                      # no break_places: breaks come between trips

    def __init__(self, settings, keep=None):
        super().__init__(settings, 'PINK', settings['keep_slots'] if keep is None else keep)
        self.caster = Caster(settings['spell'], item_warning=settings['item_warning'])
        self.most = None                # casts in all, if there's a limit
        self.ready = False              # staff on, spell can be cast
        self.loaded = False             # an item is in the inventory
        self.slot = None                # the bank slot it came from
        self.left = None                # how many are left of it, if the number can be read
        self.item_casts = 0             # casts on it
        self.item_view = None           # the inventory with it, and where it was
        self.empty_loads = 0
        self.no_good = {}               # {bank slot: (inventory pictures, slot)} that can't be alched
        self.last_done = 0.0
        self.old_weapon = None          # (inventory pictures, slot): came off for the staff
        self.had_placeholders = None    # how the bank's switch was

    def begin(self):
        self.ready = self.loaded = False                # everything is in the bank

    def after_pause(self):
        self.ready = self.loaded = False                # it goes back into the bank and comes out again

    def not_ready(self):
        if not travel.leave_bank():                     # the bank covers the spellbook
            return None                                 # not known: the first cast will tell
        found = f2.on_arceuus()
        f2.ensure_inventory()
        return 'not on the standard spellbook' if found else None

    def check_tools(self, tools):
        """The runes come out as a whole stack and the staff as one item, so see which is which."""
        staff = self.settings['staff']
        if not staff or not tools:
            return None
        f2.use_bank_tab(staff[0])
        if f2.ensure_bank_tab() or not f2.nature_rune_at(staff[1]):
            return None                                 # a wrong tab: taking the tools out says so
        if len(tools) > 1:
            return (f'{f2.bank_tab_name(staff[0])}, bank slot {staff[1]} should be the staff, '
                    'but the nature runes are there')
        f2.say('The nature runes are where the staff should be - taking them the other way round')
        slot, (tab, place, quantity) = next(iter(tools.items()))
        tools[slot] = (*staff, quantity)
        self.settings['staff'] = (tab, place)
        return None

    # ------------------------------------------------------------ the staff
    def others(self):
        """Inventory slots with anything but the tools."""
        return [x for x in f2.occupied_slots() if x not in self.keep]

    def open_bank_empty(self):
        """Bank open, with nothing but the tools in the inventory."""
        if not f2.open_bank(self.bank_bgr):
            raise Stop('bank did not open')
        if self.old_weapon and not f2.set_slot_lock(self.old_weapon[1], True):      # a logout came in between
            raise Stop(f'could not lock inventory slot {self.old_weapon[1]} for the weapon you wore')
        if self.others() and not f2.deposit_all(keep=self.keep, bank_bgr=self.bank_bgr):
            raise Stop(self.not_emptied())

    def close_bank(self):
        if not travel.leave_bank() or not f2.ensure_inventory():
            raise Stop('bank would not close')

    def wield(self, slot):
        """Bank closed: click the weapon in this slot until the slot looks different. Returns
        whether it does."""
        before = f2.inventory_pictures()
        for _ in range(3):
            f2.move_mouse(*f2.inventory_spots[slot], click=True)
            f2.log_event('wield', slot)
            f2.drift_toward_color(self.bank_bgr)        # the pointer would hide the slot
            if f2.wait_for(lambda: slot in f2.changed_slots(before), timeout=2.5, poll=(0.25, 0.45)):
                return True
            if not f2.in_game():
                break
        return False

    def put_staff_on(self, keep_weapon=True):
        """Take the staff out of the bank and wield it. If it isn't in the bank, it's worn. keep_weapon:
        what was worn before stays in the inventory, for give_back()."""
        tab, bank_slot = self.settings['staff']
        self.open_bank_empty()
        f2.use_bank_tab(tab)
        problem = f2.ensure_bank_tab()
        if problem:
            raise UsedUp(problem)
        if f2.bank_items([bank_slot]):
            slot = next(x for x in range(len(f2.inventory_spots)) if x not in self.keep)
            problem = f2.take_out(tab, bank_slot, slot)
            if problem:
                raise UsedUp(f'staff: {problem}')
            self.close_bank()
            if f2.wears_weapon_from(slot):
                f2.say('Already wearing that staff - this one goes back into the bank')
                return
            if not self.wield(slot):
                if not f2.in_game():
                    raise Stop('logged out')
                path = f2._save_unknown_screen('no_staff')      # whether the spell can be cast decides
                f2.say(f'The staff does not seem to go on (worn already, or level too low?) - see {path}')
                f2.log_event('staff_not_on', slot)
                return
            f2.say('Wielded the staff')
            if keep_weapon and slot in f2.occupied_slots():     # what was worn before
                self.old_weapon = f2.inventory_pictures(), slot
                self.keep.add(slot)
                self.open_bank_empty()                  # locks it
        else:
            f2.say('The staff is not in the bank - it must be worn already')

    def give_back(self):
        """Its turn is over: the weapon from before goes back on, and the staff into the bank with
        the rest. False if the game logged out."""
        if not f2.bank_is_open():
            f2.ensure_inventory()                       # the spellbook is showing
        if self.old_weapon:
            pictures, slot = self.old_weapon
            self.close_bank_quietly()
            if f2.in_game() and f2.same_item(pictures, slot, f2.inventory_pictures(), slot):
                self.wield(slot)
            if not f2.open_bank(self.bank_bgr) or not f2.set_slot_lock(slot, False):
                if not f2.in_game():
                    return False
                raise Stop(f'could not unlock inventory slot {slot}')
            self.keep.discard(slot)
            self.old_weapon = None
        return f2.in_game()

    def close_bank_quietly(self):
        try:
            self.close_bank()
        except Stop:
            pass                                        # logged out: the caller looks

    # ------------------------------------------------------------ the next item
    def get_ready(self):
        """Staff on and the spell in colour, or the reason why not."""
        if self.settings['staff']:
            self.put_staff_on()
        self.close_bank()
        problem = self.caster.find_the_spell()
        if problem:
            self.cannot_cast(problem)
        self.ready = True

    def cannot_cast(self, problem):
        if not f2.in_game():
            raise Stop('logged out')                    # trip() just tries again after that
        if f2.on_arceuus():
            raise WrongSpellbook('not on the standard spellbook')
        raise ToolGone(problem)                         # out of runes: look in the bank next time

    def no_more_items(self):
        slots = self.settings['bank_slots']
        where = f'bank slot {slots[0]}' if len(slots) == 1 else f'bank slots {slots[0]}-{slots[-1]}'
        cannot = f" (can't be alched: slot {', '.join(map(str, sorted(self.no_good)))})" if self.no_good else ''
        return UsedUp(f'out of supplies: nothing left to alch in {where}{cannot}')

    def reject(self, why):
        """This item can't be alched, or the game asks to confirm it: leave it alone from now on."""
        path = f2._save_unknown_screen('cannot_alch')
        f2.say(f"The item from bank slot {self.slot} can't be alched: {why} - see {path}")
        f2.log_event('cannot_alch', self.slot, why)
        self.no_good[self.slot] = self.item_view
        self.loaded = False

    def set_switches(self, notes, placeholders):
        """The bank's note and placeholder switches."""
        for worked, name in ((f2.withdraw_notes(notes), 'note'), (f2.keep_placeholders(placeholders), 'placeholder')):
            if not worked:
                path = f2._save_unknown_screen('bank_switch')
                raise UsedUp(f'could not set the {name} button of the bank - see {path}')

    def take_from(self, slot):
        """Withdraw all of this bank slot as notes. Returns the inventory slots it landed in."""
        if self.had_placeholders is None:
            self.had_placeholders = f2.placeholders_on()
        if not f2.ensure_quantity('All'):
            raise UsedUp(f'{f2.NO_QUANTITY} to All')
        self.set_switches(True, self.settings['keep_places'])
        for attempt in range(3):
            f2.withdraw([slot], allow_misses=attempt == 0)
            if f2.wait_for(self.others, timeout=2.5, poll=(0.25, 0.45)) or not f2.bank_is_open():
                break
        f2.hwait(0.35, 0.3, lo=0.25, hi=0.9)            # items all arrive on the same tick
        landed = self.others()
        self.set_switches(False, self.had_placeholders)     # as they were: the other steps count on it
        return landed

    def load_next(self):
        """Get the next item into the slot under the spell."""
        while True:
            self.open_bank_empty()
            f2.use_bank_tab(self.tab)               # the staff may have come from another one
            problem = f2.ensure_bank_tab()
            if problem:
                raise UsedUp(problem)
            moves_up = not self.settings['keep_places']     # then a slot says nothing about the item
            slots = [x for x in self.settings['bank_slots'] if moves_up or x not in self.no_good]
            full = f2.bank_items(slots) or f2.bank_items(slots)
            if not full:
                raise self.no_more_items()
            self.slot = full[0]
            landed = self.take_from(self.slot)
            self.item_view = (f2.inventory_pictures(), landed[0]) if landed else None
            if not landed:
                if not f2.in_game():
                    raise Stop('logged out')
                if moves_up:
                    raise UsedUp(f'bank slot {self.slot} gives nothing')
                self.reject('the bank gives nothing')
                continue
            if moves_up and any(view and f2.same_item(*view, *self.item_view) for view in self.no_good.values()):
                raise NextItemNoGood(f"out of supplies: what is in bank slot {self.slot} now can't be alched")
            if len(landed) > 1:
                self.reject('it has no noted form')
                continue
            break
        self.left = f2.inventory_counts(landed).get(landed[0])
        self.close_bank()
        at, home = landed[0], self.caster.home
        if at != home and home not in self.keep and f2.drag_inv_item(at, home):
            at = home                                   # else the mouse goes back and forth
        self.caster.slots = [at]
        self.caster.fresh_look()
        problem = self.caster.remember_items()
        if problem:
            raise Stop(problem)
        self.loaded, self.item_casts = True, 0
        f2.say(f'Next item: bank slot {self.slot}' + (f', {self.left} of them' if self.left else ''))
        f2.log_event('alch_item', self.slot, self.left or '')

    # ------------------------------------------------------------ for teleports
    def take_everything(self, tools, with_items):
        """A teleport leaves the bank, so take it all at once: wield the staff, then all runes and, with
        with_items, every item of the list as notes. Nothing gets locked. Returns the inventory slots
        of the items, in the order of the list."""
        self.keep.clear()
        if not f2.open_bank(self.bank_bgr):
            raise Stop('bank did not open')
        for slot in set(f2.locked_slots()) & set(f2.occupied_slots()):
            if not f2.set_slot_lock(slot, False):
                raise Stop(f'could not unlock inventory slot {slot}')
        self.open_bank_empty()
        problem = self.check_tools(tools)
        if problem:
            raise UsedUp(problem)
        if self.settings['staff']:
            self.put_staff_on(keep_weapon=False)
        while True:
            self.keep.clear()
            self.open_bank_empty()
            for slot, (tab, place, quantity) in sorted(tools.items()):
                problem = f2.take_out(tab, place, slot, quantity)
                if problem:
                    raise UsedUp(problem)
                self.keep.add(slot)
                if self.others():
                    raise UsedUp(f'{f2.bank_tab_name(tab)}, bank slot {place} should be one stack (runes), but it '
                                 'filled several inventory slots - is another item there?')
            places = self.take_items() if with_items else []
            if places is not None:
                break
        self.close_bank()
        home = self.caster.home
        if places and home not in f2.occupied_slots() and f2.drag_inv_item(places[0], home):
            places[0] = home
        return places

    def take_items(self):
        """All items of the list as notes: their inventory slots, or None if one can't be used and it has
        to start over without it."""
        f2.use_bank_tab(self.tab)
        problem = f2.ensure_bank_tab()
        if problem:
            raise UsedUp(problem)
        slots = [x for x in self.settings['bank_slots'] if x not in self.no_good]
        full = f2.bank_items(slots) or f2.bank_items(slots)
        if not full:
            raise self.no_more_items()
        full = full[:len(f2.inventory_spots) - len(self.keep) - 1]      # the coins need a slot
        places = {}
        for self.slot in sorted(full, reverse=True):    # from the back: without placeholders the rest moves up
            landed = self.take_from(self.slot)
            self.item_view = (f2.inventory_pictures(), landed[0]) if landed else None
            if not f2.in_game():
                raise Stop('logged out')
            if len(landed) != 1:
                self.reject('it has no noted form' if landed else 'the bank gives nothing')
                return None
            places[self.slot] = landed[0]
            self.keep.add(landed[0])
        return [places[slot] for slot in full]

    # ------------------------------------------------------------ casting
    def used_up(self):
        """By the number on the stack this was the last one. Look before clicking the spell again."""
        if f2.ensure_inventory() and self.caster.next_slot() is None:
            return f2.in_game()
        self.left = None                                # not so: the spell finds out
        return False

    def cast_some(self):
        """Up to CASTS_PER_TRIP casts on this item. Returns how many worked."""
        wanted, made, fails = random.randint(*CASTS_PER_TRIP), 0, 0
        if self.most:
            wanted = min(wanted, self.most - self.made)
        while made < wanted:
            if self.left == 0 and self.used_up():
                self.loaded = False
                break
            result = self.caster.cast_once()
            if result == 'ok':
                made, fails = made + 1, 0
                self.made += 1
                self.item_casts += 1
                self.left = self.left - 1 if self.left else None
                f2.lapse(LAPSE_CHANCE)
                if f2.pause_requested():
                    break
                continue
            if not f2.in_game():
                break
            if result == 'empty':
                self.caster.cancel_spell()
                self.loaded = False
                break
            if result == 'failed':
                fails += 1
                f2.log_event('cast_failed', fails)
                if fails < MAX_FAILS:
                    f2.say('That cast did not go through - trying again')
                    continue
                if self.item_casts:
                    path = f2._save_unknown_screen('alch_failed')
                    raise UsedUp(f'{MAX_FAILS} casts in a row did not work - see {path}')
                self.caster.cancel_spell()
                self.reject('casts on it do not go through (does the game ask to confirm it?)')
                break
            if self.caster.unchanged < MAX_UNCHANGED:
                self.cannot_cast(result)
            self.made -= MAX_UNCHANGED                  # those casts did nothing
            made -= MAX_UNCHANGED
            self.caster.cancel_spell()
            self.reject('casts on it change nothing')
            break
        return made

    def do_trip(self):
        if time.time() - self.last_done > 5:            # a break, or the first trip
            self.caster.fresh_look()
        if not self.ready:
            self.get_ready()
        if not self.loaded:
            self.load_next()
        made = self.cast_some()
        self.last_done = time.time()
        if made <= 0 and not self.loaded and self.slot not in self.no_good:
            self.empty_loads += 1
            if self.empty_loads >= EMPTY_LOADS:
                raise UsedUp(f'{EMPTY_LOADS} times in a row the item was gone before the first cast')
        elif made > 0:
            self.empty_loads = 0
        return True if made > 0 else None

    def trip(self, log):
        """Some casts on one item, with a new one from the bank first if need be. True if it made
        any, None: call it again."""
        log.start_trip()
        try:
            return self.do_trip()
        except Stop:
            if not f2.in_game():        # it was a logout
                return None
            raise
