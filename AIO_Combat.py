"""Fight any monster: one script, one settings window. Melee, ranged or magic.

Before you press Start:
  - tag the monsters PINK, or the color you pick (RuneLite's NPC Indicators), and leave its
    "Ignore dead NPCs" on
  - Opponent Information plugin on: the health box at the top left is how the script follows a fight
  - the game's setting "NPC attack options" on "Left-click where available". Normally a left
    click only walks when the monster's combat level is higher than yours
  - auto retaliate on; for magic, an autocast spell
  - camera zoomed out far enough to see the monsters around you
  - if you want it to eat: food tagged GREEN (Inventory Tags), any kind, and an HP to eat below
  - where monsters attack on their own: a safe tile in its own color (Ground Markers). The
    script walks there before it logs out, since the game doesn't let you leave during a fight
  - in a big area: a tile in the middle, in its own color. Going from monster to monster can end
    at the edge with the others out of sight, so the script stays where it can see that tile

The loop: click the nearest tagged monster that nobody else is fighting, follow its health in
the box until it's dead, eat when low, go on to the next. It doesn't loot or bank. It stops when
you're low and the food is gone, or when attacks keep doing nothing (out of runes or ammo).

Bosses with a big health bar at the top of the screen don't get the small box, so they don't
work, unless you turn that bar off in the game's settings.
"""
import math
import random
import time

import cv2
import pyautogui

import bot_run as b
import combat_box as m   # shows the settings window when imported
import combat_vision as see
import functions2 as f2

b.place_window()
s = m.settings
MONSTER_BGR = getattr(f2, f"{s['monster_color']}_BGR")
SAFE_BGR, MIDDLE_BGR = (None if s[key] == '(none)' else getattr(f2, f"{s[key]}_BGR")
                        for key in ('tile_color', 'middle_color'))

NO_EFFECT_SECS = (18, 28)   # a fight in which nothing happens for this long needs a new click
MAX_NO_EFFECT = 6           # that many in a row: something is wrong
MAX_MISSES = 5              # clicks on the ground in a row before looking around again
MAX_WALKS = 5               # clicks in a row that walked although the mouse was on the monster
MAX_NO_FIGHT = 15           # clicks in a row that didn't start a fight
MIDDLE_SECS = (10, 20)      # no monster in sight for this long: back to the middle
NOBODY_MIN = 5              # stop when no monster shows up for this long
ONE_HIT_SECS = 3.5          # XP came in and the box still says dead: that hit killed it
SKIP_SECS = 20              # leave a monster alone this long after it didn't work out
BLIND_SECS = 60             # can't read your hitpoints for this long: stop
LEAVE_SECS = (11, 14)       # the game wants 10 seconds without a fight before a logout
MAX_BITES = 6               # eating this often in a row without getting above the limit: stop

run = {'kills': 0, 'eaten': 0, 'fighting': False, 'eat_at': None, 'bites': 0, 'hp_seen': None,
       'no_fight': 0, 'no_effect': 0, 'nobody_since': None, 'middle_at': 0, 'turned': False, 'target': None, 'mark': None, 'walks': 0, 'skip': None, 'problem': None}


# ------------------------------------------------------------------ staying alive
def low_health():
    """True if it's time to eat. Quick enough to ask all the time."""
    if not s['eat_below']:
        return False
    if run['eat_at'] is None:
        run['eat_at'] = random.randint(*s['eat_below'])
    hp = b.hitpoints()
    if hp is None:
        return run['hp_seen'] is not None and time.time() - run['hp_seen'] > BLIND_SECS
    run['hp_seen'] = time.time()
    return hp < run['eat_at']


def check_health():
    """Eat if low. None, or a reason to stop."""
    while low_health():
        hp = b.hitpoints()
        if hp is None:
            if time.time() - run['hp_seen'] <= BLIND_SECS:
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
        f2.hwait(1.0, 0.2, lo=0.8, hi=1.6)          # the game allows a bite every 1.8 seconds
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


def react():
    """The pause before noticing something: quick when focused, slower when not."""
    if random.random() < 0.04:
        seconds = f2.human_wait(8, 0.5, lo=3, hi=30)
        f2.log_event('distracted', round(seconds, 1))
    elif f2.attention() == 'focused':
        seconds = f2.human_wait(0.6, 0.45, lo=0.25, hi=2.0)
    else:
        seconds = f2.human_wait(2.5, 0.55, lo=0.8, hi=10)
    watch(seconds)


# ------------------------------------------------------------------ fighting
def pick(found, middle=None):
    """The monster to attack: the nearest, more or less. One that is in a fight already or that
    just didn't work out only if there is nothing else. middle: the tile to stay around."""
    def cost(monster):
        extra = 400 if monster['busy'] else 0
        if run['skip'] and time.time() < run['skip'][1] and _close(monster['at'], run['skip'][0], 40):
            extra += 800
        if middle:
            extra += 0.5 * math.dist(monster['at'], middle['at']) + (300 if loses(monster, middle) else 0)
        return (monster['far'] + 20) * random.uniform(0.85, 1.15) + extra
    return min(found, key=cost)


def middle_tile(shot):
    tiles = see.tagged(shot, MIDDLE_BGR) if MIDDLE_BGR is not None else None
    return tiles[0] if tiles else None


def loses(monster, middle):
    """True if the tile in the middle would be out of sight from where this monster is."""
    x, y = (tile - (there - here) for tile, there, here in zip(middle['at'], monster['at'], see.PLAYER))
    return not any(left + 20 <= x <= right - 20 and top + 20 <= y <= bottom - 20
                   for left, top, right, bottom in see.CLICKABLE)


def back_to_middle():
    click_tile(MIDDLE_BGR, 'tile in the middle')

    def arrived():
        shot = see.look()
        tile = middle_tile(shot)
        return bool(tile and tile['far'] < 45 or see.target_health(shot) or f2.pause_requested() or low_health())
    f2.idle_wait(random.uniform(7, 10), arrived)


def _close(a, b_, distance):
    return abs(a[0] - b_[0]) <= distance and abs(a[1] - b_[1]) <= distance


def attack(target):
    """Click the monster, and again right away if the click only hit the ground. False if it's gone."""
    if f2.LOG.trip_start is None:
        f2.LOG.start_trip()
    for click in range(MAX_MISSES):
        target = aim(target)
        if target is None:
            return False
        at = pyautogui.position()
        f2.human_click()
        run['target'], run['mark'] = target['at'], see.click_mark(at)
        if run['mark'] != 'miss':
            run['walks'] = 0
            break
        if any(on_it(n, at) for n in see.tagged(see.look(), MONSTER_BGR)):
            run['walks'] += 1
            if run['walks'] >= MAX_WALKS:
                run['problem'] = ('left-clicking this monster walks instead of attacking - in the game settings, '
                                  'set "NPC attack options" to "Left-click where available"')
                return False
        else:
            run['walks'] = 0
        f2.say('The click only hit the ground - clicking again')
        f2.log_event('missed_monster', click + 1)
        f2.hwait(0.25, 0.4, lo=0.1, hi=0.7)
    f2.say(f"Attacking a monster {target['far']:.0f} px away")
    return True


def aim(target):
    """Move to the monster and look again: it may have walked on. Where it is now, or None if
    it's gone."""
    for look in range(4):
        f2.human_move(*f2.pick_point_in_contour(target['shape'], (830, 865)))
        found = [n for n in see.tagged(see.look(), MONSTER_BGR) if _close(n['at'], target['at'], 60)]
        if not found:
            return None
        at = target['at']
        target = min(found, key=lambda n: math.dist(n['at'], at))
        if on_it(target, pyautogui.position()):
            break
    return target


def on_it(monster, at):
    """True if this spot is inside the monster's outline, not just on the line."""
    return cv2.pointPolygonTest(monster['shape'], (float(at[0]), float(at[1])), True) >= 2


def killed():
    run['kills'] += 1
    run['fighting'], run['no_effect'], run['no_fight'] = False, 0, 0
    f2.log_event('kill', run['kills'])
    f2.LOG.end_trip()
    f2.say(f"{run['kills']}{'/' + str(s['kills']) if s['kills'] else ''} kills")


def skip_target():
    run['skip'] = (run['target'], time.time() + SKIP_SECS) if run['target'] else None


def next_monster():
    """Find one, click it and wait for the fight to start."""
    found = see.tagged(see.look(), MONSTER_BGR)
    if not found:
        return nobody()
    run['nobody_since'], run['turned'] = None, False
    react()
    if run['problem']:
        return None
    shot = see.look()
    if see.target_health(shot):                      # something attacked you meanwhile
        return None
    found = see.tagged(shot, MONSTER_BGR)
    if not found:
        return None
    middle = middle_tile(shot)
    target = pick(found, middle)
    if middle and middle['far'] > 60 and loses(target, middle):
        back_to_middle()
        return None
    if not attack(target) or run['mark'] == 'miss':
        return None

    shot = see.look()
    had_box, xp = see.target_health(shot) is not None, see.xp_picture(shot)
    state = {'health': None, 'xp_at': None, 'had_box': had_box}

    def started():
        now = see.look()
        state['health'] = see.target_health(now)
        if state['health'] is None:
            state['had_box'] = False                 # the old box is gone: the next one is new
        if state['xp_at'] is None and see.xp_changed(xp, see.xp_picture(now)):
            state['xp_at'] = time.time()
        if state['health'] or (state['health'] == 0 and not state['had_box']):
            return True                              # a new box, or dead at the first hit
        if state['health'] == 0 and state['xp_at'] and time.time() - state['xp_at'] > ONE_HIT_SECS:
            return True
        return f2.pause_requested() or low_health()

    far = abs(run['target'][0] - see.PLAYER[0]) + abs(run['target'][1] - see.PLAYER[1])
    patience = 5 + far / 60 if run['mark'] == 'hit' else 3 + far / 80     # no cross seen: maybe no click
    f2.idle_wait(patience * random.uniform(1, 1.3), started, poll=(0.25, 0.5), mode='still')
    if state['health'] == 0 and (not state['had_box'] or state['xp_at']):
        killed()
    elif state['health']:
        run['fighting'], run['no_fight'] = True, 0
    elif not (f2.pause_requested() or low_health()):
        run['no_fight'] += 1
        f2.say('No fight started - trying another one')
        f2.log_event('no_fight', run['no_fight'])
        skip_target()
        if run['no_fight'] >= MAX_NO_FIGHT:
            return (f'clicked monsters {MAX_NO_FIGHT} times without a fight starting - '
                    f"see {f2._save_unknown_screen('no_fight')}")
    return None


def nobody():
    """No tagged monster in sight: wait for one to come back."""
    now = time.time()
    if run['nobody_since'] is None:
        run['nobody_since'] = now
        run['middle_at'] = now + random.uniform(*MIDDLE_SECS)
        f2.say('No tagged monster in sight - waiting')
    elif now - run['nobody_since'] > NOBODY_MIN * 60:
        return f"no tagged monster for {NOBODY_MIN} minutes - see {f2._save_unknown_screen('no_monster')}"
    elif now - run['nobody_since'] > 60 and not run['turned']:
        run['turned'] = True
        f2.reset_camera()                            # only if a zoom is set
    if MIDDLE_BGR is not None and now >= run['middle_at']:
        run['middle_at'] = now + random.uniform(*MIDDLE_SECS) * 2
        back_to_middle()
    b.idle(random.uniform(3, 8), lambda: (f2.pause_requested() or low_health()
                                          or see.tagged(see.look(), MONSTER_BGR)))
    return None


def fight():
    """Follow the target's health until it's dead or something needs doing."""
    shot = see.look()
    state = {'health': see.target_health(shot), 'xp': see.xp_picture(shot), 'at': time.time(), 'gone': 0}
    patience = random.uniform(*NO_EFFECT_SECS)

    def over():
        now = see.look()
        health, xp = see.target_health(now), see.xp_picture(now)
        state['gone'] = state['gone'] + 1 if health is None else 0
        if health == 0 or state['gone'] >= 3:
            state['health'] = health
            return True
        if health is not None and (abs(health - (state['health'] or 0)) > 0.005 or see.xp_changed(state['xp'], xp)):
            state.update(health=health, xp=xp, at=time.time())
            run['no_effect'] = 0
        return time.time() - state['at'] > patience or f2.pause_requested() or low_health()

    while not b.idle(random.uniform(20, 45), over):
        pass
    if state['health'] == 0:
        killed()
    elif state['gone'] >= 3:
        f2.say('The target is gone')
        run['fighting'] = False
    elif time.time() - state['at'] > patience:
        run['fighting'] = False
        run['no_effect'] += 1
        f2.say('Nothing happens in this fight - clicking again')
        f2.log_event('no_effect', run['no_effect'])
        skip_target()
        if run['no_effect'] >= MAX_NO_EFFECT:
            return ('attacks keep doing nothing (out of runes or ammo?) - '
                    f"see {f2._save_unknown_screen('no_effect')}")
        found = see.tagged(see.look(), MONSTER_BGR)
        if found:
            attack(pick(found))
            run['fighting'] = True                   # the box still shows the fight so far
    return None


# ------------------------------------------------------------------ the run
def step():
    problem = run['problem'] or check_health()
    if problem:
        return problem
    if run['fighting'] or see.target_health(see.look()):
        if f2.LOG.trip_start is None:
            f2.LOG.start_trip()                      # it attacked first
        run['fighting'] = True
        return fight()
    return next_monster()


def click_tile(bgr, name):
    tiles = see.tagged(see.look(), bgr)
    if not tiles:
        f2.say(f'The {name} is not on screen')
        f2.log_event('tile_missing', detail=name)
        return
    f2.human_move(*f2.pick_point_in_contour(tiles[0]['shape'], (830, 865)))
    f2.human_click()
    f2.say(f'Walking to the {name}')
    f2.log_event('tile', detail=name)


def step_aside():
    """Walk to the safe tile and wait until the game lets you log out."""
    if SAFE_BGR is not None:
        click_tile(SAFE_BGR, 'safe tile')
    f2.say('Waiting for the fight to be over')
    end = time.time() + random.uniform(*LEAVE_SECS)
    while time.time() < end:
        if low_health():
            b.eat()
        f2.jitter_sleep(1.5)


def rest(long_breaks):
    """Breaks. While logged in it keeps looking at your hitpoints, and eats."""
    seconds = 0
    if long_breaks.due():
        step_aside()
        seconds = long_breaks.maybe_break(wait=watch)
    elif random.randint(0, s['break_every']) == 1:
        wait = f2.human_wait(median=48, sigma=0.6, lo=30, hi=220, mood=False)
        f2.say(f'Short break: {wait:.0f}s')
        f2.log_event('short_break', round(wait))
        if wait > 45 and random.random() < 0.6:
            f2._move_off_client()
        watch(wait)
    return seconds


def fresh():
    run.update(fighting=False, skip=None, nobody_since=None, hp_seen=time.time())


def begin():
    fresh()
    if not s['eat_below']:
        f2.say('Not eating: no HP to eat below is set')
        return None
    if not f2.wait_for(lambda: b.hitpoints() is not None, timeout=5):
        return f"can't read your hitpoints - see {f2._save_unknown_screen('no_hitpoints')}"
    f2.say(f"{b.hitpoints()} HP now, eating below {s['eat_below'][0]}-{s['eat_below'][1]}")
    if not b.see(f2.GREEN_BGR, region=f2.inv_region):
        f2.say('Careful: no green-tagged food in the inventory')
    return None


if __name__ == "__main__":
    b.run('AIO_Combat', s, step, begin=begin, fresh=fresh, rest=rest, leave=step_aside, goal=s['kills'],
          resting=lambda: not run['fighting'],
          totals=lambda: [(run['kills'], 'kills'), (run['eaten'], 'food eaten')],
          finished=lambda: 'all kills done' if s['kills'] and run['kills'] >= s['kills'] else None,
          about=f"Combat, monsters tagged {s['monster_color']}")
