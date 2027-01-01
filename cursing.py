"""Casting a curse (Confuse, Weaken, Curse, ...) on tagged monsters: the first part of AIO_Magic.py's
curse + alch + teleport loop.

A curse gives its XP whether it hits or misses, but the game refuses it on a monster whose stats
are lowered already. So every cast has to miss ("splash"): wear gear that brings your magic attack
bonus to -64 or lower. Otherwise each guard only works about once a minute.

Whether a cast went through is read from the XP counter."""
import collections
import math
import random
import time

import cv2
import numpy as np
import pyautogui

import combat_vision as see
import functions2 as f2

CURSES = ['Confuse', 'Weaken', 'Curse', 'Vulnerability', 'Enfeeble', 'Stun']   # images/curse_<name>.png

TELEPORT_TICKS = (3, 5)     # the teleport takes at least and at most this long
ARRIVED = 0.1               # share of the ground that looks different once you are somewhere else
STILL = 5                   # px a monster may move between two looks for a click: the camera glides after landing
PACE = (.06, .18)           # mouse speed: there and back every few seconds, so quicker than usual
CLOSE = 2.5                 # a monster within this many times its height reaches you before you are gone
BOOK = (760, 540)           # the spells: a monster near them is a short way for the mouse
LANDS_SECS = 1.2            # the XP comes within this time of the click, or the curse didn't work
FAILED_SECS = 60            # prefer other monsters for this long: a lowered stat takes a minute to recover
FAILED_NEAR = 50            # px around the spot that didn't work
OFTEN = 4                   # of the last 8 failed: something is wrong
MAX_WITHOUT = 80            # alchs in a row without a curse that worked: stop (about 5 minutes)
XP_DIGITS = (478, 34, 604, 50)
XP_SHOWS = 15               # bright pixels; fewer means there is no number


def ground():
    """The game view in grey, without the middle: that's where you are, and the teleport's light."""
    left, top, right, bottom = see.CLICKABLE[0]
    view = cv2.cvtColor(see.look(), cv2.COLOR_RGB2GRAY).astype(np.int16)
    x, y = see.PLAYER
    view[y - 120:y + 60, x - 70:x + 70] = 0
    return view[top:bottom, left:right]


def depths(monster):
    """How far inside its outline every pixel is, and the left and top of that picture. Two monsters
    that overlap can share an outline whose middle is on neither of them."""
    x, y, w, h = monster['box']
    inside = np.zeros((h + 2, w + 2), np.uint8)
    cv2.drawContours(inside, [monster['shape']], -1, 255, -1, offset=(1 - x, 1 - y))
    return cv2.distanceTransform(inside, cv2.DIST_L2, 5), x - 1, y - 1


def xp_digits():
    left, top, right, bottom = XP_DIGITS
    return see.look()[top:bottom, left:right].min(axis=2) > 200


class Curser:
    """One curse per loop: curse() after the teleport, then landed() before the next spell is cast,
    or that would cancel the curse."""

    def __init__(self, spell, color):
        self.spell, self.color = spell, color
        self.image = f'curse_{spell.lower()}.png'
        self.bgr = getattr(f2, f'{color}_BGR')
        self.ticks = TELEPORT_TICKS[0]
        self.recent = collections.deque(maxlen=8)   # did the last ones work?
        self.casts = self.failed = 0
        self.without = 0                            # loops since the last curse that worked, and in them:
        self.seen = self.counter_seen = False       # was a monster clicked, was the XP counter there
        self.warned = False
        self.landings = []                          # seconds each teleport took, None if it wasn't seen
        self.fresh_look()

    def fresh_look(self):
        """After a break, a pause or logging in: nothing is known about the screen."""
        self.box, self.recheck = None, 0
        self.failures = []                          # [(where on the screen, when)]
        self.pending = None                         # the curse that was just clicked

    def curse(self, last_teleport):
        """Curse a tagged monster, if there is one. The spell is clicked while the teleport is under
        way, the monster when it's over. None, or the reason to stop."""
        if self.without >= MAX_WITHOUT:
            return self._why_nothing_works()
        self.without += 1
        if not self._pick():
            return None
        problem = self._select()
        if not problem:
            self._cast(last_teleport)
        return problem

    def _select(self):
        """Click the curse in the spellbook. None, or the reason to stop."""
        if self.box is None or self.recheck <= 0:
            self.box = f2.find_spell(self.image)    # moves the pointer off the book first
            if self.box is None:
                if not f2.in_game():
                    return 'logged out'
                path = f2._save_unknown_screen('no_curse')
                return f'{self.spell} is not castable (out of runes, or not on the standard spellbook?) - see {path}'
            self.recheck = random.randint(15, 30)
        self.recheck -= 1
        self._click_icon()
        return None

    def _cast(self, last_teleport):
        """Click a monster once the teleport is over."""
        before = ground()
        target = self._pick()
        if target:
            self._move_to(target)                   # only to be near: it will be somewhere else
        self._arrive(before, last_teleport)
        target = self._aim(self._pick())
        if target is None:
            self._click_icon()                      # puts the spell away: the next click would only do that
            f2.hwait(0.2, 0.3, lo=0.1, hi=0.5)
            return
        self.seen = True
        before = xp_digits()
        f2.human_click()
        self.pending = {'at': target['at'], 'xp': before, 'time': time.time(),
                        'since_teleport': time.time() - last_teleport}

    def _arrive(self, before, last_teleport):
        """Wait until the teleport has landed. It ends a few tiles from where it did before, so the
        ground looks different then. If it doesn't, the longest time a teleport takes."""
        soonest, latest = (last_teleport + ticks * f2.TICK for ticks in (self.ticks, TELEPORT_TICKS[1]))
        time.sleep(max(0.0, soonest - 0.3 - time.time()))
        saw_it = f2.wait_for(lambda: (np.abs(ground() - before) > 12).mean() > ARRIVED,
                             timeout=max(0.0, latest - time.time()), poll=(0.03, 0.06))
        self.landings.append(time.time() - last_teleport if saw_it else None)
        time.sleep(max(0.0, soonest - time.time()))

    def describe_landings(self):
        seen = [secs for secs in self.landings if secs]
        return (f'saw {len(seen)} of {len(self.landings)} teleports land'
                + (f', after {np.median(seen):.1f}s' if seen else ''))

    def landed(self):
        """Wait until the curse gave its XP. Called before the alch is cast."""
        if not self.pending:
            return
        curse, self.pending = self.pending, None
        last = [None]

        def changed():
            now = xp_digits()
            # the same twice: a number, not the XP of the spell before floating by
            still = last[0] is not None and not (now ^ last[0]).any()
            last[0] = now
            return still and now.sum() >= XP_SHOWS and (now ^ curse['xp']).sum() >= see.XP_CHANGE

        worked = f2.wait_for(changed, timeout=max(0.3, curse['time'] + LANDS_SECS - time.time()), poll=(0.04, 0.08))
        self.counter_seen = self.counter_seen or last[0].sum() >= XP_SHOWS
        self.recent.append(worked)
        if worked:
            self.casts += 1
            self.without, self.seen, self.counter_seen = 0, False, False
            return
        self.failed += 1
        self.box = None                             # look at the icon again: maybe out of runes
        self.failures = [f for f in self.failures if time.time() - f[1] < FAILED_SECS] + [(curse['at'], time.time())]
        f2.say(f'No XP from {self.spell}: the monster is still weakened, or it was missed')
        f2.log_event('curse_failed', self.failed)
        if (self.recent.count(False) >= 6 and self.ticks < TELEPORT_TICKS[1]
                and curse['since_teleport'] < (TELEPORT_TICKS[1] + 1) * f2.TICK):
            self.recent.clear()
            self.ticks += 1                         # maybe the teleport wasn't over yet
            f2.log_event('curse_wait', self.ticks)
        if self.recent.count(False) >= OFTEN and not self.warned:
            self.warned = True
            f2.say(f'{self.spell} often fails. Is your magic attack bonus -64 or lower, so that it always misses?')

    def _why_nothing_works(self):
        path = f2._save_unknown_screen('no_curse_works')
        if not self.seen:
            return f'no monster tagged {self.color} in sight during {MAX_WITHOUT} alchs - see {path}'
        if not self.counter_seen:
            return ('the XP counter is not showing (the XP button by the minimap): '
                    f'it tells if {self.spell} worked - see {path}')
        return (f'{self.spell} gave no XP during {MAX_WITHOUT} alchs (magic attack bonus above -64, '
                f'or the monsters are out of reach?) - see {path}')

    # ------------------------------------------------------------ helpers
    def _click_icon(self):
        x1, x2, y1, y2 = self.box
        f2.move_mouse(x1 + 4, x2 - 4, y1 + 4, y2 - 4, True, min_wait=PACE[0], max_wait=PACE[1])

    def _move_to(self, monster):
        depth, left, top = depths(monster)
        y, x = random.choice(np.argwhere(depth >= 0.75 * depth.max()))
        f2.human_move(left + x, top + y, *PACE)

    def _pick(self):
        """The tagged monster nearest to you and the spellbook, more or less. One that is in a fight
        or just didn't work only if there is no other, and not at all when curses often fail: trying
        takes longer than a loop without a curse. One right beside you would hit back before you're gone.
        With one hitting you already it's that one: the game refuses the others where only one can attack."""
        shot = see.look()
        attacked = see.under_attack(shot)

        def failed(monster, secs=FAILED_SECS):
            return any(time.time() - when < secs and math.dist(monster['at'], at) < FAILED_NEAR
                       for at, when in self.failures)

        def cost(monster):
            if attacked:
                return monster['far'] + 100 * failed(monster, 8)     # two beside you: try the other one
            way = monster['far'] + math.dist(monster['at'], BOOK)
            close = monster['far'] < CLOSE * monster['box'][3]
            return way * random.uniform(0.9, 1.1) + 300 * close + 400 * monster['busy'] + 800 * failed(monster)

        found = see.tagged(shot, self.bgr)
        if self.recent.count(False) >= OFTEN and not attacked:
            found = [m for m in found if not failed(m)]
        return min(found, key=cost, default=None)

    def _aim(self, target):
        """Move onto the monster and look again, until the mouse is on it and it stands still. Where
        it is now, or None."""
        last = None
        for _ in range(10):
            if target is None:
                return None
            at = target['at']
            x, y = pyautogui.position()
            inside = cv2.pointPolygonTest(target['shape'], (float(x), float(y)), True)
            if inside >= 0.4 * depths(target)[0].max():     # well inside: it moves on until the click
                if last and math.dist(at, last) <= STILL:
                    return target
                time.sleep(0.03)
            else:
                self._move_to(target)
            last = at
            near = [m for m in see.tagged(see.look(), self.bgr) if math.dist(m['at'], at) < 80]
            target = min(near, key=lambda m: math.dist(m['at'], at), default=None)
        return None
