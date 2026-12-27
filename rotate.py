"""
Account rotation: keep 2-3 RuneLite clients open (one per account, from the Jagex
launcher) and let them take turns. Only one is ever logged in.

    python rotate.py setup    # once per VM: name each client window, pick script + preset
    python rotate.py          # run the rotation
    python rotate.py reset    # let accounts that stopped early today play again
    python rotate.py reset all   # ...and also forget today's hours

Each session: bring that account's client to the front (others minimized), run its
script with its preset (no settings window), the script logs in, plays its session and
logs out, then the next account in a fixed order. Clients are told apart by the account
name on the welcome screen ("Play Now / <name>").

Each account only plays in its own daily window, and none during the blackout: see
account_hours.py, which also holds the daily caps. New accounts get a window automatically.
Per account per day: at most its cap, and never over DAILY_HOURS online (breaks included;
the scripts' own real-time cap is lowered to what's left). An account whose session ends
with a problem (not "run time reached" and the like) sits out the rest of the day. A day
runs from the end of one blackout to the next, not from midnight.
Files (not in git, they're per VM): rotation.json, rotation_state.json, accounts/*.png
"""
import csv
import datetime
import glob
import json
import os
import random
import subprocess
import sys
import time

import cv2
import numpy as np
import pyautogui
import win32con
import win32gui

import account_hours

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, 'rotation.json')
STATE = os.path.join(HERE, 'rotation_state.json')
ACCOUNTS_DIR = os.path.join(HERE, 'accounts')
LOG_DIR = os.path.join(HERE, 'logs')
NAME_AREA = (312, 296, 520, 318)        # the account name under "Play Now" (screen coords)
NAME_MATCH = 0.9                        # same name ~1.0, different names <= 0.3 (measured)
DAILY_HOURS = 10
GAP_SECONDS = (20, 90)                  # short pause between sessions
MIN_SESSION_HOURS = 0.25                # don't log in for less than this
SCRIPTS = {                             # script -> its presets file
    'AIO_Crafting.py': 'presets.json',
    'AIO_Processing.py': 'processing_presets.json',
    'salvaging.py': 'salvaging_presets.json',
    'AIO_Gathering.py': 'gathering_presets.json',
    'gotr.py': 'gotr_presets.json',
    'herb_clean.py': 'herb_clean_presets.json',
}
BLACKOUT_STOP_MIN = 3                   # a script still running this close to it is stopped
GOOD_ENDINGS = ('run time reached', 'real-time limit', 'outside playable hours', 'blackout',
                'all ', 'finished')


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
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)
    try:
        pyautogui.press('alt')                  # lets Windows hand focus to another window
        win32gui.SetForegroundWindow(hwnd)
    except Exception:
        pass
    time.sleep(1.5)                             # let it redraw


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


# ------------------------------------------------------------------ setup
def choose(prompt, options):
    for i, option in enumerate(options, 1):
        print(f'  {i}. {option}')
    while True:
        answer = input(f'{prompt} (1-{len(options)}): ').strip()
        if answer.isdigit() and 1 <= int(answer) <= len(options):
            return options[int(answer) - 1]


def setup():
    os.makedirs(ACCOUNTS_DIR, exist_ok=True)
    windows = runelite_windows()
    if not windows:
        print('No RuneLite windows open. Open each account from the Jagex launcher first.')
        return
    print(f'Found {len(windows)} RuneLite window(s). Each one will come to the front in turn;')
    print('it should be on the Play Now screen (Play Now + account name).\n')
    accounts = []
    for h in windows:
        bring_to_front(h, windows)
        state = to_login_screen(h)
        if state != 'login':
            print(f'Window {h} is not on the Play Now screen ({state}) - skipping it.')
            continue
        name = input('Account name shown under "Play Now" (blank = skip this window): ').strip()
        if not name:
            continue
        cv2.imwrite(os.path.join(ACCOUNTS_DIR, f'{name}.png'), read_name_area())
        print(f'Which script should {name} run?')
        script = choose('Script', list(SCRIPTS))
        try:
            with open(os.path.join(HERE, SCRIPTS[script])) as f:
                presets = sorted(json.load(f).get('presets', {}))
        except Exception:
            presets = []
        if not presets:
            print(f'No presets saved for {script} yet - run it by hand once, save a preset, then setup again.')
            continue
        preset = choose('Preset', presets)
        accounts.append({'name': name, 'script': script, 'preset': preset})
        print(f'  -> {name}: {script}, preset "{preset}"\n')
    if not accounts:
        print('Nothing set up.')
        return
    with open(CONFIG, 'w') as f:
        json.dump({'accounts': accounts, 'daily_hours': DAILY_HOURS}, f, indent=2)
    print(f'Saved {CONFIG}: rotation order is {", ".join(a["name"] for a in accounts)}.')
    print('Edit that file to change the order, scripts, presets or daily_hours.')
    account_hours.add([a['name'] for a in accounts])
    print('\nPlayable hours (change them in account_hours.json):')
    account_hours.show()


# ------------------------------------------------------------------ run
def load_state(names):
    today = account_hours.play_day().isoformat()
    try:
        with open(STATE) as f:
            state = json.load(f)
    except Exception:
        state = {}
    if not isinstance(state, dict) or state.get('date') != today:   # new day: fresh hours, nobody benched
        state = {'date': today, 'hours': {}, 'benched': {},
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
    with open(STATE, 'w') as f:
        json.dump(state, f, indent=2)


def session_result(since):
    """(stop reason, stats) from the newest session log written since `since`."""
    logs = [p for p in glob.glob(os.path.join(LOG_DIR, '*.csv'))
            if not os.path.basename(p).startswith('rotation_') and os.path.getmtime(p) >= since]
    if not logs:
        return None, {}
    path = max(logs, key=os.path.getmtime)
    reason = None
    stats = {'trips': 0, 'break_s': 0.0, 'paused_s': 0.0, 'hops': 0, 'totals': {}}
    with open(path, newline='') as f:
        for row in csv.DictReader(f):
            event, value = row.get('event'), row.get('value') or ''
            number = float(value) if value.replace('.', '', 1).isdigit() else 0.0
            if event == 'stop':
                reason = row.get('detail')
            elif event == 'trip_end':
                stats['trips'] += 1
            elif event in ('short_break', 'long_break'):
                stats['break_s'] += number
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


def hours_left(state, name, cap):
    """Hours this account can still play from now: its daily cap and its window."""
    left = min(cap, account_hours.cap_today(name)) - state['hours'][name]
    return max(0.0, min(left, account_hours.minutes_left(name) / 60))


def next_turn(state, names, cap):
    """(when, name) of the first account that can play again, or None."""
    times = []
    for n in names:
        used_up = min(cap, account_hours.cap_today(n)) - state['hours'][n] < MIN_SESSION_HOURS
        ending = 0 < account_hours.minutes_left(n) < MIN_SESSION_HOURS * 60
        when = account_hours.next_open(n, skip_today=n in state['benched'] or used_up or ending)
        if when:
            times.append((when, n))
    return min(times, default=None)


def run_session(account, hwnd, hours_left):
    env = dict(os.environ, OSRS_PRESET=account['preset'], OSRS_CLIENT_HWND=str(hwnd),
               OSRS_ACCOUNT=account['name'],
               OSRS_MAX_HOURS=f'{hours_left:.2f}')
    env.pop('OSRS_IGNORE_HOURS', None)               # the rotation always keeps to the hours
    started = time.time()
    say(f"Session: {account['name']} - {account['script']} \"{account['preset']}\" "
        f"(up to {hours_left:.1f}h now)")
    rotation_log('session_start', account['name'], f"{account['script']} {account['preset']}")
    # Scripts stop by themselves well before the blackout. This is for one that hangs, or is
    # in a long game or paused: it gets killed, and the caller logs the account out.
    minutes = account_hours.minutes_to_blackout(account['name']) - BLACKOUT_STOP_MIN
    try:
        code = subprocess.call([sys.executable, account['script']], cwd=HERE, env=env,
                               timeout=None if minutes == float('inf') else max(1, minutes * 60))
        ending = f'script exited with code {code}'
    except subprocess.TimeoutExpired:
        ending = 'blackout: the script was still running, so it was stopped'
        pyautogui.keyUp('shift')                     # it may have been killed while dropping
    hours = (time.time() - started) / 3600
    reason, stats = session_result(started)
    reason = reason or ending
    rotation_log('session_end', account['name'], f'{hours:.2f}h; {reason}')
    say(f"{account['name']} done after {hours:.2f}h: {reason}")
    return hours, reason, stats


TOTALS = Totals()


def make_sure_logged_out(name, hwnd):
    """After a session: the script normally logged out already. Keep trying if it didn't."""
    for attempt in range(5):
        if to_login_screen(hwnd) not in ('in_game', 'logout_panel'):
            return
        say(f'{name} is still logged in - trying again')
        time.sleep(20)
    say(f'COULD NOT LOG {name} OUT - please log it out by hand')
    rotation_log('logout_failed', name)


def run():
    try:
        with open(CONFIG) as f:
            config = json.load(f)
    except Exception:
        print('No rotation.json yet - run "python rotate.py setup" first.')
        return
    accounts = config['accounts']
    names = [a['name'] for a in accounts]
    cap = float(config.get('daily_hours', DAILY_HOURS))
    say(f"Rotating {', '.join(names)} (fixed order, max {cap:g}h each per day)")
    try:
        account_hours.add(names)
        account_hours.show(days=1)
    except ValueError as error:
        say(f'{error} - fix it and start again')
        return
    windows = identify(names)
    missing = [n for n in names if n not in windows]
    if missing:
        say(f"Can't find a client for {', '.join(missing)} - they'll be skipped until found")

    waiting_for = None
    while True:
        try:
            added = account_hours.add(names)         # every time: an account missing from the
        except ValueError as error:                  # file would have no limits at all
            say(f'{error} - nobody plays until it is fixed')
            time.sleep(60)
            continue
        if added:
            say(f"New playable hours for {', '.join(added)} (change them in account_hours.json)")
        state = load_state(names)
        ready = [a for a in accounts
                 if a['name'] not in state['benched']
                 and hours_left(state, a['name'], cap) >= MIN_SESSION_HOURS]
        if not ready:
            turn = next_turn(state, names, cap)
            if turn is None:
                say('No account has any playable hours in the next month - check account_hours.json')
                return
            when, who = turn
            if turn != waiting_for:
                say(f'Nobody can play now - next is {who}, {when:%a} {account_hours.clock(when)} PT')
                rotation_log('waiting', who, f'{when:%Y-%m-%d %H:%M} PT')
                waiting_for = turn
            # short sleeps, so edits to account_hours.json count and a suspended VM catches up
            time.sleep(min(300, max(5, (when - account_hours.now()).total_seconds())))
            continue
        waiting_for = None
        # next in fixed order, skipping accounts that are done for the day
        for step in range(len(accounts)):
            account = accounts[(state['next'] + step) % len(accounts)]
            if account in ready:
                state['next'] = (accounts.index(account) + 1) % len(accounts)
                break
        save_state(state)                            # remember whose turn is next
        name = account['name']
        hwnd = windows.get(name)
        if not hwnd or not win32gui.IsWindow(hwnd):
            windows = identify(names)                # a client was reopened, or the handle changed
            hwnd = windows.get(name)
        if not hwnd:
            say(f'No client found for {name} - skipping it today')
            state['benched'][name] = 'client not found'
            save_state(state)
            continue

        bring_to_front(hwnd, runelite_windows())
        screen = to_login_screen(hwnd)
        if screen == 'login' and which_account([name]) != name:
            say(f'Window {hwnd} no longer shows {name} - looking again')
            windows = identify(names)
            continue

        hours, reason, stats = run_session(account, hwnd, hours_left(state, name, cap))
        TOTALS.add(name, hours, reason, stats, reason.startswith(GOOD_ENDINGS))
        TOTALS.show()
        state = load_state(names)
        state['hours'][name] += hours
        if reason.startswith('stopped by you'):
            save_state(state)
            say('Stopped by you - ending the rotation')
            return
        if not reason.startswith(GOOD_ENDINGS):
            state['benched'][name] = reason
            say(f'{name} sits out the rest of today ({reason})')
        save_state(state)

        make_sure_logged_out(name, hwnd)
        gap = random.uniform(*GAP_SECONDS)
        say(f'Next session in {gap:.0f}s')
        time.sleep(gap)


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
        else:
            run()
    except KeyboardInterrupt:
        say('Stopped by you (Ctrl+C)')
    finally:
        if TOTALS.per:
            TOTALS.show()
