"""
Account rotation: keep 2-3 RuneLite clients open (one per account, from the Jagex
launcher) and let them take turns. Only one is ever logged in.

    python rotate.py setup    # once per account: name its client window; then make a rotation
    python rotate.py          # run the rotation that is on
    python rotate.py list     # the rotations saved on this VM
    python rotate.py new      # make another one (no setup needed): a script + preset per account
    python rotate.py use NAME    # switch to another one
    python rotate.py reset    # let accounts that stopped early today play again
    python rotate.py reset all   # ...and also forget today's hours

Each session: bring that account's client to the front (others minimized), run its
script with its preset (no settings window), the script logs in, plays its session and
logs out, then the next account in a fixed order. Clients are told apart by the account
name on the welcome screen ("Play Now / <name>").

Per account per day: at most DAILY_HOURS online (breaks included; the scripts' own
real-time cap is lowered to what's left). An account whose session ends with a problem
(not "run time reached" and the like) sits out the rest of the day.
A day runs from the end of one blackout to the end of the next (blackout.py), not from midnight.

You can save several rotations, for example one where everybody does gem crab and one with
routines at a bank. One of them is on. Each says which accounts take part, in which order, with
which script and preset. The dashboard on the main PC makes, edits and switches them too. A
switch counts from the next turn. Today's hours belong to the account, whatever rotation is on.

From the dashboard you can also switch an account's script and preset, let one that
sits out play again, and hold an account: when its turn comes its client is brought to the
front and the whole rotation waits (accounts on one VM share the mouse) while you move or
resupply it. It goes on when you untick Hold, or press Enter in this window.
End run stops the account that is playing now and logs it out; the next account follows.
A trade asked for on the dashboard (supply_trade.py) comes between two runs, or while an account is
on hold.
Script and preset changes count from the account's next turn and stay in the rotation that is
on; edits to rotation.json count too. In that file "accounts" is the rotation that is on, and
"others" has the rest.
What the scripts print shows up in this window, and on the dashboard under Show log.
Today's hours are saved every minute, so you can stop this at any time, for example to update.
Files (not in git, they're per VM): rotation.json, rotation_state.json, accounts/*.png
"""
import collections
import csv
import datetime
import glob
import http.client
import json
import os
import random
import shutil
import subprocess
import sys
import threading
import time
import traceback

import cv2
import numpy as np
import pyautogui
import win32con
import win32gui

import blackout
import end_run
import rotation_link
import run_report
import shared_presets

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, 'rotation.json')
STATE = os.path.join(HERE, 'rotation_state.json')
ACCOUNTS_DIR = os.path.join(HERE, 'accounts')
LOG_DIR = os.path.join(HERE, 'logs')
NAME_AREA = (312, 296, 520, 318)        # the account name under "Play Now" (screen coords)
GAME_SIZE = (865, 830)                  # of the client, at the top left of the screen
NAME_MATCH = 0.9                        # same name ~1.0, different names <= 0.3 (measured)
DAILY_HOURS = 7                         # unless rotation.json has its own number
OLD_DAILY_HOURS = 10                    # setup used to save this one as a number: still the default
SAVE_HOURS_EVERY = 60                   # seconds; stopping the rotation loses at most this much
GAP_SECONDS = (20, 90)                  # short pause between sessions
SCRIPTS = {                             # script -> its presets file
    'AIO_Crafting.py': 'presets.json',
    'AIO_Processing.py': 'processing_presets.json',
    'salvaging.py': 'salvaging_presets.json',
    'AIO_Gathering.py': 'gathering_presets.json',
    'gotr.py': 'gotr_presets.json',
    'herb_clean.py': 'herb_clean_presets.json',
    'AIO_Magic.py': 'alch_presets.json',
    'routine.py': 'routine_presets.json',
    'AIO_Combat.py': 'combat_presets.json',
    'AIO_Agility.py': 'agility_presets.json',
    'gem_crab.py': 'gem_crab_presets.json',
    'fruit_basket.py': 'fruit_basket_presets.json',
}
RENAMED = {'alch.py': 'AIO_Magic.py'}    # old names still in a rotation.json or coming from the dashboard
NAME_LENGTH = 60
FIRST_NAME = 'My rotation'               # a rotation made before they had names
FILES = threading.RLock()                # rotation.json and rotation_state.json: one change at a time
MIN_SESSION = 15                        # minutes: don't log in for less before the blackout
TRADE_MINUTES = 45                      # a trade that takes longer hangs: it is stopped
BLACKOUT_KILL = 5                       # minutes before it: a script still running is stopped
GOOD_ENDINGS = run_report.EXPECTED_STOPS
MISSING_TRIES = 3                       # no window for an account this many times: done for today
MISSING_WAIT = 20 * 60                  # seconds before looking for its window again
END_PATIENCE = 120                      # seconds a script gets to log out and end after End run
SILENT_MINUTES = 60                     # a script that logs nothing for this long hangs: it is stopped
SILENT_EVERY = 60                       # seconds between looks at that
ERROR_WAITS = (1, 5, 15, 30)            # minutes before going on after an error in the rotation itself
WHY_FILE = os.path.join(HERE, 'logs', 'cannot_start.txt')      # a script says there why it can't start
LOGOUT_WAITS = (0, 30, 60, 120)         # seconds before each try to log out after a session


def say(text):
    print(f"[{time.strftime('%H:%M:%S')}] [rotation] {text}", flush=True)


def rotation_log(event, account='', detail=''):
    os.makedirs(LOG_DIR, exist_ok=True)
    path = os.path.join(LOG_DIR, f"rotation_{datetime.date.today().isoformat()}.csv")
    with open(path, 'a', newline='') as f:
        csv.writer(f).writerow([time.strftime('%H:%M:%S'), event, account, detail])


# ------------------------------------------------------------------ windows
def runelite_windows():
    """Top-level RuneLite client windows (not the launcher)."""
    found = []

    def handler(h, _):
        title = win32gui.GetWindowText(h)
        if win32gui.IsWindowVisible(h) and title.startswith('RuneLite') and 'Launcher' not in title:
            found.append(h)
    win32gui.EnumWindows(handler, None)
    return sorted(found)


def bring_to_front(hwnd, others=()):
    """Show this client at 0,0 (the size the scripts use) and minimize the others."""
    for h in others:
        if h != hwnd and win32gui.IsWindow(h):
            win32gui.ShowWindow(h, win32con.SW_MINIMIZE)
    win32gui.ShowWindow(hwnd, win32con.SW_RESTORE)
    win32gui.MoveWindow(hwnd, 0, 0, *GAME_SIZE, True)
    try:
        pyautogui.press('alt')                  # lets Windows hand focus to another window
        win32gui.SetForegroundWindow(hwnd)
    except Exception:
        pass
    time.sleep(1.5)                             # let it redraw


def console_beside_game():
    """Every session brings the game to the front at the top left of the screen. Put the window
    this runs in next to it, or the game covers what the scripts print. Only when it is a window
    of its own (not PyCharm) and there is room."""
    if os.name != 'nt':
        return
    try:
        import ctypes
        user32 = ctypes.windll.user32
        h = ctypes.windll.kernel32.GetConsoleWindow()
        h = user32.GetAncestor(h, 3) or h           # 3: its owner, the real window of Windows Terminal
        if not h or not win32gui.IsWindowVisible(h) or win32gui.IsIconic(h):
            return
        left, top, right, bottom = win32gui.GetWindowRect(h)
        room = user32.GetSystemMetrics(0) - GAME_SIZE[0]
        if room >= 300 and left < GAME_SIZE[0] and top < GAME_SIZE[1]:
            win32gui.MoveWindow(h, GAME_SIZE[0], max(0, top), min(right - left, room), bottom - top, True)
    except Exception as error:
        say(f"Couldn't move this window next to the game: {error!r}")


def read_name_area():
    left, top, right, bottom = NAME_AREA
    shot = pyautogui.screenshot(region=(left, top, right - left, bottom - top))
    return cv2.cvtColor(np.array(shot.convert('RGB')), cv2.COLOR_RGB2GRAY)


def which_account(names):
    """Name of the account on the welcome screen in front, or None."""
    crop = read_name_area()
    best, best_score = None, 0.0
    for name in names:
        t = cv2.imread(os.path.join(ACCOUNTS_DIR, f'{name}.png'), cv2.IMREAD_GRAYSCALE)
        if t is None or t.shape != crop.shape:
            continue
        score = float(cv2.matchTemplate(crop, t, cv2.TM_CCOEFF_NORMED)[0][0])
        if score > best_score:
            best, best_score = name, score
    return best if best_score >= NAME_MATCH else None


def to_login_screen(hwnd):
    """Make sure this client is logged out, on the 'Play Now + account name' screen
    (game_state calls that 'login'; its 'welcome' is the CLICK HERE TO PLAY screen you
    get after logging in). Returns the state."""
    import functions2 as f2
    f2.CLIENT_HWND = hwnd
    state = f2.game_state()
    if state == 'welcome':                       # logged in, not entered yet: enter, then log out
        f2.move_mouse(*f2.CLICK_TO_PLAY_SPOT, click=True)
        f2.wait_for(f2.in_game, timeout=10, poll=(0.5, 1.0))
        state = f2.game_state()
    if state in ('in_game', 'logout_panel'):
        say('This client is logged in - logging it out first')
        f2.logout()
        state = f2.game_state()
    return state


def logged_out(hwnd):
    """After a session: make sure this account is offline before another one logs in."""
    for wait in LOGOUT_WAITS:
        time.sleep(wait)
        if not win32gui.IsWindow(hwnd):
            return True                          # the client is closed
        if to_login_screen(hwnd) not in ('in_game', 'logout_panel', 'welcome'):
            return True
        say('Still logged in - trying to log out again')
    return False


def identify(names):
    """{account name: window} for every open client showing a known name."""
    mapping = {}
    windows = runelite_windows()
    for h in windows:
        bring_to_front(h, windows)
        to_login_screen(h)
        name = which_account(names)
        if name:
            mapping[name] = h
            say(f'Window {h} is {name}')
        else:
            say(f'Window {h}: no known account name on screen')
    return mapping


def window_of(name):
    """The client of an account that `setup` never saw on this VM: reads the name on each Play Now screen.
    None if it isn't open here. Call it after identify(), which logs every client out."""
    import functions2 as f2
    windows = runelite_windows()
    for h in windows:
        bring_to_front(h, windows)
        if to_login_screen(h) != 'login':
            continue
        read = f2.read_account_name('login')
        if read and run_report.name_key(read) == run_report.name_key(name):
            return h
    return None


# ------------------------------------------------------------------ setup
def choose(prompt, options):
    for i, option in enumerate(options, 1):
        print(f'  {i}. {option}')
    while True:
        answer = input(f'{prompt} (1-{len(options)}): ').strip()
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1]


def yes(question):
    return input(f'{question} (y/n): ').strip().lower() in ('y', 'yes')


def setup():
    """Name the client windows that aren't known yet, then make a rotation with them."""
    os.makedirs(ACCOUNTS_DIR, exist_ok=True)
    windows = runelite_windows()
    if not windows:
        print('No RuneLite windows open. Open each account from the Jagex launcher first.')
        return
    print(f'Found {len(windows)} RuneLite window(s). Each one will come to the front in turn;')
    print('it should be on the Play Now screen (Play Now + account name).\n')
    found = []
    for h in windows:
        bring_to_front(h, windows)
        state = to_login_screen(h)
        if state != 'login':
            print(f'Window {h} is not on the Play Now screen ({state}) - skipping it.')
            continue
        name = which_account(pictured())
        if name:
            print(f'{name}: known already')
        else:
            name = input('Account name shown under "Play Now" (blank = skip this window): ').strip()
            if not name:
                continue
            cv2.imwrite(os.path.join(ACCOUNTS_DIR, f'{name}.png'), read_name_area())
        found.append(name)
    if not found:
        print('Nothing set up.')
        return
    config = read_config()
    if config and not yes('\nThe accounts are ready. Make a new rotation now?'):
        print('You can do that any time on the dashboard, or with: python rotate.py new')
        return
    new_rotation(list(dict.fromkeys(found + known_accounts(config))))


def new_rotation(names=None):
    """Ask for a rotation and save it next to the others."""
    config = read_config()
    names = names or known_accounts(config)
    if not names:
        print('No accounts on this VM yet - run "python rotate.py setup" first.')
        return
    while True:
        title = input('Name for this rotation, like Gem crab: ').strip()[:NAME_LENGTH]
        taken = find_rotation(config, title) if config else None
        if title and not taken:
            break
        if taken:
            print(f'There is already a rotation called "{taken}".')
    accounts = []
    for name in names:
        job = choose_job(name)
        if job:
            accounts.append({'name': name, **job})
            print(f'  -> {name}: {job["script"]}, preset "{job["preset"]}"\n')
    if not accounts:
        print('Nothing saved: no account takes part.')
        return
    if config:
        problem = save_rotation('', title, accounts)
        if problem:
            print(f'Not saved: {problem}')
            return
    else:
        if os.path.exists(CONFIG):              # there is one, but it can't be used: don't lose it
            shutil.copy2(CONFIG, f"{CONFIG}.damaged-{time.strftime('%Y-%m-%d_%H%M%S')}")
        write_config({'rotation': title, 'accounts': accounts, 'daily_hours': 'default', 'others': {}})
    print(f'Saved "{title}": the order is {", ".join(a["name"] for a in accounts)}.')
    if config:
        if yes(f'Switch to it now? "{rotation_name(config)}" stays saved'):
            use_rotation(title)
        else:
            return
    print('Start it with: python rotate.py')
    print(f'Change it on the dashboard, or in {CONFIG} (also daily_hours: "default" is {DAILY_HOURS:g}, or a number).')


def choose_job(name):
    """{'script', 'preset'} for this account, or None to leave it out."""
    nothing = '(does not take part)'
    while True:
        print(f'Which script should {name} run?')
        script = choose('Script', list(SCRIPTS) + [nothing])
        if script == nothing:
            return None
        presets_file = os.path.join(HERE, SCRIPTS[script])
        shared_presets.sync(presets_file)
        presets = sorted(shared_presets.read_file(presets_file)['presets'])
        if presets:
            return {'script': script, 'preset': choose('Preset', presets)}
        print(f'No presets saved for {script} yet - run it by hand once and save one. Pick another script for now.')


def use_rotation(title):
    config = read_config()
    if not config:
        print('No usable rotation.json - run "python rotate.py setup" first.')
        return
    found = find_rotation(config, title)
    if not found:
        print(f'There is no rotation called "{title}" on this VM.')
        list_rotations()
        return
    hold = yes('Hold each account at its first turn, so that you can move or resupply it?')
    problem = switch_rotation(found, hold)
    print(f'Not switched: {problem}' if problem else
          f'"{found}" is on. If rotate.py is running, it counts from the next turn.')


def list_rotations():
    config = read_config()
    if not config:
        print('No usable rotation.json - run "python rotate.py setup" first.')
        return
    for title, accounts in all_rotations(config).items():
        print(f'{title}' + (' (on)' if title == rotation_name(config) else ''))
        for a in accounts:
            print(f'    {a["name"]}: {a["script"]}, preset "{a["preset"]}"')


# ------------------------------------------------------------------ the saved rotations
def usable(accounts):
    try:
        return bool(accounts) and all(a['name'] and a['script'] and a['preset'] for a in accounts)
    except (KeyError, TypeError):
        return False


def read_config():
    """rotation.json, or None if it's missing or damaged."""
    try:
        with open(CONFIG, encoding='utf-8-sig') as f:
            config = json.load(f)
        if not usable(config['accounts']):
            return None
    except (OSError, ValueError, KeyError, TypeError):
        return None
    for accounts in all_rotations(config).values():
        for a in accounts:
            a['script'] = RENAMED.get(a['script'], a['script'])
    return config


def write_config(config):
    """Raises OSError."""
    patiently(lambda: shared_presets.write_file(CONFIG, config))


def rotation_name(config):
    """The name of the rotation that is on."""
    return str(config.get('rotation') or FIRST_NAME)


def all_rotations(config):
    """{name: accounts}, the one that is on first. One with a mistake in it (edited by hand) is
    left out here, but stays in the file."""
    others = config.get('others')
    others = others if isinstance(others, dict) else {}
    return {rotation_name(config): config['accounts'],
            **{name: accounts for name, accounts in others.items()
               if usable(accounts) and name != rotation_name(config)}}


def find_rotation(config, title):
    """The name as it was saved (upper and lower case don't matter), or None."""
    return next((name for name in all_rotations(config) if name.casefold() == str(title).strip().casefold()), None)


def pictured():
    """Accounts whose name on the Play Now screen was saved by setup."""
    return sorted(os.path.splitext(os.path.basename(p))[0] for p in glob.glob(os.path.join(ACCOUNTS_DIR, '*.png')))


def known_accounts(config):
    """Every account of this VM, also those that aren't in the rotation that is on."""
    used = [a['name'] for accounts in all_rotations(config).values() for a in accounts] if config else []
    return list(dict.fromkeys(used + pictured()))


def job_of(account):
    return {key: account[key] for key in ('name', 'script', 'preset')}


def missing_preset(script, preset):
    """Why this VM can't run this, or None."""
    if script not in SCRIPTS:
        return f"{script} can't be run by the rotation on this VM - update the scripts here"
    path = os.path.join(HERE, SCRIPTS[script])
    if preset not in shared_presets.read_file(path)['presets']:
        shared_presets.sync(path)                   # maybe shared from another VM just now
        if preset not in shared_presets.read_file(path)['presets']:
            return f'there is no preset "{preset}" for {script} on this VM'
    return None


def _put_on(config, title, accounts, hold=False):
    """Make these accounts the rotation that is on, and save. Call it with FILES locked."""
    before, names = config['accounts'], [a['name'] for a in accounts]
    # A hold belongs to the account: it goes along to the rotation that is on
    holds = [a for some in [accounts, *all_rotations(config).values()] for a in some if a.get('hold')]
    held = {a['name'] for a in holds}
    jobs_before = {a['name']: job_of(a) for a in before}
    accounts = [job_of(a) for a in accounts]
    for a in holds:
        if a['name'] in names:
            a['hold'] = False
    config['rotation'] = title
    config['accounts'] = [{**a, 'hold': True} if hold or a['name'] in held else a for a in accounts]
    write_config(config)

    state = load_state(names)
    for a in accounts:                              # it sat out because of its old script
        if jobs_before.get(a['name']) != a and state['benched'].get(a['name']) != end_run.TEXT:
            state['benched'].pop(a['name'], None)
    # Whose turn is next: the same account as before if it still takes part, but not the one
    # that is playing now again
    playing = DOING.get('account') if DOING['what'] in ('playing', 'ending') else None
    turn = state['next']
    state['next'] = 0
    for step in range(len(before)):
        name = before[(turn + step) % len(before)]['name']
        if name in names:
            state['next'] = (names.index(name) + (name == playing)) % len(names)
            break
    save_state(state)


def switch_rotation(title, hold=False):
    """Turn another saved rotation on; the one that was on stays saved. hold: every account
    waits at its first turn. Returns None, or why it can't be done. Raises OSError."""
    with FILES:
        config = read_config()
        found = find_rotation(config, title) if config else None
        if not found:
            return f'there is no rotation called "{title}" on this VM'
        accounts, on = all_rotations(config)[found], rotation_name(config)
        for a in accounts:
            problem = missing_preset(a['script'], a['preset'])
            if problem:
                return f'{a["name"]}: {problem}'
        if found != on:
            others = config['others']               # it is there: that's where the new one comes from
            others.pop(on, None)
            # the new one takes the place of the old one, so the list keeps its order
            config['others'] = {(on if n == found else n): (config['accounts'] if n == found else some)
                                for n, some in others.items()}
        _put_on(config, found, accounts, hold)
    return None


def save_rotation(was, title, accounts):
    """Save a new rotation (was: ''), or change the one called `was`, maybe with another name.
    Returns None, or why it can't be done. Raises OSError."""
    title = str(title).strip()[:NAME_LENGTH]
    names = [a['name'] for a in accounts]
    if not title or not usable(accounts) or len(set(names)) < len(names):
        return 'a rotation needs a name and at least one account, each only once'
    accounts = [{**job_of(a), 'script': RENAMED.get(a['script'], a['script'])} for a in accounts]
    with FILES:
        config = read_config()
        if not config:
            return "rotation.json on this VM can't be read"
        old = find_rotation(config, was) if was else None
        if was and not old:
            return f'there is no rotation called "{was}" on this VM'
        taken = find_rotation(config, title)
        if taken and taken != old:
            return f'there is already a rotation called "{taken}" on this VM'
        for a in accounts:
            problem = (missing_preset(a['script'], a['preset']) if a['name'] in known_accounts(config)
                       else 'not set up on this VM, run python rotate.py setup there')
            if problem:
                return f'{a["name"]}: {problem}'
        if old and old == rotation_name(config):
            _put_on(config, title, accounts)
            return None
        others = config['others'] if isinstance(config.get('others'), dict) else {}
        if title in others and title != old:
            return f'"{title}" in rotation.json on this VM has a mistake in it: repair or remove it there first'
        if old:
            held = {a['name'] for a in others[old] if a.get('hold')}
            accounts = [{**a, 'hold': True} if a['name'] in held else a for a in accounts]
            config['others'] = {(title if n == old else n): (accounts if n == old else some)
                                for n, some in others.items()}
        else:
            config['others'] = {**others, title: accounts}
        config['rotation'] = rotation_name(config)
        write_config(config)
    return None


def delete_rotation(title):
    """Returns None, or why it can't be done. Raises OSError."""
    with FILES:
        config = read_config()
        found = find_rotation(config, title) if config else None
        if not found:
            return f'there is no rotation called "{title}" on this VM'
        if found == rotation_name(config):
            return f'"{found}" is on: switch to another rotation first'
        del config['others'][found]
        write_config(config)
    return None


# ------------------------------------------------------------------ run
def daily_cap(config):
    """The most hours an account may be online per day."""
    hours = config.get('daily_hours', 'default')
    return DAILY_HOURS if hours in ('default', OLD_DAILY_HOURS) else float(hours)


def change_account(name, **changes):
    """Change one account in rotation.json. False if it isn't in there. Raises OSError."""
    with FILES:
        config = read_config()
        account = next((a for a in config['accounts'] if a['name'] == name), None) if config else None
        if not account:
            return False
        account.update(changes)
        write_config(config)
        return True


def play_again(name):
    with FILES:
        state = load_state([name])
        if state['benched'].pop(name, None):
            save_state(state)


def load_state(names):
    today = blackout.period().isoformat()
    state = {}
    try:
        with patiently(lambda: open(STATE)) as f:
            state = json.load(f)
    except (FileNotFoundError, ValueError):         # any other error must not count as "no hours yet"
        pass
    if isinstance(state, dict) and 'date' in state:
        # Saved by an older version, which counted from midnight: keep those hours once
        if state.pop('date') in (today, datetime.date.today().isoformat()):
            state['period'] = today
    if not isinstance(state, dict) or state.get('period') != today:   # new day: fresh hours, nobody benched
        state = {'period': today, 'hours': {}, 'benched': {},
                 'next': state.get('next', 0) if isinstance(state, dict) else 0}
    # a hand-edited file may be missing parts: fill them in instead of crashing
    if not isinstance(state.get('hours'), dict):
        state['hours'] = {}
    if not isinstance(state.get('benched'), dict):
        state['benched'] = {}
    if not isinstance(state.get('next'), int):
        state['next'] = 0
    for n in names:
        state['hours'].setdefault(n, 0.0)
    return state


def save_state(state):
    """Raises OSError. Being stopped in the middle can't leave a damaged file."""
    patiently(lambda: shared_presets.write_file(STATE, state))


def patiently(action):
    """Windows can lock a file for a moment (virus scanner, another program reading it)."""
    for _ in range(10):
        try:
            return action()
        except PermissionError:
            time.sleep(0.2)
    return action()


class HoursCounter:
    """`with HoursCounter(name):` adds the time spent inside to the account's hours of today,
    every minute, so they are still there when the rotation is stopped or killed halfway.
    When a new day starts meanwhile, only its own part counts for it."""

    def __init__(self, name):
        self.name = name

    def __enter__(self):
        self.counted = time.time()                  # everything up to here is saved
        self.over = threading.Event()
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()

    def __exit__(self, *error):
        self.over.set()
        self.thread.join()
        self._add()

    def _loop(self):
        while not self.over.wait(SAVE_HOURS_EVERY):
            self._add()

    def _add(self):
        now = time.time()
        try:
            with FILES:
                state = load_state([self.name])
                state['hours'][self.name] += max(0.0, now - self.counted) / 3600
                save_state(state)
            self.counted = now
        except OSError as error:                    # still in the next one
            say(f"Couldn't save {self.name}'s hours: {error}")


def session_log(since):
    """The newest session log written since `since`, or None."""
    logs = [p for p in glob.glob(os.path.join(LOG_DIR, '*.csv'))
            if not os.path.basename(p).startswith('rotation_') and os.path.getmtime(p) >= since]
    return max(logs, key=os.path.getmtime) if logs else None


def silent_minutes(since):
    """How long the script that was started then has logged nothing. 0 while you have it paused."""
    try:
        path = session_log(since)
        if not path:
            return 0.0                               # an older script without one: can't tell
        with open(path, newline='', encoding='utf-8', errors='replace') as f:
            last = collections.deque(csv.DictReader(f), maxlen=1)
        if last and last[0].get('event') == 'pause':
            return 0.0
        return (time.time() - os.path.getmtime(path)) / 60
    except (OSError, csv.Error):
        return 0.0                                   # look again later


def session_result(since):
    """(stop reason, stats) from the newest session log written since `since`."""
    path = session_log(since)
    if not path:
        return None, {}
    reason = None
    stats = {'trips': 0, 'break_s': 0.0, 'paused_s': 0.0, 'hops': 0, 'totals': {}}
    with open(path, newline='', encoding='utf-8', errors='replace') as f:
        for row in csv.DictReader(f):
            event, value = row.get('event'), row.get('value') or ''
            number = float(value) if value.replace('.', '', 1).isdigit() else 0.0
            if event == 'stop':
                reason = row.get('detail')
            elif event == 'trip_end':
                stats['trips'] += 1
            elif event in ('short_break', 'long_break', 'afk', 'distracted'):
                stats['break_s'] += number
            elif event == 'batch_ran':              # part of a break: a batch was still being made
                stats['break_s'] -= number
            elif event == 'resume':
                stats['paused_s'] += number
            elif event == 'hop':
                stats['hops'] += 1
            elif event == 'total':
                unit = row.get('detail') or 'done'
                stats['totals'][unit] = stats['totals'].get(unit, 0) + number
    return reason, stats


class Totals:
    """Everything the rotation has done since it started, per account and overall."""

    def __init__(self):
        self.started = time.time()
        self.per = {}

    def add(self, name, hours, reason, stats, good):
        t = self.per.setdefault(name, {'sessions': 0, 'hours': 0.0, 'break_h': 0.0, 'paused_h': 0.0,
                                       'trips': 0, 'hops': 0, 'problems': [], 'totals': {}})
        t['sessions'] += 1
        t['hours'] += hours
        t['break_h'] += stats.get('break_s', 0) / 3600
        t['paused_h'] += stats.get('paused_s', 0) / 3600
        t['trips'] += stats.get('trips', 0)
        t['hops'] += stats.get('hops', 0)
        for unit, n in stats.get('totals', {}).items():
            t['totals'][unit] = t['totals'].get(unit, 0) + n
        if not good:
            t['problems'].append(f"{time.strftime('%H:%M')} {reason}")

    def lines(self):
        span = (time.time() - self.started) / 3600
        out = ['=' * 52, f'Rotation totals - {span:.1f}h since the rotation started']
        all_ = {'sessions': 0, 'hours': 0.0, 'break_h': 0.0, 'paused_h': 0.0, 'trips': 0}
        for name, t in self.per.items():
            active = t['hours'] - t['break_h'] - t['paused_h']
            made = ', '.join(f'{n:g} {u}' for u, n in t['totals'].items())
            out.append(f"{name}: {t['sessions']} session(s), {t['hours']:.1f}h online "
                       f"({active:.1f}h playing, {t['break_h']:.1f}h breaks"
                       + (f", {t['paused_h']:.1f}h paused by you" if t['paused_h'] else '') + ')')
            out.append(f"    {t['trips']} trips" + (f', {made}' if made else '')
                       + (f", {t['hops']} world hops" if t['hops'] else ''))
            for problem in t['problems']:
                out.append(f'    stopped early: {problem}')
            for k in all_:
                all_[k] += t[k]
        if len(self.per) > 1:
            out.append(f"All accounts: {all_['sessions']} sessions, {all_['hours']:.1f}h online, "
                       f"{all_['hours'] - all_['break_h'] - all_['paused_h']:.1f}h playing, "
                       f"{all_['trips']} trips")
        out.append('=' * 52)
        return out

    def show(self):
        for line in self.lines():
            print(line, flush=True)


ENDING = {}                                 # End run on the dashboard: {'run': which, 'rest': bool}


def wait_for_script(child, account, run, seconds):
    """Wait until the script ends. Returns why it was stopped, or None if it ended by itself."""
    limit = time.monotonic() + seconds
    started, look_again = time.time(), time.monotonic() + SILENT_EVERY
    asked = False

    def kill():
        child.kill()
        child.wait()
        pyautogui.keyUp('shift')                     # it may have been dropping items
        pyautogui.mouseUp()

    try:
        while True:
            try:
                child.wait(0.5)
                return end_run.TEXT if asked else None
            except subprocess.TimeoutExpired:
                pass
            if not asked and ENDING.get('run') == run:
                asked = True
                doing('ending', account=account['name'])
                try:
                    end_run.request()
                    limit = min(limit, time.monotonic() + END_PATIENCE)
                except OSError as error:
                    say(f"Couldn't ask the script to end ({error}) - stopping it")
                    limit = 0
            if time.monotonic() >= limit:
                kill()
                return end_run.TEXT if asked else 'blackout: the script was still running, so it was stopped'
            if time.monotonic() >= look_again:
                look_again = time.monotonic() + SILENT_EVERY
                if silent_minutes(started) >= SILENT_MINUTES:
                    kill()
                    return f'the script hung: nothing in its log for {SILENT_MINUTES} min, so it was stopped'
    except KeyboardInterrupt:                        # Ctrl+C reaches the script too: let it finish its log
        try:
            child.wait(20)
        except (subprocess.TimeoutExpired, KeyboardInterrupt):
            pass
        raise
    finally:
        if child.poll() is None:
            child.kill()
        end_run.clear()


def why_not_started():
    """What a script wrote when its preset couldn't be used, or None. Only tells it once."""
    try:
        with open(WHY_FILE, encoding='utf-8') as f:
            why = f.read().strip()
        os.remove(WHY_FILE)
        return why or None
    except (OSError, ValueError):
        return None


def run_session(account, hwnd, hours_left, run):
    env = dict(os.environ, OSRS_PRESET=account['preset'], OSRS_CLIENT_HWND=str(hwnd),
               OSRS_ACCOUNT=account['name'],
               OSRS_MAX_HOURS=f'{hours_left:.2f}', OSRS_ROTATION='1',
               OSRS_WHY_FILE=WHY_FILE,
               PYTHONUNBUFFERED='1')                 # or its lines can show up here much later
    env.pop('OSRS_IGNORE_BLACKOUT', None)            # the rotation always keeps to it
    started = time.time()
    say(f"Session: {account['name']} - {account['script']} \"{account['preset']}\" "
        f"(up to {hours_left:.1f}h left today)")
    rotation_log('session_start', account['name'], f"{account['script']} {account['preset']}")
    # Scripts stop by themselves well before the blackout. This is for one that hangs or is
    # paused: it is stopped here, and the caller logs the account out.
    minutes = blackout.minutes_to_start(account['name']) - BLACKOUT_KILL
    end_run.clear()                                  # left behind when the rotation was killed
    why_not_started()
    with HoursCounter(account['name']):
        child = subprocess.Popen([sys.executable, account['script']], cwd=HERE, env=env)
        ending = wait_for_script(child, account, run, max(1, minutes * 60))
    hours = (time.time() - started) / 3600
    reason, stats = session_result(started)
    if ending == end_run.TEXT:
        reason = ending                              # whatever the script made of it
    reason = reason or ending or why_not_started() or f'script exited with code {child.returncode}'
    rotation_log('session_end', account['name'], f'{hours:.2f}h; {reason}')
    say(f"{account['name']} done after {hours:.2f}h: {reason}")
    return hours, reason, stats


TOTALS = Totals()
DOING = {'what': 'starting'}                # what the dashboard shows the rotation is doing


# ------------------------------------------------------------------ steered from the dashboard
def doing(what, **more):
    global DOING
    DOING = {'what': what, 'since': time.time(), **more}
    LINK.tell()


def status():
    config = read_config() or {'accounts': []}
    accounts = config['accounts']
    with FILES:
        state = load_state([a['name'] for a in accounts])
    return {'doing': DOING, 'daily_hours': daily_cap(config),
            'accounts': [{'name': a['name'], 'script': a['script'], 'preset': a['preset'],
                          'hold': bool(a.get('hold')), 'hours': state['hours'][a['name']],
                          'benched': state['benched'].get(a['name'])} for a in accounts],
            'rotation': rotation_name(config),
            'rotations': [{'name': title, 'accounts': [job_of(a) for a in some]}
                          for title, some in all_rotations(config).items()],
            'known': known_accounts(config),
            'presets': rotation_link.presets_here(SCRIPTS, lambda file: os.path.join(HERE, file))}


def apply_change(name, action, value):
    """Carry out one change made on the dashboard. Returns None, or why it can't be done.
    name: the account, or '' for a change to the rotations themselves."""
    if action in ('use', 'save', 'forget'):
        try:
            if action == 'use':
                problem = switch_rotation(value['name'], bool(value['hold']))
                what = f'rotation "{value["name"]}" is on from the next turn' + (
                    ', each account waits for you first' if value['hold'] else '')
            elif action == 'save':
                problem = save_rotation(value['was'], value['name'], value['accounts'])
                what = f'rotation "{value["name"]}" saved'
            else:
                problem = delete_rotation(value['name'])
                what = f'rotation "{value["name"]}" deleted'
        except OSError as error:
            problem = f"rotation.json can't be saved ({error})"
        if not problem:
            say(f'From the dashboard: {what}')
            rotation_log('dashboard', detail=what)
        return problem
    if action == 'hold':
        done = change_account(name, hold=bool(value))
        what = 'hold at its next turn' if value else 'no longer on hold'
    elif action == 'again':
        done = any(a['name'] == name for a in (read_config() or {'accounts': []})['accounts'])
        if done:
            play_again(name)
        what = 'can play again today'
    elif action == 'end':
        if DOING['what'] != 'playing' or DOING['account'] != name or DOING['run'] != value['run']:
            return 'that run had ended already'
        ENDING.update(run=value['run'], rest=bool(value['rest']))
        done, what = True, 'end this run' + (', done for today' if value['rest'] else '')
    elif action == 'job':
        script, preset = RENAMED.get(value['script'], value['script']), value['preset']
        problem = missing_preset(script, preset)
        if problem:
            return problem
        done = change_account(name, script=script, preset=preset)
        if done:
            play_again(name)                        # it sat out because of the old script
        what = f'{script} "{preset}" from its next turn'
    else:
        return 'the rotation on this VM is an older version - update it'
    if not done:
        return 'this account is not in rotation.json on this VM'
    say(f'From the dashboard: {name} - {what}')
    rotation_log('dashboard', name, what)
    return None


LINK = rotation_link.Link(status, apply_change)


def enter_pressed():
    """Was Enter pressed in this window since the last call?"""
    try:
        import msvcrt
    except ImportError:
        return False
    pressed = False
    while msvcrt.kbhit():
        pressed = msvcrt.getwch() in '\r\n' or pressed
    return pressed


def on_hold(name):
    config = read_config()                          # a file being edited: keep waiting
    return config is None or any(a['name'] == name and a.get('hold') for a in config['accounts'])


def wait_while_held(name, hwnd):
    """This account's turn has come, but you want to do something with it first."""
    if hwnd and win32gui.IsWindow(hwnd):
        bring_to_front(hwnd, runelite_windows())
    say(f"ON HOLD: it's {name}'s turn, the rotation waits for you. "
        f'Untick Hold on the dashboard or press Enter here to go on.')
    rotation_log('hold_start', name)
    doing('hold', account=name)
    enter_pressed()                                 # forget anything typed before
    while on_hold(name):
        if LINK.trade:                              # goes first; then this account's turn comes again
            doing('between')
            return
        if enter_pressed():
            try:
                change_account(name, hold=False)
            except OSError as error:
                say(f"Couldn't save rotation.json ({error}) - press Enter again")
        time.sleep(1)
    play_again(name)
    say(f'{name} is no longer on hold - going on')
    rotation_log('hold_end', name)
    doing('between')


def run():
    config = read_config()
    if not config:
        print('No usable rotation.json - run "python rotate.py setup" first.')
        return
    console_beside_game()
    if LINK.config:                                 # "Rotation log" on the dashboard
        run_report.Console(LINK.config, rotation_link.log_name(LINK.config))
    for file in SCRIPTS.values():                   # so the page can offer the shared presets
        if shared_presets.sync(os.path.join(HERE, file)):
            break                                   # main PC not there: the copies here will do
    LINK.start()
    config = read_config() or config
    names = [a['name'] for a in config['accounts']]
    say(f"Rotation \"{rotation_name(config)}\": {', '.join(names)} (fixed order, max {daily_cap(config):g}h each per day)")
    windows = identify(known_accounts(config))
    missing = [n for n in names if n not in windows]
    if missing:
        say(f"Can't find a client for {', '.join(missing)} - they'll be skipped until found")

    def trade(asked):
        """Let supply_trade.py do a trade you asked for on the dashboard. False when the rotation is over."""
        nonlocal windows, online
        name = asked['account']
        try:
            if run_report.trade_word(LINK.config, asked['id'], 'claim', 'Starting on the VM'):
                return True                          # cancelled just now
        except (OSError, http.client.HTTPException, run_report.Refused, ValueError, KeyError) as error:
            say(f"Couldn't tell the dashboard that the trade starts ({error}) - leaving it")
            return True
        say(f"Trade: {name} with {asked['partner']}")
        rotation_log('trade_start', name, asked['partner'])
        doing('trading', account=name)
        # an account you were moving may be logged in: this logs every client out
        windows = identify(known_accounts(read_config() or config))
        hwnd = windows.get(name) or window_of(name)  # any account with its client open here will do
        if not hwnd:
            say(f'No client found for {name} - no trade')
            run_report.trade_over(LINK.config, asked, f'no RuneLite window of {name} is open on this VM: open it there from the Jagex launcher')
            doing('between')
            return True
        bring_to_front(hwnd, runelite_windows())
        minutes = min(TRADE_MINUTES, blackout.minutes_to_start(name) - BLACKOUT_KILL)
        env = dict(run_report.trade_environment(asked), OSRS_CLIENT_HWND=str(hwnd), OSRS_ROTATION='1')
        env.pop('OSRS_IGNORE_BLACKOUT', None)
        end_run.clear()
        online = hwnd
        with HoursCounter(name):
            child = subprocess.Popen([sys.executable, 'supply_trade.py'], cwd=HERE, env=env)
            ending = wait_for_script(child, {'name': name}, f"trade {asked['id']}", max(1, minutes * 60))
        why = 'it took too long, so it was stopped' if ending else f'the trade script ended with code {child.returncode}'
        run_report.trade_over(LINK.config, asked, why)
        rotation_log('trade_end', name, why)
        if not logged_out(hwnd):
            say(f"{name} can't be logged out - ending the rotation, so that no two accounts are online")
            rotation_log('logout_failed', name)
            return False
        online = None
        doing('between')
        return True

    looked = {}                                     # {name: (times its window was missing, look again at)}
    online = None                                   # the client whose account may still be logged in

    def turn():
        """One account's session, or waiting for the next one. False when the rotation is over."""
        nonlocal config, windows, looked, online
        if online is not None:                       # an error came in between: first get it offline
            if not logged_out(online):
                say("An account can't be logged out - ending the rotation, so that no two accounts are online")
                rotation_log('logout_failed')
                return False
            online = None
        LINK.changed.clear()
        asked = LINK.take_trade()
        if asked:
            return trade(asked)
        new = read_config()                         # changed from the dashboard, or by hand
        if new:
            config = new
        else:
            say("rotation.json can't be read - going on with what it said before")
        accounts = config['accounts']
        names = [a['name'] for a in accounts]
        cap = daily_cap(config)
        with FILES:
            state = load_state(names)
        ready = [a for a in accounts
                 if a['name'] not in state['benched'] and cap - state['hours'][a['name']] >= 0.25]
        if not ready:
            tomorrow = blackout.next_period()
            say(f'Every account is done for today - the next day starts {tomorrow:%a} {blackout.clock(tomorrow)} Pacific')
            rotation_log('all_done_today')
            doing('done_today')
            while blackout.now() < tomorrow and not LINK.changed.is_set():
                time.sleep(1)                        # not changed.wait(): on Windows Ctrl+C can't end that
            return True
        back = {a['name']: blackout.resting(a['name'], need=MIN_SESSION) for a in ready}
        ready = [a for a in ready if not back[a['name']]]
        if not ready:
            until = min(back.values())
            say(f'Blackout - going on {until:%a} around {blackout.clock(until)} Pacific')
            rotation_log('blackout', detail=f'until {until:%Y-%m-%d %H:%M} Pacific')
            doing('blackout')
            while blackout.now() < until and not LINK.changed.is_set():
                time.sleep(1)
            return True
        elsewhere = [a for a in ready if run_report.name_key(a['name']) in LINK.busy]
        if elsewhere:                               # a trade on another VM: logging in here would fail
            say(f"{', '.join(a['name'] for a in elsewhere)}: trading on another VM just now")
            ready = [a for a in ready if a not in elsewhere]
            if not ready:
                doing('between')
                until = time.time() + 30
                while time.time() < until and not LINK.changed.is_set():
                    time.sleep(1)
                return True
        there = [a for a in ready if looked.get(a['name'], (0, 0))[1] <= time.time()]
        if not there:                               # only accounts without a window are left
            again = min(looked[a['name']][1] for a in ready)
            say(f'Waiting for a client to show up - looking again in {(again - time.time()) / 60:.0f} min')
            while time.time() < again and not LINK.changed.is_set():
                time.sleep(1)
            if LINK.changed.is_set():               # you may just have opened it
                looked = {n: (times, 0) for n, (times, _) in looked.items()}
            return True
        ready = there
        # next in fixed order, skipping accounts that are done for the day
        for step in range(len(accounts)):
            account = accounts[(state['next'] + step) % len(accounts)]
            if account in ready:
                break
        name = account['name']
        hwnd = windows.get(name)
        if account.get('hold'):
            wait_while_held(name, hwnd)
            return True                              # still its turn, maybe with another script
        with FILES:
            state = load_state(names)
            state['next'] = (accounts.index(account) + 1) % len(accounts)
            save_state(state)                        # remember whose turn is next
        if not hwnd or not win32gui.IsWindow(hwnd):
            windows = identify(known_accounts(config))                # a client was reopened, or the handle changed
            hwnd = windows.get(name)
        if not hwnd:
            times = looked.pop(name, (0, 0))[0] + 1
            if times < MISSING_TRIES:
                looked[name] = times, time.time() + MISSING_WAIT
                say(f'No client found for {name} - trying again at its next turn')
                rotation_log('client_missing', name, f'{times} of {MISSING_TRIES}')
                return True
            say(f'No client found for {name} {times} times - skipping it today')
            with FILES:
                state = load_state(names)
                state['benched'][name] = 'client not found'
                save_state(state)
            return True
        looked.pop(name, None)

        bring_to_front(hwnd, runelite_windows())
        screen = to_login_screen(hwnd)
        if screen == 'login' and which_account([name]) != name:
            say(f'Window {hwnd} no longer shows {name} - looking again')
            windows = identify(known_accounts(config))
            return True

        run = f'{time.time():.3f}'                   # so End run can't hit a later one by mistake
        doing('playing', account=name, script=account['script'], preset=account['preset'], run=run)
        online = hwnd
        hours, reason, stats = run_session(account, hwnd, cap - state['hours'][name], run)
        TOTALS.add(name, hours, reason, stats, reason.startswith(GOOD_ENDINGS))
        TOTALS.show()
        stopped = reason.startswith('stopped by you')
        with FILES:
            state = load_state(names)                # its hours are in there already
            sit_out = ENDING.get('run') == run and ENDING['rest']      # even if it ended by itself just then
            if sit_out or not stopped and not reason.startswith(GOOD_ENDINGS):
                state['benched'][name] = end_run.TEXT if sit_out else reason
                say(f"{name} sits out the rest of today ({state['benched'][name]})")
            save_state(state)
        if stopped:
            say('Stopped by you - ending the rotation')
            return False
        if reason != end_run.TEXT:                   # that one says so until it is really logged out
            doing('between')

        if not logged_out(hwnd):
            say(f"{name} can't be logged out - ending the rotation, so that no two accounts are online")
            rotation_log('logout_failed', name)
            return False
        online = None
        doing('between')
        gap = random.uniform(*GAP_SECONDS)
        say(f'Next session in {gap:.0f}s')
        until = time.time() + gap
        while time.time() < until and not LINK.trade:
            time.sleep(min(1, max(0, until - time.time())))
        return True

    errors = 0                                       # in a row
    while True:
        try:
            if not turn():
                return
            errors = 0
        except pyautogui.FailSafeException:          # the mouse in the top left corner is how you stop it
            raise
        except Exception as error:                   # a client that closed just then, a screen that is locked...
            if errors >= len(ERROR_WAITS):
                say('Too many errors in a row - ending the rotation')
                raise
            print(traceback.format_exc(), flush=True)
            wait = ERROR_WAITS[errors]
            errors += 1
            say(f'Something went wrong in the rotation itself: {error!r} - going on in {wait} min')
            rotation_log('error', detail=repr(error))
            doing('between')
            time.sleep(60 * wait)


def reset(everything=False):
    try:
        with open(STATE) as f:
            state = json.load(f)
    except Exception:
        print('Nothing to reset (no rotation_state.json yet).')
        return
    benched = state.get('benched') if isinstance(state.get('benched'), dict) else {}
    for name, why in benched.items():
        print(f'  {name} can play again (had stopped: {why})')
    state['benched'] = {}
    if everything:
        state['hours'] = {}
        print("  Today's hours cleared for every account")
    save_state(state)
    print('Done.' if benched or everything else 'No account was sitting out.')


if __name__ == '__main__':
    try:
        if len(sys.argv) > 1 and sys.argv[1] == 'reset':
            reset(everything=len(sys.argv) > 2 and sys.argv[2] == 'all')
        elif len(sys.argv) > 1 and sys.argv[1] == 'setup':
            setup()
        elif len(sys.argv) > 1 and sys.argv[1] == 'new':
            new_rotation()
        elif len(sys.argv) > 1 and sys.argv[1] == 'list':
            list_rotations()
        elif len(sys.argv) > 2 and sys.argv[1] == 'use':
            use_rotation(' '.join(sys.argv[2:]))
        elif len(sys.argv) > 1:
            print('Not a command. Use: python rotate.py, or with setup, new, list, use NAME, reset or reset all')
        else:
            try:
                run()
            finally:
                doing('stopped')
                LINK.close()
    except KeyboardInterrupt:
        say('Stopped by you (Ctrl+C)')
    finally:
        if TOTALS.per:
            TOTALS.show()
