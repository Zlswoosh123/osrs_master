"""
Guardians of the Rift - milestone 1: the core loop on a mass world.

  between games  -> repair pouches if due, maybe a long break (sometimes outside the
                    door), then cross the shortcut and wait by the large remains
  0 - 85s        -> mine the large remains
  then, repeated -> workbench (essence, fill pouches, essence again)
                 -> altar: highest cell tier you can use, closer one on a tie, skipping
                    one about to switch; craft, empty pouches, craft, exit portal
                 -> power up the Great Guardian, deposit runes at the pool
                 -> out of fragments: huge remains portal if it's open, else mine the
                    large remains again
  game over      -> log it, back to the top

Everything is read off the screen (gotr_vision.py): the top-left GOTR box for the game
phase / open altars / timers / portal, highlights for where to click, the inventory for
what you're carrying. Not in this milestone: cells, barriers, rift guardians, rewards.

SETUP (RuneLite) - highlight colours, names as in functions2.py:
  GOTR Helper plugin: Elemental outline GREEN, Catalytic outline RED; essence pile and
      cell table outlines OFF
  Object markers:
      Great Guardian TEAL          Workbench YELLOW        Deposit pool BLUE
      Shortcut, temple side ORANGE Shortcut, remains side VIOLET (#8000FF)
      Large remains PINK           Huge remains PINK       Door PURPLE
      Huge-remains portal (each spot it opens) and the way back: DARK_YELLOW (#8F8F04)
      Inside every altar room: altar YELLOW, exit portal TEAL
      Uncharged cells table DARK_PINK (#A20199)
  GOTR Helper cell tiles: outline on for every tier, location Closest, and all four tier
      colours (weak/medium/strong/overcharged) DARK_BLUE #FF0000B5
  Pouch: left-click fills an empty pouch and empties a full one (or set shift-click = Empty
      in Menu Entry Swapper and pick that in the settings)
  NPC Contact: left-click = Dark Mage (if pouch repair is on)
  Mining plugin box on (the "Mining" / "NOT mining" box) - used to notice mining stopped
Start inside the temple (or just outside the door) with only the keep items + pouches.
"""
import os
import random
import time

import numpy as np
import pyautogui
import win32gui
import yaml

import core
import functions2 as f2
import gotr_vision as gv
import gotr_box as m   # shows the settings window when imported


def gfindWindow(data):
    hwnd = f2.client_window()      # the window the rotation runner picked, else by title
    win32gui.SetActiveWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)


with open("pybot-config.yaml", "r") as yamlfile:
    data = yaml.load(yamlfile, Loader=yaml.FullLoader)
try:
    gfindWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()

s = m.settings
f2.CAMERA_ZOOM = s['camera_zoom']
f2.set_ge_color(None)


def _rgb(bgr):
    return tuple(int(v) for v in bgr[::-1])


# What's highlighted in which colour (see SETUP above). Change a colour here if you tag
# something differently in RuneLite.
COLORS = {
    'elemental':        _rgb(f2.GREEN_BGR),
    'catalytic':        _rgb(f2.RED_BGR),
    'great_guardian':   _rgb(f2.TEAL_BGR),
    'workbench':        _rgb(f2.YELLOW_BGR),
    'pool':             _rgb(f2.BLUE_BGR),
    'shortcut_temple':  _rgb(f2.ORANGE_BGR),
    'shortcut_remains': _rgb(f2.VIOLET_BGR),
    'remains':          _rgb(f2.PINK_BGR),
    'portal':           _rgb(f2.DARK_YELLOW_BGR),
    'huge_remains':     _rgb(f2.PINK_BGR),
    'huge_exit':        _rgb(f2.DARK_YELLOW_BGR),
    'door':             _rgb(f2.PURPLE_BGR),
    'altar':            _rgb(f2.YELLOW_BGR),
    'altar_exit':       _rgb(f2.TEAL_BGR),
    'cell_table':       _rgb(f2.DARK_PINK),
    'cell_tile':        _rgb(f2.DARK_BLUE_BGR),
}
GG_MIN_PIXELS = 250            # the Great Guardian's outline is big; an altar room's exit ring is tiny
FULL = len(f2.inventory_spots)  # 28
OPEN_AT = 120                  # the first altars open 2:00 into the game

POUCHES = s['pouches']                         # [(slot, name, capacity)]
SHIFT_EMPTY = s.get('pouch_click') == 'shift'   # else left-click: fills when empty, empties when not
POUCH_SLOTS = [p[0] for p in POUCHES]
KEEP = set(s['keep_slots']) | set(POUCH_SLOTS)

R = dict(side='temple', outside_since=None, last_phase=None, exit_offset=None, frag_slot=None, cell_slot=None, charged_slot=None, charging=False, cell_fails=0, inv='unknown', stored={p[0]: 0 for p in POUCHES},
         needs_repair=False, games=0, games_since_repair=0, game_open=False,
         energy={'elemental': 0, 'catalytic': 0}, essence_crafted=0, total_energy=0,
         trips=0, problems=0)


class GameEnded(Exception):
    """The game finished (or the GOTR box went away) in the middle of something."""


class Stuck(Exception):
    """Something didn't work after retries; the main loop decides what to do."""


# ------------------------------------------------------------------ looking
def shot():
    return np.array(pyautogui.screenshot(region=(0, 0, 865, 830)).convert('RGB'))


OUTSIDE_CONFIRM = 5.0          # the GOTR box vanishes for a moment on every teleport's loading screen


def look(game_check=True):
    img = shot()
    ui = gv.read_ui(img)
    # 'outside', and 'ended' without the cyan bar, only count once they've lasted a few
    # seconds: a loading screen or one unreadable frame of the timer isn't the game ending
    shaky = ui['phase'] == 'outside' or (ui['phase'] == 'ended' and not ui['won'])
    if shaky:
        if R['outside_since'] is None:
            R['outside_since'] = time.time()
        if time.time() - R['outside_since'] < OUTSIDE_CONFIRM and R['last_phase'] not in (None, 'outside', 'ended'):
            ui = dict(ui, phase=R['last_phase'], blip=True)
    else:
        R['outside_since'] = None
        R['last_phase'] = ui['phase']
    if ui['timer'] is None and ui['phase'] in ('opening', 'active') and not ui.get('blip'):
        save_timer_crop(img)
    if game_check and R['game_open'] and ui['phase'] in ('lobby', 'ended', 'outside'):
        if not (ui['phase'] == 'outside' and R['side'] == 'huge'):   # the box may hide out there
            raise GameEnded(ui['phase'])
    return img, ui


def save_timer_crop(img):
    """Keep a picture of an altar timer we couldn't read (at most one a minute), so the
    digit it tripped on can be added to the font."""
    if time.time() - R.get('timer_crop_at', 0) < 60:
        return
    R['timer_crop_at'] = time.time()
    try:
        import cv2
        os.makedirs('logs', exist_ok=True)
        l, t, r, b = gv.TIMER_AREA
        path = f"logs/gotr_timer_{time.strftime('%H%M%S')}.png"
        cv2.imwrite(path, cv2.cvtColor(img[t - 4:b + 4, l - 4:r + 4], cv2.COLOR_RGB2BGR))
        f2.say(f'Could not read the altar timer - saved {path}')
    except Exception:
        pass


def find(what, img):
    found = gv.blobs(img, COLORS[what], outlines_only=what in ('elemental', 'catalytic'))
    if what == 'great_guardian':
        found = [b for b in found if b['pixels'] >= GG_MIN_PIXELS]
    elif what == 'altar_exit':
        found = [b for b in found if b['pixels'] < GG_MIN_PIXELS]   # never the Great Guardian
    return found


def nearest(what, img):
    found = find(what, img)
    return found[0] if found else None


# Structures only the temple has. Not the guardian outlines (a stray green/red in an
# altar room - the earth altar showed one) and not the door (its dark purple can turn up
# in dark rooms like cosmic's).
TEMPLE_ONLY = ('great_guardian', 'pool', 'cell_table', 'shortcut_temple', 'shortcut_remains')


def temple_score(img):
    """How sure we are this is the temple: the Great Guardian counts 2, each other
    landmark 1. The temple scores 3+ from anywhere; an altar room 0 (one stray match = 1)."""
    return sum((2 if what == 'great_guardian' else 1) for what in TEMPLE_ONLY if find(what, img))


def in_altar_room(img):
    """The altar's yellow, and the temple's own landmarks (all but maybe a stray) absent."""
    return bool(find('altar', img)) and temple_score(img) < 2


def in_temple(img):
    return temple_score(img) >= 2


def shortcut_side(img):
    """'temple' / 'remains' from where you stand along the shortcut's own direction (from
    its temple end to its remains end): past the remains end = remains side. Works from
    anywhere on screen, unlike 'which end is nearer'. None while on it / can't tell."""
    a, b = nearest('shortcut_temple', img), nearest('shortcut_remains', img)
    if not a or not b:
        return None
    ax, ay = b['cx'] - a['cx'], b['cy'] - a['cy']
    length2 = ax * ax + ay * ay
    if length2 < 25:
        return None
    t = ((gv.PLAYER[0] - a['cx']) * ax + (gv.PLAYER[1] - a['cy']) * ay) / length2
    if t > 0.7:
        return 'remains'
    if t < 0.3:
        return 'temple'
    return None


def save_screen(tag):
    try:
        os.makedirs('logs', exist_ok=True)
        path = f"logs/gotr_{tag}_{time.strftime('%H%M%S')}.png"
        pyautogui.screenshot(region=(0, 0, 865, 830)).save(path)
        f2.say(f'Saved a screenshot: {path}')
    except Exception:
        pass


# ------------------------------------------------------------------ inventory
def occupied():
    f2.ensure_inventory()
    return set(f2.occupied_slots())


def free_items(occ=None):
    """Slots holding essence / runes / stones: everything but the keep items, the
    fragment stack and the cells."""
    occ = occupied() if occ is None else occ
    skip = set(KEEP)
    for key in ('frag_slot', 'cell_slot', 'charged_slot'):
        if R[key] is not None:
            skip.add(R[key])
    return sorted(occ - skip)


def have_frags(occ=None):
    occ = occupied() if occ is None else occ
    return R['frag_slot'] is not None and R['frag_slot'] in occ


def pouch_room():
    """Essence the pouches can still take right now. Left-click pouches only fill when
    empty, so a part-filled one counts as full."""
    room = 0
    for slot, _, cap in POUCHES:
        if SHIFT_EMPTY or R['stored'][slot] == 0:
            room += max(0, cap - R['stored'][slot])
    return room


def stored():
    return sum(R['stored'].values())


# ------------------------------------------------------------------ human bits
def react():
    """The pause before noticing something changed: quick when focused, slower when not.
    Short here - mid-game you pay attention."""
    if f2.lapse(0.06, typical=3.5, lo=1.5, hi=9):
        pass
    elif f2.attention() == 'focused':
        f2.hwait(0.45, 0.45, lo=0.18, hi=1.6)
    else:
        f2.hwait(1.1, 0.5, lo=0.4, hi=4)


def idle_bit():
    """Something the hand does while waiting a few seconds."""
    r = random.random()
    if r < 0.07:
        f2._fidget()
    elif r < 0.09:
        f2._wander()


def wait_until(cond, timeout, poll=(0.35, 0.7), idle=True):
    """Poll cond(img, ui) until truthy. Raises GameEnded. Returns its value, None on timeout."""
    end = time.time() + timeout
    while time.time() < end:
        img, ui = look()
        value = cond(img, ui)
        if value:
            return value
        if idle:
            idle_bit()
        time.sleep(random.uniform(*poll))
    return None


def _floor_beside(box):
    x, y, w, h = box
    gap = random.uniform(6, 16)
    side = random.choice('lrtb')
    if side == 'l':
        return x - gap, y + random.uniform(0, h)
    if side == 'r':
        return x + w + gap, y + random.uniform(0, h)
    if side == 't':
        return x + random.uniform(0, w), y - gap
    return x + random.uniform(0, w), y + h + gap


def click_target(what, label=None, pick=None, allow_miss=True):
    """Find a highlight, move to a point inside it, take another look (the camera follows
    you while you walk, so things slide on screen) and click. Sometimes clicks the floor
    beside it first and corrects, like a person. Returns False if it isn't in sight."""
    label = label or what.replace('_', ' ')
    img = shot()
    found = find(what, img)
    if not found:
        return False
    blob = pick(found) if pick else found[0]
    if blob is None:
        return False
    if allow_miss and random.random() < f2.MISCLICK_RATE:
        f2.human_move(*_floor_beside(blob['box']))
        f2.human_click()
        f2.log_event('misclick', detail=f'{label} (floor beside it)')
        f2._notice_miss()
        img = shot()
        found = find(what, img)
        if not found:
            return False
        blob = min(found, key=lambda b: np.hypot(b['cx'] - blob['cx'], b['cy'] - blob['cy']))
    x, y = gv.click_point(img, blob)
    f2.human_move(x, y)
    img2 = shot()                                  # did it slide while the mouse moved?
    again = find(what, img2)
    if again:
        b2 = min(again, key=lambda b: np.hypot(b['cx'] - blob['cx'], b['cy'] - blob['cy']))
        if np.hypot(b2['cx'] - blob['cx'], b2['cy'] - blob['cy']) > 5:
            x, y = gv.click_point(img2, b2)
            f2.human_move(x, y, .05, .15)
    f2.human_click()
    f2.say(f'Clicked {label}')
    return True


def click_slot(slot, label, shift=False):
    f2.ensure_inventory()
    if shift:
        pyautogui.keyDown('shift')
        time.sleep(random.uniform(0.05, 0.14))
    try:
        f2.move_mouse(*f2.inventory_spots[slot], click=True)
    finally:
        if shift:
            time.sleep(random.uniform(0.03, 0.1))
            pyautogui.keyUp('shift')
    f2.say(f'Clicked {label} (slot {slot})' + (' with shift' if shift else ''))


def count_change(before, timeout, direction=0):
    """Wait for the number of occupied slots to change from `before` (direction +1/-1:
    only that way). Returns the new count, or None."""
    def cond(img, ui):
        now = len(occupied())
        if now != before and (direction == 0 or (now - before) * direction > 0):
            return now
        return None
    return wait_until(cond, timeout, poll=(0.3, 0.55), idle=False)


def wait_quiet(quiet_secs=3.0, max_wait=60):
    """Wait until the inventory stops changing for quiet_secs (crafting/mining finished)."""
    last = len(occupied())
    since = time.time()
    end = time.time() + max_wait
    while time.time() < end:
        look()                                     # game-over check
        time.sleep(random.uniform(0.5, 0.9))
        now = len(occupied())
        if now != last:
            last, since = now, time.time()
        elif time.time() - since >= quiet_secs:
            return last
        if now >= FULL:
            return now
        idle_bit()
    return last


# ------------------------------------------------------------------ moving around
def current_side():
    """Which side of the shortcut we're on, from the screen when it can tell (a game
    ending mid-crossing can leave R['side'] behind), else what we last knew."""
    img = shot()
    if R['side'] in ('temple', 'remains'):
        seen = shortcut_side(img)
        if seen and seen != R['side']:
            f2.say(f"Actually on the {seen} side")
            R['side'] = seen
    return R['side']


def cross(to):
    """Cross the agility shortcut to 'remains' or 'temple'."""
    if current_side() == to:
        return True
    what = 'shortcut_temple' if to == 'remains' else 'shortcut_remains'
    for attempt in range(3):
        if not click_target(what, label=f'shortcut (to the {to} side)'):
            f2.hwait(1.2, 0.3, lo=0.6, hi=2.5)
            continue
        if wait_until(lambda img, ui: shortcut_side(img) == to, timeout=16):
            R['side'] = to
            react()
            return True
        f2.log_event('cross_retry', attempt + 1, to)
    save_screen(f'cross_{to}')
    raise Stuck(f'could not cross the shortcut to the {to} side')


def go_temple():
    """Back to the main temple floor from wherever we are."""
    if R['side'] == 'altar' and not in_altar_room(shot()):
        R['side'] = 'temple'                        # the game ended and put us out
    if current_side() == 'remains':
        cross('temple')
    elif R['side'] == 'altar':
        leave_altar()
    elif R['side'] == 'huge':
        leave_huge()


def remember_exit():
    """Some altar rooms have several exit portals (cosmic has four). On arrival we stand
    by the one we came through: remember where it is from the altar, to leave by it."""
    img = shot()
    altar, exits = nearest('altar', img), find('altar_exit', img)
    R['exit_offset'] = None
    if altar and exits:
        came = exits[0]
        R['exit_offset'] = (came['cx'] - altar['cx'], came['cy'] - altar['cy'])


def _our_exit(found):
    """The exit portal we came in by (same place relative to the altar), else the nearest."""
    altar = nearest('altar', shot())
    if R['exit_offset'] is None or altar is None or len(found) == 1:
        return found[0]
    dx, dy = R['exit_offset']
    return min(found, key=lambda b: np.hypot(b['cx'] - altar['cx'] - dx, b['cy'] - altar['cy'] - dy))


def leave_altar():
    for attempt in range(3):
        if not in_altar_room(shot()) and not in_altar_room(shot()):   # already out (game ended)
            R['side'] = 'temple'
            return
        if click_target('altar_exit', label='exit portal', pick=_our_exit):
            if wait_until(lambda img, ui: in_temple(img), timeout=12):
                R['side'] = 'temple'
                return
        f2.hwait(1.0, 0.3, lo=0.5, hi=2)
    save_screen('leave_altar')
    raise Stuck('could not leave the altar room')


LANDMARKS = ('great_guardian', 'workbench', 'pool', 'remains', 'shortcut_temple', 'shortcut_remains',
             'cell_table', 'door')


def _landmarks(img):
    out = []
    for what in LANDMARKS:
        out += [(what, b['cx'], b['cy']) for b in find(what, img)]
    return out


def _scene_shift(before, after):
    """How far the scene moved between two looks: the median move of landmarks seen in
    both. None if too few landmarks to say."""
    moves = []
    for what, x, y in before:
        same = [(x2, y2) for w2, x2, y2 in after if w2 == what]
        if same:
            moves.append(min(np.hypot(x2 - x, y2 - y) for x2, y2 in same))
    if len(moves) < 2:
        return None
    return float(np.median(moves))


def wait_teleport(timeout):
    """True once a portal has taken us somewhere. Walking slides everything on screen a
    little at a time; a teleport moves it all at once, or swaps it for a different
    scene. One look isn't trusted: the jump has to still be there a moment later (a
    landmark sliding under the minimap or a menu isn't a teleport)."""
    img, ui = look()
    last = _landmarks(img)
    end = time.time() + timeout
    while time.time() < end:
        time.sleep(random.uniform(0.25, 0.4))
        img, ui = look()
        now = _landmarks(img)
        shift = _scene_shift(last, now)
        jumped = (shift is not None and shift > 90) or (len(last) >= 3 and _scene_shift(last, now) is None
                                                         and len(now) <= len(last) // 2)
        if jumped:
            time.sleep(random.uniform(0.3, 0.5))     # confirm: the new scene holds
            again = _landmarks(look()[0])
            back = _scene_shift(last, again)
            if back is None or back > 90:
                f2.say('Went through the portal')
                return True
        last = now
    return False


def leave_huge():
    for attempt in range(3):
        if click_target('huge_exit', label='way back from the huge remains'):
            if wait_teleport(16):
                R['side'] = 'temple'
                react()
                return
        f2.hwait(1.0, 0.3, lo=0.5, hi=2)
    save_screen('leave_huge')
    raise Stuck('could not get back from the huge remains')


def in_huge_area(img):
    """Next to the huge remains with a way-back portal close by."""
    exit_, remains = nearest('huge_exit', img), nearest('huge_remains', img)
    return bool(exit_ and exit_['dist'] < 200 and remains and remains['dist'] < 200)


def where_am_i(img, startup=False):
    if gv.read_ui(img)['phase'] == 'outside' and find('door', img) and temple_score(img) == 0:
        return 'outside'
    if (R['side'] == 'altar' or startup) and in_altar_room(img):
        looks = 0
        for _ in range(3):                           # several looks must agree
            time.sleep(random.uniform(0.3, 0.5))
            looks += in_altar_room(shot())
        if looks >= 2:
            return 'altar'
    if in_huge_area(img) and (R['side'] == 'huge' or shortcut_side(img) != 'remains'):
        return 'huge'
    return shortcut_side(img) or ('remains' if R['side'] == 'remains' else 'temple')


# ------------------------------------------------------------------ mining
def mine(where, until, label):
    """Mine the (large or huge) remains until until(img, ui) says stop. Clicks again if
    the Mining box says NOT mining twice in a row."""
    what = 'remains' if where == 'remains' else 'huge_remains'
    before = occupied()
    learn = where == 'remains'
    # The fragment stack lands in a new slot, or (fragments left over) an existing stack
    # whose number changes: watch both, every mining session
    watch = f2.inv_change_watch(sorted(before - KEEP), 'any') if learn else None
    if not click_target(what, label=label):
        save_screen(f'no_{what}')
        raise Stuck(f'{label} not in sight')
    clicked = time.time()
    not_mining = 0
    reclicks = 0
    while True:
        img, ui = look()
        if until(img, ui):
            break
        if ui['mining'] == 'no' and time.time() - clicked > 7:
            not_mining += 1
            if not_mining >= 2:
                reclicks += 1
                if reclicks > 5:
                    raise Stuck(f'{label}: mining keeps stopping')
                f2.say('Not mining - clicking again')
                f2.log_event('mine_reclick', reclicks)
                react()
                click_target(what, label=label)
                clicked, not_mining = time.time(), 0
        else:
            not_mining = 0
        if learn:
            new = sorted(occupied() - before - KEEP)
            if not new and watch():
                new = sorted(watch.changed)
            if new:
                learn = False
                if R['frag_slot'] != new[0]:
                    f2.say(f'Fragments are in slot {new[0]}')
                R['frag_slot'] = new[0]
        mood = random.choices(['still', 'fidget', 'wander'], weights=[45, 40, 15])[0]
        f2.idle_wait(random.uniform(1.2, 2.6), mode=mood)
    react()


def mine_large(until, label='large remains'):
    if current_side() != 'remains':
        go_temple()
        cross('remains')
    mine('remains', until, label)


# ------------------------------------------------------------------ pouches
def fill_pouches():
    """Put inventory essence into the pouches. Spots a pouch that took less than it
    should (degraded) for repair. With left-click pouches (fill when empty, empty when
    not) only an empty pouch can be filled."""
    for slot, name, cap in POUCHES:
        room = cap - R['stored'][slot]
        if room <= 0 or (not SHIFT_EMPTY and R['stored'][slot] > 0):
            continue
        for attempt in range(2):
            before = len(occupied())
            essence = len(free_items())
            if essence <= 0:
                return
            react()
            click_slot(slot, f'{name} pouch (fill)')
            now = count_change(before, timeout=2.5)
            if now is not None and now > before:
                # It emptied instead: it still had essence we didn't know about
                f2.say(f'{name} pouch had essence in it - it emptied, filling again')
                f2.log_event('pouch_had_essence', now - before, name)
                R['stored'][slot] = 0
                if now >= FULL:
                    return                          # craft these first
                continue
            took = 0 if now is None else before - now
            R['stored'][slot] += took
            expect = min(room, essence)
            if took < expect - 1:
                R['needs_repair'] = True
                f2.say(f'{name} pouch took {took}, expected {expect} - it has degraded, will repair')
                f2.log_event('pouch_degraded', took, f'{name} expected {expect}')
                R['stored'][slot] = cap                # treat it as full for now
            break


def empty_pouches():
    """Empty the pouches that hold essence (left-click, or shift-click with the Menu Entry
    Swapper setting). Returns how much essence came out."""
    total = 0
    for slot, name, cap in POUCHES:
        if R['stored'][slot] <= 0:
            continue
        before = len(occupied())
        if before >= FULL:
            break
        react()
        click_slot(slot, f'{name} pouch (empty)', shift=SHIFT_EMPTY)
        now = count_change(before, timeout=2.5, direction=1)
        got = 0 if now is None else now - before
        if got <= 0:
            f2.say(f'{name} pouch gave nothing - counting it as empty')
            f2.log_event('pouch_empty_failed', name)
            R['stored'][slot] = 0
            continue
        total += got
        R['stored'][slot] = max(0, R['stored'][slot] - got)
        if now >= FULL and R['stored'][slot] > 0:
            break                                   # inventory full again: craft, then come back
    return total


def repair_pouches():
    """NPC Contact (left-click = Dark Mage) -> "Can you repair my pouches?"."""
    f2.say('Repairing pouches with NPC Contact')
    f2.focus_game()
    for attempt in range(2):
        f2.move_mouse(*gv.MAGIC_TAB_SPOT, click=True)
        if wait_until(lambda img, ui: gv.spellbook_open(img), timeout=3, idle=False):
            break
    else:
        f2.say('Spellbook did not open - skipping the repair')
        f2.log_event('repair_failed', 'spellbook')
        f2.ensure_inventory()
        return False
    f2.hwait(0.5, 0.35, lo=0.2, hi=1.4)
    f2.move_mouse(*gv.NPC_CONTACT_SPOT, click=True)
    if not wait_until(lambda img, ui: gv.dark_mage_talking(img), timeout=15, idle=False):
        f2.say('The Dark Mage did not answer - skipping the repair')
        f2.log_event('repair_failed', 'no dark mage')
        f2.ensure_inventory()
        return False
    f2.hwait(0.8, 0.4, lo=0.3, hi=2.5)
    f2.press_space('continue')
    point = wait_until(lambda img, ui: gv.repair_option(img) or (gv.option_menu(img) and 'none'),
                       timeout=5, idle=False)
    if point == 'none' or point is None:
        f2.say('Nothing to repair (no repair option)')
        f2.log_event('repair_not_needed')
    else:
        f2.hwait(0.7, 0.4, lo=0.3, hi=2.0)
        x, y = point
        f2.human_move(x + random.uniform(-25, 25), y + random.uniform(-2, 2))
        f2.human_click()
        for _ in range(4):                          # our line, then "Fine. A simple transfiguration..."
            if not wait_until(lambda img, ui: f2.dialog_open(), timeout=4, idle=False):
                break
            f2.hwait(0.6, 0.4, lo=0.25, hi=1.8)
            f2.press_space('continue')
        f2.say('Pouches repaired')
        f2.log_event('pouches_repaired')
    R['needs_repair'] = False
    R['games_since_repair'] = 0
    f2.hwait(0.6, 0.4, lo=0.25, hi=1.8)
    f2.ensure_inventory()
    return True


# ------------------------------------------------------------------ cells
CELL_IMAGE = 'gotr/uncharged_cell.png'     # the cell picture, below the stack number


def find_cells():
    """Slot holding the uncharged cells, from their picture (None if there are none)."""
    f2.ensure_inventory()
    found = f2.find_item_slots([CELL_IMAGE], threshold=0.85)
    return found[0] if found else None


def need_cells(occ=None):
    """No uncharged cells in the inventory (and cells are on)."""
    if not s['use_cells'] or R['cell_fails'] >= 3:
        return False
    R['cell_slot'] = find_cells()
    return R['cell_slot'] is None


def take_cells():
    """Uncharged cells from the table (one click = 10)."""
    go_temple()
    if len(occupied()) >= FULL:
        return False
    for attempt in range(2):
        react()
        if not click_target('cell_table', label='uncharged cells table'):
            break
        slot = find_cells() if wait_until(lambda img, ui: find_cells() is not None, timeout=12) else None
        if slot is not None:
            R['cell_slot'] = slot
            R['cell_fails'] = 0
            f2.say(f'Took uncharged cells (slot {slot})')
            f2.log_event('cells_taken', slot)
            return True
    R['cell_fails'] += 1
    f2.say(f"Could not take cells ({R['cell_fails']}/3" + (' - going on without cells)' if R['cell_fails'] >= 3
                                                           else ')'))
    f2.log_event('cells_failed', R['cell_fails'])
    save_screen('cells')
    return False


def place_cell():
    """Charged cell onto the cell tile the GOTR Helper outlines (it only shows one while
    you hold a charged cell)."""
    if not s['use_cells']:
        return False
    occ = occupied()
    if R['charged_slot'] is not None and R['charged_slot'] not in occ:
        R['charged_slot'] = None
    if nearest('cell_tile', shot()) is None:       # outlined only while we hold a charged cell
        return False
    before = len(occ)
    react()
    if not click_target('cell_tile', label='cell tile (charged cell)'):
        return False
    if count_change(before, timeout=12, direction=-1) is not None:
        R['charging'] = False
        R['charged_slot'] = None
        f2.say('Placed the charged cell')
        f2.log_event('cell_placed')
        return True
    return False


# ------------------------------------------------------------------ workbench / altars / guardian
def make_essence():
    """Workbench: essence until the inventory is full or the fragments run out, filling
    the pouches in between."""
    go_temple()
    for round_ in range(1 + len(POUCHES) * 2):
        occ = occupied()
        if len(occ) >= FULL:
            if POUCHES and pouch_room() > 0:
                fill_pouches()
                continue
            break
        if not have_frags(occ) and R['frag_slot'] is not None:
            break
        before = len(occ)
        if not click_target('workbench'):
            raise Stuck('workbench not in sight')
        if count_change(before, timeout=14, direction=1) is None:
            if len(occupied()) >= FULL or not have_frags():
                break
            f2.log_event('workbench_retry')
            continue
        R['inv'] = 'essence'
        wait_quiet(quiet_secs=2.6, max_wait=70)
        react()
    if R['frag_slot'] is not None and R['frag_slot'] not in occupied():
        R['frag_slot'] = None
        f2.say('Out of fragments')


def guardian_choice(img, ui):
    """('go', kind, name, blob) for the best open altar, ('wait', secs) if both are about
    to switch / unusable / not in sight."""
    options = []
    for kind in ('elemental', 'catalytic'):
        name = ui[kind]
        if name not in gv.RUNES:                    # not open, or not read (loading screen)
            continue
        _, level, quest, tier = gv.RUNES[name]
        if s['rc_level'] < level or (quest and not s['quests'].get(quest)):
            continue
        blob = nearest(kind, img)
        if blob is None:
            continue
        options.append((tier, -blob['dist'], kind, name, blob))
    if ui.get('blip'):
        return ('wait', 1)
    timer = ui['timer'] if ui['timer'] is not None else 99
    if not options or timer < s['skip_altar_secs']:
        return ('wait', timer)
    options.sort(reverse=True)
    tier, _, kind, name, blob = options[0]
    return ('go', kind, name, blob)


def altar_trip():
    """Into the best altar, craft everything (pouches too), back out."""
    go_temple()
    entered = None
    tried = None
    last_choice = None
    clicks = 0
    give_up = time.time() + 60
    while time.time() < give_up and clicks < 6:
        img, ui = look()
        if tried and in_altar_room(img):            # got in (seen after the loading screen)
            entered = tried
            break
        choice = guardian_choice(img, ui)
        if choice[0] == 'wait':
            if ui.get('blip') or ui['timer'] is None or tried:
                time.sleep(random.uniform(0.5, 0.9))    # loading screen / arriving: look again
                continue
            f2.say(f"Waiting for the altars to switch ({choice[1]}s)")
            wait_until(lambda img2, ui2: in_altar_room(img2) or
                       (ui2['timer'] is not None and ui2['timer'] > choice[1] + 1), timeout=choice[1] + 6)
            if in_altar_room(look()[0]):
                entered = tried or last_choice
                if entered:
                    break
            continue
        _, kind, name, blob = choice
        last_choice = (kind, name)
        f2.say(f'Going to the {name} altar ({gv.TIER_NAMES[gv.RUNES[name][3]]})')
        if not click_target(kind, label=f'{name} guardian'):
            continue
        clicks += 1
        tried = (kind, name)
        pair = (ui['elemental'], ui['catalytic'])
        start_dist, clicked_at = blob['dist'], time.time()

        def arrived(img2, ui2):
            if in_altar_room(img2):
                return 'in'
            if not ui2.get('blip') and (ui2['elemental'], ui2['catalytic']) != pair:
                return 'switched'
            if time.time() - clicked_at > 6:           # not getting any closer: click again
                now = nearest(kind, img2)
                if now and now['dist'] > start_dist * 0.8 and now['dist'] > 40:
                    return 'stalled'
            return None
        got = wait_until(arrived, timeout=18)
        if got == 'in':
            entered = tried
            break
        if got == 'switched':
            time.sleep(random.uniform(0.4, 0.8))         # might be the loading screen into the room
            if in_altar_room(look()[0]):
                entered = tried
                break
        f2.log_event('altar_retry', clicks, str(got))
    if entered is None:
        save_screen('altar_entry')
        raise Stuck('could not get into an altar')
    R['side'] = 'altar'
    kind, name = entered
    remember_exit()
    # Uncharged cells in the inventory and no charged one held: crafting charges one
    R['charging'] = s['use_cells'] and R['cell_slot'] is not None and R['charged_slot'] is None
    react()
    crafted = 0
    essence = len(free_items())                     # all essence on the way in
    for round_ in range(1 + len(POUCHES) * 3):
        if essence <= 0:
            break
        watch = f2.inv_change_watch(free_items(), 'any')
        for attempt in range(3):
            if not in_altar_room(look()[0]):
                raise Stuck('not in the altar room any more')
            if not click_target('altar', label=f'{name} altar'):
                raise Stuck('altar not in sight')
            if wait_until(lambda img, ui: watch(), timeout=8, idle=False):
                break
            f2.log_event('altar_retry_click', attempt + 1)
        else:
            raise Stuck('the altar did not take the essence')
        f2.hwait(0.8, 0.3, lo=0.5, hi=1.6)          # runes and stones land
        crafted += essence
        essence = empty_pouches() if stored() > 0 else 0
    # Each essence gives one stone; the stones get their energy at the Great Guardian
    R['inv'] = 'loot'
    R['trips'] += 1
    R['last_altar'] = (kind, name, crafted)
    f2.log_event('altar', crafted, name)
    react()
    leave_altar()


def power_up_and_deposit():
    """Stones into the Great Guardian, then runes into the deposit pool."""
    go_temple()
    before = len(occupied())
    tries = 2 if R['inv'] == 'loot' else 1
    if free_items():
        for attempt in range(tries):
            if not click_target('great_guardian', label='Great Guardian (power up)',
                                pick=lambda bs: max(bs, key=lambda b: b['pixels'])):
                raise Stuck('Great Guardian not in sight')
            if count_change(before, timeout=15 if tries == 2 else 9, direction=-1) is not None:
                last = R.get('last_altar')
                if last:
                    kind, name, crafted = last
                    R['energy'][kind] += 2 * crafted
                    R['last_altar'] = None
                break
            f2.log_event('power_up_retry', attempt + 1)
        react()
    place_cell()
    left = free_items()
    if left:
        before = len(occupied())
        for attempt in range(tries):
            if not click_target('pool', label='deposit pool'):
                raise Stuck('deposit pool not in sight')
            if count_change(before, timeout=14, direction=-1) is not None:
                break
            f2.log_event('deposit_retry', attempt + 1)
        react()
    left = free_items()
    if left and len(left) == 1 and (R['charging'] or nearest('cell_tile', shot())):
        R['charged_slot'] = left[0]                 # a charged cell we couldn't place yet
        R['charging'] = False
        left = []
    R['inv'] = 'essence' if left else 'empty'


def huge_trip():
    """Through the portal, mine the huge remains until full (pouches too), back."""
    go_temple()
    if not click_target('portal', label='huge remains portal'):
        return False
    if not wait_teleport(18):
        save_screen('huge_entry')
        f2.log_event('huge_entry_failed')
        return False
    R['side'] = 'huge'
    react()
    img = shot()
    if not in_huge_area(img):
        remains = nearest('huge_remains', img)
        save_screen('huge_remains_far')
        f2.say(f"After the portal: huge remains {'not seen' if remains is None else 'at %dpx' % remains['dist']}, "
               f"way back {'seen' if nearest('huge_exit', img) else 'not seen'}")
        R['side'] = where_am_i(img)
        raise Stuck('went through the portal but the huge remains are not next to us')
    for round_ in range(1 + len(POUCHES) * 2):
        mine('huge', lambda img, ui: len(occupied()) >= FULL, 'huge remains')
        R['inv'] = 'essence'
        if POUCHES and pouch_room() > 0:
            fill_pouches()
            continue
        break
    leave_huge()
    return True


# ------------------------------------------------------------------ one step mid-game
def play_step(img, ui):
    occ = occupied()
    if R['side'] == 'temple' and s['use_cells'] and nearest('cell_tile', img) and place_cell():
        return
    if need_cells(occ) and len(occ) < FULL and not free_items(occ):
        take_cells()
        return
    items = free_items(occ)
    if items and R['inv'] in ('loot', 'unknown'):
        power_up_and_deposit()
        if R['inv'] == 'essence' and R['frag_slot'] is None and len(free_items()) == 1:
            R['frag_slot'] = free_items()[0]         # one leftover stack at the start: fragments
            R['inv'] = 'empty'
        return
    essence = len(items) + stored()
    full = len(occ) >= FULL and (not POUCHES or pouch_room() <= 0)
    frags = have_frags(occ)
    if essence and ui['phase'] == 'active' and (full or not frags):
        altar_trip()
        power_up_and_deposit()
        return
    if frags and not full and not (essence == 0 and portal_ok(ui)):
        make_essence()
        return
    if essence == 0 and portal_ok(ui):
        if huge_trip():
            return
    if essence and ui['phase'] == 'opening':
        f2.say('Essence ready - waiting for the altars to open')
        wait_until(lambda img2, ui2: ui2['phase'] != 'opening', timeout=max(5, (ui['timer'] or 10) + 3))
        return
    secs = random.uniform(*s['mine_more_secs'])
    end = time.time() + secs
    f2.say(f'Out of fragments - mining the large remains for ~{secs:.0f}s')
    mine_large(lambda img2, ui2: time.time() >= end or portal_ok(ui2))
    if portal_ok(look()[1]):
        f2.say('The huge remains portal opened - going there instead')
        if have_frags():
            go_temple()
            if huge_trip():
                return
    go_temple()
    make_essence()


def portal_ok(ui):
    if not s['use_portal'] or not ui['portal']:
        return False
    return ui['portal_secs'] is None or ui['portal_secs'] >= s['portal_min_secs']


def opening(ui):
    """0 - 85s: mine the large remains."""
    if ui['timer'] is None:                         # couldn't read it this time: look again
        time.sleep(random.uniform(0.4, 0.8))
        ui = look()[1]
        if ui['timer'] is None:
            ui = dict(ui, timer=OPEN_AT - s['mine_until'])   # assume it's time to craft
    elapsed = OPEN_AT - (ui['timer'] or 0)
    if need_cells() and elapsed < s['mine_until'] - 25:
        take_cells()
        elapsed = OPEN_AT - (look()[1]['timer'] or 0)
    if elapsed < s['mine_until'] - 3:
        f2.say(f"Opening: mining until {s['mine_until']}s into the game (now {elapsed}s)")
        mine_large(lambda img, ui2: ui2['phase'] != 'opening'
                   or (ui2['timer'] is not None and OPEN_AT - ui2['timer'] >= s['mine_until'] + random.uniform(-2, 3)))
        go_temple()
        make_essence()
        return
    play_step(*look())


# ------------------------------------------------------------------ between games
def game_over(log, reason):
    R['game_open'] = False
    R['games'] += 1
    R['games_since_repair'] += 1
    energy = R['energy']['elemental'] + R['energy']['catalytic']
    R['total_energy'] += energy
    f2.say(f"Game {R['games']} over ({reason}) - about {energy} energy "
           f"(elemental {R['energy']['elemental']}, catalytic {R['energy']['catalytic']}), {R['trips']} altar trips")
    log.event('game_end', energy, f"elemental={R['energy']['elemental']} catalytic={R['energy']['catalytic']} "
                                  f"trips={R['trips']} {reason}")
    log.end_trip()
    R['energy'] = {'elemental': 0, 'catalytic': 0}
    R['trips'] = 0
    R['inv'] = 'loot' if R['inv'] == 'loot' else 'unknown'   # leftovers get sorted out next game
    R['stored'] = {slot: 0 for slot in R['stored']}
    R['frag_slot'] = None                        # relearned when mining
    R['charging'] = False


def long_break(breaks):
    """A long break between games, sometimes walking out the door first."""
    if not breaks.due():
        return 0
    outside = False
    if random.random() < s['door_chance']:
        go_temple()
        if click_target('door', label='door out'):
            outside = bool(wait_until(lambda img, ui: ui['phase'] == 'outside', timeout=15))
            if outside:
                f2.say('Stepped outside for the break')
    secs = breaks.maybe_break()
    if outside:
        f2.ensure_logged_in()
        for attempt in range(3):
            if click_target('door', label='door back in', allow_miss=False):
                if wait_until(lambda img, ui: ui['phase'] != 'outside', timeout=15):
                    break
            f2.hwait(1.5, 0.3, lo=0.8, hi=3)
        else:
            save_screen('door_back')
            raise Stuck('could not get back in through the door')
    R['side'] = 'temple'
    return secs


def time_to_start(img):
    secs = gv.read_text(img, (336, 39, 374, 53))
    return int(secs) if secs.isdigit() else None


def lobby(img, ui, breaks):
    """Between games: repair, maybe a break, then wait by the large remains."""
    if s['repair'] and (R['needs_repair'] or (s['repair_every'] and R['games_since_repair'] >= s['repair_every'])):
        repair_pouches()
    extra = long_break(breaks)
    img, ui = look(game_check=False)
    left = time_to_start(img)
    if breaks.short_due() and left is not None:
        breaks.maybe_short_break(at_most=left - 20)      # back before the game starts
        img, ui = look(game_check=False)
        left = time_to_start(img)
    if current_side() != 'remains' and (left is None or left <= random.uniform(18, 40)):
        go_temple()
        if need_cells():
            take_cells()
        cross('remains')
    else:
        moods = f2.IDLE_MOODS[f2.attention()]
        mood = random.choices(list(moods), weights=list(moods.values()))[0]
        if mood == 'away':
            f2._move_off_client()
        f2.idle_wait(random.uniform(3, 8), done_check=lambda: gv.read_ui(shot())['phase'] != 'lobby',
                     mode='still' if mood == 'away' else mood)
    return extra


# ------------------------------------------------------------------ main
if __name__ == "__main__":
    log = f2.start_session_log('GOTR')
    print(f"Runecraft {s['rc_level']}; pouches {[(p[1], p[2]) for p in POUCHES] or 'none'}; "
          f"keep slots {sorted(KEEP)}")
    print(f"Running for {s['run_hours']} hours" + (f", {s['games']} games" if s['games'] else ''))
    print(f"This session's habits: {f2.describe_habits()}")
    log.event('settings', detail=f"rc={s['rc_level']} pouches={POUCHES} keep={sorted(KEEP)} "
                                 f"mine_until={s['mine_until']} portal={s['use_portal']}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()
    breaks = f2.BreakScheduler.from_settings(s)
    f2.PROGRESS.begin(s['games'], t_end, 'games')
    reason = 'finished'
    stuck_in_row = 0
    try:
        if f2.in_game():
            f2.open_inventory()
            f2.reset_camera()
        img, ui = look(game_check=False)
        R['side'] = where_am_i(img, startup=True)
        f2.say(f"Starting on the {R['side']} side, game phase: {ui['phase']}")
        while True:
            paused = f2.pause_point()
            if paused:
                t_end += paused
                R['inv'] = 'unknown'                     # you may have changed things
                R['side'] = where_am_i(look(game_check=False)[0])
            problem = f2.ensure_logged_in(look_at_skills=False)    # may be mid-game; breaks look
            if problem:
                reason = problem
                break
            img, ui = look(game_check=False)
            phase = ui['phase']
            if phase in ('lobby', 'ended', 'outside'):
                if R['game_open']:
                    game_over(log, phase)
                    f2.PROGRESS.update(R['games'], t_end)
                if s['games'] and R['games'] >= s['games']:
                    reason = 'all games played'
                    break
                if time.time() >= t_end:
                    reason = 'run time reached'
                    break
                if f2.real_time_up():
                    reason = f2.time_up_reason()
                    break
                if phase == 'outside':
                    stuck_in_row += 1
                    if stuck_in_row > 6:
                        save_screen('outside')
                        reason = 'the GOTR box is not showing and the door did not get us in'
                        break
                    try:
                        if not R['game_open'] and click_target('door', label='door (going in)', allow_miss=False):
                            if wait_until(lambda img2, ui2: ui2['phase'] != 'outside', timeout=15):
                                f2.say('In the temple')
                                R['side'] = 'temple'
                                stuck_in_row = 0
                                continue
                    except (Stuck, GameEnded):
                        pass
                    f2.hwait(2, 0.3, lo=1, hi=4)
                    continue
                if phase == 'ended':
                    wait_until(lambda img2, ui2: ui2['phase'] != 'ended', timeout=45)
                    continue
                try:
                    t_end += lobby(img, ui, breaks)
                    stuck_in_row = 0
                except (Stuck, GameEnded) as problem:
                    stuck_in_row += 1
                    f2.say(f'Problem between games: {problem} ({stuck_in_row} in a row)')
                    f2.log_event('stuck', stuck_in_row, str(problem))
                    if stuck_in_row >= 4:
                        reason = f'stuck: {problem}'
                        break
                    f2.hwait(2, 0.4, lo=1, hi=5)
                    if stuck_in_row >= 2:
                        f2.reset_camera()
                    R['side'] = where_am_i(look(game_check=False)[0])
                continue
            # A game is on
            if not R['game_open']:
                R['game_open'] = True
                log.start_trip()
                f2.say(f"Game {R['games'] + 1} started (power {ui['power']}%)")
                f2.log_event('game_start', R['games'] + 1)
            try:
                if phase == 'opening':
                    opening(ui)
                else:
                    play_step(img, ui)
                stuck_in_row = 0
            except GameEnded as end:
                f2.say(f'Game ended ({end})')
                f2.hwait(3, 0.3, lo=2, hi=5)            # let a walk/climb in progress finish
                R['side'] = where_am_i(look(game_check=False)[0])
            except Stuck as problem:
                stuck_in_row += 1
                R['problems'] += 1
                f2.say(f'Problem: {problem} ({stuck_in_row} in a row)')
                f2.log_event('stuck', stuck_in_row, str(problem))
                if stuck_in_row >= 4:
                    reason = f'stuck: {problem}'
                    break
                f2.hwait(2, 0.4, lo=1, hi=5)
                if stuck_in_row >= 2:                    # the camera may have been moved
                    f2.reset_camera()
                R['side'] = where_am_i(look(game_check=False)[0])
                R['inv'] = 'unknown' if free_items() else 'empty'
    except KeyboardInterrupt:
        reason = f2.end_run.reason()
    except Exception as error:
        reason = f'error: {error!r}'
        raise
    finally:
        f2.picture_of_stop(reason)
        try:
            pyautogui.keyUp('shift')
        except Exception:
            pass
        if f2.LOGOUT_WHEN_DONE and not reason.startswith('stopped by you'):
            try:
                if f2.in_game():
                    f2.logout()
            except Exception as error:
                print(f'Could not log out: {error!r}')
        log.event('total', R['games'], 'games played')
        log.event('total_energy', R['total_energy'])
        log.close(reason)
