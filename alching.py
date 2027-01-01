"""Casting high or low alch on what's in the inventory, with or without a teleport after it: what
AIO_Magic.py and the alch steps of routine.py (alch_activity.py) share.

With the item in the slot right under the spell (Caster.home) the mouse stays put and clicks the
spell and the item from the same spot."""
import random
import time

import cv2
import numpy as np
import pyautogui

import functions2 as f2

# image: the spell's icon when it can be cast. ticks: how long one cast takes.
# slot: the inventory slot that sits under the icon.
SPELLS = {
    'High alch': {'image': 'high_alch_spell.png', 'ticks': 5, 'slot': 11},
    'Low alch': {'image': 'low_alch.png', 'ticks': 3, 'slot': 4},
}

# After a teleport the next alch has to wait too: this many ticks to start with. If the
# game ignores that alch, the script waits a tick longer from then on.
TELEPORT_WAIT_TICKS = 3

LAPSE_CHANCE = 1 / 150   # per cast: about 8 an hour, like the other scripts
MAX_FAILS = 4            # casts in a row that didn't work before giving up
MAX_UNCHANGED = 5        # casts in a row that changed nothing in the inventory
PANEL_RGB = (62, 53, 41)  # inventory background
ITEM_CHANGE_PIXEL = 20   # how much a pixel of the item must change (0-255) to count
ITEM_CHANGE_SHARE = 0.25 # share of the item's pixels that must change: it's no longer that item
COUNT_ROWS = 10          # top of a slot, where the stack size is drawn (it changes every cast)
BELOW_ROWS = 5           # bottom of a slot: on some VMs the inventory is 8 pixels higher, then the stack
                         # size of the slot below shows there


# ---------------------------------------------------------------- what's in the slots
def inventory_view():
    """The inventory picture and a mask of the pixels the mouse pointer isn't covering."""
    img, left, top = f2._inventory_shot()
    seen = np.ones(img.shape[:2], bool)
    mx, my = pyautogui.position()
    px, py = int(mx) - left, int(my) - top
    seen[max(py - 2, 0):max(py + 24, 0), max(px - 2, 0):max(px + 16, 0)] = False
    return img.astype(np.int16), seen, left, top


def slot_box(slot):
    """The whole slot (x1, x2, y1, y2), measured on Zac's screenshots. It reaches lower than
    f2.inventory_spots, which cover its upper part; here the exact edge matters."""
    x, _, y, _ = f2.inventory_spots[slot]
    return x - 5, x + 31, y + 3, y + 35


def slot_part(picture, slot, left, top):
    """The slot without the stack sizes."""
    x1, x2, y1, y2 = slot_box(slot)
    return picture[y1 + COUNT_ROWS - top:y2 - BELOW_ROWS - top, x1 + 2 - left:x2 - 2 - left]


def pointer_off_panel():
    left, top, right, bottom = f2.SPELLBOOK_AREA
    x, y = pyautogui.position()
    if left - 20 <= x <= right + 10 and top - 30 <= y <= bottom + 10:
        f2.human_move(random.uniform(160, 420), random.uniform(200, 460), .25, .6)


def on(area):
    x, y = pyautogui.position()
    return area[0] <= x <= area[1] and area[2] <= y <= area[3]


def click_area(area, pace=(.15, .45)):
    """Click inside the area; the mouse only moves if it isn't there already."""
    if not on(area):
        f2.move_mouse(*area, min_wait=pace[0], max_wait=pace[1])
    f2.human_click()


class Caster:
    """Each cast is checked: the inventory must open after clicking the spell, the slot must still
    show the item it held at the start, and the spellbook must come back after clicking it."""

    def __init__(self, spell_name, slots=None, item_warning=False, teleport=None, teleport_ticks=4):
        """slots: inventory slots with items to alch (None: home). item_warning: the game asks to
        confirm the item. teleport: cast this one after every alch, or alone with teleport_once()."""
        self.spell_name = spell_name
        self.spell = SPELLS[spell_name]
        self.cast_secs = self.spell['ticks'] * f2.TICK
        self.home = self.spell['slot']
        self.slots = slots or [self.home]
        self.item_warning = item_warning
        self.teleport, self.teleport_ticks = teleport, teleport_ticks
        self.teleport_image = f'tele_{teleport.lower()}.png' if teleport else None
        self.teleport_wait_max = 10 if teleport == 'House' else 6     # the house has to load
        # Teleport icons differ only in the white letter (by 6 pixels or more) or the house (by 41 or more)
        self.letter_pixels = 15 if teleport == 'House' else 3

        self.before_item = None                 # called just before the item is clicked
        self.pace = (.15, .45)                  # how fast the mouse moves, see f2.human_move

        self.casts = self.teleports = 0
        self.items = {}                         # {slot: picture of the item}
        self.box = self.tele_box = None         # where the icons are; None = look
        self.recheck = 0                        # casts until the next look at the icon
        self.last_item_click = self.last_teleport = 0.0
        self.tele_wait = TELEPORT_WAIT_TICKS
        self.last_view = None                   # the inventory at the last cast
        self.last_count = None, None            # with a teleport: (slot, the number on its stack)
        self.unchanged = 0                      # casts since it last changed

    def fresh_look(self):
        """After a break or a pause anything may have moved: find the spell again."""
        self.box = self.tele_box = self.last_view = None
        self.last_count = None, None
        self.unchanged = 0

    def leave_out_item(self):
        """The current item can't be alched: go on with the next one. False if there is none."""
        if len(self.items) < 2:
            return False
        slot = next(iter(self.items))
        path = f2._save_unknown_screen('cannot_alch')
        f2.say(f"The item in slot {slot} can't be alched - going on with the next one - see {path}")
        f2.log_event('cannot_alch', slot)
        if self.unchanged >= MAX_UNCHANGED:
            self.casts -= MAX_UNCHANGED
        self.cancel_spell()
        self.slots = [x for x in self.slots if x != slot]
        del self.items[slot]
        self.fresh_look()
        return True

    def remember_items(self):
        """Picture of the item in each slot, so nothing else is ever alched."""
        pointer_off_panel()
        if not f2.ensure_inventory():
            return 'could not open the inventory'
        f2.hwait(0.4, 0.3, lo=0.25, hi=1.0)
        full = f2.occupied_slots()
        img, _, left, top = inventory_view()
        self.items = {x: slot_part(img, x, left, top).copy() for x in self.slots if x in full}
        if not self.items:
            return f'no items in slot(s) {self.slots}'
        return None

    def same_item(self, slot, view):
        """True if the slot still shows the item it held at the start. An emptied slot, or
        coins that landed in it, looks different."""
        img, seen, left, top = view
        then = self.items[slot]
        # Only the item's own pixels count: the empty part of a slot looks the same either way
        item = (np.abs(then - PANEL_RGB).max(axis=2) > 25) & slot_part(seen, slot, left, top)
        if item.sum() < 30:
            return False                                 # pointer in the way: caller looks again
        changed = np.abs(slot_part(img, slot, left, top) - then).max(axis=2) > ITEM_CHANGE_PIXEL
        return changed[item].mean() < ITEM_CHANGE_SHARE

    def next_slot(self):
        """Inventory showing: the slot to alch now, or None when every item is gone."""
        for slot in list(self.items):
            if self.same_item(slot, inventory_view()):
                return slot
            pointer_off_panel()                          # look again with nothing in the way
            if f2.wait_for(lambda: self.same_item(slot, inventory_view()), timeout=0.8):
                return slot
            f2.say(f'Slot {slot} is done')
            f2.log_event('slot_done', slot)
            del self.items[slot]
        return None

    def inventory_unchanged(self):
        """Counts casts in a row that left the inventory exactly the same (item can't be
        alched, for one). Every real cast changes a stack size. A teleport uses runes too, so then
        the number on the item's stack tells, as long as it can be read."""
        img, seen, _, _ = view = inventory_view()
        if self.teleport:
            slot = next(iter(self.items), None)
            count = f2.inventory_counts([slot]).get(slot) if slot is not None else None
            if count is not None:
                self.unchanged = self.unchanged + 1 if self.last_count == (slot, count) else 0
                self.last_count = slot, count
        elif self.last_view is not None:
            old, old_seen = self.last_view[:2]
            both = seen & old_seen
            changed = int((np.abs(img - old).max(axis=2) > f2.SLOT_CHANGE_PIXEL)[both].sum())
            self.unchanged = 0 if changed >= 3 else self.unchanged + 1
        self.last_view = view
        return self.unchanged >= MAX_UNCHANGED

    def shared_spot(self, slot):
        """(x1, x2, y1, y2) that is on both the spell icon and this slot, or None."""
        a1, a2, b1, b2 = self.box
        x1, x2, y1, y2 = slot_box(slot)
        x1, x2 = max(a1 + 2, x1 + 2), min(a2 - 2, x2 - 2)
        y1, y2 = max(b1 + 2, y1 + 2), min(b2 - 2, y2 - 2)
        return (x1, x2, y1, y2) if x2 - x1 >= 4 and y2 - y1 >= 4 else None

    def find_the_spell(self):
        """Show the spellbook and find the spell. None, or the reason to stop."""
        self.box = f2.find_spell(self.spell['image'])
        if self.box is None:
            if not f2.in_game():
                return 'logged out'
            path = f2._save_unknown_screen('no_alch')
            return f"{self.spell_name} is not castable (out of runes, staff not worn, or not on the standard spellbook?) - see {path}"
        if self.teleport:
            problem = self.find_the_teleport()
            if problem:
                return problem
        self.recheck = random.randint(40, 80)          # look at the icon again after this many casts
        return None

    def right_letter(self, box):
        """True if the icon in this box carries this teleport's letter. The icons are so alike
        that with this one greyed out, the best match is another teleport."""
        x1, x2, y1, y2 = box
        shot = np.array(pyautogui.screenshot(region=(x1, y1, x2 - x1, y2 - y1)).convert('RGB'))
        icon = cv2.imread('images/' + self.teleport_image)
        return int(((shot.min(axis=2) > 200) != (icon.min(axis=2) > 200)).sum()) < self.letter_pixels

    def find_the_teleport(self):
        """Show the spellbook and find the teleport. None, or the reason to stop."""
        box = f2.find_spell(self.teleport_image)
        if box is None or not self.right_letter(box):
            if not f2.in_game():
                return 'logged out'
            path = f2._save_unknown_screen('no_teleport')
            return f'{self.teleport} teleport is not castable (out of runes, or not on the standard spellbook?) - see {path}'
        self.tele_box = box
        return None

    def click_teleport(self):
        x1, x2, y1, y2 = self.tele_box
        click_area((x1 + 4, x2 - 4, y1 + 4, y2 - 4), self.pace)
        self.last_teleport = time.time()

    def teleport_once(self):
        """Teleport-only mode: one teleport. Same results as cast_once()."""
        if self.tele_box is None or self.recheck <= 0:
            problem = self.find_the_teleport()
            if problem:
                return problem
            self.recheck = random.randint(15, 30)      # the mouse covers the icon: look again now and then
        self.recheck -= 1
        time.sleep(max(0.0, self.last_teleport + self.teleport_ticks * f2.TICK - time.time())
                   + f2.human_wait(0.12, 0.4, lo=0.05, hi=0.5))
        self.click_teleport()
        self.teleports += 1
        return 'ok'

    def teleport_after_alch(self):
        """The alch is under way and the spellbook is back: add the teleport."""
        # The mouse is on the alch icon, so the teleport's icon is in plain sight
        if f2.spell_box(self.teleport_image) != self.tele_box or not self.right_letter(self.tele_box):
            problem = self.find_the_teleport()                # moves the mouse off and looks properly
            if problem:
                return problem
        self.click_teleport()
        self.teleports += 1
        return 'ok'

    def cast_once(self):
        """One alch, with a teleport after it if that's switched on. Returns 'ok', 'failed' (try again),
        'empty' (no items left), or a reason to stop."""
        if self.box is None or self.recheck <= 0 or f2.inventory_tab_open():
            problem = self.find_the_spell()
            if problem:
                return problem
        self.recheck -= 1

        slot = next(iter(self.items))
        x1, x2, y1, y2 = self.box
        click_area(self.shared_spot(slot) or (x1 + 4, x2 - 4, y1 + 4, y2 - 4), self.pace)
        if not f2.wait_for(f2.inventory_tab_open, timeout=1.5, poll=(0.04, 0.09)):
            self.box = None                            # missed, or out of runes: look at the icon
            return 'failed'

        if self.inventory_unchanged():
            path = f2._save_unknown_screen('alch_nothing_changes')
            return f'{MAX_UNCHANGED} casts changed nothing (can this item be alched?) - see {path}'
        slot = self.next_slot()
        if slot is None:
            return 'empty'

        if self.before_item:
            self.before_item()
        # The game ignores the item click until the previous cast is over
        ready = max(self.last_item_click + self.cast_secs, self.last_teleport + self.tele_wait * f2.TICK)
        after_teleport = self.last_teleport > self.last_item_click
        if not self.before_item or ready > time.time():      # after a curse there's nothing to wait for
            time.sleep(max(0.0, ready - time.time()) + f2.human_wait(0.12, 0.4, lo=0.05, hi=0.5))
        area = self.shared_spot(slot)
        x1, x2, y1, y2 = slot_box(slot)
        click_area(area if area and on(area) else (x1 + 6, x2 - 6, y1 + 6, y2 - 6), self.pace)
        self.last_item_click = time.time()

        if self.item_warning:                            # "are you sure" box on valuable items
            time.sleep(random.uniform(0.8, 1.2))
            pyautogui.press('space')
            time.sleep(random.uniform(0.8, 1.2))
            pyautogui.press('1')
            self.last_item_click = time.time()         # the cast only starts now
        if not f2.wait_for(lambda: not f2.inventory_tab_open(), timeout=2.5, poll=(0.05, 0.12)):
            self.box = None
            if after_teleport and self.tele_wait < self.teleport_wait_max:
                self.tele_wait += 1
                f2.say(f"Alch ignored after a teleport - waiting {self.tele_wait} ticks from now on")
                f2.log_event('teleport_wait', self.tele_wait)
            return 'failed'
        if self.teleport:
            self.casts += 1                            # the alch went through, whatever the teleport does
            return self.teleport_after_alch()
        self.casts += 1
        # Click the spell again just before the cast is over
        time.sleep(max(0.0, self.last_item_click + self.cast_secs - 0.6 - time.time()))
        f2.hwait(0.15, 0.4, lo=0.05, hi=0.8)
        return 'ok'

    def cancel_spell(self):
        """The spell was clicked but there's nothing left to cast it on: click between two inventory
        slots, or the next click (on the banker, say) would be the spell's target."""
        if f2.inventory_tab_open():
            f2.human_move(*f2._gap_point(f2.inventory_spots, self.home, f2.INV_GAP_X))
            f2.human_click()
            f2.hwait(0.35, 0.3, lo=0.2, hi=0.8)
