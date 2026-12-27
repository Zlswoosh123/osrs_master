"""Smelt bars at the Blast Furnace (official worlds, with the dwarves running it).

Before you press Start:
  - LOCK the coal bag's inventory slot in the bank (and the goldsmith gauntlets' slot for
    gold), or deposit-all puts them away
  - ice gloves (or smiths gloves (i)) worn; coal bag that fills on left click with the bank
    open and empties on left click with it closed
  - bank quantity on All; ore, coal and gold in the bank slots you set
  - conveyor belt tagged #00ADFF (light blue), bar dispenser PINK, bank chest RED
  - money in the coffer

Every trip carries a bag of coal plus an inventory of ore, or more coal when the furnace
doesn't hold enough yet. The script keeps count of the coal inside, which gives the usual
pattern for each bar (for mithril: coal, ore, ore). With gold switched on, gold ore goes in
on the trips that would otherwise be coal, with the goldsmith gauntlets on.
"""
import random

import Blast_Furnace_box as m   # shows the settings window when imported
import bot_run as b
import functions2 as f2

b.place_window()
s = m.settings
BELT_BGR = (255, 173, 0)                 # #00ADFF
BARS_BGR = f2.PINK_BGR
BANK_BGR = f2.RED_BGR
# Seen from the dispenser, the chest can be to the right, above the inventory
BANK_VIEWS = [b.VIEW, [600, 200, 830, 425]]

COAL_PER_BAR = {'Steel': 1, 'Mithril': 2, 'Adamant': 3, 'Rune': 4}[s['bar']]
BAG = s['bag_slot']
GLOVES = s['gloves_slot'] if s['gold'] else None
KEEP = set(s['keep_slots']) | {BAG} | ({GLOVES} if s['gold'] else set())
LOAD = 28 - len(KEEP)                    # ores per trip
BAG_COAL = 27
FURNACE_COAL = 254                       # the most it holds
if s['always_log_out']:
    f2.LOGOUT_ON_LONG_BREAK_CHANCE = 1.0

# coal and ore: what's inside the furnace. ready: bars waiting in the dispenser.
run = {'bars': 0, 'gold_bars': 0, 'coal': s['coal_inside'], 'ore': 0, 'ready': 0,
       'empty_bags': 0, 'dry': 0, 'bank_view': b.VIEW, 'gauntlets_on': False}


def melt():
    """What the furnace does with what's in it."""
    n = min(run['ore'], run['coal'] // COAL_PER_BAR)
    run['ore'] -= n
    run['coal'] -= n * COAL_PER_BAR
    run['ready'] += n


def next_load():
    """'ore', 'coal' or 'gold': what this trip's inventory should be."""
    if run['ore'] or run['ready']:       # finish the last load first: ore waiting for coal, or bars left
        return 'coal'
    need = COAL_PER_BAR * LOAD
    # Iron melts on its own into iron bars, so for steel the coal has to be in there first.
    # The other ores wait for their coal, and the bag's coal goes in right after them.
    arriving = 0 if s['bar'] == 'Steel' else BAG_COAL
    if run['coal'] + arriving >= need:
        return 'ore'
    return 'gold' if s['gold'] else 'coal'


# ------------------------------------------------------------------ bank
def bank_view():
    """The part of the screen the bank chest is in. Remembered, because an open bank covers it."""
    for region in BANK_VIEWS:
        if b.see(BANK_BGR, region):
            run['bank_view'] = region
            break
    return run['bank_view']


def open_chest():
    """Click the bank chest and wait for the bank. True once it's open."""
    return f2.bank_is_open() or f2.open_bank(BANK_BGR, region=bank_view())


def empty_inventory():
    if f2.deposit_all(keep=KEEP, bank_bgr=BANK_BGR, bank_region=run['bank_view']):
        return None
    return (f'could not empty the inventory: slot(s) {b.items(KEEP)} stay full '
            f'(locked? add them to "Other locked slots")')


def check_tools():
    """Bank open: the bag and gauntlets must be where the settings say."""
    full = f2.occupied_slots()
    for slot, what in ((BAG, 'coal bag'), (GLOVES, 'goldsmith gauntlets')):
        if slot is not None and slot not in full:
            return (f'no {what} in slot {slot}: is that slot locked in the bank? Deposit-all puts it away otherwise '
                    f"- see {f2._save_unknown_screen('blast_tools')}")
    return None


def load_up(load):
    """Bank open: fill the coal bag, withdraw this trip's ore, close the bank."""
    clicks = 2 if s['gold'] else 1               # as in the old script
    for _ in range(clicks):
        f2.move_mouse(*f2.inventory_spots[BAG], click=True)
        f2.hwait(0.25, 0.4, lo=0.12, hi=0.9)
    f2.say('Filled the coal bag')
    f2.hwait(0.8, 0.25, lo=0.6, hi=1.8)
    slot = {'ore': s['ore_slot'], 'coal': s['coal_slot'], 'gold': s['gold_slot']}[load]
    return b.withdraw([slot], BANK_BGR, region=bank_view(), keep=KEEP)


# ------------------------------------------------------------------ furnace
def wear(gauntlets):
    """Goldsmith gauntlets on for smelting gold, ice gloves on for taking the bars. They
    share one inventory slot, so one click swaps them. Checks that the slot changed."""
    if GLOVES is None or run['gauntlets_on'] == gauntlets:
        return None
    for attempt in range(3):
        f2.human_move(random.uniform(560, 610), random.uniform(300, 600))    # pointer off the slot
        before = b.slot_picture(GLOVES)
        b.click_slot(GLOVES, 'goldsmith gauntlets' if gauntlets else 'ice gloves')
        f2.human_move(random.uniform(560, 610), random.uniform(300, 600))
        if f2.wait_for(lambda: b.looks_different(before, b.slot_picture(GLOVES)), timeout=2.0):
            run['gauntlets_on'] = gauntlets
            return None
        f2.log_event('gloves_retry', attempt + 1)
    return f"could not swap gloves in slot {GLOVES} - see {f2._save_unknown_screen('gloves')}"


def on_the_belt(what):
    """Put the whole inventory on the conveyor belt. None, or a reason to stop."""
    for attempt in range(5):
        if attempt:
            f2.say(f'The {what} is still in the inventory - trying the belt again')
            f2.log_event('belt_retry', attempt, what)
        if not b.click(BELT_BGR, 'conveyor belt'):
            f2.say('The conveyor belt is not on screen')
            f2.reset_camera()
        if f2.wait_for(lambda: not b.items(KEEP), timeout=random.uniform(8, 10), poll=(0.3, 0.6)):
            return None
        if not f2.in_game():
            break
    return (f'could not put the {what} on the belt (coffer empty, or old bars still in the dispenser?) '
            f"- see {f2._save_unknown_screen('belt')}")


def empty_bag():
    """Coal bag into the inventory. True if coal came out. One time without can be a missed
    click on the bag at the bank."""
    for attempt in range(2):
        b.click_slot(BAG, 'coal bag (empty it)')
        if f2.wait_for(lambda: len(b.items(KEEP)) >= 5, timeout=2.5, poll=(0.2, 0.4)):
            run['empty_bags'] = 0
            return True
        f2.log_event('bag_retry', attempt + 1)
    f2.say('No coal came out of the bag - going on without it')
    run['empty_bags'] += 1
    return False


def take_bars():
    """Collect the bars that should be ready. Returns how many came, or a reason to stop."""
    due = min(LOAD, run['ready'])
    for attempt in range(6):
        if attempt:
            f2.say('No bars yet - trying again')
            f2.log_event('bars_retry', attempt)
        if not b.click(BARS_BGR, 'bar dispenser'):
            f2.say('The bar dispenser is not on screen')
            f2.reset_camera()
        # Walk there, answer "How many would you like to take?" with space
        f2.hwait(5.0, 0.12, lo=4.2, hi=7.0)
        f2.press_space('take bars')
        if f2.wait_for(lambda: len(b.items(KEEP)) >= max(1, due - 2), timeout=2.5, poll=(0.3, 0.5)):
            run['dry'] = 0
            return len(b.items(KEEP))
        if not f2.in_game():
            break
    got = len(b.items(KEEP))
    run['dry'] = 0 if got else run['dry'] + 1
    if got or (run['dry'] < 3 and f2.in_game()):
        # Less coal in there than the count says: the rest of the ore is still waiting for it
        f2.say(f'{got} bars instead of {due} - bringing more coal')
        # (after being logged out halfway a trip, say). Still nothing then: call it empty.
        run['ore'], run['coal'] = (due - got, 0) if run['dry'] < 2 else (0, run['coal'])
        f2.log_event('bars_short', due - got)
        return got
    return (f'no bars came out (coffer empty, not enough coal, or no ice gloves?) '
            f"- see {f2._save_unknown_screen('bars')}")


# ------------------------------------------------------------------ one trip
def step():
    f2.LOG.start_trip()
    if not open_chest():
        return 'bank did not open'
    if b.items(KEEP):
        f2.say('Items already in the inventory - depositing first')
        problem = empty_inventory()
        if problem:
            return problem
    problem = check_tools()
    if problem:
        return problem
    load = next_load()
    f2.say(f"This trip: {load} (about {run['coal']} coal in the furnace)")
    f2.log_event('load', run['coal'], load)
    problem = load_up(load)
    if problem:
        return problem

    problem = wear(gauntlets=load == 'gold') or on_the_belt(load)
    if problem:
        return problem
    if load == 'coal':
        run['coal'] += LOAD
    elif load == 'ore':
        run['ore'] += LOAD
    else:
        run['ready'] += LOAD
    melt()
    f2.hwait(0.4, 0.35, lo=0.2, hi=1.2)
    if empty_bag():
        problem = on_the_belt('coal')
        if problem:
            return problem
        run['coal'] = min(FURNACE_COAL, run['coal'] + BAG_COAL)
        melt()
    elif run['empty_bags'] >= 3:
        return f"no coal came out of the bag in slot {BAG} - see {f2._save_unknown_screen('coal_bag')}"

    collected = run['ready'] > 0
    if collected:
        f2.hwait(1.0, 0.25, lo=0.7, hi=2.0)
        if load == 'gold':                       # ice gloves before the gold melts would cost XP
            f2.hwait(1.8, 0.2, lo=1.3, hi=3.0)
        problem = wear(gauntlets=False)
        if problem:
            return problem
        got = take_bars()
        if isinstance(got, str):
            return got
        run['ready'] = 0
        run['gold_bars' if load == 'gold' else 'bars'] += got
        f2.say(f"{run['bars']} {s['bar'].lower()} bars" + (f", {run['gold_bars']} gold" if s['gold'] else ''))
    if not open_chest():
        return 'bank did not open'
    if collected:
        problem = empty_inventory()
        if problem:
            return problem
    f2.LOG.end_trip()
    return None


def begin():
    f2.say('Reminder: the coal bag' + (' and goldsmith gauntlets' if s['gold'] else '') +
           ' must be in LOCKED bank slots, or deposit-all puts them away')
    return None


def finished():
    if s['total'] and run['bars'] >= s['total']:
        return 'all bars smelted'
    return None


def totals():
    made = [(run['bars'], f"{s['bar'].lower()} bars")]
    return made + ([(run['gold_bars'], 'gold bars')] if s['gold'] else [])


if __name__ == "__main__":
    b.run('Blast_Furnace', s, step, begin=begin, finished=finished, totals=totals,
          about=f"Blast Furnace: {s['bar']} bars" + (' and gold' if s['gold'] else ''))
