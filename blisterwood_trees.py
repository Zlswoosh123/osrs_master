"""Chop a bloodwood tree for buckets of sap (77 Woodcutting, The Blood Moon Rises).

Before you press Start:
  - stand next to the tree, tagged BLUE (Object Markers), with your own tile tagged PINK
    (Ground Markers): clicking yourself pulls the axe back
  - empty buckets in the inventory, axe equipped

For each bucket: pull the axe back twice, chop, and repeat until the tree is wounded. Then
tap it now and then until the bucket is full. The game puts the next bucket down by itself.
Stops when every bucket you started with is full.
"""
import random
import time

import cv2
import numpy as np

import blisterwood_trees_box as m   # shows the settings window when imported
import bot_run as b
import functions2 as f2

b.place_window()
s = m.settings
BUCKET = 'bucket.png'
SAP = 'bloodwood_sap.png'
MAX_OFF = 0.04            # how far a slot may be from a bucket picture and still be one
FILL_SECS = 120           # tap for this long before deciding the tree needs more chopping
MAX_REWOUNDS = 2

run = {'sap': 0, 'goal': 0, 'wounded': False, 'rewounds': 0, 'fresh_bucket': True, 'missing': 0}


def look():
    """(empty buckets, buckets of sap). The two are the same shape and differ only in what's
    inside, so each slot goes to the picture it is closest to."""
    img, left, top = f2._inventory_shot(pad=16)
    bgr = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_RGB2BGR)
    counts = {BUCKET: 0, SAP: 0}
    for x1, x2, y1, y2 in f2.inventory_spots:
        slot = bgr[y1 - 6 - top:y2 + 16 - top, x1 - 8 - left:x2 + 8 - left]
        off = {name: float(cv2.matchTemplate(slot, f2._item_template(name), cv2.TM_SQDIFF_NORMED).min())
               for name in counts}
        best = min(off, key=off.get)
        if off[best] <= MAX_OFF:
            counts[best] += 1
    return counts[BUCKET], counts[SAP]


def buckets():
    return look()[0]


def saps():
    return look()[1]


def count_buckets():
    """What's left to fill, from what the inventory shows."""
    if not f2.ensure_inventory():
        return 'the inventory would not open'
    run['goal'] = run['sap'] + buckets()
    f2.say(f"{run['goal'] - run['sap']} empty buckets to fill")
    if run['goal'] == run['sap']:
        return 'all buckets filled' if run['sap'] else 'no empty buckets in the inventory'
    return None


def missing(what):
    """A highlight isn't there. None (try again), or a reason to stop."""
    run['missing'] += 1
    f2.say(f'{what} is not on screen')
    f2.log_event('missing', run['missing'], what)
    if run['missing'] >= 4:
        return f"{what} is not on screen - see {f2._save_unknown_screen('bloodwood')}"
    f2.hwait(2, 0.4, lo=1, hi=5)
    f2.reset_camera()
    return None


def chop():
    """Pull the axe back twice (both on yourself), then swing at the tree."""
    if not b.click(f2.PINK_BGR, 'yourself (pull the axe back)'):
        return missing('your pink tile')
    f2.hwait(0.18, 0.35, lo=0.08, hi=0.5)
    f2.human_click()                                 # same spot, so no need to move
    f2.hwait(1.3, 0.12, lo=1.1, hi=2.2)
    if not b.click(f2.BLUE_BGR, 'tree'):
        return missing('the blue tree')
    run['missing'] = 0
    f2.hwait(0.7, 0.15, lo=0.55, hi=1.4)
    return None


def wound(chops):
    """None once that many chops are done, or a reason to stop."""
    f2.say(f'Wounding the tree ({chops} chops)')
    done = 0
    while done < chops:
        if f2.pause_requested():
            return None
        problem = chop()
        if problem:
            return problem
        if not run['missing']:
            done += 1
        if done % 10 == 0 and not f2.in_game():
            return None
        if random.random() < 0.01:
            f2.log_event('distracted', round(f2.hwait(6, 0.5, lo=3, hi=20), 1))
    run['wounded'] = True
    return None


def drain():
    """Tap the tree until a new bucket of sap arrives. None, or a reason to stop."""
    before = saps()
    end = time.time() + FILL_SECS
    while time.time() < end:
        if not b.click(f2.BLUE_BGR, 'tree (tap)'):
            problem = missing('the blue tree')
            if problem:
                return problem
        else:
            run['missing'] = 0
        got_one = b.idle(random.uniform(*s['tap_every']), lambda: saps() > before or f2.pause_requested())
        if saps() > before:
            run['sap'] += 1
            run['wounded'], run['fresh_bucket'], run['rewounds'] = False, True, 0
            f2.log_event('sap', run['sap'])
            f2.LOG.end_trip()
            f2.say(f"{run['sap']}/{run['goal']} buckets filled")
            b.react()
            return None
        if got_one or not f2.inventory_tab_open():   # a pause, or the inventory got closed
            f2.ensure_inventory()
            return None
    run['rewounds'] += 1
    f2.log_event('no_sap', run['rewounds'])
    if run['rewounds'] > MAX_REWOUNDS:
        return f"no sap after {run['rewounds']} tries at this tree - see {f2._save_unknown_screen('no_sap')}"
    f2.say('No sap yet - the tree may need more chopping')
    run['wounded'] = False
    return None


def step():
    if run['fresh_bucket']:
        f2.LOG.start_trip()
        run['fresh_bucket'] = False
    if run['wounded']:
        return drain()
    chops = random.randint(*s['chops'])
    return wound(max(1, chops // 2) if run['rewounds'] else chops)


def fresh():
    """Logging out clears the tree and takes the bucket under it, so count again."""
    run['wounded'], run['rewounds'], run['fresh_bucket'] = False, 0, True
    if f2.ensure_inventory():
        run['goal'] = run['sap'] + buckets()


def finished():
    if run['goal'] and run['sap'] >= run['goal']:
        return 'all buckets filled'
    return None


if __name__ == "__main__":
    b.run('blisterwood_trees', s, step, begin=count_buckets, fresh=fresh, finished=finished,
          resting=lambda: run['fresh_bucket'],
          totals=lambda: [(run['sap'], 'buckets of bloodwood sap')], about='Bloodwood tree')
