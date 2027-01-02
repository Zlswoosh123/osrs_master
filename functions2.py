import sys
import win32gui
import core
import time
import numpy as np
import cv2
import yaml
import pyautogui
import random
from PIL import Image, ImageGrab
import math
import os
import csv
import collections
import base64
import re
import traceback
import blackout
import end_run
import run_report
import run_progress
import skill_levels

DEBUG = True  # flip False to quiet logs
end_run.watch()

BLUE_BGR = (255, 0, 0)
PINK_BGR = (255, 0, 255)
GREEN_BGR = (0, 255, 0)
PURPLE_BGR = (65, 4, 41)
RED_BGR = (0, 0, 255)
YELLOW_BGR = (0, 255, 255)
TEAL_BGR = (255, 255, 0)
ORANGE_BGR = (0, 130, 255)
DARK_YELLOW_BGR = (4, 143, 143)
DARK_BLUE_BGR = (181, 0, 0)
DARK_PINK = (153, 1 , 162)
VIOLET_BGR = (255, 0, 128)       # #8000FF in RuneLite

SEARCH_REGION = [0, 180, 600, 635]
SEARCH_REGION_1 = [370, 370, 465, 450]
SEARCH_REGION_2 = [210, 300, 510, 530]
SEARCH_REGION_3 = [105, 240, 550, 585]
SEARCH_REGION_ZOOMED = [390,390,440,450]
SEARCH_REGION_WEST = [0, 180, 400, 635]

inventory_spots = [  # measured in-game by calibrate_gaps.py, 5px inside each slot
    (646, 671, 483, 504),  # Spot 1
    (688, 713, 483, 504),  # Spot 2
    (730, 755, 483, 504),  # Spot 3
    (772, 797, 483, 504),  # Spot 4
    (646, 671, 519, 540),  # Spot 5
    (688, 713, 519, 540),  # Spot 6
    (730, 755, 519, 540),  # Spot 7
    (772, 797, 519, 540),  # Spot 8
    (646, 671, 555, 576),  # Spot 9
    (688, 713, 555, 576),  # Spot 10
    (730, 755, 555, 576),  # Spot 11
    (772, 797, 555, 576),  # Spot 12
    (646, 671, 591, 612),  # Spot 13
    (688, 713, 591, 612),  # Spot 14
    (730, 755, 591, 612),  # Spot 15
    (772, 797, 591, 612),  # Spot 16
    (646, 671, 627, 648),  # Spot 17
    (688, 713, 627, 648),  # Spot 18
    (730, 755, 627, 648),  # Spot 19
    (772, 797, 627, 648),  # Spot 20
    (646, 671, 663, 684),  # Spot 21
    (688, 713, 663, 684),  # Spot 22
    (730, 755, 663, 684),  # Spot 23
    (772, 797, 663, 684),  # Spot 24
    (646, 671, 699, 720),  # Spot 25
    (688, 713, 699, 720),  # Spot 26
    (730, 755, 699, 720),  # Spot 27
    (772, 797, 699, 720),  # Spot 28
]

# The bank's item grid, scrolled to the top: slot 0 is the first item of the open tab, 8 the first
# of the second row. Measured in-game by calibrate_gaps.py (5px inside the slot), the rest of the
# grid on 15 screenshots: the stack numbers of every row are exactly there.
BANK_SPOT, BANK_COLUMNS, BANK_ROWS, BANK_PITCH = (127, 152, 112, 133), 8, 6, (48, 36)
bank_spots = [(BANK_SPOT[0] + BANK_PITCH[0] * column, BANK_SPOT[1] + BANK_PITCH[0] * column,
               BANK_SPOT[2] + BANK_PITCH[1] * row, BANK_SPOT[3] + BANK_PITCH[1] * row)
              for row in range(BANK_ROWS) for column in range(BANK_COLUMNS)]

shop_spots = {
    'row4_item4':(270, 285, 380, 392)
}

special_spots = {
    'empty':(478, 503, 606, 631),  # deposit inventory, measured in-game
    'spec_orb':(675, 687, 175, 188),
    'empty_deposit_box':(180, 195, 457, 472),
    'degrime':(763, 773, 606, 618),  # (763, 773, 606, 618),
    "BANK_CLOSE_X": (528, 541, 40, 52)   # bank window's X button (x1, x2, y1, y2)
} # call using: move_mouse(*special_spots["empty"])

worlds = [303, 304, 305, 306, 307, 310, 311, 312, 313, 314, 315, 317, 319, 320, 321, 322, 323,
          324, 325, 327, 328, 329, 331, 332, 333, 334, 336, 337, 338, 339, 340, 341, 342, 343, 344, 346, 347, 348, 349,
          350, 351, 352, 353,
          354, 355, 356, 357, 358, 359, 360, 361, 362, 363, 364, 366, 367, 368, 369, 370, 373, 374, 375, 376, 377, 378,
          386,
          387, 388, 389, 390, 391, 395, 396, 402, 403, 404, 405, 406, 407, 408, 409, 410, 411,
          412, 416, 420, 421, 422, 423, 424, 425, 428, 429, 438, 439, 440, 441, 443, 444, 445, 446, 447,448,
          449, 450, 459, 463, 464, 465, 466, 470, 471, 472, 473, 475, 476, 477, 478, 479, 480, 481, 482, 484, 485, 486, 487, 488, 489, 490,
          491, 492, 493, 494,
          495, 496, 505, 506, 507, 508, 509, 510, 511, 512, 513, 514, 515, 516, 517, 518, 519, 520, 521, 522, 523, 524,
          525, 526, 527,
          528, 529, 531, 532, 534, 535, 536, 538, 541, 542, 543, 544, 545, 546, 547, 550, 551, 556, 557, 558, 559, 562, 563, 564,
          566, 567, 573, 574, 575, 582, 590, 591, 596, 597, 599, 600, 601, 602, 603, 604, 609, 610, 611, 612, 613,
          614, 615, 616, 617, 619, 620, 621, 622, 624, 625, 626, 693, 694, 695]

worlds_us = [305, 306, 307, 313, 314, 315, 320, 321, 322, 323, 324, 329, 331, 332, 337, 338, 339, 340,
             346, 347, 348, 354, 355, 356, 357, 362, 369, 370, 374, 378, 385, 386, 394, 402, 403, 404, 409, 410, 411,
             421, 422, 423, 438, 439, 440, 441, 443, 444, 445, 446, 470, 471, 472, 473, 475, 476, 477, 478, 479, 480, 481, 482,
             484, 485, 486, 487, 488, 489, 490, 491, 492, 493, 494, 495, 496, 538, 541, 542, 543, 544, 545, 546, 547,
             573, 574, 575, 578, 596, 597, 599, 600, 601, 602, 603, 604, 609, 610, 611, 612, 613, 614, 615, 616, 617
             ]

INVENT_CAPACITY = 28
INV_LEFT, INV_TOP, INV_RIGHT, INV_BOTTOM = 620, 460, 814, 737
inv_region = (620, 460, 814, 737)

# Shared window variables
hwnd = None
# With several RuneLite clients open (all titled "RuneLite"), the rotation runner tells
# each script which window to drive. Unset = find the window by its title as before.
CLIENT_HWND = int(os.environ.get('OSRS_CLIENT_HWND') or 0) or None


def client_window(title=None):
    """The game window to drive: the one the rotation runner picked, else by title."""
    if CLIENT_HWND and win32gui.IsWindow(CLIENT_HWND):
        return CLIENT_HWND
    return core.game_window(title or data[0]['Config']['client_title'])

x_win, y_win, w_win, h_win = None, None, None, None

def gfindWindow(data):
    global hwnd

    hwnd = client_window(data)

    if not hwnd:
        raise RuntimeError(f"Window not found: {data}")

    win32gui.SetActiveWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)

    # Get actual window and client dimensions
    left, top, right, bottom = win32gui.GetWindowRect(hwnd)
    _, _, client_w, client_h = win32gui.GetClientRect(hwnd)
    client_x, client_y = win32gui.ClientToScreen(hwnd, (0, 0))

    # Target client dimensions and origin from VM
    target_w, target_h = 849, 814
    target_x, target_y = 8, 0

    # Calculate corrections
    new_x = left + target_x - client_x
    new_y = top + target_y - client_y
    new_w = (right - left) + target_w - client_w
    new_h = (bottom - top) + target_h - client_h

    win32gui.MoveWindow(hwnd, new_x, new_y, new_w, new_h, True)

    return hwnd

def startup(config_path="pybot-config.yaml"):
    global hwnd, x_win, y_win, w_win, h_win

    with open(config_path, "r") as yamlfile:
        data = yaml.safe_load(yamlfile)

    client_title = data[0]['Config']['client_title']

    try:
        hwnd = gfindWindow(client_title)

        print("BEFORE core.getWindow():")
        print("Window bounds:", win32gui.GetWindowRect(hwnd))
        print("Client bounds:", win32gui.GetClientRect(hwnd))
        print("Client origin:", win32gui.ClientToScreen(hwnd, (0, 0)))

        x_win, y_win, w_win, h_win = core.getWindow(client_title)

        print("AFTER core.getWindow():")
        print("Window bounds:", win32gui.GetWindowRect(hwnd))
        print("Client bounds:", win32gui.GetClientRect(hwnd))
        print("Client origin:", win32gui.ClientToScreen(hwnd, (0, 0)))

    except Exception as e:
        print(f"Unable to initialize window: {client_title}")
        print(f"Error: {e}")
        core.printWindows()
        raise

    print(f"Successfully initialized: {client_title}")

    return x_win, y_win, w_win, h_win

with open("pybot-config.yaml", "r") as yamlfile:
    data = yaml.load(yamlfile, Loader=yaml.FullLoader)

try:
    gfindWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()
    pass

try:
    x_win, y_win, w_win, h_win = core.getWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()
    pass

def ensure_client_foreground():
    """Bring the client window to the front (best-effort; safe if it fails)."""
    try:
        window = client_window()
        win32gui.ShowWindow(window, 5)
        win32gui.SetForegroundWindow(window)
        win32gui.SetActiveWindow(window)
    except Exception:
        pass

def focus_game():
    """Key presses go to whichever window has focus. When you start a script from
    PyCharm, PyCharm has it, so F1/Escape/space would land there instead of the game.
    Bring the game to the front; if Windows won't allow that, click the RuneLite title
    bar (harmless) to give it focus. Returns True if the game has focus (or if we can't
    tell)."""
    try:
        title = data[0]['Config']['client_title'].lower()

        def game_has_focus():
            front = win32gui.GetForegroundWindow()
            if CLIENT_HWND:
                return front == CLIENT_HWND
            return title in win32gui.GetWindowText(front).lower()

        if game_has_focus():
            return True
        ensure_client_foreground()
        time.sleep(0.15)
        if game_has_focus():
            return True
        # RuneLite's title bar, in screen coordinates (the window sits at 0,0)
        human_move(random.uniform(105, 170), random.uniform(5, 16))
        human_click()
        log_event('focus_click')
        say('Clicked the RuneLite title bar to give the game keyboard focus')
        time.sleep(0.2)
        return game_has_focus()
    except Exception:
        return True


def get_client_origin():
    """
    Return (x0, y0) top-left of client window, always without raising NameError.
    Caches into x_win/y_win/w_win/h_win globals when we discover them.
    """
    global x_win, y_win, w_win, h_win
    x0 = globals().get('x_win') or 0
    y0 = globals().get('y_win') or 0
    if x0 == 0 and y0 == 0:
        # Try core.getWindow first
        try:
            x_win, y_win, w_win, h_win = core.getWindow(data[0]['Config']['client_title'])
            x0, y0 = x_win, y_win
        except Exception:
            # Win32 fallback
            try:
                hwnd_local = client_window()
                l, t, r, b = win32gui.GetWindowRect(hwnd_local)
                x_win, y_win, w_win, h_win = l, t + 30, r - l, b - t - 60     # as core.getWindow does
                x0, y0 = x_win, y_win
            except Exception:
                # Leave (0,0); caller may warn if window isn't pinned there
                x0, y0 = 0, 0
    return x0, y0

# =====================================================================
#  HUMAN-LIKE TIMING
# =====================================================================

class _Mood:
    """Slowly drifting pace multiplier (focus / fatigue). ~0.85 = sharp, ~1.4 = sluggish."""
    def __init__(self):
        self.v = 1.0

    def step(self):
        self.v += random.gauss(0, 0.03) + (1.0 - self.v) * 0.02   # random walk, pulled back toward 1.0
        self.v = min(max(self.v, 0.8), 1.5)
        return self.v

MOOD = _Mood()


def human_wait(median=0.9, sigma=0.35, lo=0.05, hi=8.0, mood=True):
    """Right-skewed (log-normal) delay in seconds. Returns the number, does not sleep."""
    t = random.lognormvariate(math.log(median), sigma)
    if mood:
        t *= MOOD.step()
    return min(max(t, lo), hi)


def random_wait(a=.1, b=.3, distract=0.0):
    """
    Drop-in replacement. (a, b) is still the 'normal' range, but values now
    cluster near the middle and occasionally run long instead of being flat.
    distract = chance (0-1) of a rare 'looked away' pause of a few seconds.
    """
    if a <= 0:
        a = 0.01
    if b <= a:
        b = a * 1.5
    median = math.sqrt(a * b)                # geometric middle of the range
    sigma = math.log(b / a) / 3.29           # ~90% of draws land inside [a, b]
    t = human_wait(median, sigma, lo=a * 0.6, hi=b * 3)
    if distract and random.random() < distract:
        t += human_wait(3.0, 0.5, lo=1.5, hi=12)
    time.sleep(t)
    return t


def jitter_sleep(base, rel=0.06):
    """Sleep for 'base' seconds +/- a proportional amount (6% of 45s is ~ +/-2.7s)."""
    t = max(0.05, base * random.gauss(1, rel) * MOOD.step())
    time.sleep(t)
    return t


def wait_for(check_fn, timeout=30, poll=(0.15, 0.35)):
    """Poll check_fn() until it returns truthy. Returns True if it did before timeout."""
    start = time.time()
    while time.time() - start < timeout:
        if check_fn():
            return True
        time.sleep(random.uniform(*poll))
    return False


def idle_wait(total, done_check=None, poll=(0.4, 1.2), mode='fidget'):
    """
    Wait up to `total` seconds in small slices. If done_check is given, returns
    early as soon as it's true. mode sets what the idle hand does:
      'still'  - no movement
      'fidget' - occasional small drifts (about every 15s)
      'wander' - moves around the game screen every few seconds, hovering things
      'away'   - mouse is on the other screen; rare small drifts there
    """
    move_chance = {'still': 0.0, 'fidget': 0.06, 'wander': 0.15, 'away': 0.03}.get(mode, 0.06)
    end = time.time() + total
    while time.time() < end:
        if done_check is not None and done_check():
            return True
        if random.random() < move_chance:
            if mode == 'wander':
                _wander()
            else:
                _fidget()
        time.sleep(min(random.uniform(*poll), max(0.0, end - time.time())))
    return done_check() if done_check is not None else True


def _wander():
    """Idle move somewhere over the game window, like glancing around or hovering things."""
    x0, y0 = get_client_origin()
    tx = x0 + random.uniform(30, 600)      # game view, left of the inventory panel
    ty = y0 + random.uniform(60, 620)      # above the chatbox
    human_move(tx, ty, .25, .7)


def _fidget():
    """Small idle drift of the cursor, like a resting hand."""
    x, y = pyautogui.position()
    _bezier_move(x + random.gauss(0, 25), y + random.gauss(0, 18),
                 duration=random.uniform(0.15, 0.5))


def random_afk_roll(max=50, wait_min=30, wait_max=220):
    """
    Same signature and odds (1 in max+1). Break lengths are now heavy-tailed:
    mostly near wait_min, occasionally long, rarely near wait_max.
    """
    if random.randint(0, max) != 1:
        return
    _short_break(human_wait(median=wait_min * 1.6, sigma=0.6, lo=wait_min, hi=wait_max, mood=False))


def _short_break(secs, wait=None, place='', busy=False):
    """Stay logged in and do nothing for a while. wait(seconds) replaces the plain sleep.
    busy: the character is working, so no visit to the Grand Exchange."""
    say(f'Short break: {secs:.0f}s' + (f' ({place})' if place else ''))
    log_event('short_break', round(secs), place)
    ge = None if busy else _ge_when(GE_SHORT_BREAK_CHANCE)
    if ge == 'start':
        visit_ge()
    if secs > 45 and random.random() < 0.6:
        _move_off_client()
    (wait or time.sleep)(secs)
    if ge == 'end':
        visit_ge()


def _screen_layout():
    """(left, top, width, height) of the whole desktop across all monitors, plus the
    main (primary) screen size. The game window sits on the primary screen at 0,0."""
    pw, ph = pyautogui.size()
    try:
        import win32api
        vx, vy = win32api.GetSystemMetrics(76), win32api.GetSystemMetrics(77)
        vw, vh = win32api.GetSystemMetrics(78), win32api.GetSystemMetrics(79)
    except Exception:
        vx, vy, vw, vh = 0, 0, pw, ph
    return (vx, vy, vw, vh), (pw, ph)


def describe_screens():
    (vx, vy, vw, vh), (pw, ph) = _screen_layout()
    if vx < 0:
        return f'other screen is to the LEFT ({-vx}px wide); idle trips go there'
    if vw > pw:
        return 'other screen is to the RIGHT; idle trips go there'
    return 'only one screen found; idle trips go to the empty area right of the game'


def _other_screen_point():
    """A point on the other monitor (or beside the game window if there's only one).
    Stays well away from screen corners so pyautogui's corner failsafe never fires."""
    (vx, vy, vw, vh), (pw, ph) = _screen_layout()
    ty = random.uniform(max(vy, 0) + 120, min(vy + vh, ph) - 120)
    if vx < 0:                                   # a monitor to the left of the game screen
        tx = random.uniform(vx + 150, -150)
    elif vw > pw:                                # a monitor to the right
        tx = random.uniform(pw + 150, vx + vw - 150)
    else:                                        # single screen: beside the game window
        tx = random.uniform(900, pw - 80) if pw > 1000 else random.uniform(40, pw - 40)
    return tx, ty


def _move_off_client():
    """Move the mouse to the other screen, like switching to something else."""
    tx, ty = _other_screen_point()
    _bezier_move(tx, ty, min_wait=.35, max_wait=.8)


# How far the run is, for the dashboard: the scripts say it, nothing here acts on it
PROGRESS = run_progress.Progress()


# ---------------------------------------------------------------- real-time limit
# "Run duration" counts active time (long breaks push the end back). This is a hard stop
# on real clock time, breaks included, because the game logs you out after 6 hours.
MAX_REAL_HOURS = 5.5
if os.environ.get('OSRS_MAX_HOURS'):          # the rotation runner's daily cap for this account
    MAX_REAL_HOURS = min(MAX_REAL_HOURS, max(0.1, float(os.environ['OSRS_MAX_HOURS'])))
RUN_STARTED = None


def start_real_clock():
    """Call once when a run starts."""
    global RUN_STARTED
    RUN_STARTED = time.time()
    latest = time.strftime('%I:%M %p', time.localtime(RUN_STARTED + MAX_REAL_HOURS * 3600)).lstrip('0')
    print(f'Hard stop at {latest} at the latest ({MAX_REAL_HOURS}h of real time, breaks included)')
    left = playable_minutes()
    if left < MAX_REAL_HOURS * 60:
        print(f'Blackout tonight: this run stops around {blackout.clock(blackout.in_minutes(left))} Pacific')


def real_minutes_left():
    if RUN_STARTED is None:
        return float('inf')
    return min((RUN_STARTED + MAX_REAL_HOURS * 3600 - time.time()) / 60, playable_minutes())


def real_time_up():
    return real_minutes_left() <= 0


def time_up_reason():
    """Why real_time_up() said stop, for the log and the dashboard."""
    if playable_minutes() <= 0:
        return blackout.TEXT
    return f'real-time limit ({MAX_REAL_HOURS}h incl. breaks) reached'


# ---------------------------------------------------------------- blackout
# Nobody is online during it, except accounts exempt on this VM. The hours are in blackout.py
def playable_minutes():
    """Minutes until this account has to be offline for the blackout (0 = now)."""
    if os.environ.get('OSRS_IGNORE_BLACKOUT') == '1':
        return float('inf')
    return blackout.minutes_left(os.environ.get('OSRS_ACCOUNT') or SEEN_ACCOUNT[0])


def blackout_problem():
    """Why nobody may play now, or None. Reads the account's name first if it isn't known yet:
    it may be an exempt one."""
    if playable_minutes() > 0:
        return None
    if not os.environ.get('OSRS_ACCOUNT') and not SEEN_ACCOUNT[0]:
        if game_state() == 'login':
            remember_account()
        else:
            remember_account_in_game()
    return blackout.TEXT if playable_minutes() <= 0 else None


# Where in a trip a break can fall, for scripts with a bank, and how often it does. Each break
# picks its place anew, so breaks don't all land on the same step.
BREAK_PLACES = {
    'batch start': 40,      # it's running: click and walk away (clicking by hand: partway through)
    'batch end': 25,        # everything made, before going to the bank
    'bank': 25,             # bank open, everything deposited
    'withdrawn': 10,        # bank closed again, before starting the batch
}


class BreakScheduler:
    """
    Short and long breaks, each on its own timer, not per-action rolls.
    every_min / length_min (long) and short_every_min are (low, high) ranges in minutes,
    short_secs in seconds; None turns that kind off. A long break starts the short timer anew.
    Keep length_min's high end under your in-game logout timer.
    """
    def __init__(self, every_min=(45, 100), length_min=(5, 13), short_every_min=None, short_secs=None):
        self.every = every_min
        self.length = length_min
        self.short_every = short_every_min
        self.short_secs = short_secs
        self.short_enabled = short_every_min is not None and short_secs is not None
        self.place = None               # the place picked for the break that is due
        self._schedule_short()
        self.enabled = every_min is not None and length_min is not None
        if self.enabled:
            self._schedule_next()
            typical = [(lo * hi) ** 0.5 for lo, hi in (length_min, every_min)]
            PROGRESS.break_share = typical[0] / max(1, typical[1])
        else:
            PROGRESS.breaks()

    @classmethod
    def from_settings(cls, s):
        """From what ui_common.parse_breaks() returned."""
        return cls(s['long_break_every'], s['long_break_length'], s['short_break_every'], s['short_break_length'])

    @staticmethod
    def _draw(lo, hi, sigma):
        """Value in [lo, hi], weighted toward the middle with occasional outliers."""
        if hi <= lo:
            return lo
        return human_wait(median=(lo * hi) ** 0.5, sigma=sigma, lo=lo, hi=hi, mood=False)

    def _schedule_next(self):
        mins = self._draw(*self.every, sigma=0.35)
        self.next_break = time.time() + mins * 60
        at = time.strftime('%I:%M %p', time.localtime(self.next_break)).lstrip('0')
        print(f'Next long break in {mins:.0f} min (around {at})')
        PROGRESS.breaks(until=self.next_break)

    def _schedule_short(self):
        if self.short_enabled:
            self.next_short = time.time() + self._draw(*self.short_every, sigma=0.28) * 60

    def due(self):
        """Is it time for a long break?"""
        return self.enabled and time.time() >= self.next_break

    def short_due(self):
        return self.short_enabled and time.time() >= self.next_short

    def due_at(self, place, places):
        """Is a break due, and is this the place in the trip for it? places: {place: weight},
        the ones this script has; one is picked when a break has come due."""
        if not (self.due() or self.short_due()):
            return False
        if self.place not in places:
            self.place = random.choices(list(places), weights=list(places.values()))[0]
        return place == self.place

    def break_at(self, place):
        """Take the break that due_at() said is for this place. Like maybe_break()."""
        self.place = None
        return self.maybe_break(place=place, busy=place == 'batch start')

    def maybe_short_break(self, wait=None, at_most=None, place='', busy=False):
        """Take a short break if one is due, cut to at_most seconds. If that leaves less than
        the shortest one, it stays due. It counts as run time, so callers extend nothing."""
        if not self.short_due() or real_minutes_left() < 2:
            return
        secs = self._draw(*self.short_secs, sigma=0.5)
        if at_most is not None:
            if at_most < self.short_secs[0]:
                return
            secs = min(secs, at_most)
        _short_break(secs, wait, place, busy)
        self._schedule_short()

    def maybe_break(self, wait=None, place='', busy=False):
        """Call at a natural stopping point. Takes a long or a short break if one is due.
        wait(seconds) replaces the plain sleep, for scripts that must keep an eye on the game
        meanwhile. place: for the log. busy: the character is still working, so don't click
        anything at the start. Returns the seconds spent on a long break (0 if none), so callers
        can extend their end time."""
        if not self.due():
            self.maybe_short_break(wait, place=place, busy=busy)
            return 0
        mins = self._draw(*self.length, sigma=0.3)
        room = real_minutes_left() - 5               # back with time to play, not to log straight out
        if room < 2:
            return 0
        mins = min(mins, room)
        back = time.strftime('%I:%M %p', time.localtime(time.time() + mins * 60)).lstrip('0')
        print(f'--- ON BREAK: {mins:.1f} min, back around {back}' + (f' ({place})' if place else '') + ' ---')
        start = time.time()
        log_event('long_break_start')
        PROGRESS.breaks(on=True, until=start + mins * 60)
        if not busy:
            check_skills()
        ge = _ge_when(GE_LONG_BREAK_CHANCE)
        if ge == 'start' and busy:
            ge = 'end'
        if ge == 'start':
            visit_ge()                               # check prices, then step away
        logged_out = random.random() < LOGOUT_ON_LONG_BREAK_CHANCE and logout()
        _move_off_client()
        (wait or time.sleep)(mins * 60)
        if logged_out:
            problem = ensure_logged_in()             # back from the break: log in again
            if problem:
                say(f'Could not log back in after the break: {problem}')
        if ge == 'end' and in_game():
            visit_ge()                               # back: check prices, then resume
        secs = time.time() - start
        print(f"--- Break over, resuming at {time.strftime('%I:%M %p').lstrip('0')} ---")
        log_event('long_break', round(secs), place)
        PROGRESS.was_away(secs)
        self._schedule_next()
        self._schedule_short()
        return secs


# =====================================================================
#  GRAND EXCHANGE CHECKS DURING BREAKS
#  Open the GE (a highlighted booth/clerk), look around without clicking anything
#  inside it, then close it. Scripts switch this on with set_ge_color().
# =====================================================================

GE_BGR = None                    # set by set_ge_color(); None = never visit
GE_LONG_BREAK_CHANCE = 0.75      # share of long breaks with a GE check
GE_SHORT_BREAK_CHANCE = 0.1      # share of short breaks with a GE check
GE_OPEN_IMAGE = 'ge_open.png'    # the "Grand Exchange" title text, in images/
GE_TITLE_AREA = (40, 150, 600, 260)          # where to look for that title (left, top, right, bottom)
GE_LOOK_AREA = (85, 255, 540, 470)           # the offer slots, for idle hovering (no clicks)
GE_CLOSE_X = None                # (x1, x2, y1, y2) of the GE window's X; None = always Escape


def set_ge_color(color_name):
    """Turn GE checks on with the highlight colour's name (e.g. 'GREEN'), or off with None."""
    global GE_BGR
    GE_BGR = globals()[f'{color_name}_BGR'] if color_name else None


def _ge_when(chance):
    """For one break: 'start', 'end' or None (no GE check)."""
    if GE_BGR is None or random.random() >= chance:
        return None
    return random.choice(['start', 'end'])


def ge_open():
    left, top, right, bottom = GE_TITLE_AREA
    return Image_count(GE_OPEN_IMAGE, image='geshot.png', threshold=0.85,
                       left=left, top=top, right=right, bottom=bottom) > 0


def visit_ge():
    """Open the GE, look at it for a while (hovering only), then close it with Escape."""
    say('Checking the Grand Exchange')
    if bank_is_open():
        close_bank()                                 # can't click past an open bank
        hwait(0.6, 0.35, lo=0.3, hi=1.5)
    if not click_object(GE_BGR, spam=True, label='Grand Exchange'):
        say('Grand Exchange not found on screen - skipping the check')
        log_event('ge_failed', detail='not found')
        return False
    if not wait_for(ge_open, timeout=12, poll=(0.3, 0.6)):
        say("Grand Exchange didn't open - skipping the check")
        log_event('ge_failed', detail='did not open')
        return False
    hwait(0.7, 0.4, lo=0.3, hi=2.0)                  # take it in

    x0, y0 = get_client_origin()
    left, top, right, bottom = GE_LOOK_AREA
    look = human_wait(10, 0.5, lo=5, hi=30, mood=False)
    end = time.time() + look
    while time.time() < end:
        if random.random() < 0.65:                   # hover an offer / slot, never click
            human_move(x0 + random.uniform(left, right), y0 + random.uniform(top, bottom), .3, .7)
        time.sleep(min(random.uniform(1.2, 4.5), max(0.0, end - time.time())))

    if GE_CLOSE_X is not None and random.random() < 0.3:
        move_mouse(*GE_CLOSE_X, click=True)
        how = 'X button'
    else:
        pyautogui.press('escape')
        how = 'Escape'
    if not wait_for(lambda: not ge_open(), timeout=3, poll=(0.3, 0.5)):
        pyautogui.press('escape')                    # make sure it's closed
    say(f'Closed the Grand Exchange ({how}) after {look:.0f}s')
    log_event('ge_visit', round(look), how)
    return True


# =====================================================================
#  LOGIN / LOGOUT
#  Reference images (in images/) were cut from your screenshots and each matches only
#  its own screen. Coordinates are (x1, x2, y1, y2) click boxes in the 865x830 client.
# =====================================================================

LOGOUT_X_SPOT = (800, 814, 35, 49)          # the tan X above the minimap
LOGOUT_BUTTON_SPOT = (662, 778, 695, 708)   # red "Click here to logout"
# After a hop the logout tab shows the World Switcher; its door button (bottom right)
# switches it back to the normal logout panel
WORLD_DOOR_IMAGE = 'world_switcher_logout.png'
WORLD_DOOR_AREA = (770, 690, 830, 750)
WORLD_DOOR_SPOT = (796, 808, 714, 732)
PLAY_NOW_SPOT = (322, 508, 266, 314)        # "Play Now" on the login screen
CLICK_TO_PLAY_SPOT = (318, 518, 335, 395)   # red "CLICK HERE TO PLAY" after logging in
OK_BUTTON_SPOT = (352, 480, 314, 343)       # "Ok" under a login-screen message (e.g. disconnected)
TRY_AGAIN_SPOT = (352, 480, 325, 353)       # "Try again" under "Failed to login" (no connection)
LOGOUT_WHEN_DONE = True                     # log out when a run ends
LOGOUT_ON_LONG_BREAK_CHANCE = 0.3           # share of long breaks spent logged out
RELOGIN_WAITS_MIN = [0, 1, 3, 10]           # minutes to wait before each log-back-in attempt
UNKNOWN_RECHECK_SECS = 8                    # keep looking this long before 'unknown' counts as logged out

_STATE_IMAGES = [       # (state, image, search area (left, top, right, bottom))
    ('members_world', 'login_members_world.png',  (240, 200, 600, 250)),   # "You need a members' account..."
    ('world_select',  'world_select.png',         (20, 20, 180, 60)),      # the world list
    ('login_message', 'login_ok_button.png',      (330, 290, 505, 375)),
    ('login_failed',  'login_try_again.png',      (330, 300, 505, 380)),
    ('welcome',      'welcome_click_to_play.png', (360, 330, 545, 400)),
    ('login',        'login_play_now.png',        (340, 240, 495, 315)),
    ('logout_panel', 'logout_button.png',         (625, 670, 815, 735)),
    # Only the solid rows of the WIKI banner: the game world shows through around its
    # edges, and pale ground there (a beach) once made this miss while logged in.
    ('in_game',      'ingame_wiki.png',           (750, 160, 840, 220)),
]


def game_state():
    """'members_world' (free account on a members world), 'world_select' (the world list),
    'login_message' (a message with an Ok button, e.g. disconnected), 'login_failed'
    ('Failed to login. Please try again.', i.e. no connection), 'welcome', 'login',
    'logout_panel' (in game, logout tab open), 'in_game' or 'unknown'."""
    for state, image, (left, top, right, bottom) in _STATE_IMAGES:
        if Image_count(image, image='stateshot.png', threshold=0.85,
                       left=left, top=top, right=right, bottom=bottom) > 0:
            return state
    return 'unknown'


def _save_unknown_screen(tag):
    os.makedirs('logs', exist_ok=True)
    path = f"logs/screen_{tag}_{time.strftime('%H%M%S')}.png"
    pyautogui.screenshot(region=(0, 0, 865, 830)).save(path)
    say(f'Saved a screenshot of the unrecognised screen: {path}')
    return path


def login_message_kind():
    """What the login-screen message says: 'disconnected' or 'unknown'.
    'You were disconnected from the server.' is shown after an idle timeout too."""
    if Image_count('msg_disconnected.png', image='stateshot.png', threshold=0.85,
                   left=260, top=235, right=575, bottom=290) > 0:
        return 'disconnected'
    return 'unknown'


def in_game():
    return game_state() in ('in_game', 'logout_panel')


def ensure_logged_in(look_at_skills=True):
    """
    Call between trips. look_at_skills=False: also called in the middle of something, so don't open
    the skills tab when it is time for that.
    If the game isn't on screen (logged out, disconnected, timed out), get back in.
    Returns None when in the game, or a reason to stop the run:
      - a login-screen message we don't recognise (e.g. a game update): stop, keep a screenshot
      - still can't get in after waiting 1, 3 and 10 minutes between tries
    """
    if in_game():
        if LOG is not None and LOG.reporter:
            LOG.reporter.event('seen_in_game')   # e.g. you logged back in by hand
        remember_account_in_game()
        if look_at_skills:
            check_skills()
        return None
    # 'unknown' can be a passing thing (a loading screen, something over the minimap)
    if not wait_for(lambda: game_state() != 'unknown', timeout=UNKNOWN_RECHECK_SECS, poll=(0.4, 0.8)):
        say(f'Screen still not recognised after {UNKNOWN_RECHECK_SECS}s')
    state = game_state()
    if state in ('in_game', 'logout_panel'):
        return None
    log_event('logged_out_detected', detail=state)
    MAKE_MEMORY[0] += 1                          # even if you log back in by hand
    say(f'Not in the game (screen: {state}) - trying to log back in')
    for attempt, wait_min in enumerate(RELOGIN_WAITS_MIN):
        if wait_min:
            say(f'Waiting {wait_min} min before trying to log in again')
            time.sleep(wait_min * 60 * random.uniform(0.9, 1.2))
        state = game_state()
        if state in ('in_game', 'logout_panel'):
            return None
        problem = blackout_problem()
        if problem:
            say(f'Not logging in: {problem}')
            return problem
        if state == 'login_message':
            kind = login_message_kind()
            if kind == 'unknown':
                path = _save_unknown_screen('login_message')
                log_event('login_message_unknown', detail=path)
                return f'unrecognised login-screen message (game update?) - see {path}'
            say(f'Login screen says: {kind} - clicking Ok')
            log_event('login_message', detail=kind)
            hwait(1.5, 0.5, lo=0.6, hi=5.0)
            move_mouse(*OK_BUTTON_SPOT, click=True)
            wait_for(lambda: game_state() == 'login', timeout=6, poll=(0.4, 0.8))
        if game_state() == 'login_failed':
            # no connection yet: 'Try again' goes back to the login screen; the waits
            # between attempts (1, 3, 10 min) give the connection time to come back
            say('Login failed (no connection?) - clicking Try again')
            log_event('login_message', detail='failed to login')
            hwait(1.0, 0.5, lo=0.4, hi=4.0)
            move_mouse(*TRY_AGAIN_SPOT, click=True)
            wait_for(lambda: game_state() == 'login', timeout=6, poll=(0.4, 0.8))
        if game_state() in ('login', 'welcome', 'members_world', 'world_select') and login():
            hwait(1.0, 0.4, lo=0.5, hi=3.0)
            return None
    _save_unknown_screen('could_not_log_in')
    return 'could not log back in'


def _close_interfaces(attempt=0):
    """An open bank (or other window) stops the logout tab from opening, so close it
    first. First try: the bank only, with this session's habit. Retries: Escape anyway
    (closes whatever is open; with nothing open it just shows the inventory), then the
    bank's X if the bank is somehow still there."""
    if attempt == 0:
        if bank_is_open():
            log_event('logout_bank_open')
            close_bank()
            if wait_for(lambda: not bank_is_open(), timeout=2.5, poll=(0.3, 0.5)):
                hwait(0.4, 0.35, lo=0.2, hi=1.2)
                return
            say('Bank still open')
        else:
            return
    focus_game()
    pyautogui.press('escape')
    hwait(0.6, 0.3, lo=0.35, hi=1.4)
    if bank_is_open():
        say('Bank still open - clicking its X')
        log_event('logout_bank_open', attempt)
        move_mouse(*special_spots["BANK_CLOSE_X"], click=True)
        wait_for(lambda: not bank_is_open(), timeout=2.5, poll=(0.3, 0.5))
    hwait(0.4, 0.35, lo=0.2, hi=1.2)


def world_switcher_open():
    """True if the World Switcher list is showing (its logout door is visible)."""
    score = _template_score(WORLD_DOOR_IMAGE, WORLD_DOOR_AREA)
    return score is not None and score >= 0.85


def logout():
    """Log out the way a person does: the X above the minimap, then 'Click here to logout'.
    Returns True once the login screen shows."""
    state = game_state()
    if state == 'login':
        return True
    say('Logging out')
    focus_game()
    for attempt in range(3):
        if game_state() != 'logout_panel':
            _close_interfaces(attempt)
            if attempt == 0 and state == 'in_game':
                check_skills(SKILLS_LAST_LOOK_MIN)
            move_mouse(*LOGOUT_X_SPOT, click=True)
            if not wait_for(lambda: game_state() == 'logout_panel', timeout=3, poll=(0.3, 0.5)):
                if world_switcher_open():
                    say('World Switcher is showing - clicking its logout door')
                    log_event('world_switcher_door')
                    hwait(0.5, 0.4, lo=0.2, hi=1.5)
                    move_mouse(*WORLD_DOOR_SPOT, click=True)
                    wait_for(lambda: game_state() == 'logout_panel', timeout=3, poll=(0.3, 0.5))
                if game_state() != 'logout_panel':
                    say('Logout tab did not open - trying again')
                    continue
            hwait(0.6, 0.4, lo=0.25, hi=2.0)
        move_mouse(*LOGOUT_BUTTON_SPOT, click=True)
        if wait_for(lambda: game_state() == 'login', timeout=10, poll=(0.4, 0.8)):
            say('Logged out')
            log_event('logout')
            return True
        say('Still not logged out - trying again')
    _save_unknown_screen('logout_failed')
    log_event('logout_failed')
    return False


INV_TAB_AREA = (691, 747, 720, 776)   # the backpack tab button (left, top, right, bottom)


def inventory_tab_open():
    """True if the inventory tab is the one showing: its button gets a dark red
    background when selected. Measured on 6 of your screenshots: 115-265 red pixels
    when selected, 0 when another panel (e.g. the world list after a hop) is open."""
    left, top, right, bottom = INV_TAB_AREA                       # screen coordinates
    shot = pyautogui.screenshot(region=(left, top, right - left, bottom - top))
    px = np.array(shot.convert('RGB')).astype(int)
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    return int(((r >= 50) & (r > 2 * g) & (r > 2 * b) & (g < 55)).sum()) >= 40


def ensure_inventory(tries=3):
    """Make sure the inventory is showing (hopping opens the world list, for one).
    Escape is your inventory key; F1 first if Escape alone didn't do it. Returns True
    once it's showing."""
    for attempt in range(tries):
        if inventory_tab_open():
            return True
        focus_game()
        say('Inventory not showing - opening it')
        log_event('inventory_hidden', attempt + 1)
        if attempt == 0:
            pyautogui.press('escape')
            time.sleep(human_wait(0.5, 0.3, lo=0.3, hi=1.2, mood=False))
        else:
            open_inventory()
    return inventory_tab_open()


def open_inventory():
    """The inventory is closed after logging in. Your keybinds: F1 opens another tab, then
    Escape opens the inventory. Pressing F1 first means Escape can't accidentally close an
    inventory that was already open."""
    focus_game()
    pyautogui.press('f1')
    time.sleep(human_wait(0.35, 0.35, lo=0.15, hi=1.0, mood=False))
    pyautogui.press('escape')
    time.sleep(human_wait(0.5, 0.3, lo=0.3, hi=1.2, mood=False))
    say('Opened the inventory (F1, then Escape)')


# ---------------------------------------------------------------- skill levels, for the dashboard
SKILLS_EVERY_MIN = 45           # minutes between two looks at the skills tab
SKILLS_LAST_LOOK_MIN = 5        # before logging out: look again if the last time was longer ago
SEEN_SKILLS = [None]            # {'at', 'levels': {skill: level}}, or {'at', 'picture'} if they couldn't be read
_SKILLS_TRIED = [None]          # when it last looked, also if that didn't work


def check_skills(every_min=SKILLS_EVERY_MIN):
    """Open the skills tab (F2), read the levels for the dashboard and go back to the inventory.
    Does nothing if the last look was less than every_min ago, if this VM isn't linked to a dashboard,
    with the bank open, or when the run stopped because of a problem (log out first)."""
    if LOG is None or LOG.reporter is None or LOG.stop:
        return
    if _SKILLS_TRIED[0] and time.time() - _SKILLS_TRIED[0] < every_min * 60:
        return
    try:
        if bank_is_open():
            return                              # at the next opportunity
        _SKILLS_TRIED[0] = time.time()
        _look_at_skills()
    except Exception as error:                  # the run itself matters more
        say(f'Could not look at the skills: {error!r}')


def _look_at_skills():
    def screen():
        return np.array(pyautogui.screenshot(region=(0, 0, 865, 830)).convert('RGB'))

    focus_game()
    left, top, right, bottom = skill_levels.PANEL
    x, y = pyautogui.position()
    if x >= left - 20 and y >= top - 20:        # pointing at a skill opens a box over the others
        human_move(random.uniform(160, 420), random.uniform(200, 460), .25, .6)
    try:
        if not skill_levels.tab_open(screen()):
            pyautogui.press('f2')
        if not wait_for(lambda: skill_levels.tab_open(screen()), timeout=3, poll=(0.2, 0.4)):
            say('The skills tab did not open with F2')
            log_event('skills_failed', detail='tab did not open')
            return
        levels = None
        for _ in range(3):
            hwait(0.8, 0.35, lo=0.4, hi=2.0)
            shot = screen()
            levels = skill_levels.read(shot)
            if levels:
                break
    finally:
        if in_game() and not inventory_tab_open():
            pyautogui.press('escape')
            time.sleep(human_wait(0.5, 0.3, lo=0.3, hi=1.2, mood=False))
            ensure_inventory()
    if levels:
        SEEN_SKILLS[0] = {'at': time.time(), 'levels': levels}
        say(f'Skills: total level {sum(levels.values())}')
        log_event('skills', sum(levels.values()))
    elif skill_levels.tab_open(shot):
        ok, jpeg = cv2.imencode('.jpg', cv2.cvtColor(shot[top:bottom, left:right], cv2.COLOR_RGB2BGR),
                                [cv2.IMWRITE_JPEG_QUALITY, 85])
        SEEN_SKILLS[0] = {'at': time.time(), 'picture': base64.b64encode(jpeg.tobytes()).decode()}
        say("Couldn't read the skill levels - sending a picture of them instead")
        log_event('skills_failed', detail='not readable')


SWITCH_WORLD_SPOT = (360, 472, 292, 318)     # "Switch World" on the members-world message
# World list (measured on your screenshot): two columns of 21 rows, 19px apart from y=87.
# Free worlds have a silver number badge, members worlds a gold one.
WORLD_ROWS_Y0, WORLD_ROW_H, WORLD_ROWS = 87, 19, 21
WORLD_COLS = [  # (badge x1, badge x2, click x1, click x2) per column
    (38, 62, 130, 290),
    (317, 341, 405, 570),
]


def free_world_rows():
    """Clickable spots (x1, x2, y1, y2) of the free worlds showing in the world list."""
    shot = np.array(pyautogui.screenshot(region=(0, 0, 600, WORLD_ROWS_Y0 + WORLD_ROW_H * WORLD_ROWS)).convert('RGB')).astype(int)
    spots = []
    for bx1, bx2, cx1, cx2 in WORLD_COLS:
        for k in range(WORLD_ROWS):
            y = WORLD_ROWS_Y0 + WORLD_ROW_H * k
            badge = shot[y - 5:y + 5, bx1:bx2]
            colour = (badge.max(axis=2) - badge.min(axis=2)).mean()   # gold ~40, silver ~0
            if colour < 15 and badge.mean() > 50:
                spots.append((cx1, cx2, y - 5, y + 5))
    return spots


def switch_to_free_world():
    """Free account on a members world: 'Switch World', pick a free world from the list.
    Returns True once back on the login screen."""
    say('Members world with a free account - switching to a free world')
    log_event('members_world')
    hwait(1.0, 0.5, lo=0.4, hi=3.0)                     # read the message
    move_mouse(*SWITCH_WORLD_SPOT, click=True)
    if not wait_for(lambda: game_state() == 'world_select', timeout=6, poll=(0.4, 0.7)):
        say('World list did not open')
        return False
    hwait(1.2, 0.5, lo=0.5, hi=4.0)                     # look over the list
    spots = free_world_rows()
    if not spots:
        say('No free worlds on this page of the list')
        _save_unknown_screen('no_free_world')
        return False
    spot = random.choice(spots)
    move_mouse(*spot, click=True)
    log_event('free_world_picked', detail=str(spot))
    return wait_for(lambda: game_state() in ('login', 'welcome'), timeout=8, poll=(0.4, 0.7))


def login():
    """From the login screen: 'Play Now', then 'CLICK HERE TO PLAY'. Returns True once
    back in the game."""
    for attempt in range(5):
        state = game_state()
        if state in ('in_game', 'logout_panel'):
            return True
        if state in ('login_message', 'login_failed'):
            return False                              # ensure_logged_in() deals with messages
        if state in ('members_world', 'world_select'):
            if state == 'world_select' or switch_to_free_world():
                if game_state() == 'world_select':      # e.g. opened by hand: pick a free world
                    spots = free_world_rows()
                    if spots:
                        move_mouse(*random.choice(spots), click=True)
                        wait_for(lambda: game_state() in ('login', 'welcome'), timeout=8, poll=(0.4, 0.7))
            continue
        if state == 'login':
            remember_account()                       # whose bank PIN to use later
            say('Logging in (Play Now)')
            move_mouse(*PLAY_NOW_SPOT, click=True)
            if not wait_for(lambda: game_state() in ('welcome', 'in_game', 'members_world'),
                            timeout=25, poll=(0.5, 1.0)):
                say('Welcome screen did not appear - trying again')
                continue
            state = game_state()
            if state == 'members_world':
                continue                              # handled at the top of the loop
        if state == 'welcome':
            hwait(1.2, 0.5, lo=0.5, hi=4.0)          # glance at the welcome screen
            move_mouse(*CLICK_TO_PLAY_SPOT, click=True)
            if wait_for(lambda: game_state() in ('in_game', 'logout_panel'), timeout=15, poll=(0.4, 0.8)):
                hwait(1.5, 0.4, lo=0.8, hi=4.0)      # let the game finish loading
                open_inventory()
                say('Logged in')
                MAKE_MEMORY[0] += 1
                log_event('login')
                reset_camera()                       # same view every login (if a zoom is set)
                return True
            say('Game did not load after the welcome screen - trying again')
            continue
        if state == 'unknown':
            say('Not on a screen I recognise - waiting a moment')
            time.sleep(random.uniform(3, 6))
    _save_unknown_screen('login_failed')
    log_event('login_failed')
    return False


# =====================================================================
#  HUMAN-LIKE MOUSE
# =====================================================================

def _gauss_in_range(lo, hi):
    """Point in [lo, hi) that clusters toward the centre instead of being flat."""
    if hi - lo < 2:
        return (lo + hi) / 2
    v = random.gauss((lo + hi) / 2, (hi - lo) / 5)
    return min(max(v, lo), hi - 1)


def gauss_point(cx, cy, w, h):
    """Centre-weighted point inside a w x h box centred on (cx, cy)."""
    return (_gauss_in_range(cx - w / 2, cx + w / 2),
            _gauss_in_range(cy - h / 2, cy + h / 2))


MOVE_SPEED_SCALE = 1.9   # from your recording: your aimed moves took ~1.6-2.2x as long (1.0 = old speed)


def _move_duration(dist, min_wait=.15, max_wait=.45):
    """
    Fitts-style: short hops are quick, long sweeps slower. The caller's
    min_wait/max_wait range is what a ~300px move takes.
    """
    scale = math.log2(1 + dist / 40) / math.log2(1 + 300 / 40)
    d = random.uniform(min_wait, max_wait) * scale * MOOD.step() * MOVE_SPEED_SCALE
    d *= min(max(random.lognormvariate(0, 0.18), 0.65), 1.6)     # some moves brisk, some lazy
    return min(max(d, 0.06), 1.6)


SPEED_WOBBLE = 0.35        # how uneven the speed is within one move (0 = perfectly smooth)
HESITATE_CHANCE = 0.30     # longer moves that slow down shortly before the target, then finish


def _speed_profile(steps, duration, dist):
    """
    How far along the path the mouse is after each step (rising to 1). A hand speeds up quickly
    and brakes for longer, doesn't hold an even speed in between, and on longer moves sometimes
    nearly stops before the last bit. Changes only the speed along the way, not the total time.
    """
    u = (np.arange(steps) + 0.5) / steps
    speed = u ** random.uniform(1.3, 2.0) * (1 - u) ** random.uniform(1.8, 2.8)
    knots = max(3, round(duration / 0.09) + 1)                 # a new little push about every 90 ms
    pushes = [random.gauss(0, SPEED_WOBBLE) for _ in range(knots)]
    speed *= np.exp(np.interp(u, np.linspace(0, 1, knots), pushes))
    if dist > 120 and random.random() < HESITATE_CHANCE:
        at, width = random.uniform(0.55, 0.75), random.uniform(0.05, 0.08)
        speed *= 1 - random.uniform(0.55, 0.9) * np.exp(-((u - at) / width) ** 2 / 2)
    along = np.cumsum(speed)
    return (along / along[-1]).tolist()


def _bezier_move(tx, ty, duration=None, min_wait=.15, max_wait=.45):
    """Curved, slightly noisy path at an uneven speed from the current cursor position to (tx, ty)."""
    sx, sy = pyautogui.position()
    dist = math.hypot(tx - sx, ty - sy)
    if dist < 1:
        return
    if duration is None:
        duration = _move_duration(dist, min_wait, max_wait)

    # Two control points pushed sideways off the straight line -> natural arc
    nx, ny = -(ty - sy) / dist, (tx - sx) / dist
    bow = random.gauss(0, 0.30) * dist   # how much the path bends (recording: path 1.07x a straight line)
    c1x = sx + (tx - sx) * random.uniform(.2, .4) + nx * bow * random.uniform(.6, 1.2)
    c1y = sy + (ty - sy) * random.uniform(.2, .4) + ny * bow * random.uniform(.6, 1.2)
    c2x = sx + (tx - sx) * random.uniform(.6, .8) + nx * bow * random.uniform(.3, .9)
    c2y = sy + (ty - sy) * random.uniform(.6, .8) + ny * bow * random.uniform(.3, .9)

    steps = max(6, int(duration * random.uniform(80, 120)))   # ~100 updates/sec
    profile = _speed_profile(steps, duration, dist)
    t0 = time.perf_counter()
    for i, s in enumerate(profile, 1):
        u = i / steps
        x = (1-s)**3*sx + 3*(1-s)**2*s*c1x + 3*(1-s)*s**2*c2x + s**3*tx
        y = (1-s)**3*sy + 3*(1-s)**2*s*c1y + 3*(1-s)*s**2*c2y + s**3*ty
        shake = 0.8 * (1 - u)                                  # tremor that fades on arrival
        pyautogui.moveTo(round(x + random.uniform(-shake, shake)),
                         round(y + random.uniform(-shake, shake)), _pause=False)
        delay = t0 + duration * i / steps - time.perf_counter()
        if delay > 0:
            time.sleep(delay)
    pyautogui.moveTo(round(tx), round(ty), _pause=False)


OVERSHOOT_CHANCE = 0.30   # from your recording: 29% of longer moves overshoot and correct


def human_move(tx, ty, min_wait=.15, max_wait=.45):
    """Curved path; on longer moves, sometimes overshoot slightly then correct."""
    sx, sy = pyautogui.position()
    dist = math.hypot(tx - sx, ty - sy)
    if dist > 120 and random.random() < OVERSHOOT_CHANCE:
        over = random.uniform(0.03, 0.08)
        ox = tx + (tx - sx) * over + random.gauss(0, 3)
        oy = ty + (ty - sy) * over + random.gauss(0, 3)
        _bezier_move(ox, oy, min_wait=min_wait, max_wait=max_wait)
        time.sleep(human_wait(0.04, 0.5, lo=0.0, hi=0.2, mood=False))
        _bezier_move(tx, ty, duration=random.uniform(0.1, 0.22) * MOVE_SPEED_SCALE / 1.5)
    else:
        _bezier_move(tx, ty, min_wait=min_wait, max_wait=max_wait)


def human_click(button='left'):
    """Short settle, then press/release with a varied hold time."""
    time.sleep(human_wait(0.06, 0.4, lo=0.02, hi=0.3, mood=False))
    pyautogui.mouseDown(button=button, _pause=False)
    time.sleep(human_wait(0.091, 0.13, lo=0.06, hi=0.15, mood=False))   # recording: 74-108ms
    pyautogui.mouseUp(button=button, _pause=False)


def move_mouse(x1, x2, y1, y2, click=False, type='left', min_wait=.15, max_wait=.45):
    """Drop-in replacement: same arguments as before."""
    human_move(_gauss_in_range(x1, x2), _gauss_in_range(y1, y2), min_wait, max_wait)
    if click and type == 'left':
        human_click('left')
    if click and type == 'right':
        human_click('right')
    if click and type == 'drop':
        pyautogui.keyDown('shift')
        time.sleep(human_wait(0.05, 0.3, lo=0.02, hi=0.15, mood=False))
        human_click('left')
        pyautogui.keyUp('shift')


def click_client(x, y, jitter=0, move_dur=(0.001, 0.002)):
    """
    Drop-in replacement. The old near-zero move_dur teleported the cursor;
    tiny values are now ignored and a normal human speed is used instead.
    """
    x0, y0 = get_client_origin()
    dx, dy = gauss_point(0, 0, 2 * jitter, 2 * jitter) if jitter else (0, 0)
    lo, hi = move_dur
    if hi < 0.05:
        lo, hi = .15, .45
    human_move(x0 + x + dx, y0 + y + dy, lo, hi)
    human_click('left')


def pick_point_in_contour(c, shape):
    """
    Centre-weighted random point guaranteed to be inside the blob
    (and a couple of pixels away from its edge when the blob is big enough).
    """
    filled = np.zeros(shape[:2], np.uint8)
    cv2.drawContours(filled, [c], -1, 255, thickness=-1)
    inner = cv2.erode(filled, np.ones((5, 5), np.uint8))
    if cv2.countNonZero(inner) > 0:
        filled = inner
    M = cv2.moments(filled, binaryImage=True)
    x, y, w, h = cv2.boundingRect(c)
    if M["m00"] == 0:
        return x + w // 2, y + h // 2
    cx, cy = M["m10"] / M["m00"], M["m01"] / M["m00"]
    for _ in range(25):
        px = int(round(random.gauss(cx, w / 6)))
        py = int(round(random.gauss(cy, h / 6)))
        if 0 <= py < filled.shape[0] and 0 <= px < filled.shape[1] and filled[py, px]:
            return px, py
    ys, xs = np.nonzero(filled)
    i = int(np.argmin((xs - cx) ** 2 + (ys - cy) ** 2))
    return int(xs[i]), int(ys[i])

def grab_client_region(region=None):
    x0, y0 = get_client_origin()
    ww = globals().get('w_win', 0)
    hh = globals().get('h_win', 0)

    if region is None:
        left, top = x0, y0
        right  = x0 + (ww or 865)
        bottom = y0 + (hh or 830)
    else:
        l, t, r, b = region
        left, top, right, bottom = x0 + l, y0 + t, x0 + r, y0 + b

    im = ImageGrab.grab(bbox=(left, top, right, bottom))

    rgb = np.asarray(im)          # RGB
    bgr = rgb[..., ::-1].copy()   # BGR faster than cvtColor for this conversion
    return bgr, (left, top)

def find_image(
    template_name: str,
    threshold: float = 0.85,
    region=None,                 # client-relative [l,t,r,b] or None for whole client
    method=cv2.TM_CCOEFF_NORMED,
    max_results: int = 10,
    nms_radius: int = 6,         # suppress near-duplicates
    debug: bool = False,
):
    """
    Find template matches in the client region.

    Returns:
      list of dicts sorted by score desc:
        [{
          "score": float,
          "rel_x": int, "rel_y": int,          # client-relative click point (center)
          "abs_x": int, "abs_y": int,          # absolute screen click point
          "bbox": (x1, y1, x2, y2),            # client-relative bbox of match
        }, ...]
    """
    ensure_client_foreground()

    # Grab screenshot of region (client-relative)
    img_bgr, (abs_left, abs_top) = grab_client_region(region)
    img_gray = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2GRAY)

    template = cv2.imread('images/' + template_name, 0)
    if template is None:
        raise FileNotFoundError(f"Template not found: images/{template_name}")

    th, tw = template.shape[:2]  # note: template is gray
    res = cv2.matchTemplate(img_gray, template, method)

    # Collect candidates above threshold
    ys, xs = np.where(res >= threshold)
    if len(xs) == 0:
        return []

    # Build candidates with scores
    cands = []
    for (x, y) in zip(xs, ys):
        score = float(res[y, x])
        cands.append((score, x, y))

    # Sort by score desc
    cands.sort(key=lambda t: t[0], reverse=True)

    # Non-max suppression (very lightweight)
    picked = []
    for score, x, y in cands:
        if len(picked) >= max_results:
            break
        too_close = False
        for ps, px, py in picked:
            if abs(px - x) <= nms_radius and abs(py - y) <= nms_radius:
                too_close = True
                break
        if not too_close:
            picked.append((score, x, y))

    # Convert to click points
    out = []
    reg_l = 0 if region is None else region[0]
    reg_t = 0 if region is None else region[1]

    for score, x, y in picked:
        # match bbox in client-relative coords
        x1 = x + reg_l
        y1 = y + reg_t
        x2 = x1 + tw
        y2 = y1 + th

        # center point (client-relative)
        rel_cx = x1 + tw // 2
        rel_cy = y1 + th // 2

        # absolute screen point
        abs_cx = abs_left + x + tw // 2
        abs_cy = abs_top  + y + th // 2

        out.append({
            "score": score,
            "rel_x": int(rel_cx),
            "rel_y": int(rel_cy),
            "abs_x": int(abs_cx),
            "abs_y": int(abs_cy),
            "bbox": (int(x1), int(y1), int(x2), int(y2)),
        })

    if debug and out:
        best = out[0]
        print(f"[find_image] {template_name} best score={best['score']:.3f} rel=({best['rel_x']},{best['rel_y']})")

    return out

def click_image(
    template_name: str,
    threshold: float = 0.85,
    region=None,                 # client-relative [l,t,r,b]
    clicks: int = 1,
    which: int = 0,              # 0 = best match, 1 = 2nd best, etc.
    click_all: bool = False,
    click_type: str = "left",    # "left" | "right"
    jitter: int = 0,
    move_dur=(0.01, 0.04),
    post_click_sleep=(0.05, 0.15),
    debug: bool = False,
):
    """
    Find image(s) and click.
    Returns (ok: bool, info: dict)
    """
    matches = find_image(
        template_name=template_name,
        threshold=threshold,
        region=region,
        max_results=10,
        debug=debug,
    )

    if not matches:
        if debug:
            print(f"[click_image] No match for {template_name} (th={threshold})")
        return False, {"found": 0}

    # Determine targets
    targets = matches if click_all else [matches[min(which, len(matches)-1)]]

    for t in targets:
        for _ in range(clicks):
            # Use click_client (client-relative), since your window can move.
            click_client(t["rel_x"], t["rel_y"], jitter=jitter, move_dur=move_dur)

            if click_type == "right":
                pyautogui.rightClick()

            time.sleep(random.uniform(*post_click_sleep))

    return True, {
        "found": len(matches),
        "clicked": len(targets) * clicks,
        "best_score": matches[0]["score"],
        "targets": targets,
    }

def human_type(text):
    """Type text with uneven gaps between keys (a steady 30ms per key looks scripted).
    A short pause after a space, like glancing at what comes next."""
    for i, ch in enumerate(text):
        pyautogui.write(ch, _pause=False)
        if i < len(text) - 1:
            gap = human_wait(0.11, 0.35, lo=0.05, hi=0.4, mood=False)
            if ch == ' ':
                gap += human_wait(0.15, 0.6, lo=0.0, hi=0.8, mood=False)
            time.sleep(gap)


def hop_worlds(world = None, to=None):
    """Hop to a random world from `worlds` (never `world`, the one we're on) with the
    RuneLite ::hop command, or to the world `to`. Returns the new world."""
    new_world = to or world
    while new_world == world:
        new_world = random.choice(worlds)
    focus_game()
    pyautogui.keyDown('ctrl', _pause=False)                      # clear anything half-typed
    time.sleep(human_wait(0.08, 0.4, lo=0.03, hi=0.25, mood=False))
    pyautogui.press('backspace', _pause=False)
    time.sleep(human_wait(0.06, 0.4, lo=0.02, hi=0.2, mood=False))
    pyautogui.keyUp('ctrl', _pause=False)
    time.sleep(human_wait(0.2, 0.4, lo=0.08, hi=0.6, mood=False))
    human_type('::hop ' + str(new_world))
    time.sleep(human_wait(0.25, 0.5, lo=0.08, hi=1.0, mood=False))  # check it, then Enter
    pyautogui.press('enter', _pause=False)
    log_event('hop', new_world)
    say(f'Hopping to world {new_world}')
    return new_world

def screen_Image(left=0, top = 0, right=800, bottom=800, name='screenshot.png'):  # Takes image and gives a name
    # print('Starting screen_image')
    myScreenshot = ImageGrab.grab(bbox=(left, top, right, bottom))
    # print('About to screen_image: ', name)
    myScreenshot.save('images/' + name)
    # print(f"Screenshot size: {myScreenshot.size}")
    # print(f"Saving region: left={left}, top={top}, right={right}, bottom={bottom}")
    assert 0 <= left < right, "Invalid horizontal coordinates"
    assert 0 <= top < bottom, "Invalid vertical coordinates"

def onscreen_check(name='gemcrab_name.png', image='gc_name_area.png', left=195, top=45, right=420, bottom=110):
    return Image_count(name,image, threshold=0.8, left=left, top=top, right=right, bottom=bottom)


def safe_open(image, png):
    # print('Starting safe_open')
    count = 0
    while image is None and count < 5:
        image = cv2.imread('C:/Users/Zlswo/PycharmProjects/osrs_master/images/' + png)
        print(f'Sleeping until image is created')
        # time.sleep(.3)
        count += 1
    if count == 5:
        print('Safe open failed!')
        return image
    return image

def hwait(median=0.9, sigma=0.35, lo=0.05, hi=8.0):
    """Human-like wait: sleeps, and returns how long it slept."""
    t = human_wait(median, sigma, lo, hi)
    time.sleep(t)
    return t

def Image_count(object, image='inventshot.png', threshold=0.8,
                left=624, top=465, right=814, bottom=737,
                retries=5, retry_sleep=0.05, pad=2):
    """How many times images/<object> appears in a screen area.
    The screenshot is used straight from memory. It used to be saved to images/<image>
    and read back, and that read sometimes failed or got a stale file (a run died with
    the bank open while this said 'closed'). <image> is now only kept for old callers."""
    img_rgb = None
    for _ in range(retries):
        try:
            shot = ImageGrab.grab(bbox=(left, top, right, bottom))
            img_rgb = cv2.cvtColor(np.asarray(shot.convert('RGB')), cv2.COLOR_RGB2BGR)
            break
        except Exception:
            time.sleep(retry_sleep)
    if img_rgb is None:
        return 0

    template = cv2.imread('images/' + object, 0)
    if template is None:
        raise FileNotFoundError(f"Template not found: images/{object}")

    img_gray = cv2.cvtColor(img_rgb, cv2.COLOR_BGR2GRAY)
    w, h = template.shape[::-1]

    res = cv2.matchTemplate(img_gray, template, cv2.TM_CCOEFF_NORMED)

    count = 0
    while True:
        _, max_val, _, (x, y) = cv2.minMaxLoc(res)
        if max_val < threshold:
            break

        count += 1

        # Suppress a slightly larger region to avoid double-counting
        x0 = max(x - pad, 0)
        y0 = max(y - pad, 0)
        x1 = min(x + w + pad, res.shape[1])
        y1 = min(y + h + pad, res.shape[0])
        res[y0:y1, x0:x1] = -1.0

    return count

def clamp255(x):
    return max(0, min(255, int(x)))


def click_color_bgr_in_region(
    target_bgr=(255,173,0),          # teal in BGR (FF00ADFF -> ARGB -> BGR)
    tol=20,                           # per-channel tolerance (try 45–60 while tuning)
    region=SEARCH_REGION,                      # [l,t,r,b] client-relative (None = whole client)
    min_area=30,                      # accept small blobs; we'll still click centroid fallback
    max_tries=3,
    morph_kernel=3,
    post_click_sleep=(0.01, 0.011),
    debug=False,
    use_hsv=True,
    click = True,
    dark_ok=False
):
    """
    Find a blob of the target color in the region and click its centroid.
    dark_ok: also match darker shades of the same colour (where two highlights
    overlap, the outline comes out darker).
    Returns (ok: bool, info: dict). Writes dbg images when debug=True.
    """
    ensure_client_foreground()
    last_info = {}
    k = cv2.getStructuringElement(cv2.MORPH_ELLIPSE, (morph_kernel, morph_kernel))


    for attempt in range(max_tries):
        img_bgr, _ = grab_client_region(region)

        if use_hsv:
            # --- HSV masking (more robust to AA/lighting) ---
            tgt = np.uint8([[list(target_bgr)]])
            tH, tS, tV = cv2.cvtColor(tgt, cv2.COLOR_BGR2HSV)[0, 0]
            tH, tS, tV = int(tH), int(tS), int(tV)  # avoid uint8 overflow
            h_tol = 10
            s_tol = max(10, tol)
            v_tol = max(10, tol)
            h_lo, h_hi = tH - h_tol, tH + h_tol
            s_lo, s_hi = max(0, tS - s_tol), min(255, tS + s_tol)
            v_lo, v_hi = max(0, tV - v_tol), min(255, tV + v_tol)
            if dark_ok:
                v_lo = min(v_lo, int(tV * 0.45))   # e.g. yellow (0,255,255) -> (4,143,143) still matches

            img_hsv = cv2.cvtColor(img_bgr, cv2.COLOR_BGR2HSV)
            if h_lo < 0:
                lo1 = np.array([0,   s_lo, v_lo], np.uint8)
                hi1 = np.array([min(179, h_hi), s_hi, v_hi], np.uint8)
                lo2 = np.array([179 + h_lo, s_lo, v_lo], np.uint8)
                hi2 = np.array([179,        s_hi, v_hi], np.uint8)
                mask = cv2.bitwise_or(cv2.inRange(img_hsv, lo1, hi1),
                                      cv2.inRange(img_hsv, lo2, hi2))
            elif h_hi > 179:
                lo1 = np.array([max(0, h_lo), s_lo, v_lo], np.uint8)
                hi1 = np.array([179,          s_hi, v_hi], np.uint8)
                lo2 = np.array([0,            s_lo, v_lo], np.uint8)
                hi2 = np.array([h_hi - 179,   s_hi, v_hi], np.uint8)
                mask = cv2.bitwise_or(cv2.inRange(img_hsv, lo1, hi1),
                                      cv2.inRange(img_hsv, lo2, hi2))
            else:
                lo = np.array([h_lo, s_lo, v_lo], np.uint8)
                hi = np.array([h_hi, s_hi, v_hi], np.uint8)
                mask = cv2.inRange(img_hsv, lo, hi)
        else:
            # --- Original BGR masking ---
            B, G, R = target_bgr
            lower = np.array([clamp255(B - tol), clamp255(G - tol), clamp255(R - tol)], np.uint8)
            upper = np.array([clamp255(B + tol), clamp255(G + tol), clamp255(R + tol)], np.uint8)
            mask = cv2.inRange(img_bgr, lower, upper)

        # Thicken/close holes so thin outlines become solid blobs
        if morph_kernel > 1:
            mask = cv2.morphologyEx(mask, cv2.MORPH_CLOSE, k, iterations=2)
            mask = cv2.dilate(mask, k, iterations=1)

        cnts, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)

        if not cnts:
            # print('not cnts fired')
            # ---- Fallback: centroid of all non-zero pixels ----
            nz = cv2.findNonZero(mask)
            if nz is not None and len(nz) > 0:
                cx = int(np.mean(nz[..., 0]))
                cy = int(np.mean(nz[..., 1]))
                rel_x = cx + (0 if region is None else region[0])
                rel_y = cy + (0 if region is None else region[1])
                if debug:
                    cv2.imwrite("dbg_deposit_region.png", img_bgr)
                    cv2.imwrite("dbg_deposit_mask.png", mask)
                    print(f"[color] attempt {attempt+1}: no contours; using nonzero centroid @{rel_x},{rel_y}")
                if click:
                    click_client(rel_x, rel_y, jitter=0)
                    # click_client(rel_x, rel_y, jitter=0)
                time.sleep(random.uniform(*post_click_sleep))
                return True, {
                    "attempt": attempt + 1,
                    "area": 0.0,
                    "found": 0,
                    "fallback": "nonzero-centroid",
                    "click_x": rel_x,
                    "click_y": rel_y
                }
            # else truly nothing detected
            last_info = {"attempt": attempt+1, "area": 0.0, "found": 0}
            if debug:
                cv2.imwrite("dbg_deposit_region.png", img_bgr)
                cv2.imwrite("dbg_deposit_mask.png", mask)
                print(f"[color] attempt {attempt+1}: empty mask; wrote dbg images")
            time.sleep(random.uniform(0.15, 0.30))

            continue



        # Largest contour
        c = max(cnts, key=cv2.contourArea)
        x, y, w, h = cv2.boundingRect(c)
        last_info["bbox"] = (x, y, w, h)
        area = float(cv2.contourArea(c))
        last_info = {"attempt": attempt+1, "area": area, "found": len(cnts), "bbox": (x, y, w, h)}

        # Compute click point (moments with robust fallback)
        if area < float(min_area):
            nz = cv2.findNonZero(mask)
            if nz is None or len(nz) == 0:
                if debug:
                    print(f"[color] attempt {attempt+1}: small area={area:.1f}, no nonzero; retrying…")
                # time.sleep(random.uniform(0.15, 0.30))
                continue
            cx = int(np.mean(nz[..., 0]))
            cy = int(np.mean(nz[..., 1]))
        else:
            cx, cy = pick_point_in_contour(c, mask.shape)

        rel_x = cx + (0 if region is None else region[0])
        rel_y = cy + (0 if region is None else region[1])

        if debug:
            print(f"[color] click @ client-rel [{rel_x}, {rel_y}] area={area:.1f} found={len(cnts)}")

        if click:
            click_client(rel_x, rel_y)
        # time.sleep(random.uniform(*post_click_sleep))

        last_info["click_x"] = rel_x
        last_info["click_y"] = rel_y
        return True, last_info

    return False, last_info

def click_color_multi(
    target_bgr=(255,173,0),          # teal in BGR (FF00ADFF -> ARGB -> BGR)
    tol=20,                           # per-channel tolerance (try 45–60 while tuning)
    region=SEARCH_REGION,                      # [l,t,r,b] client-relative (None = whole client)
    min_area=30,                      # accept small blobs; we'll still click centroid fallback
    max_tries=3,
    morph_kernel=3,
    post_click_sleep=(0.01, 0.011),
    debug=False,
    use_hsv=True, # set True if BGR path is flaky
    click = True,
    min_clicks = 1,
    max_clicks = 3
):
    clicks = random.randint(min_clicks, max_clicks)
    for i in range(clicks):
        wait = random.uniform(.025,.17)
        click_color_bgr_in_region(
            target_bgr=target_bgr,
            tol = tol,
            region=region,
            min_area=min_area,
            max_tries=max_tries,
            morph_kernel=morph_kernel,
            post_click_sleep=post_click_sleep,
            debug=debug,
            use_hsv=use_hsv,
            click=click
        )
        time.sleep(wait)

def inv_count(name, threshhold = .8):
    return Image_count(name, threshold=threshhold, left=0, top=0, right=810, bottom=750)

def icon_check(name='empty_all_icon.png', image = 'bank_image.png',  threshold=0.7,
               left=462, top=595, right=522, bottom=655):
    return Image_count(name, image, threshold=threshold, left=left, top=top, right=right, bottom=bottom)

def resizeImage(image=None):
    # print('Starting resizeImage -- See resize_quick')
    # resize_quick()
    png = 'images/' + image
    im = Image.open(png)
    # saves new cropped image
    width, height = im.size
    new_size = (width * 7, height * 7)
    im1 = im.resize(new_size)
    # print('Taking textshot.png!')
    im1.save(f'images/{image}_enhanced.png')


def Image_to_Text(preprocess, image, parse_config='--psm 7'):
    resizeImage(image)
    image = cv2.imread('images/' + image + '_enhanced.png')

    # ✅ Better grayscale for colored text:
    gray = np.max(image, axis=2).astype(np.uint8)
    gray = cv2.normalize(gray, None, 0, 255, cv2.NORM_MINMAX)
    gray = cv2.bitwise_not(gray)

    if preprocess == "thresh":
        gray = cv2.threshold(gray, 0, 255, cv2.THRESH_BINARY | cv2.THRESH_OTSU)[1]

    if preprocess == "blur":
        gray = cv2.medianBlur(gray, 3)

    if preprocess == 'adaptive':
        gray = cv2.adaptiveThreshold(
            gray, 255,
            cv2.ADAPTIVE_THRESH_GAUSSIAN_C,
            cv2.THRESH_BINARY,
            31, 2
        )

    filename = f"{os.getpid()}.png"
    cv2.imwrite(filename, gray)

    import pytesseract                          # only the older scripts read text this way
    pytesseract.pytesseract.tesseract_cmd = data[0]['Config']['tesseract_path'] + 'tesseract'
    with Image.open(filename) as im:
        text = pytesseract.image_to_string(im, config=parse_config)

    os.remove(filename)
    return text

def expanding_color_search(color=BLUE_BGR, min_clicks = 1, max_clicks = 3):
    SEARCH_LIST = [
        SEARCH_REGION_1,
        SEARCH_REGION_2,
        SEARCH_REGION_3,
        SEARCH_REGION
    ]

    for i, region in enumerate(SEARCH_LIST):
        if click_color_bgr_in_region(
            target_bgr=color,
            region=region,
            click = False
        )[0]:
            click_color_multi(
                target_bgr=color,
                region=region,
                min_clicks=min_clicks,
                max_clicks=max_clicks)
            print('Found color in Search:', i, ',', region)
            return True
        else:
            print('Did not find color in Search:', i, ',', region)
    return False


# =====================================================================
#  SHARED SCRIPT HELPERS (banking, inventory slots, processing waits)
#  Used by AIO_Crafting.py and AIO_processing.py
# =====================================================================

TICK = 0.6  # seconds per game tick

# Each session leans toward one way of closing the bank, like a real habit
CLOSE_HABIT = 'escape' if random.random() < 0.7 else 'x'


def pick_inv_slot(slots, label=''):
    """First slot is the habit (~75%); otherwise a safe slot, preferring ones near the habit."""
    habit = slots[0]
    if len(slots) == 1 or random.random() < 0.75:
        slot = habit
    else:
        others = slots[1:]

        def grid_dist(a, b):  # inventory is 4 columns wide
            return abs(a % 4 - b % 4) + abs(a // 4 - b // 4)

        weights = [1 / grid_dist(habit, o) for o in others]
        slot = random.choices(others, weights=weights)[0]
    log_event('slot_pick', slot, label)
    return slot


def drift_toward_color(target_bgr, region=SEARCH_REGION, onto=False, dark_ok=False):
    """Pre-move toward a highlighted object, getting ready for the next click.
    onto=True: hover right on it (a point inside the highlight), like waiting on the
    banker when you're paying attention. Otherwise stop loosely short of it."""
    ok, info = click_color_bgr_in_region(target_bgr=target_bgr, region=region, click=False, max_tries=1,
                                         dark_ok=dark_ok)
    if not ok or 'click_x' not in info:
        return False
    x0, y0 = get_client_origin()
    tx, ty = x0 + info['click_x'], y0 + info['click_y']
    if onto:
        human_move(tx, ty)
        log_event('drift', detail='onto')
        return True
    cx, cy = pyautogui.position()
    frac = random.uniform(0.6, 0.95)  # stop short of the target, not on it
    human_move(cx + (tx - cx) * frac + random.gauss(0, 20),
               cy + (ty - cy) * frac + random.gauss(0, 15), .25, .6)
    log_event('drift')
    return False


def close_bank(habit_rate=0.8):
    """Close the bank with this session's habit (Escape or the X) most of the time."""
    if random.random() < habit_rate:
        method = CLOSE_HABIT
    else:
        method = 'x' if CLOSE_HABIT == 'escape' else 'escape'
    if method == 'escape':
        focus_game()
        pyautogui.press('escape')
    else:
        move_mouse(*special_spots["BANK_CLOSE_X"], click=True)
    log_event('close_bank', detail=method)
    say(f'Closed bank ({"Escape" if method == "escape" else "X button"})')


# ---------------------------------------------------------------- session habits
# Multi-click habit: how many times you click things where extra clicks are harmless.
# Base: usually 2-3, sometimes 1, rarely 4. Each session leans a little differently.
_SPAM_BASE = {1: 15, 2: 50, 3: 30, 4: 5}
SPAM_WEIGHTS = {n: w * random.uniform(0.6, 1.4) for n, w in _SPAM_BASE.items()}

# Space-bar habit: sometimes pressed 2-3 times (extra presses are harmless).
_SPACE_BASE = {1: 42, 2: 32, 3: 26}   # from your recording
SPACE_WEIGHTS = {n: w * random.uniform(0.6, 1.4) for n, w in _SPACE_BASE.items()}

# Chance that an eligible click misses first (harmless spots only), varied per session
MISCLICK_RATE = 0.03 * random.uniform(0.6, 1.4)


def describe_habits():
    total = sum(SPAM_WEIGHTS.values())
    spam = ', '.join(f'{n}x {w / total:.0%}' for n, w in SPAM_WEIGHTS.items())
    total = sum(SPACE_WEIGHTS.values())
    space = ', '.join(f'{n}x {w / total:.0%}' for n, w in SPACE_WEIGHTS.items())
    return (f'close bank mostly with {CLOSE_HABIT}; multi-click {spam}; space {space}; '
            f'misclick rate {MISCLICK_RATE:.1%}; drop order {_DROP_HABIT.replace("_", " ")}; '
            f'{describe_screens()}')


def _press(button='left'):
    """One quick press/release with a varied hold time (no settle pause)."""
    pyautogui.mouseDown(button=button, _pause=False)
    time.sleep(human_wait(0.091, 0.13, lo=0.06, hi=0.15, mood=False))
    pyautogui.mouseUp(button=button, _pause=False)


def spam_click(label='', stop_when=None):
    """Click where the mouse is, 1-4 times by habit, with a little hand wobble.
    Repeat clicks come about 110-175ms apart, press to press (recording: median 143ms).
    Only use where extra clicks are harmless
    (banker, deposit-all, processor when no item is selected).
    stop_when: checked before each extra click; True stops clicking (e.g. the bank
    window has appeared, so more clicks would land on whatever is under the mouse in it)."""
    n = random.choices(list(SPAM_WEIGHTS), weights=list(SPAM_WEIGHTS.values()))[0]
    if n == 1:
        human_click()
        return 1
    time.sleep(human_wait(0.06, 0.4, lo=0.02, hi=0.3, mood=False))   # settle on the target
    done = 0
    for i in range(n):
        if i and stop_when is not None and stop_when():
            log_event('multi_click_stopped', i, label)
            break
        done += 1
        interval = human_wait(0.143, 0.15, lo=0.10, hi=0.20, mood=False)  # press-to-press
        hold = min(human_wait(0.085, 0.15, lo=0.05, hi=0.13, mood=False), interval - 0.035)
        pyautogui.mouseDown(_pause=False)
        time.sleep(hold)
        pyautogui.mouseUp(_pause=False)
        if i < n - 1:
            if random.random() < 0.6:
                x, y = pyautogui.position()
                pyautogui.moveTo(round(x + random.gauss(0, 1.2)), round(y + random.gauss(0, 1.2)), _pause=False)
            time.sleep(max(0.0, interval - hold - 0.02))   # ~20ms goes on the stop check
    log_event('multi_click', done, label)
    return done


def press_space(label='make'):
    """Press space 1-3 times by habit. Repeats are about 210-280ms apart and each press
    is held ~130ms (from your recording). Extra presses are harmless (at most a space
    typed in the chat box, never sent)."""
    focus_game()
    n = random.choices(list(SPACE_WEIGHTS), weights=list(SPACE_WEIGHTS.values()))[0]
    for i in range(n):
        interval = human_wait(0.24, 0.12, lo=0.19, hi=0.31, mood=False)    # press-to-press
        hold = min(human_wait(0.128, 0.2, lo=0.08, hi=0.2, mood=False), interval - 0.05)
        pyautogui.keyDown('space', _pause=False)
        time.sleep(hold)
        pyautogui.keyUp('space', _pause=False)
        if i < n - 1:
            time.sleep(interval - hold)
    if n > 1:
        log_event('multi_space', n, label)
    say(f'Pressed space' + (f' x{n}' if n > 1 else ''))
    return n


# Goes up whenever the game may no longer remember what was made last (space makes that again)
MAKE_MEMORY = [0]


def press_option(number):
    """Pick an option of the "what would you like to make" menu by its number key."""
    focus_game()
    pyautogui.keyDown(str(number), _pause=False)
    time.sleep(human_wait(0.128, 0.2, lo=0.08, hi=0.2, mood=False))
    pyautogui.keyUp(str(number), _pause=False)
    log_event('make_option', number)
    say(f'Pressed {number} to choose what to make')


def _notice_miss():
    """The short pause before a person corrects a misclick."""
    time.sleep(human_wait(0.25, 0.35, lo=0.12, hi=0.8, mood=False))


# ---------------------------------------------------------------- misclick safe spots
# Gap misclicks land between two items, so they must be measured precisely: your
# bank_spots / inventory_spots boxes cover the bulk of each item, not its full
# clickable area. Until these are measured from a screenshot they stay None, and
# those misclicks are switched off (nothing is clicked that could grab an item).
BANK_GAP_X = [163.5 + BANK_PITCH[0] * i for i in range(BANK_COLUMNS - 1)]   # measured in-game by calibrate_gaps.py
INV_GAP_X = [679.5, 721.5, 763.5]          # measured in-game by calibrate_gaps.py
# Safe spots next to deposit-inventory, (x1, x2, y1, y2). A miss that clips the button just
# deposits anyway. Never beside it: the worn-items button is on the right.
DEPOSIT_MISS_ZONES = [(475, 506, 638, 641),   # just below the button
                      (497, 506, 596, 599)]   # just above, right of the 8th bank column only


def _gap_point(spots, index, gap_xs):
    """A point in a measured gap just left or right of spot `index` (same row).
    Returns None if gaps aren't measured or there's no gap beside this spot."""
    if not gap_xs:
        return None
    x1, x2, y1, y2 = spots[index]
    cx = (x1 + x2) / 2
    near = [g for g in gap_xs if abs(g - cx) < 40]     # the gap on each side of this item
    if not near:
        return None
    gx = random.choice(near) + random.uniform(-1.0, 1.0)
    gy = random.uniform(y1, y2)
    return gx, gy


def _point_outside_bbox(bbox, region, x0, y0):
    """A floor point just outside a highlighted object's outline (absolute screen coords)."""
    bx, by, bw, bh = bbox
    rx, ry = (region[0], region[1]) if region is not None else (0, 0)
    side = random.choice(['left', 'right', 'top', 'bottom'])
    gap = random.uniform(6, 18)
    if side == 'left':
        px, py = bx - gap, by + random.uniform(0, bh)
    elif side == 'right':
        px, py = bx + bw + gap, by + random.uniform(0, bh)
    elif side == 'top':
        px, py = bx + random.uniform(0, bw), by - gap
    else:
        px, py = bx + random.uniform(0, bw), by + bh + gap
    return x0 + rx + px, y0 + ry + py


HOVER_TEXT_AREA = (0, 150, 620, 665)        # screen: with the pointer here, its hover text can cover the game


def clear_view():
    """RuneLite draws what's under the pointer as a text box beside it ("Exchange Grand Exchange
    Clerk"), which can cover the banker next door. If the pointer is over the game, move it
    down to the chatbox. Returns True if it was moved."""
    x, y = pyautogui.position()
    left, top, right, bottom = HOVER_TEXT_AREA
    if not (left <= x <= right and top <= y <= bottom):
        return False
    human_move(random.uniform(60, 420), random.uniform(678, 712))     # not on "Click here to continue"
    log_event('view_cleared')
    hwait(0.3, 0.3, lo=0.2, hi=0.8)
    return True


def _find_highlight(target_bgr, region, dark_ok, label):
    """Where a highlighted object is: click_color_bgr_in_region's info, or None if it isn't seen."""
    def look():
        ok, info = click_color_bgr_in_region(target_bgr=target_bgr, region=region, click=False, dark_ok=dark_ok)
        return info if ok and 'click_x' in info else None

    info = look()
    if (info is None or info['area'] < 30) and clear_view():     # covered, or only a sliver showing
        seen = look()
        if seen is not None and info is None:
            say(f'Found {label or "it"} after moving the mouse away')
        info = seen or info
    return info


def click_object(target_bgr, region=SEARCH_REGION, spam=False, miss=False, label='', dark_ok=False,
                 stop_when=None):
    """
    Find a highlighted object, move to it and click it.
    spam: click 1-4 times by habit.  miss: sometimes click the floor just beside it
    first (you may take a step), then re-find it and click it properly. Beside a banker
    that can hit a GE clerk: open_bank closes the GE window if that happens.
    dark_ok: also match darker shades (overlapping highlights).
    Returns False if the object wasn't found.
    """
    info = _find_highlight(target_bgr, region, dark_ok, label)
    if info is None:
        return False
    x0, y0 = get_client_origin()

    if miss and 'bbox' in info and random.random() < MISCLICK_RATE:
        mx, my = _point_outside_bbox(info['bbox'], region, x0, y0)
        human_move(mx, my)
        human_click()
        log_event('misclick', detail=f'{label} (floor beside it)')
        _notice_miss()
        info = _find_highlight(target_bgr, region, dark_ok, label)
        if info is None:
            return False

    human_move(x0 + info['click_x'], y0 + info['click_y'])
    if spam:
        n = spam_click(label, stop_when=stop_when)
    else:
        human_click()
        n = 1
    say(f'Clicked {label}' + (f' x{n}' if n > 1 else ''))
    return True


def click_inv_item(slots, label=''):
    """Click an inventory item when nothing is selected. Sometimes misses into the gap
    beside it first (harmless with nothing selected), then corrects."""
    slot = pick_inv_slot(slots, label)
    if random.random() < MISCLICK_RATE:
        gap = _gap_point(inventory_spots, slot, INV_GAP_X)
        if gap:
            human_move(*gap)
            human_click()
            log_event('misclick', detail=f'{label} (gap)')
            _notice_miss()
    move_mouse(*inventory_spots[slot], click=True)
    return slot


WEAPON_SLOT = (636, 658, 544, 576)      # where the picture of the worn weapon may start: x, y


def wears_weapon_from(slot):
    """True if the weapon in this inventory slot is the same as the one you wear: putting it on would
    change nothing you can see. Bank closed. Looks at the equipment tab (your key: F4) and opens the
    inventory again. On your screenshot a staff of fire fits exactly, the other staffs are 16% off."""
    if not ensure_inventory():
        return False
    left, _, top, _ = (int(v) - 5 for v in inventory_spots[slot])
    x, y = pyautogui.position()
    if 600 < x < 840 and 460 < y < 760:             # the pointer could cover one of them
        human_move(random.uniform(160, 420), random.uniform(200, 460), .25, .6)
    item = np.array(pyautogui.screenshot(region=(left, top, 36, 36)).convert('RGB')).astype(int)
    mine = np.abs(item - (62, 53, 41)).max(axis=2) > 25
    if mine.sum() < 40:
        return False

    def worn():
        x1, x2, y1, y2 = WEAPON_SLOT
        shot = np.array(pyautogui.screenshot(region=(x1, y1, x2 - x1 + 36, y2 - y1 + 36)).convert('RGB')).astype(int)
        return any((np.abs(shot[dy:dy + 36, dx:dx + 36][mine] - item[mine]).max(axis=1) > 40).mean() < 0.08
                   for dy in range(y2 - y1 + 1) for dx in range(x2 - x1 + 1))

    focus_game()
    pyautogui.press('f4')
    found = bool(wait_for(worn, timeout=1.8, poll=(0.2, 0.35)))
    log_event('worn_weapon', slot, 'the same' if found else 'another')
    ensure_inventory()
    return found


def drag_inv_item(slot, to, tries=3):
    """Drag the item in one inventory slot to another (empty) one, inventory showing. Held for about
    a second, as RuneLite's Anti Drag ignores quick drags. True once it's there."""
    def there():
        full = occupied_slots()
        return to in full and slot not in full

    for attempt in range(tries):
        if slot not in occupied_slots():
            break
        say(f'Dragging the item from inventory slot {slot} to {to}')
        log_event('drag', to, f'from {slot}')
        x1, x2, y1, y2 = inventory_spots[to]
        move_mouse(*inventory_spots[slot])
        time.sleep(human_wait(0.12, 0.4, lo=0.05, hi=0.4, mood=False))
        pyautogui.mouseDown(button='left', _pause=False)
        try:
            time.sleep(human_wait(0.25, 0.3, lo=0.15, hi=0.5, mood=False))
            _bezier_move(_gauss_in_range(x1, x2), _gauss_in_range(y1, y2), duration=random.uniform(0.6, 1.0))
            time.sleep(human_wait(0.2, 0.3, lo=0.12, hi=0.45, mood=False))
        finally:
            pyautogui.mouseUp(button='left', _pause=False)
        time.sleep(human_wait(0.15, 0.4, lo=0.05, hi=0.5, mood=False))
        human_move(random.uniform(160, 420), random.uniform(200, 460), .25, .6)     # or the pointer hides it
        if wait_for(there, timeout=1.8, poll=(0.2, 0.35)):
            return True
    return there()


def select_inv_item(slots, label=''):
    """Select ("Use") one inventory item and check it really got selected (white outline),
    re-clicking if not. Returns the slot, or None if it wouldn't select."""
    if not ensure_inventory():           # a closed inventory = clicking the game floor
        return None
    clear_selection()
    slot = click_inv_item(slots, label)
    for _ in range(2):
        if _wait_selected(slot):
            return slot
        say(f'{label}: slot {slot} did not get selected - trying again')
        log_event('select_retry', slot, label)
        clear_selection()
        move_mouse(*inventory_spots[slot], click=True)
    if _wait_selected(slot):
        return slot
    log_event('select_failed', slot, label)
    clear_selection()
    return None


def use_item_on_item(slots_a, slots_b, label=''):
    """
    Use an item from slots_a (a tool or first item) on an item from slots_b, CHECKING the
    game's response at each step, so a click that didn't land can't leave an item stuck
    selected:
      0. if anything is already selected, unselect it first
      1. click A, and check A shows the white "selected" outline (re-click if not)
      2. click B, and check the selection is gone (re-click B if A is still selected)
    The deliberate misclicks (into the gaps between items) still happen, and the same
    checks make sure they get corrected. Returns (a, b), or None if it didn't work.
    """
    if not ensure_inventory():           # a closed inventory = clicking the game floor
        return None
    clear_selection()
    a = pick_inv_slot(slots_a, f'{label} A')
    b = pick_inv_slot(slots_b, f'{label} B')

    # optional deliberate miss on the first click (nothing selected, so harmless)
    if random.random() < MISCLICK_RATE:
        gap = _gap_point(inventory_spots, a, INV_GAP_X)
        if gap:
            human_move(*gap)
            human_click()
            log_event('misclick', detail=f'{label} A (gap)')
            _notice_miss()
            clear_selection()                         # in case the "gap" click hit an item

    # 1. select A
    for attempt in range(3):
        move_mouse(*inventory_spots[a], click=True)
        if _wait_selected(a):
            break
        sel = selected_slots()
        say(f'{label}: slot {a} did not get selected' + (f' (slot {sel[0]} is instead)' if sel else '')
            + ' - trying again')
        log_event('select_retry', a, label)
        clear_selection()
        time.sleep(human_wait(0.3, 0.3, lo=0.15, hi=0.8, mood=False))
    else:
        say(f'{label}: could not select slot {a}')
        log_event('select_failed', a, label)
        return None
    hwait(0.12, 0.4, lo=0.05, hi=0.6)

    # optional deliberate miss on the second click: cancels the selection, so re-select A
    if random.random() < MISCLICK_RATE:
        gap = _gap_point(inventory_spots, b, INV_GAP_X)
        if gap:
            human_move(*gap)
            human_click()
            log_event('misclick', detail=f'{label} B (gap, deselects A)')
            _notice_miss()
            if not _wait_selected(a, timeout=0.3):
                clear_selection()
                move_mouse(*inventory_spots[a], click=True)
                if not _wait_selected(a):
                    say(f'{label}: could not re-select slot {a}')
                    log_event('select_failed', a, label)
                    clear_selection()
                    return None
                hwait(0.12, 0.4, lo=0.05, hi=0.6)

    # 2. use it on B
    for attempt in range(3):
        move_mouse(*inventory_spots[b], click=True)
        if _wait_selected(a, want=False):
            bx, by = pyautogui.position()
            say(f'{label}: used slot {a} on slot {b} (clicked at {bx},{by})')
            return a, b
        say(f'{label}: click on slot {b} did not take (slot {a} still looks selected) - clicking again')
        log_event('use_retry', b, label)
        time.sleep(human_wait(0.3, 0.3, lo=0.15, hi=0.8, mood=False))
    say(f'{label}: could not use slot {a} on slot {b}')
    log_event('use_failed', b, label)
    clear_selection()
    return None


def safety_tile_ok(tile_bgr, retries=2):
    """True if the safety tile color is on screen. Checks a couple of times so a
    brief camera move or tooltip doesn't stop the run. Skips the check (returns True)
    if the bank is open, because the bank window covers the tile."""
    if bank_is_open():
        return True
    for i in range(retries + 1):
        ok, _ = click_color_bgr_in_region(target_bgr=tile_bgr, region=SEARCH_REGION,
                                          click=False, max_tries=1)
        if ok:
            say('Safety tile OK' if i == 0 else 'Safety tile found on recheck')
            return True
        if i < retries:
            say('Safety tile not seen, rechecking...')
            clear_view()                             # the hover text may cover it
            time.sleep(random.uniform(1.0, 2.0))
    log_event('safety_tile_missing')
    return False


BANK_ICON_AREA = (462, 595, 522, 655)   # where icon_check looks (left, top, right, bottom)


def _move_clear_of_bank_icon():
    """Hover tooltips (e.g. 'Deposit inventory') can cover the icon that tells us the
    bank is open. If the mouse is anywhere near it, move it to the middle of the screen
    first (no click), so an open bank isn't mistaken for a closed one."""
    left, top, right, bottom = BANK_ICON_AREA
    x, y = pyautogui.position()
    if left - 70 <= x <= right + 70 and top - 70 <= y <= bottom + 70:
        x0, y0 = get_client_origin()
        human_move(x0 + random.uniform(160, 420), y0 + random.uniform(200, 460), .25, .6)
        time.sleep(random.uniform(0.12, 0.25))      # let the tooltip disappear


BANK_CLOSE_AREA = (515, 30, 555, 62)     # around the bank's X button (left, top, right, bottom)
BANK_X_IMAGE = 'bank_close_x.png'         # crop of that X, in images/
_TEMPLATES = {}
LAST_BANK_SCORES = {}


def _template_score(name, area):
    """Best match (0-1) of images/<name> inside a client area, straight from a fresh
    screenshot in memory (no temp file). None if the template file is missing."""
    if name not in _TEMPLATES:
        _TEMPLATES[name] = cv2.imread('images/' + name, cv2.IMREAD_GRAYSCALE)
    template = _TEMPLATES[name]
    if template is None:
        return None
    left, top, right, bottom = area
    # Screen coordinates, like inventory_spots and the other measured spots (the game
    # window sits at 0,0). Not get_client_origin(): that adds 30px for the title bar.
    shot = pyautogui.screenshot(region=(int(left), int(top), int(right - left), int(bottom - top)))
    gray = cv2.cvtColor(np.array(shot.convert('RGB')), cv2.COLOR_RGB2GRAY)
    if gray.shape[0] < template.shape[0] or gray.shape[1] < template.shape[1]:
        return None
    return float(cv2.matchTemplate(gray, template, cv2.TM_CCOEFF_NORMED).max())


def bank_window_up():
    """Quick look for the bank's X button (no mouse movement). Used to stop
    multi-clicking the banker once the bank has opened."""
    score = _template_score(BANK_X_IMAGE, BANK_CLOSE_AREA)
    return score is not None and score >= 0.8


# Bank tabs (measured on your bank screenshot): cells 40px wide from x=74 ('+' is
# cell 0, the main tab is 1, your tabs 2-10). Unselected tabs have a light line then a
# dark line along their bottom edge at y=103/104; the selected tab has neither.
BANK_TAB_X0, BANK_TAB_W, BANK_TAB_EDGE_Y = 74, 40, 103
START_TAB = None    # the tab the bank was on at the start (withdrawals rely on it)
SET_TAB = None      # the tab a routine asked for (use_bank_tab); None = stay on START_TAB


def bank_selected_tab():
    """Which bank tab is selected (1 = main tab), or None if it can't tell."""
    x, y = pyautogui.position()
    if 60 <= y <= 110 and BANK_TAB_X0 <= x <= BANK_TAB_X0 + 11 * BANK_TAB_W:
        human_move(random.uniform(160, 420), random.uniform(200, 460), .25, .6)   # off the tabs
    shot = pyautogui.screenshot(region=(BANK_TAB_X0, BANK_TAB_EDGE_Y, 11 * BANK_TAB_W, 2))
    px = np.array(shot.convert('RGB')).astype(int).mean(axis=2)
    selected = []
    for i in range(1, 11):
        a, b = i * BANK_TAB_W + 5, i * BANK_TAB_W + 35
        light, dark = px[0, a:b].mean(), px[1, a:b].mean()
        if light < 80 and dark > 50:              # no border line: this tab is selected
            selected.append(i)
    return selected[0] if len(selected) == 1 else None


def bank_tab_name(i):
    """As the bank's title bar says it: "Tab 1" is the first one next to the main tab."""
    return 'main tab' if i == 1 else f'Tab {i - 1}' if i else 'an unknown tab'


def bank_tab_spot(i):
    x1 = BANK_TAB_X0 + i * BANK_TAB_W
    return (x1 + 9, x1 + 31, 74, 96)


def use_bank_tab(tab, expected_items=None):
    """Withdraw from this bank tab from now on (counted from the left, 1 = main tab): the next
    withdraw clicks it. For switching to other materials, so the Withdraw-X amount is
    set again too. expected_items: how many slots a withdraw fills there, if known."""
    global START_TAB, SET_TAB, EXPECTED_ITEMS
    START_TAB = SET_TAB = tab
    EXPECTED_ITEMS = expected_items
    NEED_WITHDRAW_X[0] = True


def ensure_bank_tab():
    """Remember which bank tab we start on; if a stray click has since switched tabs,
    click the original tab again. Returns None, or a reason it couldn't be fixed."""
    global START_TAB
    tab = bank_selected_tab()
    if START_TAB is None:
        START_TAB = tab
        if tab is not None:
            say(f'Bank is on {bank_tab_name(tab)} - will keep it there')
        return None
    if tab == START_TAB or (tab is None and SET_TAB is None):
        return None
    if SET_TAB is None:
        say(f'Bank switched to {bank_tab_name(tab)} - clicking back to {bank_tab_name(START_TAB)}')
        log_event('bank_tab_fix', tab, f'back to {START_TAB}')
    else:
        say(f'Clicking the bank tab: {bank_tab_name(START_TAB)}')
        log_event('bank_tab', START_TAB, f'from {tab}')
    for _ in range(2):
        hwait(0.5, 0.4, lo=0.2, hi=1.5)
        move_mouse(*bank_tab_spot(START_TAB), click=True)
        if wait_for(lambda: bank_selected_tab() == START_TAB, timeout=2.5, poll=(0.3, 0.5)):
            return None
    return (f'{NO_TAB} {bank_tab_name(START_TAB)}: it stays on {bank_tab_name(bank_selected_tab())} '
            f'(does this account have that tab?)')


def bank_is_open():
    """True if the bank window is open, after making sure the mouse isn't parked on the
    icon. Checks the deposit-inventory icon the usual way; if that says no, double-checks
    both the icon and the bank's X button from a fresh in-memory screenshot (a session
    once died with the bank open but the usual check saying 'closed' for 30+ seconds)."""
    _move_clear_of_bank_icon()
    if icon_check():
        return True
    icon = _template_score('empty_all_icon.png', BANK_ICON_AREA)
    close_x = _template_score(BANK_X_IMAGE, BANK_CLOSE_AREA)
    LAST_BANK_SCORES.update(icon=icon, close_x=close_x)
    if (icon is not None and icon >= 0.7) or (close_x is not None and close_x >= 0.8):
        log_event('bank_check_disagree', round(icon or 0, 2), f'x={round(close_x or 0, 2)}')
        say('Bank is open (the usual check missed it)')
        return True
    return False


# ---------------------------------------------------------------- bank PIN
# Typed with RuneLite's keyboard bank-PIN option. The PIN comes from Windows Credential
# Manager (bank_pin.py), is only typed when the PIN screen is showing AND the game window
# has keyboard focus (so digits can never land in chat or another program), is never
# printed or logged, and after a wrong PIN is never tried again in that run (no lockouts).
BANK_PIN_IMAGE = 'bank_pin_screen.png'        # "Please enter your PIN using the buttons below."
BANK_PIN_AREA = (130, 210, 490, 260)
_PIN_TRIED = [False]


def bank_pin_screen():
    score = _template_score(BANK_PIN_IMAGE, BANK_PIN_AREA)
    return score is not None and score >= 0.85


SEEN_ACCOUNT = [None]
ACCOUNT_NAME_AREA = (312, 296, 520, 318)     # the name under "Play Now" (same as rotate.py)


def read_account_name(where):
    """The account name as text, from the 'login' screen or the in-game 'chat' box, or None.
    Uses the spelling of a name already set up on this VM (rotation, bank PIN) if there is one."""
    try:
        import glob as _glob
        import name_reader
        box = name_reader.LOGIN_AREA if where == 'login' else name_reader.CHAT_AREA
        read = name_reader.read_login if where == 'login' else name_reader.read_chat
        left, top, right, bottom = box
        name = read(np.array(pyautogui.screenshot(
            region=(left, top, right - left, bottom - top)).convert('RGB')))
        if not name:
            return None
        known = [os.path.splitext(os.path.basename(p))[0] for p in _glob.glob(os.path.join('accounts', '*.png'))]
        try:
            import contextlib
            import io
            import bank_pin
            with contextlib.redirect_stdout(io.StringIO()):     # no PINs on this VM is fine here
                known = list(bank_pin.stored_accounts()) + known
        except (Exception, SystemExit):
            pass
        return name_reader.match(name, known) or name
    except Exception:
        return None


def _seen_account(name):
    new = SEEN_ACCOUNT[0] != name
    SEEN_ACCOUNT[0] = name                       # first: the event sends it to the dashboard
    if new:
        say(f'Account: {name}')
        log_event('account', detail=name)


def remember_account_in_game():
    """Started while already in the game: the chat box shows the name too. Tries again at the
    next check while a dialog covers it."""
    if not os.environ.get('OSRS_ACCOUNT') and not SEEN_ACCOUNT[0]:
        name = read_account_name('chat')
        if name:
            _seen_account(name)


def remember_account():
    """On the Play Now screen: read the account name, so a standalone run knows whose PIN to
    use. If the text can't be read, compare with accounts/<name>.png ('python rotate.py setup')."""
    name = read_account_name('login')
    if name:
        _seen_account(name)
        return
    try:
        import glob as _glob
        left, top, right, bottom = ACCOUNT_NAME_AREA
        crop = cv2.cvtColor(np.array(pyautogui.screenshot(
            region=(left, top, right - left, bottom - top)).convert('RGB')), cv2.COLOR_RGB2GRAY)
        best, best_score = None, 0.0
        for path in _glob.glob(os.path.join('accounts', '*.png')):
            t = cv2.imread(path, cv2.IMREAD_GRAYSCALE)
            if t is None or t.shape != crop.shape:
                continue
            score = float(cv2.matchTemplate(crop, t, cv2.TM_CCOEFF_NORMED)[0][0])
            if score > best_score:
                best, best_score = os.path.splitext(os.path.basename(path))[0], score
        if best and best_score >= 0.9:
            _seen_account(best)
    except Exception:
        pass


def _game_has_keyboard():
    try:
        front = win32gui.GetForegroundWindow()
        return front == client_window()
    except Exception:
        return False


def enter_bank_pin():
    """Type the bank PIN if the PIN screen is up. Returns True once it's accepted."""
    if not bank_pin_screen():
        return True
    if _PIN_TRIED[0]:
        say('Bank PIN screen again after a try this session - not typing it again')
        return False
    try:
        import bank_pin
        names = bank_pin.stored_accounts()
        account = (os.environ.get('OSRS_ACCOUNT') or SEEN_ACCOUNT[0]
                   or (names[0] if len(names) == 1 else None))
        if not account and len(names) > 1:
            say('Several bank PINs are stored on this PC and I do not know which account this is - '
                'start the script from the login screen (with accounts/<name>.png saved by '
                '"python rotate.py setup") so I can read the name')
        pin = bank_pin.get_pin(account) if account else None
    except SystemExit:
        pin = None
    if not pin:
        say('Bank PIN screen, but no PIN stored for this account (python bank_pin.py set <account>)')
        log_event('bank_pin_missing')
        return False
    _PIN_TRIED[0] = True
    say('Entering the bank PIN')
    log_event('bank_pin')
    hwait(0.8, 0.4, lo=0.3, hi=2.0)
    for i, digit in enumerate(pin):
        focus_game()
        if not _game_has_keyboard() or not bank_pin_screen():
            say('Stopped typing the PIN (game lost focus or the PIN screen closed)')
            log_event('bank_pin_aborted', i)
            return False
        pyautogui.press(digit, _pause=False)
        time.sleep(human_wait(0.45, 0.35, lo=0.2, hi=1.2, mood=False))   # screen updates per digit
    if wait_for(lambda: not bank_pin_screen(), timeout=4, poll=(0.4, 0.6)):
        say('Bank PIN accepted')
        _PIN_TRIED[0] = False                     # a later login (after a break) may ask again
        return True
    say('Bank PIN not accepted - not trying again (avoids a lockout)')
    log_event('bank_pin_rejected')
    return False


# ---------------------------------------------------------------- camera
# North-facing, top-down, fixed zoom - the view the highlights and spots were set up in.
# CAMERA_ZOOM = notches scrolled out after zooming fully in, or 'ctrl' to tap Ctrl (RuneLite
# Camera plugin with Control Function = reset zoom, set to your zoom there); None = leave it.
CAMERA_ZOOM = None
COMPASS_SPOT = (657, 669, 46, 58)       # the compass above the minimap: click = face north


# Mouse wheel. Windows has several ways to send a wheel turn and some games only react to
# some of them, so wheel_test.py tries each one, asks you which zoomed, and saves the
# answer in wheel_method.txt. A real notch is 120 wheel units.
WHEEL_DELTA = 120
WHEEL_METHODS = ['mouse_event', 'sendinput', 'pynput', 'postmessage']
WHEEL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'wheel_method.txt')


def wheel_method():
    try:
        with open(WHEEL_FILE, encoding='utf-8') as f:
            name = f.read().strip()
        if name in WHEEL_METHODS:
            return name
    except OSError:
        pass
    return 'mouse_event'


def _wheel_once(up, method):
    delta = WHEEL_DELTA if up else -WHEEL_DELTA
    if not sys.platform.startswith('win'):
        pyautogui.scroll(1 if up else -1, _pause=False)
        return
    if method == 'mouse_event':
        import win32api
        import win32con
        win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, delta, 0)
    elif method == 'sendinput':
        import ctypes
        from ctypes import wintypes

        class MOUSEINPUT(ctypes.Structure):
            _fields_ = [('dx', wintypes.LONG), ('dy', wintypes.LONG), ('mouseData', wintypes.DWORD),
                        ('dwFlags', wintypes.DWORD), ('time', wintypes.DWORD),
                        ('dwExtraInfo', ctypes.POINTER(ctypes.c_ulong))]

        class INPUT(ctypes.Structure):
            _fields_ = [('type', wintypes.DWORD), ('mi', MOUSEINPUT)]   # mouse input is the largest member

        inp = INPUT(type=0, mi=MOUSEINPUT(0, 0, ctypes.c_uint32(delta).value, 0x0800, 0, None))
        ctypes.windll.user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))
    elif method == 'pynput':
        from pynput.mouse import Controller
        Controller().scroll(0, 1 if up else -1)
    elif method == 'postmessage':
        import win32api
        import win32gui
        x, y = pyautogui.position()
        hwnd = win32gui.WindowFromPoint((x, y))
        wparam = (delta & 0xFFFF) << 16
        lparam = ((y & 0xFFFF) << 16) | (x & 0xFFFF)
        win32api.PostMessage(hwnd, 0x020A, wparam, lparam)          # WM_MOUSEWHEEL


def wheel(notches, method=None, gap=(0.015, 0.035)):
    """Turn the mouse wheel: + zooms in, - zooms out (the mouse must be over the game).
    One flick: notches come 15-35ms apart, like a finger rolling the wheel."""
    method = method or wheel_method()
    for i in range(abs(int(notches))):
        _wheel_once(notches > 0, method)
        time.sleep(random.uniform(*gap))


def reset_camera(zoom_out=None):
    """Face north, tilt to top-down, then set the zoom: 'ctrl' taps Ctrl (Camera plugin
    reset), a number zooms fully in and back out that many notches (default CAMERA_ZOOM).
    Does nothing when no zoom is set."""
    zoom_out = CAMERA_ZOOM if zoom_out is None else zoom_out
    if zoom_out is None:
        return False
    say('Setting up the camera (north, top-down, ' +
        ('Ctrl to reset the zoom)' if zoom_out == 'ctrl' else f'{zoom_out} notches out)'))
    focus_game()
    if bank_is_open():                       # scrolling over the bank would scroll the bank
        close_bank()
        wait_for(lambda: not bank_is_open(), timeout=2.5, poll=(0.3, 0.5))
    move_mouse(*COMPASS_SPOT, click=True)                      # face north
    hwait(0.4, 0.3, lo=0.2, hi=1.0)
    pyautogui.keyDown('up', _pause=False)                      # tilt all the way up
    time.sleep(random.uniform(1.6, 2.3))
    pyautogui.keyUp('up', _pause=False)
    hwait(0.3, 0.3, lo=0.15, hi=0.8)
    human_move(random.uniform(180, 420), random.uniform(220, 420))   # over the game view
    hwait(0.2, 0.3, lo=0.1, hi=0.6)
    if zoom_out == 'ctrl':                                     # Camera plugin: Ctrl resets the zoom
        pyautogui.keyDown('ctrl', _pause=False)
        time.sleep(random.uniform(0.06, 0.14))
        pyautogui.keyUp('ctrl', _pause=False)
        log_event('camera_reset', 'ctrl')
        hwait(0.5, 0.3, lo=0.25, hi=1.2)
        return True
    left = random.randint(45, 55)                              # all the way in, in flicks
    while left > 0:
        flick = min(left, random.randint(7, 13))
        wheel(flick)
        left -= flick
        time.sleep(human_wait(0.12, 0.4, lo=0.05, hi=0.3, mood=False))   # finger back for the next flick
    hwait(0.3, 0.3, lo=0.15, hi=0.7)
    left = zoom_out                                            # then out to the set zoom
    while left > 0:
        flick = min(left, random.randint(4, 9))
        wheel(-flick)
        left -= flick
        time.sleep(human_wait(0.15, 0.4, lo=0.06, hi=0.35, mood=False))
    log_event('camera_reset', zoom_out)
    hwait(0.5, 0.3, lo=0.25, hi=1.2)
    return True


def close_ge_window():
    """If the Grand Exchange window is open (e.g. a misclick hit the GE clerk beside the
    banker), close it with Escape. Only when it's really open: Escape with no window
    open would close your inventory. Returns True if it closed one."""
    if not ge_open():
        return False
    say('Grand Exchange window is open - closing it')
    log_event('ge_window_closed')
    hwait(0.6, 0.4, lo=0.25, hi=2.0)                # "oops"
    focus_game()
    pyautogui.press('escape')
    wait_for(lambda: not ge_open(), timeout=2.5, poll=(0.3, 0.5))
    hwait(0.4, 0.35, lo=0.2, hi=1.2)
    return True


def open_bank(bank_bgr=PINK_BGR, region=SEARCH_REGION, attempts=3):
    """Click the banker (by habit 1-4 times, rarely missing first) and wait until the
    bank is open. If it isn't open after all that (or it looked open and then wasn't),
    click the banker again, like a person would - up to `attempts` rounds. Returns False
    only if it never opens."""
    if bank_is_open():
        return True                                  # already open
    say('Opening bank')
    for attempt in range(attempts):
        if attempt:
            say(f'Bank still not open - clicking the banker again ({attempt + 1}/{attempts})')
            close_ge_window()
            reset_camera()                           # maybe the view changed (zoom / angle)
            log_event('bank_reopen_try', attempt + 1, ', '.join(
                f'{k} {v:.2f}' for k, v in LAST_BANK_SCORES.items() if v is not None))
            hwait(0.8, 0.4, lo=0.3, hi=2.5)
        failsafe = 0
        click_object(bank_bgr, region, spam=True, miss=(attempt == 0), label='banker',
                     stop_when=bank_window_up)
        while not bank_is_open() and failsafe < 20:
            hwait(1.0, 0.3, lo=0.6, hi=2.0)         # poll while walking to the bank
            failsafe += 1
            if close_ge_window():                    # a misclick hit the GE clerk next door
                click_object(bank_bgr, region, spam=True, label='banker', stop_when=bank_window_up)
                continue
            if bank_pin_screen():                    # first bank of the session
                if not enter_bank_pin():
                    break
                failsafe = 0
                continue
            if failsafe == 10:
                say('Bank still closed after ~10s, clicking banker again')
                click_object(bank_bgr, region, spam=True, label='banker retry', stop_when=bank_window_up)
        hwait(0.6, 0.35, lo=0.3, hi=2.0)            # react to the bank opening
        # A few looks, not one: a single unlucky reading shouldn't end the run
        if wait_for(bank_is_open, timeout=3, poll=(0.4, 0.7)):
            # A banker click still on its way can close the bank for a moment (then it
            # reopens). Look again a tick later before clicking anything inside it.
            time.sleep(random.uniform(0.7, 1.0))
            if bank_is_open() or wait_for(bank_is_open, timeout=2.5, poll=(0.3, 0.5)):
                say('Bank open')
                return True
            log_event('bank_closed_again')
    path = _save_unknown_screen('bank_failed')
    scores = ', '.join(f'{k} {v:.2f}' for k, v in LAST_BANK_SCORES.items() if v is not None)
    log_event('bank_failed', detail=f'{scores}; {path}')
    return False


def _inventory_shot(pad=6):
    """One screenshot covering all 28 inventory slots plus `pad` pixels around them:
    (image, left, top)."""
    xs = [v for s_ in inventory_spots for v in s_[:2]]
    ys = [v for s_ in inventory_spots for v in s_[2:]]
    left, top = int(min(xs)) - pad, int(min(ys)) - pad
    width, height = int(max(xs)) + pad - left, int(max(ys)) + pad - top
    img = np.array(pyautogui.screenshot(region=(left, top, width, height)).convert('RGB'))
    return img, left, top


def _slots_with(mask, left, top, min_pixels):
    out = []
    for i, (x1, x2, y1, y2) in enumerate(inventory_spots):
        # the full slot (the click box is 5px inside each edge)
        box = mask[int(y1) - 5 - top:int(y2) + 5 - top, int(x1) - 5 - left:int(x2) + 5 - left]
        if box.sum() >= min_pixels:
            out.append(i)
    return out


def occupied_slots():
    """Inventory slots that hold an item. Every item sprite has a black outline, and the
    inventory background never gets that dark, so a slot with a handful of near-black
    pixels is occupied. Only the middle of each slot is checked: big sprites (rings, rune
    stacks) hang a few pixels into the slot below, which made empty slots look full.
    Measured on 5 of your screenshots: empty slots 0 such pixels, items 24-170.
    The mouse pointer has a black outline too and shows in VM screenshots, so the area
    under it is ignored."""
    img, left, top = _inventory_shot()
    dark = img.max(axis=2) < 25
    mx, my = pyautogui.position()
    px, py = int(mx) - left, int(my) - top
    dark[max(py - 2, 0):max(py + 24, 0), max(px - 2, 0):max(px + 16, 0)] = False   # pointer
    out = []
    for i, (x1, x2, y1, y2) in enumerate(inventory_spots):
        box = dark[int(y1) - 1 - top:int(y2) + 2 - top, int(x1) - 3 - left:int(x2) + 3 - left]
        if box.sum() >= 8:
            out.append(i)
    return out


def selected_slots():
    """Inventory slots whose item is selected ("Use"): the game draws a white outline
    around it. Unselected items have no pure-white pixels (checked on your screenshots:
    0 in every slot), so a slot with a white outline stands out clearly.
    The mouse pointer is white too, and in the VM it shows up in screenshots, so the
    area under the pointer is ignored (otherwise the item you just clicked looks
    'selected' because the pointer is sitting on it)."""
    img, left, top = _inventory_shot()
    white = img.min(axis=2) >= 235
    mx, my = pyautogui.position()
    px, py = int(mx) - left, int(my) - top
    white[max(py - 2, 0):max(py + 24, 0), max(px - 2, 0):max(px + 16, 0)] = False   # pointer: hotspot, down-right
    return _slots_with(white, left, top, 15)


def clear_selection(tries=2):
    """If an item is selected, click an empty gap in the inventory to unselect it
    (clicking empty space with an item selected cancels it). Returns True if clear."""
    for _ in range(tries):
        sel = selected_slots()
        if not sel:
            return True
        say(f'Slot {sel[0]} is still selected - unselecting it')
        log_event('clear_selection', sel[0])
        gap = _gap_point(inventory_spots, sel[0], INV_GAP_X)
        if gap is None:                               # no measured gaps: use it on itself
            move_mouse(*inventory_spots[sel[0]], click=True)
        else:
            human_move(*gap)
            human_click()
        time.sleep(human_wait(0.35, 0.3, lo=0.2, hi=0.8, mood=False))
    return not selected_slots()


def _wait_selected(slot, want=True, timeout=1.6):
    """Wait until `slot` is (want=True) or is no longer (want=False) selected.
    Starts checking after ~0.25s and allows for the game's up-to-0.6s tick delay."""
    time.sleep(random.uniform(0.22, 0.3))
    if want:
        return wait_for(lambda: slot in selected_slots(), timeout=timeout, poll=(0.12, 0.2))
    return wait_for(lambda: slot not in selected_slots(), timeout=timeout, poll=(0.12, 0.2))


def deposit_all(max_tries=3, keep=(), bank_bgr=PINK_BGR):
    """Bank must be open. Clicks deposit-all (by habit 1-4 times), then makes sure the
    inventory really is empty, clicking again if not (e.g. after a missed click).
    Returns False if it still isn't empty after max_tries. keep: slots that stay put
    (locked inventory slots, which deposit-all skips) - they don't count as "not empty".
    What is locked in any other slot, like a knife another script left there, gets unlocked and
    banked too.
    bank_bgr: the banker's highlight, in case the bank has to be opened again.
    Sometimes misclicks first, but only inside DEPOSIT_MISS_ZONES (measured safe spots,
    never the deposit-worn-items button)."""
    for attempt in range(max_tries):
        if not bank_is_open():
            # With the bank closed, the deposit button's spot is the game floor: clicking
            # it walks the character away. Open the bank again instead.
            say('Bank is not open - opening it before depositing')
            log_event('deposit_bank_closed', attempt + 1)
            if not open_bank(bank_bgr):
                break
        _deposit_click(allow_miss=attempt == 0)
        if wait_for(lambda: not [x for x in occupied_slots() if x not in keep], timeout=2.5, poll=(0.25, 0.45)):
            return True
        left = len([x for x in occupied_slots() if x not in keep])
        if bank_is_open() and unlock_others(keep):
            continue
        if attempt < max_tries - 1:
            say(f'Inventory not empty after deposit-all ({left} items left) - clicking it again')
            log_event('deposit_retry', left)
            hwait(0.5, 0.4, lo=0.2, hi=1.5)
    say('Could not empty the inventory')
    log_event('deposit_failed')
    return False


def _deposit_click(allow_miss=True):
    x1, x2, y1, y2 = special_spots['empty']
    if allow_miss and random.random() < MISCLICK_RATE:
        if DEPOSIT_MISS_ZONES:
            zx1, zx2, zy1, zy2 = random.choice(DEPOSIT_MISS_ZONES)
            human_move(random.uniform(zx1, zx2), random.uniform(zy1, zy2))
            human_click()
            log_event('misclick', detail='deposit-all (safe zone)')
        else:
            human_move((x1 + x2) / 2 + random.choice([-1, 1]) * random.uniform(12, 20),
                       (y1 + y2) / 2 + random.uniform(-6, 6))
            log_event('near_miss', detail='deposit-all (no click)')
        _notice_miss()
    move_mouse(x1, x2, y1, y2)
    n = spam_click('deposit-all')
    say('Deposited all' + (f' (x{n})' if n > 1 else ''))
    hwait(0.3, 0.35, lo=0.15, hi=1.0)


def withdraw(bank_slot_list, allow_misses=True):
    """Bank must be open. Clicks each bank slot once, in order (does not close the bank).
    Sometimes misses into the gap between two items first. Usually that's corrected right
    away; sometimes it isn't noticed until after closing the bank (see withdraw_and_close).
    Only the last one can go unnoticed: taken out later, an earlier one would end up behind
    the others, and recipes count on the order in the inventory.
    Returns the slots that were missed and NOT corrected."""
    say(f'Withdrawing bank slot(s) {bank_slot_list}')
    missed = []
    for slot in bank_slot_list:
        if allow_misses and random.random() < MISCLICK_RATE:
            gap = _gap_point(bank_spots, slot, BANK_GAP_X)
            if gap:
                human_move(*gap)
                human_click()
                if slot == bank_slot_list[-1] and random.random() < 0.35:
                    log_event('misclick', detail=f'bank slot {slot} (gap, not noticed yet)')
                    missed.append(slot)
                    hwait(0.25, 0.4, lo=0.08, hi=1.2)
                    continue
                log_event('misclick', detail=f'bank slot {slot} (gap)')
                _notice_miss()
        move_mouse(*bank_spots[slot], click=True)
        bx, by = pyautogui.position()
        log_event('withdraw_click', slot, f'{bx},{by}')
        hwait(0.25, 0.4, lo=0.08, hi=1.2)
    hwait(0.3, 0.4, lo=0.1, hi=1.2)
    return missed


# ---------------------------------------------------------------- Withdraw-X
# Measured on your bank screenshots. The X quantity button is red when selected (~590
# red pixels; 0 for the others). The right-click menu's "Withdraw-X" line is found by its
# white/yellow text (the item name is orange), "Enter amount:" by its text.
BANK_X_BUTTON = (264, 297, 606, 635)
BANK_X_SPOT = (268, 293, 610, 630)
BANK_QUANTITY = {'1': 153, 'All': 301}          # left edges of the other quantity buttons, 34px wide
MENU_WITHDRAW_X_IMAGE = 'menu_withdraw_x.png'     # mask of "aw-X" (1.0 on the line, <=0.78 others)
ENTER_AMOUNT_IMAGE = 'enter_amount.png'
NEED_WITHDRAW_X = [True]        # set X on the first withdraw of a run and after a pause


def _quantity_selected(x1, x2, y1, y2):
    px = np.array(pyautogui.screenshot(region=(x1, y1, x2 - x1, y2 - y1)).convert('RGB')).astype(int)
    return int(((px[..., 0] > 110) & (px[..., 1] < 60) & (px[..., 2] < 60)).sum()) >= 200


def bank_x_mode():
    return _quantity_selected(*BANK_X_BUTTON)


QUANTITY_TRIES = 4              # clicks on a quantity button before giving up: one can get lost


def _choose_quantity(name, spot, selected, on_prompt=None, what='Bank quantity'):
    """Click a quantity button until it's selected. on_prompt: what to do if the game asks for
    an amount instead. Also for the other buttons in that row (what: how to call it)."""
    for attempt in range(QUANTITY_TRIES):
        if selected():
            return True
        if not bank_is_open():                       # the button's spot is the game floor then
            return False
        say(f'{what} is not {name} - clicking it' + (' again' if attempt else ''))
        log_event('bank_quantity', attempt + 1, name)
        move_mouse(*spot, click=True)
        wait_for(lambda: selected() or (on_prompt and enter_amount_prompt()), timeout=2.5, poll=(0.3, 0.5))
        if on_prompt and not selected() and enter_amount_prompt():
            on_prompt()
            wait_for(selected, timeout=2.0, poll=(0.3, 0.5))
    return selected()


def ensure_quantity(name):
    """Make sure the bank's quantity is '1' or 'All'."""
    left = BANK_QUANTITY[name]
    return _choose_quantity(name, (left + 4, left + 29, 610, 630),
                            lambda: _quantity_selected(left, left + 33, 606, 635))


def ensure_x_mode(amount):
    """Make sure the bank's quantity is X (1 / 5 / 10 / All would withdraw the wrong amount). If
    the game asks which amount (none set on this account yet, say), type it."""
    return _choose_quantity('X', BANK_X_SPOT, bank_x_mode, on_prompt=lambda: _type_amount(amount))


# Two switches in the same row, red while they are on
NOTE_BUTTON = (111, 144, 606, 635)              # withdraw as notes
PLACEHOLDER_BUTTON = (395, 428, 606, 635)       # an item that's all taken out leaves a placeholder


def _set_switch(box, on, what):
    x1, x2, y1, y2 = box

    def right():
        if _quantity_selected(*box) == on:
            return True
        x, y = pyautogui.position()
        if x1 - 20 <= x <= x2 and y1 - 20 <= y <= y2:       # its hover text may cover the red, and
            human_move(random.uniform(120, 460), random.uniform(680, 760), .25, .6)     # another click
            return _quantity_selected(*box) == on           # would switch it back
        return False

    return _choose_quantity('on' if on else 'off', (x1 + 4, x2 - 5, y1 + 4, y2 - 5), right, what=what)


def withdraw_notes(on):
    """Make sure the bank gives items as notes, or not. False if that didn't work. Whatever turns
    it on turns it off again, and everything else that withdraws checks that it's off."""
    return _set_switch(NOTE_BUTTON, on, 'Withdraw as note')


def placeholders_on():
    return _quantity_selected(*PLACEHOLDER_BUTTON)


def keep_placeholders(on):
    """Make sure an item that's all taken out leaves a placeholder in the bank, or doesn't (then the
    next items move up). False if that didn't work."""
    return _set_switch(PLACEHOLDER_BUTTON, on, 'Always set placeholders')


def enter_amount_prompt():
    score = _template_score(ENTER_AMOUNT_IMAGE, CHATBOX_REGION)
    return score is not None and score >= 0.85


def _find_menu_text(image, above=20):
    """(x, y, width, height) of a line's text in the open right-click menu, or None.
    above: how far over the mouse to look (the menu moves up near the bottom of the game)."""
    t = _TEMPLATES.get(image)
    if t is None:
        t = cv2.imread('images/' + image, cv2.IMREAD_GRAYSCALE)
        if t is None:
            return None
        _TEMPLATES[image] = t = t.astype(np.float32)
    mx, my = pyautogui.position()
    left, top = max(0, int(mx) - 260), max(0, int(my) - above)
    right, bottom = min(865, int(mx) + 260), min(830, int(my) + 280)
    px = np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB')).astype(int)
    text = (((px[..., 0] > 180) & (px[..., 1] > 180)) * 255).astype(np.float32)
    if text.shape[0] < t.shape[0] or text.shape[1] < t.shape[1]:
        return None
    res = cv2.matchTemplate(text, t, cv2.TM_CCOEFF_NORMED)
    _, best, _, (bx, by) = cv2.minMaxLoc(res)
    if best < 0.9:
        return None
    return left + bx, top + by, t.shape[1], t.shape[0]


def _menu_withdraw_x_point():
    """Screen point on the 'Withdraw-X' line of an open right-click menu, or None."""
    found = _find_menu_text(MENU_WITHDRAW_X_IMAGE)
    if found is None:
        return None
    x, y, _, height = found
    # template covers the end of "Withdraw-X"; aim at the word itself
    return x - random.uniform(18, 42), y + height / 2 + random.uniform(-1.5, 1.5)


def _right_click(x1, x2, y1, y2):
    """Right-click inside a box and take a moment to read the menu."""
    human_move(_gauss_in_range(x1, x2), _gauss_in_range(y1, y2))
    time.sleep(human_wait(0.12, 0.4, lo=0.04, hi=0.4, mood=False))
    pyautogui.mouseDown(button='right', _pause=False)
    time.sleep(human_wait(0.09, 0.3, lo=0.05, hi=0.15, mood=False))
    pyautogui.mouseUp(button='right', _pause=False)
    time.sleep(human_wait(0.35, 0.35, lo=0.2, hi=0.9, mood=False))


# ---------------------------------------------------------------- locked inventory slots
# With the bank open, a locked slot has a thin pure red frame, and the item's right-click
# menu says "Unlock-slot" (or "Lock-slot"). Measured on your screenshots.
MENU_LOCK_IMAGE = 'menu_lock_slot.png'            # "Lock-s"
MENU_UNLOCK_IMAGE = 'menu_unlock_slot.png'        # "Unlock-s"


EMPTY_LOCKS = set()      # locked slots whose item got used up (bait): there's no menu to unlock them with
UNLOCKED = set()         # slots with a locked item no preset mentions, unlocked and banked during this run


def locked_slots():
    """Inventory slots that are locked. The bank must be open."""
    img, left, top = _inventory_shot(pad=8)
    img = img.astype(int)
    red = (img[..., 0] > 200) & (img[..., 1] < 40) & (img[..., 2] < 40)
    out = []
    for i, (x1, x2, y1, y2) in enumerate(inventory_spots):
        x1, x2, y1, y2 = int(x1) - left, int(x2) - left, int(y1) - top, int(y2) - top
        sides = (red[y1 - 6, x1:x2].mean(), red[y1:y2, x1 - 7].mean(), red[y1:y2, x2 + 2].mean())
        if sum(s >= 0.7 for s in sides) >= 2:     # the mouse pointer may cover one
            out.append(i)
    return out


def set_slot_lock(slot, lock):
    """Lock or unlock the inventory slot of an item by its right-click menu. The bank must be
    open. Returns True once the slot's frame shows it worked."""
    word = 'Lock' if lock else 'Unlock'

    def right():
        return (slot in locked_slots()) == lock
    for attempt in range(4):
        if right():
            return True
        if not bank_is_open():
            return False
        say(f'{word}ing inventory slot {slot}')
        _right_click(*inventory_spots[slot])
        found = _find_menu_text(MENU_LOCK_IMAGE if lock else MENU_UNLOCK_IMAGE, above=280)
        if found is None:
            say(f'"{word}-slot" not found in the menu - moving off it')
            log_event('lock_menu_missing', attempt + 1, word)
            mx, my = pyautogui.position()
            human_move(mx - random.uniform(280, 330), my + random.uniform(-40, 40))
            hwait(0.5, 0.3, lo=0.3, hi=1.2)
            continue
        x, y, width, height = found
        human_move(x + random.uniform(4, width - 2), y + height / 2 + random.uniform(-2, 2), .15, .35)
        human_click()
        log_event('slot_lock', slot, word)
        if wait_for(right, timeout=2.5, poll=(0.25, 0.45)):
            return True
    return right()


def unlock_others(keep=()):
    """Bank open: unlock the items in locked slots that aren't in keep, because deposit-all skips them.
    Returns True if there were any and all of them are unlocked now."""
    slots = sorted(set(locked_slots()) & set(occupied_slots()) - set(keep))
    for slot in slots:
        if slot not in EMPTY_LOCKS:         # (one it knows was empty: only a material landed there)
            say(f"Inventory slot {slot} is locked, but this preset doesn't use a locked item there - banking it")
            UNLOCKED.add(slot)
        if not set_slot_lock(slot, False):
            say(f'Could not unlock inventory slot {slot}')
            return False
        EMPTY_LOCKS.discard(slot)
    return bool(slots)


def take_out(tab, bank_slot, slot, quantity='1'):
    """Withdraw one item ('All': the whole stack) from this bank tab and slot into the (first free)
    inventory slot `slot`. Its place in the bank stays: the placeholder switch is on meanwhile. The
    bank must be open. Returns None, or what went wrong."""
    use_bank_tab(tab)
    where = f'{bank_tab_name(tab)}, bank slot {bank_slot}'
    problem = ensure_bank_tab()
    if problem:
        return problem
    if not ensure_quantity(quantity):
        return f'could not switch the bank quantity to {quantity}'
    if not withdraw_notes(False):
        return 'could not switch off withdrawing as notes'
    had_placeholders = placeholders_on()
    if not keep_placeholders(True):
        return 'could not switch the bank placeholders on'
    for _ in range(3):
        if not bank_is_open():
            return 'the bank closed while taking a tool out'
        withdraw([bank_slot], allow_misses=False)
        if wait_for(lambda: slot in occupied_slots(), timeout=2.5, poll=(0.25, 0.45)):
            break
    else:
        return f'the tool did not come out of the bank ({where}) - is it there?'
    if not had_placeholders:
        keep_placeholders(False)            # as it was: the other steps may count on it
    return None


def take_tool(tab, bank_slot, slot, quantity='1'):
    """take_out(), and lock the inventory slot."""
    problem = take_out(tab, bank_slot, slot, quantity)
    if problem:
        return problem
    if not set_slot_lock(slot, True):
        return f'could not lock inventory slot {slot} for the tool'
    return None


def _type_amount(amount):
    """Type a number at the "Enter amount:" prompt, then Enter. Types only while the prompt is
    showing and the game has keyboard focus, so digits can't end up in chat. True if it worked."""
    hwait(0.5, 0.4, lo=0.2, hi=1.5)
    for digit in str(amount):
        focus_game()
        if not _game_has_keyboard() or not enter_amount_prompt():
            say('Stopped typing the amount (focus lost or prompt closed)')
            log_event('withdraw_x_aborted')
            return False
        pyautogui.press(digit, _pause=False)
        time.sleep(human_wait(0.14, 0.35, lo=0.06, hi=0.45, mood=False))
    if not _game_has_keyboard() or not enter_amount_prompt():
        return False
    pyautogui.press('enter', _pause=False)
    return True


def set_withdraw_x(slot, amount):
    """Right-click a bank slot, choose Withdraw-X, type the amount, Enter. That withdraws
    `amount` of that item, and with the quantity on X left-clicks withdraw that many from now
    on. Returns True if it worked."""
    for attempt in range(2):
        _right_click(*bank_spots[slot])
        point = _menu_withdraw_x_point()
        if point is None:
            say('Withdraw-X not found in the menu - moving off it')
            log_event('withdraw_x_menu_missing', attempt + 1)
            mx, my = pyautogui.position()
            human_move(mx + random.choice([-1, 1]) * random.uniform(280, 330), my + random.uniform(-40, 40))
            hwait(0.5, 0.3, lo=0.3, hi=1.2)
            continue
        human_move(*point, .15, .35)
        human_click()
        if not wait_for(enter_amount_prompt, timeout=2.5, poll=(0.25, 0.4)):
            say('No "Enter amount" prompt - not typing')
            log_event('withdraw_x_no_prompt', attempt + 1)
            continue
        if not _type_amount(amount):
            return False
        say(f'Set Withdraw-X to {amount}')
        log_event('withdraw_x_set', amount)
        NEED_WITHDRAW_X[0] = False
        hwait(0.4, 0.4, lo=0.15, hi=1.2)
        return True
    return False


EXPECTED_ITEMS = None   # learned on the first good trip: how many slots a withdraw fills
SHORT = False           # the last withdraw gave less than that, because a material is running out


def _bank_counts(slots):
    """The numbers on these bank stacks, {slot: (count, rounded) or None}. Looks at the open bank
    without touching anything, and never stops a run."""
    try:
        import bank_counts
        return bank_counts.read_slots(slots, bank_spots)
    except Exception as error:
        log_event('bank_counts_failed', detail=repr(error))
        return {}


def bank_items(slots):
    """Which of these bank slots hold an item, bank open. Every item has a black outline; a
    placeholder is see-through and has none. On your screenshots items have 39 or more such pixels,
    placeholders and empty slots 0."""
    left, top = bank_spots[0][0] - 5, bank_spots[0][2] - 5
    right, bottom = bank_spots[-1][1] + 5, bank_spots[-1][3] + 5
    x, y = pyautogui.position()
    if left - 40 <= x <= right + 20 and top - 60 <= y <= bottom + 30:       # its hover text could cover some
        human_move(random.uniform(120, 460), random.uniform(680, 760), .25, .6)
        time.sleep(random.uniform(0.15, 0.3))
    shot = np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB'))
    dark = shot.max(axis=2) < 25
    return [slot for slot in slots for x1, x2, y1, y2 in [bank_spots[slot]]
            if dark[y1 - 1 - top:y2 + 2 - top, x1 - 3 - left:x2 + 3 - left].sum() >= 20]


def nature_rune_at(slot):
    """True if this bank slot shows nature runes, bank open. Below the stack number, where the symbol
    is: on your screenshots at most 11% of those pixels differ, with other runes 18% or more."""
    rune = cv2.imread('images/nature_rune.png')[..., ::-1].astype(int)
    height, width = rune.shape[:2]
    x1, x2, y1, y2 = (int(v) for v in bank_spots[slot])
    x, y = pyautogui.position()
    if x1 - 40 <= x <= x2 + 20 and y1 - 60 <= y <= y2 + 30:             # its hover text could cover some
        human_move(random.uniform(120, 460), random.uniform(680, 760), .25, .6)
        time.sleep(random.uniform(0.15, 0.3))
    left, top = x1 - 12, y1 - 8
    shot = np.array(pyautogui.screenshot(region=(left, top, x2 - x1 + 24, y2 - y1 + 22)).convert('RGB')).astype(int)
    return any((np.abs(shot[dy:dy + height, dx:dx + width] - rune).max(axis=2) > 40).mean() < 0.14
               for dy in range(shot.shape[0] - height + 1) for dx in range(shot.shape[1] - width + 1))


def _inventory_ok(keep=()):
    """(ok, count): the inventory has items, and at least as many as a normal trip.
    keep: slots that always hold something (locked runes, a pouch) and don't count."""
    def filled():
        return len([x for x in occupied_slots() if x not in keep])
    wait_for(lambda: filled() > 0, timeout=2.5, poll=(0.25, 0.45))
    time.sleep(random.uniform(0.25, 0.4))            # items all arrive on the same tick
    count = filled()
    ok = count > 0 and (EXPECTED_ITEMS is None or count >= EXPECTED_ITEMS)
    return ok, count


def _placeholders(slots, counts):
    """The bank slots that show a 0: only a placeholder is left of the item. Looks twice."""
    def zeros(found):
        return [slot for slot in slots if found.get(slot) and found[slot][0] == 0]
    if not zeros(counts):
        return []
    hwait(0.8, 0.35, lo=0.6, hi=2.0)
    return zeros(_bank_counts(slots))


def _runs_out(bank_slot_list, keep):
    """After a withdraw that gave less than normal: True if every bank slot did give something. Then
    no click got lost, there just wasn't more."""
    filled = [x for x in occupied_slots() if x not in keep]
    return len(item_runs(inventory_pictures(), filled)) == len(bank_slot_list)


def ran_out(problem):
    """Is this withdraw_and_close problem about missing materials?"""
    return problem.startswith('out of supplies')


def only_this_activity(problem):
    """Is this withdraw_and_close problem one that other activities needn't have?"""
    return ran_out(problem) or problem.startswith((NO_QUANTITY, NO_TAB, NO_NOTES_OFF))


NO_QUANTITY = 'could not switch the bank quantity'
NO_TAB = 'could not open the bank tab'
NO_NOTES_OFF = 'could not switch off withdrawing as notes'


def _quantity_problem(name, habit_rate):
    """The reason to stop, with a picture of the bank as it was."""
    path = _save_unknown_screen('bank_quantity')
    if bank_is_open():
        close_bank(habit_rate)
    return f'{NO_QUANTITY} to {name} - see {path}'


def withdraw_and_close(bank_slot_list, bank_bgr=PINK_BGR, habit_rate=0.8, x_amount=None, keep=(),
                       before_close=None, uses=None):
    """Withdraw, check the inventory (while the bank is still open), close the bank.
    - A bank slot shows a 0 (a placeholder): stop, that material is used up.
    - Nothing arrived: click the bank slots once more, like noticing nothing came out.
    - Fewer than a normal trip, but something from every bank slot: that was the last of a
      material. Go on with it, SHORT is True then.
    - Fewer, and nothing from one of the slots: deposit everything and withdraw again, up to twice
      (a withdraw click that didn't take).
    - Still nothing, or nothing from one of them: keep a screenshot of the open bank and stop (a
      material ran out, bank scrolled...).
    - A deliberate unnoticed miss: realise it after closing, reopen, take it, close.
    The first good trip teaches it how many inventory slots a withdraw normally fills.
    keep: locked inventory slots that never get deposited, so they aren't counted.
    x_amount: withdraw this many per slot. Without it: All, as many as there's room for. The
    bank's quantity button is set to match every time, whatever it was left on.
    before_close (optional): called once the inventory is right, just before the bank closes.
    uses (optional): {bank slot: how many a trip uses up}, for the dashboard, when that isn't
    what it withdraws because some go back.
    Returns None if all went well, otherwise the reason to stop the run."""
    global EXPECTED_ITEMS, SHORT
    SHORT = False

    def out_of_supplies(count, what):
        path = _save_unknown_screen('withdraw_problem')
        log_event('out_of_materials', count, path)
        PROGRESS.bank_counts(stacks, uses or x_amount or EXPECTED_ITEMS or 1, taken=False)
        close_bank(habit_rate)
        return f'out of supplies: {what} - see {path}'

    def short(ok, count):
        """Not a normal trip, but the last items of a material: good enough."""
        if ok or not count or not bank_is_open() or not _runs_out(bank_slot_list, keep):
            return False
        say(f'Only {count} items came out, a normal trip has {EXPECTED_ITEMS} - using up the last ones')
        log_event('short_trip', count)
        if x_amount:
            NEED_WITHDRAW_X[0] = True      # or X was on a lower amount: set it again next time
        return True

    if not bank_is_open():                 # bank slots are the game floor when it's closed
        say('Bank is not open - opening it before withdrawing')
        log_event('withdraw_bank_closed')
        if not open_bank(bank_bgr):
            return 'bank did not open'
    problem = ensure_bank_tab()           # a stray click on a bank tab would withdraw the wrong things
    if problem:
        path = _save_unknown_screen('bank_tab')
        close_bank(habit_rate)
        return f'{problem} - see {path}'
    stacks = _bank_counts(bank_slot_list)
    empty = _placeholders(bank_slot_list, stacks)
    if empty:
        return out_of_supplies(0, f'nothing left in bank slot {", ".join(map(str, empty))}')
    if not withdraw_notes(False):         # notes can't be crafted, cooked or cleaned
        path = _save_unknown_screen('bank_notes')
        if bank_is_open():
            close_bank(habit_rate)
        return f'{NO_NOTES_OFF} - see {path}'
    if x_amount:                          # quantity X, and X = the amount (first trip / after a pause)
        if not ensure_x_mode(x_amount):
            return _quantity_problem('X', habit_rate)
        if NEED_WITHDRAW_X[0] and bank_slot_list and set_withdraw_x(bank_slot_list[0], x_amount):
            missed = withdraw(bank_slot_list[1:]) if len(bank_slot_list) > 1 else []
        else:
            missed = withdraw(bank_slot_list)
    else:
        if not ensure_quantity('All'):
            return _quantity_problem('All', habit_rate)
        missed = withdraw(bank_slot_list)
    if not missed:
        ok, count = _inventory_ok(keep)
        if count == 0:
            # nothing came out at all: most likely the clicks didn't take, so try once more.
            # (Not when SOME items came: clicking again would just add more of what's left.)
            say('Withdraw gave nothing - clicking the bank slots again')
            log_event('withdraw_retry', count)
            if bank_is_open():
                withdraw(bank_slot_list, allow_misses=False)
            ok, count = _inventory_ok(keep)
        SHORT = short(ok, count)
        if not ok and not SHORT and bank_is_open():
            # Some came out but not all: probably one withdraw click didn't take. Clicking
            # again would add more of what's already there, so put it all back and redo
            # the whole withdraw, up to twice. Still short after that = a material really ran out.
            for _ in range(2):
                if ok or SHORT or count == 0 or not bank_is_open():
                    break
                say(f'Withdraw gave {count} items, a normal trip has {EXPECTED_ITEMS} - '
                    f'depositing and withdrawing again')
                log_event('withdraw_redo', count)
                hwait(0.7, 0.45, lo=0.25, hi=2.5)               # "huh, that's short"
                if deposit_all(keep=keep, bank_bgr=bank_bgr):
                    ensure_bank_tab()
                    withdraw(bank_slot_list, allow_misses=False)
                    ok, count = _inventory_ok(keep)
                    SHORT = short(ok, count)
        if not ok and not SHORT:
            return out_of_supplies(count, 'the bank gave nothing' if count == 0 else
                                   f'the bank gave {count} items, a normal trip has {EXPECTED_ITEMS}')
        # The login screen looks like a few items. More than before: the first trip was a short one
        if not SHORT and (EXPECTED_ITEMS is None or count > EXPECTED_ITEMS) and in_game():
            EXPECTED_ITEMS = count
            say(f'A normal trip fills {count} inventory slots - will check this every trip')
        PROGRESS.bank_counts(stacks, uses or x_amount or max(1, count // max(1, len(bank_slot_list))))
        if before_close is not None:
            before_close()
    close_bank(habit_rate)
    hwait(0.5, 0.35, lo=0.2, hi=1.5)
    if missed:
        hwait(0.9, 0.5, lo=0.3, hi=3.0)                # "wait, that's missing"
        say(f'Noticed bank slot(s) {missed} were missed - reopening the bank')
        log_event('reopen_bank', detail=str(missed))
        if not open_bank(bank_bgr):
            return 'bank did not open'
        had = len([x for x in occupied_slots() if x not in keep])
        withdraw(missed, allow_misses=False)
        ok, count = _inventory_ok(keep)
        if not ok and count <= had and bank_is_open():      # nothing came: a click that didn't take?
            say('Nothing came out - clicking the bank slot(s) again')
            log_event('withdraw_retry', count)
            withdraw(missed, allow_misses=False)
            ok, count = _inventory_ok(keep)
        SHORT = short(ok, count)
        if not ok and not SHORT:
            return out_of_supplies(count, f'the bank gave {count} items')
        PROGRESS.bank_counts(stacks, uses or x_amount or max(1, count // max(1, len(bank_slot_list))))
        if before_close is not None:
            before_close()
        close_bank(habit_rate)
        hwait(0.5, 0.35, lo=0.2, hi=1.5)
    return None


CHATBOX_REGION = (12, 653, 525, 790)        # (left, top, right, bottom) of the chatbox
CONTINUE_IMAGE = 'click_to_continue.png'    # "Click here to continue" crop, in images/


def dialog_open():
    """True if a 'Click here to continue' box (level-up, etc.) is showing in the chatbox."""
    left, top, right, bottom = CHATBOX_REGION
    return Image_count(CONTINUE_IMAGE, image='chatshot.png', threshold=0.85,
                       left=left, top=top, right=right, bottom=bottom) > 0


def clear_dialog(max_pages=5):
    """Press space until no 'Click here to continue' box is left: a level-up can have more than
    one page. Returns True once it's gone."""
    for page in range(max_pages):
        if not dialog_open():
            return True
        focus_game()
        pyautogui.press('space')
        log_event('dialog_cleared', page + 1)
        hwait(0.7, 0.35, lo=0.4, hi=1.8)             # the next page, or the chat again
    return not dialog_open()


# The title of the "What would you like to make?" menu ("How many would you like to cook?"...) is
# bold dark brown at the top of the chatbox. That exact colour is hardly used otherwise: at most
# 47 pixels in 72 of your screenshots, against 620 to 719 in pictures of three such titles.
MAKE_TITLE_RGB = (64, 48, 32)
MAKE_TITLE_PIXELS = 250
EARLY_SPACE_RATE = 0.06             # how often space is pressed too early, before the menu is there
_MAKE_MENU = {'seen': 0, 'missed': 0}


def make_menu_open():
    """True if the chatbox asks what (or how many) to make."""
    left, top, right, bottom = CHATBOX_REGION
    top -= 8                                                      # the title is at the very top
    px = np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB')).astype(int)
    rows = (np.abs(px - MAKE_TITLE_RGB).max(axis=2) <= 2).sum(axis=1)
    return int(np.convolve(rows, np.ones(16, int)).max()) >= MAKE_TITLE_PIXELS     # on one line of text


def answer_make_menu(expected, press=None):
    """The make menu should open in about `expected` seconds: wait until it's there, react and
    press space (or call press, to choose an option). Now and then space comes too early first,
    like a person's. If the menu isn't seen, press anyway: extra presses do no harm. Some have
    no such menu (an anvil), so after two trips without one it goes by time alone."""
    start = time.time()
    by_time = _MAKE_MENU['missed'] >= 2 and not _MAKE_MENU['seen']
    if press is None and not by_time and random.random() < EARLY_SPACE_RATE:
        if not wait_for(make_menu_open, timeout=expected * random.uniform(0.4, 0.85), poll=(0.1, 0.2)):
            log_event('early_space')
            say('Pressing space a little early')
            press_space('early')
    limit = expected if by_time else expected + 3
    seen = wait_for(make_menu_open, timeout=limit - (time.time() - start), poll=(0.1, 0.2))
    _MAKE_MENU['seen' if seen else 'missed'] += 1
    if not seen and not by_time:
        log_event('make_menu_missed')
        say("Didn't see the make menu - pressing anyway")
    hwait(0.45, 0.4, lo=0.18, hi=2.5)                              # notice it
    (press or press_space)()
    return seen


class _Attention:
    """
    Switches between 'focused' (watching the game: quick reactions, often hovering the
    next target while waiting) and 'distracted' (watching something else: a few seconds
    late, mouse mostly left alone). Each phase lasts a few minutes, varied.
    """
    PHASE_MIN = {'focused': (2, 12, 4), 'distracted': (3, 25, 10)}   # (shortest, longest, typical) minutes

    def __init__(self):
        self.mode = random.choice(['focused', 'distracted'])
        self._new_phase(announce=False)

    def _new_phase(self, announce=True):
        lo, hi, typical = self.PHASE_MIN[self.mode]
        mins = human_wait(typical, 0.5, lo=lo, hi=hi, mood=False)
        self.until = time.time() + mins * 60
        if announce:
            say(f'Attention: {self.mode} for ~{mins:.0f} min')
        log_event('attention', round(mins, 1), self.mode)

    def state(self):
        if time.time() >= self.until:
            self.mode = 'distracted' if self.mode == 'focused' else 'focused'
            self._new_phase()
        return self.mode


ATTENTION = None


def attention():
    """Current attention: 'focused' or 'distracted' (created on first use)."""
    global ATTENTION
    if ATTENTION is None:
        ATTENTION = _Attention()
    return ATTENTION.state()


LAPSE_CHANCE = 0.12          # share of the moments to react to something that are missed for a while


def lapse(chance=LAPSE_CHANCE, typical=8, lo=3, hi=30, wait=time.sleep):
    """Now and then the mind wanders: wait some seconds (wait(seconds) replaces the plain
    sleep). Returns True if it did."""
    if random.random() >= chance:
        return False
    secs = human_wait(typical, 0.5, lo=lo, hi=hi)
    log_event('distracted', round(secs, 1))
    wait(secs)
    return True


# What the idle hand does while waiting, by attention. Overall this matches your
# recording: still in about half the waits, off the game window in about 1 in 10.
IDLE_MOODS = {
    'focused':    {'still': 30, 'fidget': 35, 'wander': 25, 'away': 10},
    'distracted': {'still': 50, 'fidget': 25, 'wander': 10, 'away': 15},
}
# Chance of pre-moving toward the next target, and when (early / mid / late in the wait).
PREMOVE_CHANCE = {'focused': 0.6, 'distracted': 0.15}
PREMOVE_TIMING = [25, 58, 17]                    # recording: early 25%, mid 58%, late 17%
HOVER_ONTO_CHANCE = {'focused': 0.7, 'distracted': 0.2}   # pre-move right onto the target vs near it
REFOCUS_CLICK_CHANCE = 0.4                       # after the other screen, click a blank inventory gap


# Raw and cooked food can look nearly the same: raw -> cooked salmon changes 10% of the slot by
# more than 40, raw -> cooked monkfish 1%. A slot where nothing happens stays exactly the same.
SLOT_CHANGE_SHARE = 0.03     # share of the slot's pixels that must change (3%)
SLOT_CHANGE_PIXEL = 20       # how much a pixel must change (0-255) to count
_slot_debug_saved = [0]


def slot_watch(slot):
    """
    Returns a check that becomes True once inventory `slot` clearly looks different.
    The game works through items in inventory order, so when the LAST slot of a batch
    changes (item used up, or turned into the product), the batch is finished.

    Made robust against false alarms and misses:
      - compares colour, not just brightness (raw -> cooked often keeps the brightness)
      - counts how many pixels clearly changed, instead of an average that a small
        change can't move much
      - ignores checks while the mouse is on or next to that slot (hover effects)
      - takes its 'before' picture only once the mouse is away from the slot
      - needs the change on two checks in a row
    """
    x1, x2, y1, y2 = inventory_spots[slot]
    box = (int(x1), int(y1), int(x2 - x1), int(y2 - y1))
    cx, cy = (x1 + x2) / 2, (y1 + y2) / 2
    state = {'before': None, 'streak': 0, 'last_share': 0.0}

    def grab():
        return np.array(pyautogui.screenshot(region=box).convert('RGB'), dtype=np.int16)

    def mouse_near():
        mx, my = pyautogui.position()
        return abs(mx - cx) < 45 and abs(my - cy) < 40

    def changed():
        if mouse_near():
            state['streak'] = 0
            return False
        now = grab()
        if state['before'] is None:
            state['before'] = now
            return False
        share = float((np.abs(now - state['before']).max(axis=2) > SLOT_CHANGE_PIXEL).mean())
        state['last_share'] = share
        state['streak'] = state['streak'] + 1 if share > SLOT_CHANGE_SHARE else 0
        if state['streak'] >= 2:
            if _slot_debug_saved[0] < 5:          # keep a few before/after pictures to check
                _slot_debug_saved[0] += 1
                os.makedirs('logs', exist_ok=True)
                stamp = time.strftime('%H%M%S')
                Image.fromarray(state['before'].astype(np.uint8)).resize((box[2] * 4, box[3] * 4)).save(
                    f'logs/slot{slot}_{stamp}_before.png')
                Image.fromarray(now.astype(np.uint8)).resize((box[2] * 4, box[3] * 4)).save(
                    f'logs/slot{slot}_{stamp}_after.png')
            log_event('slot_changed', round(share, 2), f'slot {slot}')
            return True
        return False

    say(f'Watching inventory slot {slot} for the batch to finish')
    changed()                                     # take the 'before' picture now if we can
    return changed


def inventory_pictures():
    """What every inventory slot looks like now, for changed_slots()."""
    img, left, top = _inventory_shot()
    mx, my = pyautogui.position()
    return img.astype(np.int16), left, top, int(mx) - left, int(my) - top


def inventory_counts(slots):
    """The numbers on the stacks in these inventory slots, {slot: number}. Slots without a readable,
    exact one are left out: a lone item, 100K or more, or the mouse pointer in front of it. On your
    screenshots the inventory is at one of two heights, 8 pixels apart."""
    import bank_counts
    now, left, top, px, py = inventory_pictures()
    found = {}
    for slot in slots:
        x1, y1, x2, y2 = bank_counts.text_box(inventory_spots[slot])
        for lower in (0, 8):
            a1, b1, a2, b2 = x1 - left, y1 - top + lower, x2 - left, y2 - top + lower
            if px - 2 < a2 and px + 16 > a1 and py - 2 < b2 and py + 24 > b1:
                continue                             # it could hide the last digits
            count = bank_counts.read_count(now[b1:b2, a1:a2])
            if count and count[0] and not count[1]:
                found[slot] = count[0]
                break
    return found


def changed_slots(before, now=None, pixel=SLOT_CHANGE_PIXEL, share=SLOT_CHANGE_SHARE):
    """Slots that look different from `before` (an inventory_pictures()). The mouse pointer
    shows in VM screenshots, so the spots under it (then and now) don't count."""
    now = now or inventory_pictures()
    img, left, top = before[:3]
    diff = np.abs(now[0] - img).max(axis=2) > pixel
    for px, py in (before[3:], now[3:]):
        diff[max(py - 2, 0):max(py + 24, 0), max(px - 2, 0):max(px + 16, 0)] = False
    return {i for i, (x1, x2, y1, y2) in enumerate(inventory_spots)
            if diff[int(y1) - top:int(y2) - top, int(x1) - left:int(x2) - left].mean() > share}


SAME_ITEM_PIXEL = 8          # like SLOT_CHANGE_PIXEL, for telling two items apart


def same_item(before, slot_a, now, slot_b):
    """True if slot_a of one inventory_pictures() holds the same item as slot_b of another (or the
    same) one. The game draws an item the same way in every slot: on your screenshots no pixel
    differs by more than 8 between slots with the same item. Logs and oak logs have the same shape
    and differ by 8 to 19 nearly everywhere, so SLOT_CHANGE_PIXEL would miss that."""
    crops = []
    for (img, left, top, px, py), slot in ((before, slot_a), (now, slot_b)):
        seen = np.ones(img.shape[:2], bool)
        seen[max(py - 2, 0):max(py + 24, 0), max(px - 2, 0):max(px + 16, 0)] = False      # the pointer
        x1, x2, y1, y2 = (int(v) for v in inventory_spots[slot])
        box = slice(y1 - top, y2 - top), slice(x1 - left, x2 - left)
        crops.append((img[box], seen[box]))
    (a, seen_a), (b, seen_b) = crops
    return bool((((np.abs(a - b).max(axis=2) > SAME_ITEM_PIXEL) & seen_a & seen_b).mean()) <= SLOT_CHANGE_SHARE)


def same_items(before, slots_a, now, slots_b):
    """The same for two groups of slots, one kind of item in each: what most of them say (RuneLite's
    text at the pointer can cover a few). A single slot each can be a stack: its number changes, so
    that can't be told and counts as the same."""
    if len(slots_a) == len(slots_b) == 1:
        return True
    pairs = list(zip(slots_a, slots_b))
    return 2 * sum(same_item(before, a, now, b) for a, b in pairs) >= len(pairs)


def item_runs(pictures, slots):
    """These inventory slots, split where the next item is a different one: [[1, 2, 3], [4, 5]].
    After a withdraw that's one run per bank slot, in the order they were clicked."""
    runs = []
    for slot in slots:
        if runs and same_item(pictures, runs[-1][-1], pictures, slot):
            runs[-1].append(slot)
        else:
            runs.append([slot])
    return runs


def started_watch(slots):
    """
    Returns a check that becomes True once ANY of `slots` clearly changes, i.e. the
    first items of the batch have been processed, so the action really started.
    Unlike slot_watch, slots under the mouse are NOT skipped: right after clicking, the
    mouse usually sits on exactly these slots, and missing a real start would make us
    redo (interrupt) an action that was working.
    """
    slots = set(slots)
    before = inventory_pictures()
    streak = [0]

    def changed():
        streak[0] = streak[0] + 1 if changed_slots(before) & slots else 0
        return streak[0] >= 2

    return changed


def inv_change_watch(slots, need='all'):
    """
    Returns a check for several inventory slots at once (one screenshot per check).
    need='all': True once EVERY slot has clearly changed (e.g. every salvage sorted,
    whatever order the game does them in). need='any': True once any slot changed.
    A slot counts as changed after two checks in a row show it; a changed slot stays
    changed. Slots under the mouse pointer are skipped (the VM screenshot shows the
    pointer). check.changed is the set of slots seen changing so far, check.last_change
    when the latest one was first seen, check.shares the last measured change per slot.
    """
    slots = list(dict.fromkeys(s_ for s_ in slots if 0 <= s_ < len(inventory_spots)))
    before, streak, changed = {}, {}, set()

    def near_pointer(slot):
        mx, my = pyautogui.position()
        x1, x2, y1, y2 = inventory_spots[slot]
        return abs(mx - (x1 + x2) / 2) < 45 and abs(my - (y1 + y2) / 2) < 40

    def check():
        if not slots:
            return need == 'all'
        img, left, top = _inventory_shot()
        for slot in slots:
            if slot in changed:
                continue
            if near_pointer(slot):
                streak[slot] = 0
                continue
            x1, x2, y1, y2 = inventory_spots[slot]
            now = img[int(y1) - top:int(y2) - top, int(x1) - left:int(x2) - left].astype(np.int16)
            if slot not in before:
                before[slot] = now
                continue
            share = float((np.abs(now - before[slot]).max(axis=2) > SLOT_CHANGE_PIXEL).mean())
            streak[slot] = streak.get(slot, 0) + 1 if share > SLOT_CHANGE_SHARE else 0
            check.shares[slot] = round(share, 3)
            if streak[slot] >= 2:
                changed.add(slot)
                check.last_change = time.time()
        return bool(changed) if need == 'any' else len(changed) == len(slots)

    check.changed = changed
    check.last_change = None
    check.shares = {}
    check.before = before
    check.slots = slots
    check()                                       # 'before' pictures
    return check


# ---------------------------------------------------------------- spellbook
# A spell you can cast right now is drawn in colour; without the runes (or on another
# spellbook) its icon is a dark shape or missing, so it doesn't match the picture.
SPELLBOOK_AREA = (620, 470, 816, 730)         # screen (left, top, right, bottom)


def spell_box(image, threshold=0.85):
    """Screen box (x1, x2, y1, y2) of a castable spell's icon, or None if it isn't showing."""
    if image not in _TEMPLATES:
        _TEMPLATES[image] = cv2.imread('images/' + image, cv2.IMREAD_GRAYSCALE)
    t = _TEMPLATES[image]
    if t is None:
        raise FileNotFoundError(f'Template not found: images/{image}')
    left, top, right, bottom = SPELLBOOK_AREA
    shot = pyautogui.screenshot(region=(left, top, right - left, bottom - top))
    gray = cv2.cvtColor(np.array(shot.convert('RGB')), cv2.COLOR_RGB2GRAY)
    _, best, _, (x, y) = cv2.minMaxLoc(cv2.matchTemplate(gray, t, cv2.TM_CCOEFF_NORMED))
    if best < threshold:
        return None
    return left + x, left + x + t.shape[1], top + y, top + y + t.shape[0]


def find_spell(image, tries=3):
    """Show the spellbook if it isn't already, and return the spell's box (or None).
    Your keybinds: F6 is the spellbook. If F6 alone didn't do it, F1 first, so F6 can't
    just close a spellbook that was already open."""
    left, top, right, bottom = SPELLBOOK_AREA
    x, y = pyautogui.position()
    if left - 10 <= x <= right + 10 and top - 10 <= y <= bottom + 10:   # the pointer may hide the icon
        human_move(random.uniform(160, 420), random.uniform(200, 460), .25, .6)
    for attempt in range(tries + 1):
        if wait_for(lambda: spell_box(image) is not None, timeout=1.2, poll=(0.15, 0.3)):
            return spell_box(image)
        if attempt == tries:
            return None
        say('Spell not showing - opening the spellbook')
        log_event('spellbook_hidden', attempt + 1)
        focus_game()
        if attempt:
            pyautogui.press('f1')
            time.sleep(human_wait(0.35, 0.35, lo=0.15, hi=1.0, mood=False))
        pyautogui.press('f6')
        time.sleep(human_wait(0.4, 0.3, lo=0.25, hi=1.0, mood=False))


def on_arceuus():
    """Show the spellbook and tell whether it is the Arceuus one (bank closed). Its home teleport
    needs no runes, so it's always in colour; the other spellbooks have a differently
    coloured one. Degrime counts too, in case a filter hides the teleports."""
    return find_spell('arceuus_home.png') is not None or spell_box('degrime.PNG') is not None


def cast_spell(image, label='spell'):
    """Click a spell once. Returns False if it isn't showing or can't be cast."""
    box = find_spell(image)
    if box is None:
        return False
    x1, x2, y1, y2 = box
    move_mouse(x1 + 5, x2 - 5, y1 + 5, y2 - 5, click=True)
    say(f'Cast {label}')
    log_event('cast', detail=label)
    return True


# ---------------------------------------------------------------- dropping
# Orders a person might drop a full inventory in (slot = row * 4 + column).
def _drop_orders():
    rows = [[r * 4 + c for c in range(4)] for r in range(7)]
    cols = [[r * 4 + c for r in range(7)] for c in range(4)]
    return {
        'rows':          [s_ for row in rows for s_ in row],
        'snake_rows':    [s_ for i, row in enumerate(rows) for s_ in (row if i % 2 == 0 else row[::-1])],
        'columns':       [s_ for col in cols for s_ in col],
        'snake_columns': [s_ for i, col in enumerate(cols) for s_ in (col if i % 2 == 0 else col[::-1])],
        'pairs':         [r * 4 + c for r in range(7) for c in (0, 1)] + [r * 4 + c for r in range(7) for c in (2, 3)],
    }


DROP_ORDERS = _drop_orders()
_DROP_BASE = {'rows': 1, 'snake_rows': 4, 'columns': 1, 'snake_columns': 9, 'pairs': 85}
_DROP_HABIT = random.choices(list(_DROP_BASE), weights=[w * random.uniform(0.6, 1.4) for w in _DROP_BASE.values()])[0]
DROP_SKIP_CHANCE = 0.015 * random.uniform(0.6, 1.4)   # skip a slot now and then; picked up after


def _click_pass(slots, order_name, give_up=None, skip_chance=DROP_SKIP_CHANCE, longest_pause=1.2):
    """Click each of `slots` once, quickly, in the given order. Returns how many were clicked.
    give_up(clicked so far), before each click: True ends the pass."""
    wanted = set(slots)
    order = [s_ for s_ in DROP_ORDERS[order_name] if s_ in wanted]
    clicked = 0
    for slot in order:
        if give_up is not None and give_up(clicked):
            break
        if random.random() < skip_chance:
            log_event('drop_skip', slot)
            continue
        x1, x2, y1, y2 = inventory_spots[slot]
        human_move(_gauss_in_range(x1, x2), _gauss_in_range(y1, y2), .08, .22)
        time.sleep(human_wait(0.035, 0.4, lo=0.01, hi=0.15, mood=False))   # settle
        _press()
        clicked += 1
        if random.random() < 0.04:                                       # tiny hesitation
            time.sleep(human_wait(0.35, 0.5, lo=0.15, hi=longest_pause, mood=False))
    return clicked


def _drop_pass(slots, order_name):
    """One shift-drop pass over `slots` in the given order. Returns how many were clicked."""
    pyautogui.keyDown('shift', _pause=False)
    try:
        time.sleep(human_wait(0.08, 0.4, lo=0.03, hi=0.3, mood=False))
        return _click_pass(slots, order_name)
    finally:
        time.sleep(human_wait(0.06, 0.4, lo=0.02, hi=0.2, mood=False))
        pyautogui.keyUp('shift', _pause=False)


def click_slots(slots, give_up=None):
    """Click every one of these inventory slots (grimy herbs), like dropping: the order is picked
    anew each time by the _DROP_BASE weights, so mostly pairs. No slot is skipped, and no pause is
    so long that the game starts cleaning by itself. The inventory must be showing."""
    order = random.choices(list(_DROP_BASE), weights=list(_DROP_BASE.values()))[0]
    log_event('click_slots', len(slots), order)
    return _click_pass(slots, order, give_up, skip_chance=0, longest_pause=0.6)


def drop_slots(slots):
    """Shift-drop just these slots (e.g. gems while mining), in this session's order."""
    if not slots or not ensure_inventory():
        return
    _drop_pass(slots, _DROP_HABIT)


def shift_drop(keep=()):
    """
    Drop everything in the inventory except the `keep` slots (needs the game's
    shift-click drop setting on). Uses this session's drop order most of the time,
    otherwise one picked by the _DROP_BASE weights. Afterwards it checks the inventory and
    drops anything that was skipped or missed, in the same order (up to 2 more passes).
    Returns the slots it couldn't drop.
    """
    keep = set(keep)
    if not ensure_inventory():
        say('Inventory is not showing - not dropping anything')
        log_event('drop_blocked')
        return [s_ for s_ in occupied_slots() if s_ not in keep]
    targets = [s_ for s_ in occupied_slots() if s_ not in keep]
    if not targets:
        return []
    order = _DROP_HABIT if random.random() < 0.8 else random.choices(list(_DROP_BASE), weights=list(_DROP_BASE.values()))[0]
    say(f'Dropping {len(targets)} items ({order.replace("_", " ")})')
    log_event('drop', len(targets), order)
    _drop_pass(targets, order)
    left = targets
    for _ in range(2):
        hwait(0.7, 0.3, lo=0.4, hi=1.6)                  # items vanish on the next tick
        if not ensure_inventory():
            return [s_ for s_ in targets]
        left = [s_ for s_ in occupied_slots() if s_ in set(targets)]
        if not left:
            return []
        say(f'{len(left)} item(s) still there - dropping them')
        log_event('drop_cleanup', len(left))
        _drop_pass(left, order)
    hwait(0.7, 0.3, lo=0.4, hi=1.6)
    return [s_ for s_ in occupied_slots() if s_ in set(targets)]


def _refocus_click():
    """Click a blank gap in the inventory, like clicking back into the game window."""
    slot = random.randrange(len(inventory_spots))
    gap = _gap_point(inventory_spots, slot, INV_GAP_X)
    if gap:
        human_move(*gap)
        human_click()
        log_event('refocus_click')


def _wait_once(seconds, done_check, drift_bgr, slack, watch_dialog):
    """One processing wait. Returns True if a level-up (or other dialog) interrupted it.

    What the idle hand does depends on attention (focused / distracted): stay still,
    fidget, wander over the game, or a short trip to the other screen; and, when
    drift_bgr is given, sometimes a pre-move toward the next target (early, mid-way or
    late in the wait). After a pre-move the hand rests near the target."""
    start = time.time()
    hit = {'dialog': False}

    def stop():
        # Ignore the first ~1.2s, so a dialog our own click is closing isn't counted
        if watch_dialog and time.time() - start > 1.2 and dialog_open():
            hit['dialog'] = True
            return True
        return done_check is not None and done_check()

    def finished():
        return hit['dialog'] or (done_check is not None and done_check())

    check = stop if (watch_dialog or done_check is not None) else None
    total = seconds * random.gauss(1.0, 0.04) + slack
    att = attention()
    moods = IDLE_MOODS[att]
    mood = random.choices(list(moods), weights=list(moods.values()))[0]
    premove = drift_bgr is not None and random.random() < PREMOVE_CHANCE[att]
    say(f'Processing ~{total:.0f}s ({att}, idle: {mood}' + (', will pre-move' if premove else '') + ')')

    def left():
        return max(0.0, total - (time.time() - start))

    if mood == 'away':
        # A short trip to the other screen somewhere in the wait (recording: ~20% of it)
        leave_at = total * random.uniform(0.05, 0.6)
        if idle_wait(leave_at, done_check=check, mode='still') and check is not None and finished():
            return hit['dialog']
        _move_off_client()
        log_event('away')
        stay = min(left(), max(2.0, total * human_wait(0.2, 0.4, lo=0.08, hi=0.5, mood=False)))
        if idle_wait(stay, done_check=check, mode='away') and check is not None and finished():
            return hit['dialog']
        # the inventory gaps are only blank with the inventory showing, not on a spellbook
        if random.random() < REFOCUS_CLICK_CHANCE and inventory_tab_open():
            _refocus_click()
        else:
            _wander()
        mood = 'fidget'

    if premove:
        when = random.choices([random.uniform(0.1, 0.35),     # early: start, then wait
                               random.uniform(0.4, 0.7),      # mid-way
                               random.uniform(0.75, 0.9)],    # near the end
                              weights=PREMOVE_TIMING)[0]
        pre_t = max(0.0, total * when - (time.time() - start))
        idle_wait(pre_t, done_check=check, mode=mood)
        if not finished():
            onto = drift_toward_color(drift_bgr, onto=random.random() < HOVER_ONTO_CHANCE[att])
            # hovering right on it: keep the hand still so it stays there; otherwise rest nearby
            near_mode = 'still' if (onto or mood == 'still') else 'fidget'
            idle_wait(left(), done_check=check, mode=near_mode)
    else:
        idle_wait(left(), done_check=check, mode=mood)
    return hit['dialog']


# ---------------------------------------------------------------- RuneLite skill box
# The Woodcutting / Fishing / Mining plugins draw a box top-left whose title is pure green
# (0,255,0) while you're gathering and pure red (255,0,0) ("NOT woodcutting") when you've
# stopped. Several boxes can stack, so the area is tall. Only text-shaped pixels count:
# a row of small letter-sized blobs, so a green or red highlight passing behind the boxes
# (an outline is one long thin blob) doesn't fool it.
SKILL_BOX_AREA = (5, 35, 205, 420)     # left, top, right, bottom (screen)


def _title_rows(mask):
    """How many rows of letter-shaped blobs (a title) are in a True/False mask."""
    n, _, stats, cents = cv2.connectedComponentsWithStats(mask.astype(np.uint8), connectivity=8)
    letters = [(cents[i][1], stats[i][0], stats[i][0] + stats[i][2])
               for i in range(1, n)
               if 4 <= stats[i][3] <= 13 and stats[i][2] <= 12 and stats[i][4] >= 3]
    letters.sort()
    rows, i = 0, 0
    while i < len(letters):
        j = i
        while j + 1 < len(letters) and letters[j + 1][0] - letters[i][0] <= 4:
            j += 1
        group = letters[i:j + 1]
        if len(group) >= 4 and max(g[2] for g in group) - min(g[1] for g in group) >= 20:
            rows += 1
        i = j + 1
    return rows


def skill_box_state():
    """'active' if any skill box title is green, 'idle' if titles are only red,
    None if no box is showing (plugin off, or timed out)."""
    left, top, right, bottom = SKILL_BOX_AREA
    px = np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB'))
    r, g, b = px[..., 0], px[..., 1], px[..., 2]
    if _title_rows((r == 0) & (g == 255) & (b == 0)):
        return 'active'
    if _title_rows((r == 255) & (g == 0) & (b == 0)):
        return 'idle'
    return None


def _item_template(name):
    """An item image in colour, cut to the item's black outline. The spare background around
    the item doesn't match every slot, and it made the image too wide for the edge slots.
    Loaded in colour because IMREAD_GRAYSCALE applies the gamma stored in some PNGs, which
    made a sapphire's grey too different from the screenshot's to match."""
    key = ('item', name)
    if key not in _TEMPLATES:
        t = cv2.imread('images/' + name, cv2.IMREAD_COLOR)
        if t is not None:
            ys, xs = np.where(t.max(axis=2) < 25)
            if len(xs):
                t = t[ys.min():ys.max() + 1, xs.min():xs.max() + 1]
        _TEMPLATES[key] = t
    return _TEMPLATES[key]


def find_item_slots(template_names, threshold=0.8):
    """Inventory slots showing any of the given item images (e.g. uncut gems)."""
    img, left, top = _inventory_shot(pad=16)      # items reach past the slot edges
    bgr = cv2.cvtColor(img.astype(np.uint8), cv2.COLOR_RGB2BGR)
    found = set()
    for name in template_names:
        t = _item_template(name)
        if t is None or bgr.shape[0] < t.shape[0] or bgr.shape[1] < t.shape[1]:
            continue
        res = cv2.matchTemplate(bgr, t, cv2.TM_CCOEFF_NORMED)
        for y, x in zip(*np.where(res >= threshold)):
            cx, cy = x + left + t.shape[1] / 2, y + top + t.shape[0] / 2
            for i, (x1, x2, y1, y2) in enumerate(inventory_spots):
                if x1 - 6 <= cx <= x2 + 6 and y1 - 6 <= cy <= y2 + 6:
                    found.add(i)
    return sorted(found)


def _wait_until_quiet(action_secs, max_wait=60):
    """Wait until no inventory slot changes for about 1.5 actions. Returns how many
    times it caught the inventory still changing (0 = it really was finished)."""
    still_going = 0
    end = time.time() + max_wait
    while time.time() < end:
        watch = inv_change_watch(occupied_slots(), 'any')
        if not idle_wait(action_secs * 1.5 + 0.6, done_check=watch, poll=(0.25, 0.45), mode='still'):
            break                                    # quiet: really finished
        still_going += 1
        if still_going == 1:
            say('Inventory is still changing - not finished yet, waiting')
            log_event('finish_not_quiet')
    return still_going


def _resume(resume, action_secs):
    """Go on after an interruption, and check that something is being made again. False if not."""
    for attempt in range(3):
        if attempt:
            say('Not going on yet - trying again')
            log_event('resume_retry', attempt)
            clear_dialog()
        resume()
        if not action_secs:
            return True
        going = started_watch(occupied_slots())
        if idle_wait(action_secs * 2 + 2.5, done_check=going, mode='still'):
            return True
    say('Could not get it going again - moving on')
    log_event('resume_gave_up')
    clear_selection()
    return False


def _stopped_meanwhile(time_is_up, logged_out, action_secs, left):
    """Back from a break during a batch: did it stop with items left to make?"""
    ensure_inventory()
    if logged_out or dialog_open():
        return True                                  # the caller finds out how many are left
    if not time_is_up or left is None or not action_secs:
        return False                                 # still running, or can't tell
    _wait_until_quiet(action_secs)                   # perhaps it is on its last items
    return bool(left())


def wait_processing(expected, done_check=None, drift_bgr=None, slack=1.5,
                    resume=None, max_resumes=8, finish_slot=None,
                    start_slots=None, restart=None, action_secs=None, start_watch=None,
                    confirm_quiet=True, left=None, on_start=None):
    """
    Wait out a processing action like a person: jittered length, idle fidgets,
    optional drift toward drift_bgr near the end, and an occasional distracted pause.
    expected is in seconds. done_check (optional) ends the wait early.

    resume (optional): a function that restarts the action. If given, a level-up
    'Click here to continue' box is watched for; when it appears, we react like a
    person, clear it, call resume(), and wait only for what was left. With action_secs we
    also check that it really goes on, and call resume() again if not.
    left (optional): how many actions are still to do, going by the inventory (None = can't
    tell). Without it the time that has passed decides what's left.

    finish_slot (optional): the inventory slot that is processed LAST. Once it changes,
    the batch is done and we move on (the timer becomes just a backstop).

    start_slots + restart + action_secs (optional): slots that change with the FIRST
    action. If none of them changes within about two actions' time, nothing is being made
    (e.g. a click didn't register), so we redo the action with restart(), like a person
    noticing nothing happened. Up to 2 redos; then returns 'not_started' right away.
    The other items are watched too: after a redo the first ones may be done already.
    start_watch (optional): makes the start check instead of started_watch(start_slots).
    confirm_quiet: when the batch looks finished early, first make sure the inventory has
    stopped changing (nothing processed for ~1.5 actions) before moving on, so a wrong
    'finished' reading can't send us to the bank in the middle of a batch.
    on_start (optional): called once the batch is running. It may take a break, returning True
    if it did: afterwards we look how far the batch got, and call resume() if it stopped.
    Otherwise returns 'done'.
    """
    if finish_slot is not None:
        slot_done = slot_watch(finish_slot)
        if done_check is None:
            done_check = slot_done
        else:
            other = done_check
            done_check = lambda: other() or slot_done()
    remaining = expected
    if start_slots and restart is not None and action_secs:
        at_first = inventory_pictures()
        for attempt in range(3):
            started = (start_watch(start_slots) if start_watch
                       else started_watch(set(start_slots) | set(occupied_slots())))
            t0 = time.time()
            if idle_wait(action_secs * 2 + 2.5, done_check=started, mode='still'):
                remaining = max(0.0, remaining - (time.time() - t0))
                break
            made = changed_slots(at_first)
            if attempt == 2 and start_watch is None and len(made) > 2:   # 1-2: a selected item
                say(f'It stopped, but {len(made)} items did get made - moving on')
                log_event('restart_partly', len(made))
                clear_selection()
                return 'done'
            if attempt == 2:
                clear_dialog()
                say('Still nothing being made after 2 redos - giving up on this batch')
                log_event('restart_gave_up')
                clear_selection()
                return 'not_started'
            say('Nothing is being made - redoing it')
            log_event('restart', attempt + 1)
            hwait(0.8, 0.5, lo=0.3, hi=3.0)                      # "huh, it didn't start"
            clear_dialog()
            restart()
    stopped = False
    if on_start is not None:
        start, logins = time.time(), MAKE_MEMORY[0]
        if on_start():
            if not in_game():
                return 'done'                        # callers check for a logout themselves
            running_for = time.time() - start
            batch_secs = remaining
            if resume is not None:
                stopped = _stopped_meanwhile(running_for >= remaining, MAKE_MEMORY[0] != logins,
                                             action_secs, left)
            if MAKE_MEMORY[0] == logins:             # logging out stops the batch right away
                remaining = max(0.0, remaining - running_for)
                to_do = left() if stopped and left is not None and action_secs else None
                if to_do is not None:                # a level-up stopped it early
                    batch_secs -= to_do * action_secs
                log_event('batch_ran', round(max(0.0, min(batch_secs, running_for)), 1))   # so not all idle
    resumes = 0
    while True:
        start = time.time()
        interrupted = stopped or _wait_once(remaining, done_check, drift_bgr, slack,
                                            watch_dialog=resume is not None)
        stopped = False
        if not interrupted:
            break
        remaining = max(0.0, remaining - (time.time() - start))
        hwait(1.3, 0.5, lo=0.5, hi=6)                # notice it and read the message
        clear_dialog()
        to_do = left() if left is not None else None
        if to_do is not None and action_secs:
            remaining = to_do * action_secs
        if to_do == 0 or (to_do is None and remaining < 1.5):
            log_event('interrupted', round(remaining, 1), 'almost done, not resuming')
            break                                    # it was the last item anyway
        if resumes >= max_resumes:
            log_event('interrupted', round(remaining, 1), 'too many resumes, moving on')
            print('Interrupted too many times this batch, moving on')
            break
        resumes += 1
        say('It stopped (a level-up, another message or a logout), '
            + (f'{to_do} left to make' if to_do is not None else f'about {remaining:.0f}s left') + ' - going on')
        log_event('interrupted', round(remaining, 1), f'resume {resumes}')
        if not _resume(resume, action_secs):
            break

    if done_check is not None and done_check():
        if confirm_quiet and action_secs:
            _wait_until_quiet(action_secs)
        log_event('finished_early')
        say('Batch finished early (the inventory shows it is done)')
    if lapse(typical=6, hi=20):
        pass
    elif attention() == 'focused':
        hwait(0.45, 0.4, lo=0.2, hi=1.5)             # watching: react quickly
    else:
        hwait(2.5, 0.5, lo=1.0, hi=8.0)              # watching something else: a few seconds late
    return 'done'


# =====================================================================
#  SESSION LOG
#  One CSV per run in logs/, plus a summary printed when the run ends.
# =====================================================================

class SessionLog:
    FIELDS = ['time', 'elapsed_min', 'script', 'trip', 'event', 'value', 'detail']

    def __init__(self, script, folder='logs'):
        os.makedirs(folder, exist_ok=True)
        self.path = os.path.join(folder, f"{script}_{time.strftime('%Y-%m-%d_%H%M%S')}.csv")
        self.script = script
        self.start = time.time()
        self.trip = 0
        self.trip_start = None
        self.trip_breaks = 0.0       # seconds of this trip spent on breaks
        self.trip_times = []
        self.counts = collections.Counter()
        self.totals = collections.Counter()
        self._file = open(self.path, 'w', newline='', encoding='utf-8')
        self._writer = csv.DictWriter(self._file, fieldnames=self.FIELDS)
        self._writer.writeheader()
        self.stop = None             # picture and last lines of an unexpected stop
        self.reporter = None         # sends this run to the dashboard, if this VM is set up for it
        print(f'Session log: {self.path}')

    def event(self, event, value='', detail=''):
        if self._file.closed:
            return
        self._writer.writerow({
            'time': time.strftime('%H:%M:%S'),
            'elapsed_min': round((time.time() - self.start) / 60, 2),
            'script': self.script,
            'trip': self.trip,
            'event': event,
            'value': value,
            'detail': detail,
        })
        self._file.flush()  # so the file is complete even if the script crashes
        if self.reporter:
            self.reporter.event(event, value)
        if event in ('short_break', 'long_break'):
            self.trip_breaks += value
        self.counts[(event, detail)] += 1
        if isinstance(value, (int, float)) and not isinstance(value, bool):
            self.totals[event] += value

    def start_trip(self):
        self.trip += 1
        self.trip_start = time.time()
        self.trip_breaks = 0.0
        self.event('trip_start')
        say(f'--- Trip {self.trip} ---')

    def end_trip(self):
        if self.trip_start is None:
            return
        secs = max(0.0, time.time() - self.trip_start - self.trip_breaks)
        self.trip_times.append(secs)
        self.event('trip_end', round(secs, 1))
        self.trip_start = None
        say(f'Trip {self.trip} done in {secs:.0f}s')

    def close(self, reason='finished'):
        if self._file.closed:
            return
        picture_of_stop(reason)      # if the script didn't already, before logging out
        self.event('stop', detail=reason)
        self._file.close()
        self.print_summary(reason)
        if self.reporter:
            self.reporter.finish(reason, self.stop)

    def print_summary(self, reason):
        runtime = (time.time() - self.start) / 60
        c = self.counts
        lines = [
            '=' * 44,
            f'Session summary ({self.script}) - stopped: {reason}',
            f'Runtime: {runtime:.1f} min, trips completed: {len(self.trip_times)}',
        ]
        if self.trip_times:
            t = sorted(self.trip_times)
            lines.append(f'Trip time: avg {sum(t) / len(t):.1f}s, min {t[0]:.1f}s, max {t[-1]:.1f}s')
        places = collections.Counter()
        for (event, place), n in c.items():
            if event in ('short_break', 'long_break'):
                places[event] += n
                places[place] += n
        lines.append(f"Short breaks: {places['short_break']} ({self.totals['short_break'] / 60:.1f} min total)")
        if c[('pause', '')]:
            lines.append(f"Paused by you: {c[('pause', '')]} times ({self.totals['resume'] / 60:.1f} min total)")
        lines.append(f"Long breaks: {places['long_break']} ({self.totals['long_break'] / 60:.1f} min total)")
        if any(places[place] for place in BREAK_PLACES):
            lines.append('Breaks taken at: ' + ', '.join(f'{place} {places[place]}' for place in BREAK_PLACES))
        lines.append(f"Distracted pauses: {c[('distracted', '')]}, drifts toward target: {c[('drift', '')]}, "
                     f"trips to other screen: {c[('away', '')]}")
        afk = sum(n for (event, _), n in c.items() if event == 'afk')
        if afk:
            lines.append(f"AFK moments: {afk} ({self.totals['afk'] / 60:.1f} min total)")
        multi = sum(n for (event, _), n in c.items() if event == 'multi_click')
        misses = sum(n for (event, _), n in c.items() if event in ('misclick', 'near_miss'))
        spaces = sum(n for (event, _), n in c.items() if event == 'multi_space')
        redos = sum(n for (event, _), n in c.items() if event == 'restart')
        if redos:
            lines.append(f"Actions redone because nothing started (missed click etc.): {redos}")
        fixes = sum(n for (e, _), n in c.items() if e in ('select_retry', 'use_retry', 'clear_selection'))
        if fixes:
            lines.append(f"Clicks that didn't take and were fixed (selection checks): {fixes}")
        reopened = sum(n for (event, _), n in c.items() if event == 'reopen_bank')
        lines.append(f"Batches finished early (inventory showed it was done): {c[('finished_early', '')]}"
                     + (f", bank reopened after an unnoticed miss: {reopened}" if reopened else ''))
        lines.append(f"Multi-clicks: {multi}, multi-space presses: {spaces}, "
                     f"misclicks/near-misses corrected: {misses}")
        resumed = sum(n for (event, detail), n in c.items()
                      if event == 'interrupted' and detail.startswith('resume'))
        if resumed:
            lines.append(f"Level-up interruptions resumed: {resumed}")
        if c[('close_bank', 'escape')] or c[('close_bank', 'x')]:
            lines.append(f"Bank closed with Escape: {c[('close_bank', 'escape')]}, X button: {c[('close_bank', 'x')]}")
        hops = sum(n for (e, _), n in c.items() if e == 'hop')
        if hops:
            found = sum(n for (e, _), n in c.items() if e in ('wreck_found', 'resource_found'))
            lines.append(f"World hops: {hops}, found something right after a hop: {found}")
        sorts = sum(n for (e, _), n in c.items() if e == 'sort')
        if sorts:
            lines.append(f"Inventories sorted: {sorts} ({self.totals['sort']} salvage), "
                         f"items dropped: {self.totals['drop']}, missed drops picked up after: "
                         f"{self.totals['drop_cleanup']}")
        reclicks = sum(n for (e, _), n in c.items() if e == 'hook_reclick')
        if reclicks:
            lines.append(f"Hook clicked again after salvaging stalled: {reclicks}")
        ge_visits = sum(n for (event, _), n in c.items() if event == 'ge_visit')
        if ge_visits:
            lines.append(f"Grand Exchange checks during breaks: {ge_visits}")
        if c[('safety_tile_missing', '')]:
            lines.append("Safety tile went missing - check where your character is!")
        if c[('deposit_retry', '')] or sum(n for (e, _), n in c.items() if e == 'deposit_retry'):
            lines.append(f"Deposit-all clicked again (inventory wasn't empty): "
                         f"{sum(n for (e, _), n in c.items() if e == 'deposit_retry')}")
        if any(e == 'out_of_materials' for (e, _) in c):
            lines.append("Stopped: withdraw came up empty/short (see the screenshot in logs)")
        bank_failed = sum(n for (e, _), n in c.items() if e == 'bank_failed')
        if bank_failed:
            lines.append(f"Bank failed to open: {bank_failed} times (screenshots in logs)")
        disagree = sum(n for (e, _), n in c.items() if e == 'bank_check_disagree')
        if disagree:
            lines.append(f"Bank was open but the usual check missed it: {disagree} times")
        lines.append(f'Log file: {self.path}')
        lines.append('=' * 44)
        print('\n'.join(lines))


LOG = None

# Reasons to stop that need no picture; anything else is unexpected
EXPECTED_STOPS = run_report.EXPECTED_STOPS


def picture_of_stop(reason):
    """Call when a run ends, before logging out: an unexpected stop goes to the dashboard with a
    picture of the game and the last status lines. Once per run, and only if this VM is linked.
    The picture isn't kept here; the dashboard throws it away after a while."""
    end_run.stopping()
    if LOG is None or LOG.reporter is None or LOG.stop or reason.startswith(EXPECTED_STOPS):
        return
    try:
        lines = list(RECENT_LINES)
        if sys.exc_info()[1] is not None:
            lines += ''.join(traceback.format_exception(*sys.exc_info())).strip().splitlines()[-6:]
        LOG.stop = {'lines': lines, 'picture': None}
        saved = re.findall(r'logs[/\\]screen_\S+?\.png', reason)     # taken when it went wrong
        shot = cv2.imread(saved[-1]) if saved else None
        if shot is None:
            shot = cv2.cvtColor(np.array(pyautogui.screenshot(region=(0, 0, 865, 830)).convert('RGB')),
                                cv2.COLOR_RGB2BGR)
        ok, jpeg = cv2.imencode('.jpg', shot, [cv2.IMWRITE_JPEG_QUALITY, 60])
        if ok:
            LOG.stop['picture'] = base64.b64encode(jpeg.tobytes()).decode()
    except Exception as error:
        print(f'No picture of this stop for the dashboard: {error!r}')


def start_session_log(script):
    """Call once at the start of a script. Everything after this gets logged."""
    global LOG
    problem = blackout_problem()
    if problem:                                  # nothing touched: you may be playing yourself
        sys.exit(f'Not starting: {problem}.\n'
                 'For an account it should not apply to: python blackout.py exempt NAME\n'
                 'For this one time: set OSRS_IGNORE_BLACKOUT=1')
    run_report.drop_old_logs()
    LOG = SessionLog(script)
    remember_account_in_game()                   # already in the game: send the name from the start
    LOG.reporter = run_report.start(
        os.path.splitext(os.path.basename(LOG.path))[0], script,
        account=lambda: os.environ.get('OSRS_ACCOUNT') or SEEN_ACCOUNT[0],
        online=lambda: game_state() in ('in_game', 'logout_panel', 'unknown'),
        progress=lambda: PROGRESS.snapshot(60 * real_minutes_left()),
        skills=lambda: SEEN_SKILLS[0])
    if LOG.reporter:
        PROGRESS.tell = LOG.reporter.wake.set
    if os.environ.get('OSRS_ACCOUNT'):
        log_event('account', detail=os.environ['OSRS_ACCOUNT'])
    start_pause_hotkey()
    return LOG


# ---------------------------------------------------------------- pause / take over
# Ctrl+Shift+P asks the script to pause at its next safe point (between trips /
# inventories, or while it's just waiting), so you can take over - trade items, move
# things - without killing the run. Ctrl+Shift+P again resumes. Pressed before the
# pause starts, it cancels the request. Paused time doesn't count toward the run time.
PAUSE_HOTKEY = '<ctrl>+<shift>+p'
_PAUSE = {'state': 'running'}           # running / requested / paused


def _toggle_pause():
    if _PAUSE['state'] == 'running':
        _PAUSE['state'] = 'requested'
        print(f"[{time.strftime('%H:%M:%S')}] Pause requested - pausing at the next safe point "
              f"(Ctrl+Shift+P again to cancel)", flush=True)
    elif _PAUSE['state'] == 'requested':
        _PAUSE['state'] = 'running'
        print(f"[{time.strftime('%H:%M:%S')}] Pause cancelled", flush=True)
    else:
        _PAUSE['state'] = 'running'          # pause_point() sees this and carries on


def start_pause_hotkey():
    try:
        from pynput import keyboard
        listener = keyboard.GlobalHotKeys({PAUSE_HOTKEY: _toggle_pause})
        listener.daemon = True
        listener.start()
        print('Pause / take over: Ctrl+Shift+P (again to resume)')
    except Exception as error:
        print(f'Pause hotkey not available ({error!r}) - pip install pynput to enable it')


def pause_requested():
    return _PAUSE['state'] == 'requested'


def pause_point():
    """Call at safe points. If a pause was asked for, wait here until resumed.
    Returns the seconds spent paused (0 if no pause)."""
    if _PAUSE['state'] != 'requested':
        return 0.0
    _PAUSE['state'] = 'paused'
    try:
        pyautogui.keyUp('shift')                    # never leave a key held for you
    except Exception:
        pass
    say('PAUSED - the game is yours. Press Ctrl+Shift+P to resume.')
    log_event('pause')
    try:
        import winsound
        winsound.MessageBeep()
    except Exception:
        pass
    started = time.time()
    while _PAUSE['state'] == 'paused':
        time.sleep(0.3)
    paused = time.time() - started
    say(f'Resuming after {paused / 60:.1f} min - taking a fresh look first')
    log_event('resume', round(paused))
    PROGRESS.was_away(paused)
    global START_TAB
    START_TAB = SET_TAB                            # you may have changed bank tabs
    NEED_WITHDRAW_X[0] = True                      # ...or the Withdraw-X amount
    MAKE_MEMORY[0] += 1                            # ...or made something else
    focus_game()
    hwait(1.0, 0.4, lo=0.4, hi=2.5)
    return paused


VERBOSE = True   # status lines while the script runs; set False for a quiet console
RECENT_LINES = collections.deque(maxlen=15)     # the last ones, for picture_of_stop()


def say(msg):
    """One timestamped status line, e.g. [13:27:05] Bank open."""
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    RECENT_LINES.append(line)
    if VERBOSE:
        print(line)


# How some logged events show up in the console (others are printed where they happen)
_EVENT_TEXT = {
    'misclick':            lambda v, d: f'  misclick: {d} - correcting',
    'near_miss':           lambda v, d: f'  overshot {d.split(" (")[0]} - correcting',
    'drift':               lambda v, d: ('  hovering the next target' if d == 'onto'
                                         else '  pre-moving toward the next target'),
    'away':                lambda v, d: '  mouse to the other screen',
    'distracted':          lambda v, d: f'  distracted pause {v}s',
    'bank_failed':         lambda v, d: 'Bank did not open',
    'safety_tile_missing': lambda v, d: 'Safety tile NOT found',
}


def log_event(event, value='', detail=''):
    """Safe to call anywhere; records to the session log (if started) and prints a
    status line for the events in _EVENT_TEXT."""
    if LOG is not None:
        LOG.event(event, value, detail)
    if event in _EVENT_TEXT:
        say(_EVENT_TEXT[event](value, detail))
