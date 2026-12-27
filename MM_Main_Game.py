"""Mastering Mixology: read the three orders, mix and process each potion, hand them in.

Before you press Start:
  - RuneLite's Mastering Mixology plugin on, with the station to use highlighted PINK and
    ORANGE for digweed / the station's speed-up
  - levers tagged BLUE (mox), GREEN (aga), RED (lye); mixing vessel purple (#290441);
    conveyor belt YELLOW; hopper dark yellow (#8F8F04)
  - camera zoomed very far out, so the orders at the top left have a black background
  - three free inventory slots, paste stored (refine herbs with MM_Herb_deposit first)

Orders are read letter by letter from the game's own font, by potion name, so the letters
behind the name don't have to be readable.
"""
import difflib
import random
import re
import time

import numpy as np
import pyautogui

import bot_run as b
import functions2 as f2
import MM_Main_Game_box as m   # shows the settings window when imported
import name_reader

b.place_window()
s = m.settings
VIEW = f2.SEARCH_REGION                   # below the orders
VESSEL_BGR = f2.PURPLE_BGR
STATION_BGR = f2.PINK_BGR
ORANGE_BGR = f2.ORANGE_BGR
BELT_BGR = f2.YELLOW_BGR
HOPPER_BGR = f2.DARK_YELLOW_BGR
LEVERS = {'M': (f2.BLUE_BGR, 'mox lever'), 'A': (f2.GREEN_BGR, 'aga lever'), 'L': (f2.RED_BGR, 'lye lever')}
DIGWEED = 'digweed.png'

ORDER_ROWS = [(71, 97), (97, 122), (121, 150)]   # top, bottom of each order line (screen)
ORDER_X = (43, 232)
RECIPES = {
    'Mammoth-might mix': 'MMM', 'Mystic mana amalgam': 'MMA', 'Marley s moonlight': 'MML',
    'Alco-augmentator': 'AAA', 'Azure aura mix': 'AAM', 'Aqualux amalgam': 'ALA',
    'Liplack liquor': 'LLL', 'Megalite liquid': 'MLL', 'Anti-leech lotion': 'ALL', 'Mixalot': 'MAL',
}
WALK_SECS = 16                            # a station click that did nothing by now gets repeated
STATION_LIMIT = 75                        # the longest one potion should take at a station
MAX_FAILS = 4
SEEN_ORDERS = {}                          # order line pixels -> what they say

run = {'potions': 0, 'fails': 0, 'paste_due': 0.0, 'just_delivered': True, 'at_levers': False, 'unread': 0,
       'others': []}                      # slots that held something before this round's potions


# ------------------------------------------------------------------ the orders
def read_order(row):
    """(recipe, done) for one order line, or None if it can't be read."""
    top, bottom = ORDER_ROWS[row]
    left, right = ORDER_X
    shot = np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB'))
    ink = shot.max(axis=2) > 110
    if not 60 <= ink.sum() <= 900:
        return None
    key = ink.tobytes()
    if key not in SEEN_ORDERS:                # reading takes about half a second, so only once
        if len(SEEN_ORDERS) > 200:
            SEEN_ORDERS.clear()
        SEEN_ORDERS[key] = understand(ink)
    return SEEN_ORDERS[key]


def understand(ink):
    """(recipe, done) from an order line's letters, or None."""
    rows = np.flatnonzero(ink.any(axis=1))
    ink = np.pad(ink[rows[0]:rows[-1] + 1], ((3, 6), (0, 0)))
    found = name_reader.decode(ink, name_reader.font('chat'))
    if not found:
        return None
    text = found[0]
    best, score = None, 0.0
    for name in RECIPES:
        match = difflib.SequenceMatcher(None, text[:len(name)].lower(), name.lower()).ratio()
        if match > score:
            best, score = name, match
    if score < 0.8:
        return None
    done = re.search('done', text[len(best) - 2:], re.IGNORECASE) is not None
    return RECIPES[best], done


def read_orders():
    """All three orders, or None. Looks a few times: they change for a moment on hand-in."""
    for _ in range(4):
        orders = [read_order(row) for row in range(3)]
        if None not in orders:
            return orders
        time.sleep(random.uniform(0.6, 1.0))
    return None


# ------------------------------------------------------------------ steps
def station_lit():
    return b.see(STATION_BGR, VIEW) is not None


def mix(recipe):
    """Pull the three levers and take the potion. None, or what went wrong."""
    f2.say(f'Mixing {recipe}')
    for i, letter in enumerate(recipe):
        bgr, label = LEVERS[letter]
        if not b.click(bgr, label, VIEW):
            return f'the {label} is not on screen'
        if i == 0 and not run['at_levers']:
            f2.hwait(5.2, 0.08, lo=4.6, hi=7.0)          # walk to the levers
            run['at_levers'] = True
        else:
            f2.hwait(0.75, 0.2, lo=0.6, hi=1.6)
    for attempt in range(3):
        f2.human_move(*(p + random.gauss(0, 14) for p in pyautogui.position()))    # hover text off the vessel
        if not b.click(VESSEL_BGR, 'mixing vessel', VIEW):
            return 'the mixing vessel is not on screen'
        if f2.wait_for(station_lit, timeout=2.6 + attempt, poll=(0.2, 0.4)):
            return None
        f2.log_event('vessel_retry', attempt + 1)
    return 'the vessel gave no potion (out of paste?)'


def handle_orange():
    """Something orange: the station's speed-up, or digweed that just bloomed. Click it, and
    if digweed arrives in the inventory, use it. Returns True if you had to walk away."""
    had = len(digweed_slots())
    if not b.click(ORANGE_BGR, 'orange highlight', VIEW):
        return False
    f2.log_event('orange')
    f2.hwait(0.6, 0.2, lo=0.45, hi=1.2)
    if b.see(ORANGE_BGR, VIEW) is None:
        return False                                     # gone at once: the station's speed-up
    # Still there: a plant you're walking to. It lives for about 20 seconds.
    if f2.wait_for(lambda: len(digweed_slots()) > had or b.see(ORANGE_BGR, VIEW) is None, timeout=9, poll=(0.4, 0.8)):
        f2.hwait(0.7, 0.2, lo=0.5, hi=1.5)
    run['at_levers'] = False
    if len(digweed_slots()) > had:
        f2.log_event('digweed_picked')
        f2.say('Picked digweed')
    return True


def digweed_slots():
    return f2.find_item_slots([DIGWEED], 0.85)


def use_digweed():
    """Put digweed on a potion. If the first one has some already, try the next."""
    if not digweed_slots() or not f2.ensure_inventory():
        return
    weed = digweed_slots()
    full = [slot for slot in f2.occupied_slots() if slot not in weed]
    potions = [slot for slot in full if slot not in run['others']] or full
    for slot in potions[:3]:
        f2.use_item_on_item([weed[0]], [slot], 'digweed on potion')
        if f2.wait_for(lambda: weed[0] not in digweed_slots(), timeout=2.5):
            f2.log_event('digweed_used', slot)
            return


def process():
    """Work the potion at the pink station until the highlight goes. None, or what went wrong."""
    start = time.time()
    clicked = 0.0
    dark = 0
    while time.time() - start < STATION_LIMIT:
        if b.see(ORANGE_BGR, VIEW):
            if handle_orange():
                clicked = 0.0                            # walked off to the plant: back to the station
            continue
        if not station_lit():
            dark += 1
            if dark >= 3:
                run['at_levers'] = False
                return None
            time.sleep(random.uniform(0.12, 0.25))
            continue
        dark = 0
        if time.time() - clicked > WALK_SECS:
            if clicked:
                f2.say('Still not done - clicking the station again')
                f2.log_event('station_retry')
            b.click(STATION_BGR, 'station', VIEW)
            clicked = time.time() + random.uniform(0, 3)
            f2.human_move(*(p + random.gauss(0, 30) for p in pyautogui.position()))
        f2.idle_wait(random.uniform(0.5, 1.1), poll=(0.2, 0.4))
    return f'the station did not finish within {STATION_LIMIT}s'


def add_paste():
    f2.say('Refilling the hopper')
    if not b.click(HOPPER_BGR, 'hopper', VIEW):
        f2.say('The hopper is not on screen')
        f2.log_event('paste_failed')
        run['paste_due'] = time.time() + 120
        return
    f2.hwait(8, 0.08, lo=7, hi=10)
    f2.press_space('add paste')
    f2.hwait(1.2, 0.3, lo=0.7, hi=2.5)
    f2.log_event('paste')
    run['at_levers'] = False
    run['paste_due'] = time.time() + random.uniform(0.95, 1.1) * 60 * random.uniform(*s['paste_every'])


def deliver():
    """Hand in the potions. None, or what went wrong."""
    use_digweed()
    for attempt in range(3):
        if not b.click(BELT_BGR, 'conveyor belt', VIEW):
            return 'the conveyor belt is not on screen'
        f2.hwait(4.6, 0.1, lo=4.0, hi=6.5)
        orders = read_orders()
        if orders and not all(done for _, done in orders):
            run['potions'] += 3
            run['at_levers'] = False
            run['just_delivered'] = True
            f2.LOG.end_trip()
            f2.say(f"{run['potions']} potions handed in")
            return None
        f2.log_event('deliver_retry', attempt + 1)
    return 'the orders did not change after handing in'


def step():
    """One potion, or one hand-in."""
    if run['just_delivered']:
        f2.LOG.start_trip()
        run['just_delivered'] = False
        run['others'] = f2.occupied_slots() if f2.ensure_inventory() else []
    if s['paste_every'] and time.time() >= run['paste_due']:
        add_paste()
    if b.see(ORANGE_BGR, VIEW):
        handle_orange()

    orders = read_orders()
    if orders is None:
        run['unread'] += 1
        f2.log_event('orders_unread', run['unread'])
        if run['unread'] >= 3:
            return f"can't read the orders at the top left - see {f2._save_unknown_screen('orders')}"
        f2.reset_camera()
        f2.hwait(3, 0.3, lo=2, hi=6)
        return None
    run['unread'] = 0
    todo = [recipe for recipe, done in orders if not done]
    if todo:
        problem = None if station_lit() else mix(todo[0])     # lit already: a potion is waiting
        problem = problem or process()
    else:
        problem = deliver()
    if not problem:
        # A potion that never gets ticked off would be made forever
        def ticked_off():
            after = read_orders()
            return after is None or sum(not done for _, done in after) < len(todo)
        if todo and not f2.wait_for(ticked_off, timeout=4, poll=(0.4, 0.8)):
            problem = f'made {todo[0]}, but the order is still open'
    if not problem:
        run['fails'] = 0
        return None
    run['fails'] += 1
    run['at_levers'] = False
    f2.say(problem)
    f2.log_event('mm_problem', run['fails'], problem)
    if run['fails'] >= MAX_FAILS:
        return f"{problem} - see {f2._save_unknown_screen('mixology')}"
    if 'paste' in problem and s['paste_every'] and run['fails'] == 2:
        run['paste_due'] = 0.0                                # maybe the hopper really is empty
    b.react()
    return None


def fresh():
    run['at_levers'] = False


def finished():
    if s['total'] and run['potions'] >= s['total']:
        return 'all potions made'
    return None


if __name__ == "__main__":
    b.run('MM_Main_Game', s, step, fresh=fresh, finished=finished, resting=lambda: run['just_delivered'],
          totals=lambda: [(run['potions'], 'mixology potions')], about='Mastering Mixology')
