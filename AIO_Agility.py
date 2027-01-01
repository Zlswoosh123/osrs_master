"""Run laps on an agility course: nine rooftops, Ape Atoll, Colossal Wyrm, Prifddinas, Gnome Stronghold,
Barbarian Outpost and Shayzien. The course is a setting. No tagging by hand.

Set up RuneLite once:
  - Plugin Hub: install "Rooftop Agility Improved". Its colors, with the opacity slider all the way up:
      Next = pink #FF00FF, Next unavailable = yellow #FFFF00, Stop = red #FF0000, Mark of grace = blue #0000FF
    and Other with the opacity all the way down (invisible)
  - RuneLite's own Agility plugin: Show clickboxes on, Overlay color pink #FF00FF, Mark highlight color blue
    #0000FF, Portals color green #00FF00, Highlight agility shortcuts off
  - Ground Markers on, and the XP counter visible at the top right (as for AIO_Combat)
For each course once: python agility_courses.py tiles COURSE, then import it in the game (right-click the world
map orb, Import Ground Markers). Teal numbers are the obstacles, orange ones the way to the first obstacle.
To check what it sees without clicking: python agility_courses.py look COURSE

Before you press Start:
  - stand on the course, best beside the first obstacle, run on
  - camera zoomed out until the next obstacle is in view from where you land, but not so far that a tile is
    narrower than about 30 pixels (agility_courses.py look says how wide it is), or the numbers can't be read
  - food tagged GREEN (Inventory Tags) if it should eat
  - Ape Atoll: be a monkey already (greegree in hand)
  - Colossal Wyrm from level 62: two ways light up after the first obstacle, it takes the nearer one

After a fall it walks back along the orange numbers. Somewhere without numbers (the pit under the Barbarian
ropeswing, say) it clicks whatever you tagged pink there yourself (Object Markers).
"""
import random
import time

import cv2
import pyautogui

import agility_box as m      # shows the settings window when imported
import agility_vision as see
import bot_run as b
import combat_vision as cv
import functions2 as f2
from agility_courses import COURSES, PLUGIN, PORTAL, key_of, planes

b.place_window()
s = m.settings
course = COURSES[key_of(s['course'])]
PLANES = planes(key_of(s['course']))   # {number: floors}, for the courses with numbers
STILL_SECS = 3.0          # the obstacle hasn't moved on screen for this long: the click did nothing
# ...but on a numbers course nothing shows that you are climbing it, so wait longer after a good click: a
# second click can send you back over it
CLIMB_SECS = 9.0
STILL_PX = 6
CROSS_SECS = 30           # no obstacle takes longer, with the walk up to it
MAX_CLICKS = 6            # on the same obstacle without getting over it: stop
LOST_SECS = 45            # nothing to click for this long: stop
MARK_TRIES = {'mark first': 3}         # per obstacle, else 1: a mark can lie on a roof you can't reach from here
OFF_SECS = 1.5            # on the wrong floor for this long: that's a fall, not just the moment of landing
ROOF_SECS = 5             # ...and on another roof than expected for this long: go on from there
BLIND_SECS = 5            # crossing, and the next obstacle doesn't come into view: look for it
MARK_TILES = 7            # only marks this near
MAX_WALKS = 40            # path tiles clicked without reaching an obstacle: going round in circles, stop
XP_ROWS, XP_COLUMNS = slice(35, 49), slice(520, 604)     # only the digits of the XP counter: white walls show around it

run = {'next': None,      # the number of the next obstacle; None = not known
       'since': 0, 'laps': 0, 'crossed': 0, 'falls': 0, 'marks': 0, 'eaten': 0,
       'clicks': 0, 'mark_tries': 0, 'lost_at': None, 'off_at': None, 'camera': False, 'nudged': False,
       'walked': None, 'walks': 0, 'went_back': False, 'eat_at': None,
       'tile': see.TILE, 'shot': None, 'xp': None, 'xp_last': None}


def look():
    run['shot'] = cv.look()
    seen = see.look(run['shot'], course.kind, run['tile'])
    run['tile'] = seen.tile
    return seen


# ------------------------------------------------------------------ clicking
def point_in(shape, near=None):
    """A spot in the shape, close to the number if there is one: two highlights that overlap look
    like one shape, and the number says which part is meant."""
    for _ in range(40):
        x, y = f2.pick_point_in_contour(shape, (830, 865))
        if near is None or see.far((x, y), near) <= 1.2 * run['tile']:
            return x, y
    spots = [(near[0] + random.gauss(0, 0.3) * run['tile'], near[1] + random.gauss(0, 0.3) * run['tile'])
             for _ in range(40)]
    inside = [spot for spot in spots if cv2.pointPolygonTest(shape, spot, False) >= 0]
    return inside[0] if inside else (x, y)


def click_at(x, y, label):
    """Click a spot. What the game's cross says: 'hit' = on something, 'miss' = on the ground, or
    None if it wasn't seen."""
    f2.human_move(x, y)
    at = pyautogui.position()
    f2.human_click()
    f2.say(f'Clicked {label}')
    return cv.click_mark(at)


def click_shape(shape, label, near=None):
    """Click a highlight, once more if that only hit the ground beside it. 'miss' if both did."""
    if click_at(*point_in(shape, near), label) == 'miss':
        f2.log_event('missed', detail=label)
        f2.hwait(0.3, 0.4, lo=0.15, hi=0.8)
        return click_at(*point_in(shape, near), f'{label} again')
    return 'hit'


def react():
    """The moment before the next click. Now and then the mind wanders, more so between laps."""
    if f2.lapse(chance=f2.LAPSE_CHANCE if run['next'] == 1 else f2.LAPSE_CHANCE / 4):
        return
    if f2.attention() == 'focused':
        f2.hwait(0.4, 0.5, lo=0.12, hi=2.0)
    else:
        f2.hwait(1.1, 0.6, lo=0.3, hi=6.0)


# ------------------------------------------------------------------ where you are in the lap
def number_of(seen):
    """Which obstacle to click now: its key in seen.targets, or None if it isn't in view."""
    if course.kind == PLUGIN:
        # Two at once where the course lets you choose: the nearer one
        return min(seen.targets, key=lambda i: see.far(see.middle(seen.targets[i])), default=None)
    return run['next'] if run['next'] in seen.targets else None


def off_course(wrong):
    """True once something has been wrong for a while."""
    if not wrong:
        run['off_at'] = None
        return False
    run['off_at'] = run['off_at'] or time.time()
    return time.time() - run['off_at'] >= OFF_SECS


def find_place(seen):
    """Work out the next obstacle when it isn't known, after a fall or at the end of a lap."""
    expected = run['next']
    if course.kind == PLUGIN:
        if expected is None and seen.ground:
            run['next'] = 1
        elif off_course(seen.ground and not course.lap_on_ground and expected != 1):
            back_at_start(fell=run['since'] < course.obstacles - 1)
        return
    ahead = sorted(n for n in seen.numbers if n < PORTAL)
    if expected is None:
        if ahead or seen.ground:
            run['next'] = 1 if 1 in ahead or not ahead else ahead[0]
        return
    # Which floor is this? Only its own numbers show
    floors = [PLANES[n] for n in seen.numbers if n in PLANES] + [{0}] * bool(seen.ground)
    floor = set.intersection(*floors) if floors else set()
    if not off_course(floor and not floor & PLANES[expected]):
        return
    if expected + 1 in ahead:                    # the ladder you just climbed
        run['next'] = expected + 1
        run['clicks'] = 0
    elif floor == {0}:
        back_at_start(fell=True)
    elif ahead and time.time() - run['off_at'] > ROOF_SECS:      # on another roof than thought: the nearest one
        number = min(ahead, key=lambda n: see.far(seen.numbers[n]))
        f2.log_event('found_place', number, f'expected {expected}')
        run.update(next=number, clicks=0, off_at=None, went_back=False)


def back_at_start(fell):
    if fell:
        run['falls'] += 1
        f2.say('Fell off - back to the first obstacle')
        f2.log_event('fell', run['next'])
    elif run['since']:
        lap_done()
    run.update(next=1, since=0, clicks=0, mark_tries=0, off_at=None)


def lap_done():
    run['laps'] += 1
    f2.LOG.end_trip()
    f2.say(f"{run['laps']}{'/' + str(s['total']) if s['total'] else ''} laps")


def crossed(steps=1):
    """Over the obstacle: on to the next."""
    run['crossed'] += 1
    run['since'] += 1
    run['clicks'] = run['mark_tries'] = 0
    run['went_back'] = False
    if run['next'] is None:
        return
    run['next'] += steps
    if run['next'] > course.obstacles and (course.kind != PLUGIN or course.lap_on_ground):
        lap_done()
        run.update(next=1, since=0)


# ------------------------------------------------------------------ waiting for something to happen
def wait_until(done, at, seconds, still=STILL_SECS):
    """Watch the screen until done(seen) is true. at(seen): where the thing you clicked is now; if it
    stops moving, you aren't on your way to it. 'done', 'still' or 'timeout'."""
    end = time.time() + seconds
    last, since = None, time.time()
    while time.time() < end:
        f2.jitter_sleep(0.2)
        seen = look()
        if done(seen):
            return 'done'
        now = at(seen)
        if now is None or last is None or see.far(now, last) > STILL_PX:
            last, since = now, time.time()
        elif time.time() - since >= still:
            return 'still'
    return 'timeout'


def xp_digits():
    return run['shot'][XP_ROWS, XP_COLUMNS].min(axis=2) > 200


def got_xp():
    """XP since the first click on this obstacle: you are over it (numbers courses). The new number
    has to stay for two looks: scenery passing behind the counter doesn't."""
    if not run['clicks'] or run['next'] in course.no_xp:
        return False
    now, last = xp_digits(), run['xp_last']
    run['xp_last'] = now
    return cv.xp_changed(run['xp'], now) and last is not None and not cv.xp_changed(last, now)


def cross(seen, number):
    """Click the obstacle and wait until you're over it."""
    first = run['next'] in (None, 1)
    label = f"obstacle {run['next']}" if run['next'] else 'the obstacle'
    if first and not run['since']:
        f2.LOG.start_trip()
    if not run['clicks']:
        run['xp'] = xp_digits()
    run['clicks'] += 1
    mark = click_shape(seen.targets[number], label, seen.numbers.get(number))
    state = {'gone': None, 'off': 0}

    def over(now):
        if course.kind == PLUGIN:
            # Its color changes, or it disappears, while you cross; then the next one shows up
            if state['gone'] is None and now.state in ('busy', None):
                state['gone'] = time.time()
            if state['gone'] is None:
                return False
            landed = now.ground and not first and not course.lap_on_ground     # the end of the lap, or a fall
            return landed or now.state in ('go', 'mark first') or (
                now.state is None and time.time() - state['gone'] > BLIND_SECS)
        if got_xp():
            return True
        # Not at the first look: the numbers can be covered for a moment
        floor0 = number not in now.numbers and now.ground and 0 not in PLANES[number]
        climbed = number in course.no_xp and number not in now.numbers and number + 1 in now.numbers
        state['off'] = state['off'] + 1 if floor0 or climbed else 0
        if state['off'] >= 6:
            state['failed'] = not climbed
            return True
        return False

    def at(now):
        shape = now.targets.get(number) if course.kind != PLUGIN or now.state == 'go' else None
        return see.middle(shape) if shape is not None else None

    result = wait_until(over, at, CROSS_SECS,
                        STILL_SECS if course.kind == PLUGIN or mark == 'miss' else CLIMB_SECS)
    if result != 'done':
        f2.log_event('no_progress', run['clicks'], f'{label}: {result}')
    elif not state.get('failed'):                    # a fall is for find_place() to sort out
        crossed()


def through_portal(seen, number):
    """A Prifddinas portal in place of this obstacle."""
    if not run['clicks']:
        run['xp'] = xp_digits()
    run['clicks'] += 1
    click_shape(seen.portals[PORTAL + number], f'portal (instead of obstacle {number})', seen.numbers[PORTAL + number])
    if wait_until(lambda now: got_xp(),
                  lambda now: now.numbers.get(PORTAL + number), 12) == 'done':
        f2.log_event('portal', number)
        crossed(2 if number == 5 else 1)             # that one also takes you up the ladder after it


def take_mark(seen):
    """Pick up the nearest mark of grace. False if none is near enough."""
    near = sorted(seen.marks, key=lambda shape: see.far(see.middle(shape)))
    if not near or see.far(see.middle(near[0])) > MARK_TILES * run['tile']:
        return False
    run['mark_tries'] += 1
    count = len(seen.marks)
    click_shape(near[0], 'mark of grace')

    def where(now):
        return min((see.middle(shape) for shape in now.marks), key=see.far, default=None)
    if wait_until(lambda now: len(now.marks) < count, where, 10) == 'done':
        run['marks'] += 1
        run['mark_tries'] = 0
        f2.log_event('mark', run['marks'])
    return True


# ------------------------------------------------------------------ walking by the orange numbers
def path_spot(seen):
    """(number, spot) of the path tile to walk to, or None."""
    own = [(n, at) for n, at in seen.roofs.items() if n // 100 == run['next']]
    if own:
        return min(own)
    if seen.ground:
        return min(seen.ground.items())
    if not seen.roofs:
        return None
    # Another roof's tiles can be in view: the nearest one says which roof you are on
    here = min(seen.roofs, key=lambda n: see.far(seen.roofs[n])) // 100
    return min((n, at) for n, at in seen.roofs.items() if n // 100 == here)


def walk(number, spot):
    """Walk to the path tile, or a tile's width beside it: not the same spot every lap."""
    x, y = spot[0] + random.gauss(0, 0.35) * run['tile'], spot[1] + random.gauss(0, 0.35) * run['tile']
    click_at(x, y, f'path tile {number}')

    def arrived(now):
        ahead = path_spot(now)
        return number_of(now) is not None or (ahead is not None and ahead[0] < number)

    def at(now):
        return (now.ground if number < 100 else now.roofs).get(number)
    wait_until(arrived, at, 15)


# ------------------------------------------------------------------ one look, one action
def check_health():
    """Eat until you're above the limit. None, or a reason to stop."""
    if not s['eat_below']:
        return None
    for _ in range(8):
        if run['eat_at'] is None:
            run['eat_at'] = random.randint(*s['eat_below'])
        hp = b.hitpoints()
        if hp is None or hp >= run['eat_at']:
            return None
        f2.say(f'{hp} HP - eating')
        if not b.eat():
            return f'low on hitpoints ({hp}) and no green-tagged food left' if f2.in_game() else None
        run['eaten'] += 1
        run['eat_at'] = None
        f2.hwait(1.4, 0.2, lo=1.1, hi=2.2)
    return f'low on hitpoints ({hp}) and eating does not help'


def step():
    problem = check_health()
    if problem:
        return problem
    seen = look()
    if course.kind != PLUGIN and got_xp():           # it came just after we stopped waiting for it
        crossed()
    find_place(seen)
    number = number_of(seen)
    if run['went_back'] and run['clicks'] >= 2 and run['next'] + 1 in seen.targets:
        run.update(next=run['next'] + 1, clicks=0, went_back=False)     # no need to do that one again after all
        return None
    if seen.state == 'busy':
        run['lost_at'] = run['lost_at'] or time.time()
        if time.time() - run['lost_at'] > LOST_SECS:
            return lost_reason()
        f2.jitter_sleep(0.3)
        return None
    if run['clicks'] >= MAX_CLICKS:
        return f"could not get over obstacle {run['next'] or ''} - see {f2._save_unknown_screen('agility_stuck')}"
    if s['marks'] and seen.marks and run['mark_tries'] < MARK_TRIES.get(seen.state, 1):
        react()
        if take_mark(look()):
            return None
    if s['portals'] and run['next'] and PORTAL + run['next'] in seen.portals:
        found()
        react()
        through_portal(seen, run['next'])
        return None
    if number is not None:
        found()
        react()
        seen = look()                                # you may still have been moving
        if number in seen.targets:
            cross(seen, number)
        return None
    return search(seen)


def found():
    run.update(lost_at=None, camera=False, nudged=False, walks=0)


def search(seen):
    """The next obstacle isn't in view: walk towards it, turn the camera back, or give up."""
    now = time.time()
    if run['lost_at'] is None:
        run['lost_at'] = now
    lost = now - run['lost_at']
    if lost > 0.8 and not run['nudged']:
        run['nudged'] = True                         # the pointer, or its tooltip, can be over the number
        x, y = pyautogui.position()
        f2.human_move(min(max(x + random.choice((-1, 1)) * random.uniform(70, 160), 40), 590),
                      min(max(y + random.uniform(-60, 60), 110), 620))
        return None
    # On the ground in the middle of a lap the path leads the wrong way: first see if it shows up
    spot = path_spot(seen)
    way_back = run['next'] in (None, 1) or not seen.ground or lost > 15 or (spot and spot[0] >= 100)
    if spot and way_back and lost > 0.8:
        if spot[0] != run['walked']:             # getting closer
            run['walked'], run['lost_at'] = spot[0], now
        run['walks'] += 1
        if run['walks'] > MAX_WALKS:
            return lost_reason()
        if spot[0] < 100 and run['next'] != 1:
            back_at_start(fell=True)
        walk(*spot)
        return None
    if lost > 5 and run['next'] and run['next'] + 1 in seen.targets and not spot:     # a fall can skip one
        f2.log_event('one_ahead', run['next'])
        run.update(next=run['next'] + 1, clicks=0, went_back=False)
        found()
        return None
    if lost > 5 and run['next'] and run['next'] - 1 in seen.targets:
        f2.say(f"Obstacle {run['next']} isn't in view but {run['next'] - 1} is: that one again")
        f2.log_event('one_back', run['next'])
        run.update(next=run['next'] - 1, clicks=0, since=max(0, run['since'] - 1), went_back=True)
        found()
        return None
    if lost > 6 and seen.spare and course.kind != PLUGIN:
        shape = min(seen.spare, key=lambda shape: see.far(see.middle(shape)))
        click_shape(shape, 'something pink without a number')
        f2.hwait(4, 0.2, lo=3, hi=6)
        return None if lost < LOST_SECS else lost_reason()
    if lost > 8 and not run['camera']:
        run['camera'] = True
        f2.reset_camera()
    if lost > LOST_SECS:
        return lost_reason()
    f2.jitter_sleep(0.5)
    return None


def lost_reason():
    return f"no obstacle or path tile in sight - see {f2._save_unknown_screen('agility_lost')}"


def begin():
    fresh()
    seen = look()
    f2.say('Sees: ' + see.describe(seen, course))
    if not seen.numbers and not seen.ground and not seen.roofs:
        f2.say(f'*** No numbered tiles in view. Import them once: python agility_courses.py tiles {key_of(s["course"])} ***')
    if course.kind != PLUGIN and not xp_digits().any():
        return 'the XP counter at the top right is not visible: this course needs it'
    return None


def fresh():
    """After a break, a pause or logging in: look again. The place in the lap is still right."""
    run.update(lost_at=None, off_at=None, camera=False, nudged=False, clicks=0)


if __name__ == "__main__":
    b.run('AIO_Agility', s, step, begin=begin, fresh=fresh, goal=s['total'],
          resting=lambda: run['next'] in (None, 1) and not run['since'],
          finished=lambda: 'all laps done' if s['total'] and run['laps'] >= s['total'] else None,
          totals=lambda: [(run['laps'], 'laps'), (run['crossed'], 'obstacles'), (run['marks'], 'marks of grace'),
                          (run['falls'], 'falls'), (run['eaten'], 'food eaten')],
          about=f'{course.name} agility course')
