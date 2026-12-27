"""Giants' Foundry, the whole loop: commission, mould, metals, pour, refine, hand in.
(Built on Giants_Foundry_Simple.py. Not run in the game yet: expect to fix some click spots,
waits or colours the first time.)

Before you press Start:
  - RuneLite's Giants' Foundry plugin on: GREEN = the machine to use now, PINK = the lava or
    waterfall when the temperature is off, BLUE = the next thing to click (Kovac, mould jig,
    crucible), YELLOW = bank chest
  - best moulds sorted to the top of each list
  - ice gloves (or smiths gloves (i)) worn and the inventory EMPTY: a sword takes 28 bars
  - the two metals in the bank slots you set

You can start with a sword in hand, with the mould window open, or with nothing.
Breaks happen after the mould is set, when there's nothing in your hands to cool down.
"""
import random
import time

import pyautogui

import bot_run as b
import functions2 as f2
import Giants_Foundry_box as m   # shows the settings window when imported

b.place_window()
s = m.settings
VIEW = f2.SEARCH_REGION
MACHINE_BGR, HEAT_BGR, NEXT_BGR = f2.GREEN_BGR, f2.PINK_BGR, f2.BLUE_BGR
BANK_BGR, SWEET_BGR = f2.YELLOW_BGR, f2.PURPLE_BGR

KEYS = {'Bronze': '1', 'Iron': '2', 'Steel': '3', 'Mithril': '4', 'Adamant': '5', 'Rune': '6'}
METALS = [(s['metal1'], s['bank_slot1'])]
if s['metal2'] != '(none)':
    METALS.append((s['metal2'], s['bank_slot2']))
BARS_EACH = 28 // len(METALS)

# The mould window (x1, x2, y1, y2): the three part tabs, the top of the list, "Set"
MOULD_TABS = [(105, 150, 315, 324), (105, 150, 355, 365), (105, 150, 397, 408)]
MOULD_TOP = (268, 384, 325, 333)
MOULD_SET = (438, 480, 270, 282)

STAGES = ['commission', 'mould', 'metals', 'crucible', 'pour', 'forge']
MAX_FAILS = 4
LOST_SECS = 45                            # forging with nothing highlighted for this long

run = {'swords': 0, 'stage': None, 'fails': 0, 'seen_at': 0.0, 'done_looks': 0, 'trip': False}


def seen(bgr):
    return b.see(bgr, VIEW) is not None


def mould_window():
    return f2.icon_check(name='GF_Menu.PNG', image='menu_title.png', left=170, top=182, right=450, bottom=215) > 0


def off_the_object():
    """Hovering changes a highlight's colour, so rest the mouse just beside it."""
    x, y = pyautogui.position()
    f2.human_move(x + random.gauss(0, 12), y + random.uniform(38, 65), .08, .2)


# ------------------------------------------------------------------ refining
def heat():
    """Hold the sword in the lava or waterfall until the temperature is right."""
    f2.say('Temperature is off - fixing it')
    start = time.time()
    again = 0.0
    dark = 0
    while time.time() - start < 45:
        if not seen(HEAT_BGR):
            dark += 1
            if dark >= 2:
                return
            time.sleep(0.05)
            continue
        dark = 0
        if time.time() >= again:
            if again:
                f2.log_event('heat_retry')
            b.click(HEAT_BGR, 'lava / waterfall', VIEW)
            off_the_object()
            again = time.time() + random.uniform(7, 10)
        time.sleep(random.uniform(0.05, 0.12))


def work():
    """Use the machine until its highlight goes. Quick looks: working on past the right
    temperature damages the sword."""
    b.click(MACHINE_BGR, 'machine', VIEW)
    off_the_object()
    end = time.time() + 25
    sweet_at = 0.0
    while time.time() < end:
        if s['sweet_spots'] and time.time() > sweet_at and seen(SWEET_BGR):
            b.click(SWEET_BGR, 'sweet spot', VIEW)      # once: extra clicks miss the action
            off_the_object()
            f2.log_event('sweet_spot')
            sweet_at = time.time() + 8
        elif not seen(MACHINE_BGR) and not (s['sweet_spots'] and seen(SWEET_BGR)):
            return
        time.sleep(random.uniform(0.04, 0.1))
    f2.log_event('machine_timeout')


def forge():
    """One look and one action on the sword. None, or a reason to stop."""
    if seen(HEAT_BGR):
        heat()
    elif seen(MACHINE_BGR):
        work()
    elif seen(NEXT_BGR) or seen(SWEET_BGR):
        run['done_looks'] += 1
        if run['done_looks'] >= 4:                       # nothing left to refine: hand it in
            run['done_looks'] = 0
            run['stage'] = 'commission'
            run['trip'] = True
        time.sleep(random.uniform(0.2, 0.4))
        return None
    else:
        if time.time() - run['seen_at'] > LOST_SECS:
            return f"nothing highlighted while refining - see {f2._save_unknown_screen('foundry')}"
        time.sleep(random.uniform(0.1, 0.3))
        return None
    run['done_looks'] = 0
    run['seen_at'] = time.time()
    f2.hwait(0.22, 0.4, lo=0.08, hi=0.8)
    return None


# ------------------------------------------------------------------ a new sword
def talk(at_least):
    """Space through what Kovac says: that many times, and on for as long as the chat box
    shows "Click here to continue"."""
    for n in range(6):
        f2.hwait(0.9, 0.25, lo=0.6, hi=2.0)
        if n >= at_least and not f2.dialog_open():
            return
        f2.focus_game()
        pyautogui.press('space')


def commission():
    """Kovac: hand in the last sword, take the next commission, open the mould jig."""
    if mould_window():
        return None
    if not f2.dialog_open():                             # else he's still talking to you
        if not b.click(NEXT_BGR, 'Kovac', VIEW):
            return 'nothing blue on screen (Kovac or the mould jig)'
        f2.wait_for(f2.dialog_open, timeout=8, poll=(0.3, 0.6))
    talk(2)
    f2.focus_game()
    pyautogui.press('1')
    f2.hwait(1.0, 0.25, lo=0.7, hi=2.0)
    talk(0)
    b.click(NEXT_BGR, 'mould jig', VIEW)
    if f2.wait_for(mould_window, timeout=6, poll=(0.3, 0.6)):
        if run['trip']:                                  # a sword really was handed in
            run['trip'] = False
            run['swords'] += 1
            f2.LOG.end_trip()
            f2.say(f"{run['swords']} swords handed in")
        return None
    return 'the mould window did not open'


def mould():
    """Pick the top mould for each part and set them."""
    for tab in MOULD_TABS:
        f2.move_mouse(*tab, click=True)
        f2.hwait(0.9, 0.25, lo=0.6, hi=1.8)
        f2.move_mouse(*MOULD_TOP, click=True)
        f2.hwait(0.9, 0.25, lo=0.6, hi=1.8)
    f2.move_mouse(*MOULD_SET, click=True)
    if f2.wait_for(lambda: not mould_window(), timeout=3, poll=(0.3, 0.5)):
        return None
    return 'the mould window did not close after setting the moulds'


def metals():
    """28 bars from the bank."""
    if len(f2.occupied_slots()) >= 28:
        return None
    if not f2.open_bank(BANK_BGR, region=VIEW):
        return 'bank did not open'
    if f2.occupied_slots() and not f2.deposit_all(bank_bgr=BANK_BGR, bank_region=VIEW):
        return 'could not empty the inventory (a locked slot? a sword needs all 28)'
    problem = b.withdraw([slot for _, slot in METALS], BANK_BGR, region=VIEW, x_amount=BARS_EACH)
    if problem:
        return problem
    return None if len(f2.occupied_slots()) >= 28 else 'fewer than 28 bars in the inventory'


def crucible():
    """Put both metals in."""
    for i, (metal, _) in enumerate(METALS):
        left_over = 28 - BARS_EACH * (i + 1)
        for attempt in range(3):
            if len(f2.occupied_slots()) <= left_over:
                break
            if not b.click(NEXT_BGR, 'crucible', VIEW):
                return 'the crucible is not blue on screen'
            if i == 0 and attempt == 0:
                f2.hwait(3.6, 0.12, lo=3.0, hi=5.0)      # walk there
            else:
                f2.hwait(1.3, 0.25, lo=0.8, hi=2.5)
            f2.focus_game()
            pyautogui.press(KEYS[metal])
            f2.say(f'Adding {metal.lower()} (key {KEYS[metal]})')
            if f2.wait_for(lambda: len(f2.occupied_slots()) <= left_over, timeout=5, poll=(0.3, 0.5)):
                break
            f2.log_event('crucible_retry', attempt + 1, metal)
        else:
            return f'the {metal.lower()} bars would not go in the crucible'
        f2.hwait(0.7, 0.3, lo=0.4, hi=1.8)
    return None


def pour():
    """Pour the crucible (green), then pick the sword up from the mould jig (blue)."""
    if not b.click(MACHINE_BGR, 'crucible (pour)', VIEW):
        if not seen(NEXT_BGR):
            return 'nothing to pour on screen'
    else:
        f2.hwait(7, 0.08, lo=6, hi=9)
    for _ in range(5):
        # In hand: a machine or the temperature lights up and nothing blue is left
        if seen(HEAT_BGR) or (seen(MACHINE_BGR) and not seen(NEXT_BGR)):
            return None
        b.click(NEXT_BGR, 'mould jig (pick up the sword)', VIEW)
        f2.wait_for(lambda: seen(HEAT_BGR), timeout=random.uniform(5, 7), poll=(0.2, 0.4))
    return 'could not pick up the sword from the mould jig (ice gloves on?)'


ACTIONS = {'commission': commission, 'mould': mould, 'metals': metals, 'crucible': crucible, 'pour': pour}


def where_are_we():
    """Starting, or back after a break: work out the stage from the screen."""
    if mould_window():
        return 'mould'
    if seen(HEAT_BGR) or (seen(MACHINE_BGR) and not seen(NEXT_BGR)):
        return 'forge'
    return 'commission'


def step():
    if run['stage'] is None:
        run['stage'] = where_are_we()
        run['seen_at'] = time.time()
        f2.say(f"Starting at: {run['stage']}")
    stage = run['stage']
    if stage == 'forge':
        return forge()
    if stage == 'metals':
        f2.LOG.start_trip()
    problem = ACTIONS[stage]()
    if not problem:
        run['fails'] = 0
        run['stage'] = STAGES[STAGES.index(stage) + 1]
        run['seen_at'] = time.time()
        return None
    run['fails'] += 1
    f2.say(problem)
    f2.log_event('foundry_problem', run['fails'], f'{stage}: {problem}')
    if run['fails'] >= MAX_FAILS or 'out of materials' in problem or 'ran out' in problem:
        return problem if 'see ' in problem else f"{problem} - see {f2._save_unknown_screen('foundry')}"
    if stage == 'mould' and not mould_window():
        run['stage'] = 'commission'
    b.react()
    return None


def fresh():
    """Breaks come right after the moulds are set, and the game remembers them."""
    if run['stage'] != 'metals':
        run['stage'] = None


def finished():
    if s['total'] and run['swords'] >= s['total']:
        return 'all swords made'
    return None


if __name__ == "__main__":
    b.run('Giants_Foundry', s, step, fresh=fresh, finished=finished,
          resting=lambda: run['stage'] == 'metals',
          totals=lambda: [(run['swords'], 'giant swords')],
          about="Giants' Foundry: " + ' + '.join(metal for metal, _ in METALS))
