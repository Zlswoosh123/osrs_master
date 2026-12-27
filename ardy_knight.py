"""Pickpocket a trapped Knight of Ardougne (55 Thieving).

Before you press Start:
  - stand next to a knight that's trapped in the house, tagged BLUE (NPC Indicators)
  - pickpocket on left click
  - coins already in the inventory, so the pouches always land in the slot you set
  - food or dodgy necklaces tagged GREEN (Inventory Tags)

It clicks from the same spot while the knight is under the mouse, waits out most stuns, opens
the pouches after a varied number of pickpockets, and eats by the hitpoints on screen. If the
number can't be read it eats once per round of pouches, like the old script did.
"""
import random
import time

import pyautogui

import ardy_knight_box as m   # shows the settings window when imported
import bot_run as b
import functions2 as f2

b.place_window()
s = m.settings
POUCH = s['pouch_slot']
STUN_SECS = 4.8           # after a failed pickpocket
LOOK_EVERY = (8, 20)      # clicks between looks at everything else (login, pause, breaks)

run = {'clicks': 0, 'stuns': 0, 'left': 0, 'round': 0, 'hp': None, 'eat_at': None, 'no_pouch': 0, 'missing': 0}


def new_round():
    run['left'] = random.randint(*s['clicks'])
    run['round'] += 1
    f2.LOG.start_trip()


def eat_threshold():
    if run['eat_at'] is None:
        run['eat_at'] = random.randint(*s['eat_below'])
    return run['eat_at']


def check_health():
    """Notice a stun, eat if low. None, or a reason to stop."""
    hp = b.hitpoints()
    before, run['hp'] = run['hp'], hp
    if hp is None:
        return None
    if before is not None and hp < before:
        run['stuns'] += 1
        f2.log_event('stunned', before - hp)
        if random.random() < 0.8:                    # otherwise keep clicking through it
            time.sleep(STUN_SECS * random.uniform(0.8, 1.05))
            f2.hwait(0.3, 0.5, lo=0.1, hi=1.5)
    if s['green_item'] == 'Food' and hp < eat_threshold():
        f2.say(f'{hp} HP - eating')
        if b.eat():
            run['eat_at'] = None
            run['hp'] = b.hitpoints()
            return None
        return 'all food eaten'
    if hp < s['stop_below']:
        return f'low on hitpoints ({hp})'
    return None


def on_knight(box):
    """The pointer is well inside the knight's highlight, so there's no need to move it."""
    x, y = pyautogui.position()
    x1, x2, y1, y2 = box
    dx, dy = (x2 - x1) * 0.22, (y2 - y1) * 0.22
    return x1 + dx <= x <= x2 - dx and y1 + dy <= y <= y2 - dy


def pickpocket():
    """One click on the knight. None, or a reason to stop."""
    box = b.see(f2.BLUE_BGR)
    if box is None:
        if f2.wait_for(lambda: b.see(f2.BLUE_BGR), timeout=8):
            box = b.see(f2.BLUE_BGR)
        if box is None:
            run['missing'] += 1
            f2.say('The knight is not on screen')
            f2.log_event('knight_missing', run['missing'])
            if run['missing'] >= 3:
                return f"the knight is gone - see {f2._save_unknown_screen('no_knight')}"
            f2.reset_camera()
            return None
    run['missing'] = 0
    if on_knight(box):
        f2.human_click()
    elif not f2.click_object(f2.BLUE_BGR, region=b.VIEW, label='knight'):
        return None                                  # just stepped out of sight
    run['clicks'] += 1
    run['left'] -= 1
    f2.hwait(0.72, 0.28, lo=0.45, hi=1.7)
    if random.random() < 0.006:                      # looked away for a moment
        f2.log_event('distracted', round(f2.hwait(7, 0.5, lo=3, hi=25), 1))
    return None


def open_pouches():
    """End of a round. None, or a reason to stop."""
    f2.hwait(2.2, 0.35, lo=1.0, hi=5.0)              # the last pickpocket, or a stun, finishes
    if not f2.ensure_inventory():
        return 'the inventory would not open'
    if POUCH not in f2.occupied_slots():
        run['no_pouch'] += 1
        f2.log_event('no_pouches', run['no_pouch'])
        if run['no_pouch'] >= 2:
            return (f"no coin pouches in slot {POUCH} after two rounds "
                    f"- see {f2._save_unknown_screen('no_pouches')}")
    else:
        run['no_pouch'] = 0
        for attempt in range(3):
            b.click_slot(POUCH, 'coin pouches')
            f2.human_move(random.uniform(300, 560), random.uniform(250, 480))
            if f2.wait_for(lambda: POUCH not in f2.occupied_slots(), timeout=2.5):
                break
            f2.log_event('pouch_retry', attempt + 1)
        else:
            return (f"slot {POUCH} would not empty: are the coin pouches really there? "
                    f"- see {f2._save_unknown_screen('pouches')}")
    if s['green_item'] == 'Dodgy necklace':
        if not b.eat():                              # wearing one already: it just swaps
            f2.say('No green-tagged necklace left')
    elif s['green_item'] == 'Food' and run['hp'] is None:
        for _ in range(2 if run['round'] % 3 == 1 else 1):
            if not b.eat():
                return 'all food eaten'
            f2.hwait(1.8, 0.2, lo=1.3, hi=3.0)
    f2.LOG.end_trip()
    f2.say(f"{run['clicks']} pickpockets so far, stunned {run['stuns']} times")
    new_round()
    return None


def step():
    if run['left'] <= 0:
        return open_pouches()
    for _ in range(random.randint(*LOOK_EVERY)):
        problem = check_health() or pickpocket()
        if problem or run['left'] <= 0 or run['missing'] or f2.pause_requested():
            return problem
    return None


def finished():
    if s['total'] and run['clicks'] >= s['total']:
        return 'all pickpockets done'
    return None


def fresh():
    run['hp'] = None


if __name__ == "__main__":
    b.run('ardy_knight', s, step, begin=new_round, fresh=fresh, finished=finished,
          totals=lambda: [(run['clicks'], 'pickpocket clicks')],
          about=f"Ardougne knight, pouches in slot {POUCH}, green item: {s['green_item']}")
