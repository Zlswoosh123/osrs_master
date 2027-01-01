"""Fight the Gemstone Crab, following it through the caves (needs Children of the Sun).

Before you press Start:
  - tag every version of the crab PINK (NPC Indicators) and the three cave entrances BLUE
    (Object Markers)
  - boss health bar on (the script looks for the name "Gemstone Crab" at the top)
  - auto retaliate on, camera zoomed far out
  - special attack: the weapon in the inventory slot you set. "Boosts you right away" is for
    weapons like the dragon battleaxe: swap, click the orb, swap back. "Hits the crab" is for
    the rest: swap, attack with specials until the energy or your maximum is used, swap back
  - food tagged GREEN (Inventory Tags), any kind, and in the window the HP to eat below. It keeps
    looking at your hitpoints, also between crabs and on breaks. Low with no food left, or the
    number can't be read for a minute: it walks away from the crab and logs out

The crab burrows about every 10 minutes. Breaks, and the end of the run, wait for that moment:
the game doesn't let you log out during a fight. End run on the dashboard, the blackout and the
6 hour limit don't wait: you walk away from the crab, stand still for 10 seconds and log out.
"""
import math
import random
import time

import cv2
import numpy as np
import pyautogui

import bot_run as b
import combat_vision as see
import functions2 as f2
import gem_crab_box as m   # shows the settings window when imported

b.place_window()
s = m.settings
SPEC_HIT_SECS = 8         # a special has to land (and use energy) within this long
MAX_LOST = 6              # trips through the cave without finding the crab before giving up
BLIND_SECS = 60           # can't read your hitpoints for this long: stop
MAX_BITES = 6             # eating this often in a row without getting above the limit: stop
ARRIVE_SECS = 20          # the crawl and the walk to the crab
CLEAR_TILES = 3           # this far from the crab's outline it can't reach you (it is 5 tiles wide)
WALK_TRIES = 8            # clicks on the ground to get that far

run = {'crabs': 0, 'specs': 0, 'hit_at': 0.0, 'spec_at': 0.0, 'between': True, 'lost': 0, 'fighting': False,
       'eat_at': None, 'weapon': None,
       'eaten': 0, 'bites': 0, 'hp_seen': time.time(), 'problem': None, 'stuck': 0}


def crab_here():
    """The crab's name is on the health bar at the top of the screen."""
    if f2.onscreen_check('gemcrab_name.PNG') > 0:
        return True
    x, y = pyautogui.position()
    if not (170 <= x <= 430 and 20 <= y <= 120):
        return False
    f2.human_move(random.uniform(300, 560), random.uniform(200, 460))    # the pointer was over the name
    return f2.onscreen_check('gemcrab_name.PNG') > 0


def crab_shape():
    """The crab's whole outline, or None. Health bars and the names of things on the ground cut
    it into pieces, so this goes around all of them."""
    pieces = [piece['shape'] for piece in see.tagged(see.look(), f2.PINK_BGR)]
    return cv2.convexHull(np.vstack(pieces)) if pieces else None


def attack():
    """Click the crab, and again if the click only hit the ground (the game's yellow cross).
    False if it isn't on screen."""
    for tries in range(4):
        shape = crab_shape()
        if shape is None:
            return False
        for _ in range(20):
            x, y = f2.pick_point_in_contour(shape, (830, 865))
            if cv2.pointPolygonTest(shape, (float(x), float(y)), True) >= 10:
                break                                # well inside, not on the edge
        f2.human_move(x, y)
        at = pyautogui.position()
        f2.human_click()
        if see.click_mark(at) != 'miss':
            break
        f2.say('The click only hit the ground - clicking again')
        f2.log_event('missed_crab', tries + 1)
        f2.hwait(0.25, 0.4, lo=0.1, hi=0.7)
    f2.say('Clicked crab')
    run['hit_at'] = time.time() + random.uniform(*s['reclick_every'])
    return True


def hit_with_specials():
    """Use specials on the crab, up to the maximum per swap. The energy shows whether one
    really went off, so a click never switches a waiting special off again."""
    energy = b.special_energy()
    if energy is None:
        f2.say("Can't read the special attack energy - using one special")
    for n in range(s['spec_count'] if energy is not None else 1):
        f2.move_mouse(*f2.special_spots['spec_orb'], click=True)
        f2.hwait(0.5, 0.3, lo=0.3, hi=1.2)
        if not attack() or low_health():             # your health comes first
            return
        if energy is None:
            f2.hwait(4.5, 0.15, lo=3.8, hi=6)
            return
        if not f2.wait_for(lambda: (b.special_energy() or energy) < energy or low_health(),
                           timeout=SPEC_HIT_SECS):
            f2.say(f'{n} special(s) used, {energy}% energy left')      # not enough for another
            return
        energy = b.special_energy() or 0
        f2.log_event('spec_hit', n + 1, f'{energy}% left')
        f2.hwait(0.5, 0.35, lo=0.25, hi=1.5)


def weapon_in_slot():
    """True if the special attack weapon is in its inventory slot, so your own is in hand."""
    slot = s['spec_slot']
    return slot in f2.occupied_slots() and not b.looks_different(run['weapon'], b.slot_picture(slot))


def own_weapon_back():
    """Put the special attack weapon back in its slot if it's still in hand."""
    for attempt in range(4):
        f2.human_move(random.uniform(560, 610), random.uniform(300, 600))    # pointer off the slot
        if weapon_in_slot():
            return
        if attempt:
            f2.say('Your own weapon is not back yet - clicking again')
            f2.log_event('spec_swap_retry')
        b.click_slot(s['spec_slot'], 'your own weapon')
        f2.hwait(0.9, 0.25, lo=0.7, hi=1.6)


def is_food(slot):
    """True if the item in this slot is tagged green."""
    red, green, blue = (b.slot_picture(slot)[..., i] for i in range(3))
    return int(((green > 200) & (red < 80) & (blue < 80)).sum()) >= 15


def check_weapon():
    """Being logged out halfway through a special attack leaves the wrong weapon in hand."""
    if run['weapon'] is not None and f2.ensure_inventory() and not weapon_in_slot():
        own_weapon_back()


def special_attack():
    """Swap in the weapon, click the orb, swap back. Checks the slot really changed, so a
    click that got lost can't leave you fighting with the wrong weapon."""
    run['spec_at'] = time.time() + random.uniform(*s['spec_every'])
    slot = s['spec_slot']
    if s['spec_kind'] != 'Hits the crab' and (b.special_energy() or 100) < 100:
        run['spec_at'] = time.time() + random.uniform(10, 30)    # boosts need the full bar
        return
    if not f2.ensure_inventory():
        return
    f2.human_move(random.uniform(300, 560), random.uniform(200, 460))    # pointer off the slot
    if slot not in f2.occupied_slots():
        f2.say(f'No weapon in slot {slot} - skipping the special attack')
        f2.log_event('spec_no_weapon', slot)
        return
    if is_food(slot):
        f2.say(f'*** Slot {slot} holds green-tagged food, not a weapon: no special attacks this run ***')
        f2.log_event('spec_slot_is_food', slot)
        s['use_spec'] = False
        return
    if run['weapon'] is None:
        run['weapon'] = b.slot_picture(slot)         # what the slot looks like normally
    if not weapon_in_slot():
        own_weapon_back()
    b.click_slot(slot, 'special attack weapon')
    f2.hwait(1.0, 0.25, lo=0.75, hi=1.8)
    f2.human_move(random.uniform(560, 610), random.uniform(200, 300))
    if weapon_in_slot():
        f2.say('The weapon did not swap - leaving it for next time')
        f2.log_event('spec_no_swap')
        return
    if s['spec_kind'] == 'Hits the crab':
        hit_with_specials()
    else:
        f2.move_mouse(*f2.special_spots['spec_orb'], click=True)
        f2.hwait(1.0, 0.25, lo=0.75, hi=1.8)
    own_weapon_back()
    run['specs'] += 1
    f2.log_event('spec')
    run['hit_at'] = 0.0                              # swapping stops the fight: attack again


# ------------------------------------------------------------------ staying alive (as in AIO_Combat)
def low_health():
    """True if it's time to eat. Quick enough to ask all the time."""
    if not s['eat_below']:
        return False
    if run['eat_at'] is None:
        run['eat_at'] = random.randint(*s['eat_below'])
    hp = b.hitpoints()
    if hp is None:
        return time.time() - run['hp_seen'] > BLIND_SECS
    run['hp_seen'] = time.time()
    return hp < run['eat_at']


def check_health():
    """Eat until you're above the limit. None, or a reason to stop."""
    while low_health():
        hp = b.hitpoints()
        if hp is None:
            if not f2.in_game() or time.time() - run['hp_seen'] <= BLIND_SECS:
                return None
            return f"can't read your hitpoints - see {f2._save_unknown_screen('no_hitpoints')}"
        if run['bites'] >= MAX_BITES:
            return f'low on hitpoints ({hp}) and eating does not help'
        f2.say(f'{hp} HP - eating')
        if not b.eat():
            if not f2.in_game():
                return None
            return f'low on hitpoints ({hp}) and no green-tagged food left'
        run['bites'] += 1
        run['eaten'] += 1
        run['hit_at'] = 0.0                          # eating interrupts the fight
        f2.hwait(1.0, 0.2, lo=0.8, hi=1.6)           # the game allows a bite every 1.8 seconds
    if run['bites']:
        run['bites'], run['eat_at'] = 0, None
    return None


def watch(seconds):
    """Wait, but keep eating. A reason to stop ends it early and is kept in run['problem']."""
    end = time.time() + seconds
    while time.time() < end and not run['problem']:
        if f2.in_game():
            run['problem'] = check_health()
            f2.jitter_sleep(min(1.5, max(0.01, end - time.time())))
        else:
            time.sleep(max(0.01, end - time.time()))    # logged out for the break


# ------------------------------------------------------------------ the crab
def fight():
    """Stay on the crab until something needs doing. None, or a reason to stop."""
    if not run['fighting']:
        run['fighting'], run['lost'] = True, 0
        f2.LOG.start_trip()
        b.react(wait=watch)
        check_weapon()
    problem = run['problem'] or check_health()
    if problem:
        return problem
    if s['use_spec'] and time.time() >= run['spec_at']:
        special_attack()
        problem = check_health()
        if problem:
            return problem
    if time.time() >= run['hit_at'] and not attack():
        f2.say('The crab is up but not highlighted pink on screen')
        run['hit_at'] = time.time() + 15

    misses = [0]

    def gone():
        if f2.pause_requested() or low_health():
            return True
        misses[0] = 0 if crab_here() else misses[0] + 1
        return misses[0] >= 3                        # three looks in a row, not one

    due = min(run['hit_at'], run['spec_at'] if s['use_spec'] else run['hit_at'])
    b.idle(min(max(1.0, due - time.time()), random.uniform(20, 45)), gone)
    if misses[0] >= 3:
        if not f2.in_game():
            return None                              # logged out, not burrowed: the main loop logs back in
        f2.say('The crab burrowed')
        run['crabs'] += 1
        run['fighting'], run['between'] = False, True
        f2.LOG.end_trip()
        b.react(wait=watch)
    return None


def follow():
    """Crawl through the cave: it always leads to where the crab is now."""
    watch(f2.human_wait(8, 0.5, lo=3, hi=25))        # it takes about 18 seconds to surface
    if crab_here():
        run['between'] = False
        return None
    if not b.click(f2.BLUE_BGR, 'cave'):
        f2.say('No blue cave on screen')
        f2.reset_camera()
    b.idle(ARRIVE_SECS, lambda: crab_here() or low_health())
    if low_health():
        return check_health()
    if not crab_here() and run['lost'] and b.see(f2.PINK_BGR):
        # Not on the first try: right after it burrows, the pink could be its empty shell
        f2.say('No health bar, but something pink is here - trying that')
        attack()
        f2.wait_for(crab_here, timeout=8)
    if crab_here():
        run['between'] = False
        return None
    run['lost'] += 1
    f2.log_event('crab_not_found', run['lost'])
    if run['lost'] >= MAX_LOST:
        return f"could not find the crab - see {f2._save_unknown_screen('no_crab')}"
    return None


def step():
    problem = run['problem'] or check_health()
    if problem:
        return problem
    if crab_here():
        run['between'] = False
        return fight()
    if run['fighting']:                              # gone while we weren't looking
        run['fighting'] = False
        f2.LOG.end_trip()
    return follow()


def eat_for(seconds):
    """Wait, eating what's left. For the end of a run, when there's nothing left to stop."""
    end = time.time() + seconds
    while time.time() < end:
        if low_health() and b.hitpoints() is not None:
            b.eat()
        f2.jitter_sleep(1.5)


def crab_gap():
    """(shape, tiles between you and the crab's outline), or None if it isn't on screen."""
    shape = crab_shape()
    if shape is None:
        return None
    tile = max(cv2.boundingRect(shape)[2:]) / 5
    return shape, -cv2.pointPolygonTest(shape, see.PLAYER, True) / tile


def ground_away(shape, turn):
    """A spot on open ground, straight away from the crab or turned this many degrees, or None."""
    box = cv2.boundingRect(shape)
    dx, dy = see.PLAYER[0] - (box[0] + box[2] / 2), see.PLAYER[1] - (box[1] + box[3] / 2)
    angle = math.atan2(dy, dx) + math.radians(turn + random.uniform(-12, 12))
    far = max(box[2:]) / 5 * random.uniform(5, 7.5)
    x, y = see.PLAYER[0] + far * math.cos(angle), see.PLAYER[1] + far * math.sin(angle)
    if not any(left + 8 <= x <= right - 8 and top + 8 <= y <= bottom - 8
               for left, top, right, bottom in see.CLICKABLE):
        return None
    caves = [cave['shape'] for cave in see.tagged(see.look(), f2.BLUE_BGR)]
    if any(cv2.pointPolygonTest(tagged, (float(x), float(y)), True) > -20 for tagged in caves + [shape]):
        return None
    return x, y


def walk_away():
    """Walk out of the crab's reach. Not through the cave: that is blocked while the crab is up
    here. And its name stays on the health bar nearby, so the distance is what counts.
    True once you're clear of it."""
    turns = [0, 35, -35, 70, -70, 105, -105]         # round whatever is in the way
    for _ in range(WALK_TRIES):
        gap = crab_gap()
        if gap is None or gap[1] >= CLEAR_TILES:
            return True
        spot = None
        while turns and spot is None:
            spot = ground_away(gap[0], turns.pop(0))
        if spot is None:
            return False
        f2.say('Walking away from the crab')
        f2.human_move(*spot)
        at = pyautogui.position()
        f2.human_click()
        if see.click_mark(at) == 'hit':              # a tree or a person, not the ground
            continue
        eat_for(random.uniform(3, 4.5))
        now = crab_gap()
        if now and now[1] >= gap[1] + 1:
            turns.insert(0, 0)                       # this way works
    gap = crab_gap()
    return gap is None or gap[1] >= CLEAR_TILES


def leave():
    """The run is over: out of the fight, so logging out works, and your own weapon back."""
    if crab_here():
        if not walk_away():
            f2.log_event('stuck_at_crab')
            run['stuck'] += 1
        if run['stuck'] > 1:                         # standing still didn't do it the first time
            f2.say("Can't get away from the crab - waiting for it to burrow")
            end = time.time() + 180                  # bot_run tries 5 times: a burrow is in there
            while time.time() < end and crab_here():
                eat_for(5)
        eat_for(random.uniform(11, 14))              # the game wants 10 seconds without a fight
    check_weapon()


def rest(long_breaks):
    """Breaks. While logged in it keeps looking at your hitpoints, and eats."""
    return long_breaks.maybe_break(wait=watch)


def begin():
    fresh()
    if not s['eat_below']:
        f2.say('*** NOT EATING: no HP to eat below is set. Stop now (Ctrl+C) if this account can die here ***')
        return None
    if not f2.wait_for(lambda: b.hitpoints() is not None, timeout=5):
        return f"can't read your hitpoints - see {f2._save_unknown_screen('no_hitpoints')}"
    f2.say(f"{b.hitpoints()} HP now, eating below {s['eat_below'][0]}-{s['eat_below'][1]}")
    if not b.see(f2.GREEN_BGR, region=f2.inv_region):
        f2.say('Careful: no green-tagged food in the inventory')
    return None


def fresh():
    run['hit_at'] = 0.0
    run['fighting'] = False
    run['hp_seen'] = time.time()


if __name__ == "__main__":
    b.run('gem_crab', s, step, begin=begin, fresh=fresh, rest=rest, resting=lambda: run['between'], leave=leave,
          totals=lambda: [(run['crabs'], 'crabs fought'), (run['eaten'], 'food eaten')],
          about='Gemstone Crab' + (f", special attack from slot {s['spec_slot']}" if s['use_spec'] else ''))
