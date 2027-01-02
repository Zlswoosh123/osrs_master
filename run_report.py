"""
Tell the dashboard on the main PC what this VM is running (see dashboard.py).

    python run_report.py setup ADDRESSES KEY --vm NAME   # once per VM; dashboard.py prints this line
    python run_report.py autostart                       # once, and after an update: show when this VM is on but idle, do trades
    python run_report.py import                          # once: send the runs already in logs/
    python run_report.py test                            # can this VM reach the dashboard?
    python run_report.py clear-logs                      # delete this VM's old logs (asks first)

Nothing else to do: every script that keeps a session log (functions2.start_session_log)
then reports its start, a progress update every minute, and why it stopped (with a picture
of the game if it wasn't supposed to). A VM that was
never set up reports nothing and runs as before. `setup` also does `autostart`: a small
program that starts with Windows and tells the dashboard every few seconds that this VM is on. When
nothing else runs here, it also does the trades you ask for on the dashboard (supply_trade.py).

The scripts never wait for the dashboard. If the PC can't be reached, the run is kept in
run_reports_unsent/ and sent the next time a script on this VM gets through.
Files (not in git, they're per VM): run_report.json, run_reports_unsent/
"""
import argparse
import atexit
import collections
import csv
import datetime as dt
import glob
import hashlib
import hmac
import http.client
import json
import os
import re
import socket
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, 'run_report.json')
UNSENT = os.path.join(HERE, 'run_reports_unsent')
LOG_DIR = os.path.join(HERE, 'logs')
DEFAULT_PORT = 8765
EVERY_SECONDS = 60
HERE_SECONDS = 10               # how often a VM says that it is on, and asks for a trade to do
HERE_PORT = 8764                # held on this VM only, so the program runs once
TIMEOUT = 3                     # seconds to wait for each address
CLEAR_KEEP_SECONDS = 600        # clear-logs leaves files this new alone
LOGS_KEEP_DAYS = 14             # older logs and screenshots are deleted when a script starts
ASLEEP_AFTER = 300              # no update for this long = the VM was suspended, not playing


# Reasons for a run to end that are fine: no picture on the dashboard, and the rotation goes on
# with the account. Anything else is a problem.
EXPECTED_STOPS = ('finished', 'run time reached', 'real-time limit', 'blackout', 'all ', 'stopped by you',
                  'ended from the dashboard',
                  'stopped at the manual-banking popup', 'stopped at the walking popup')

# As the skills tab shows them, left to right, top to bottom
SKILLS = ('Attack', 'Hitpoints', 'Mining', 'Strength', 'Agility', 'Smithing', 'Defence', 'Herblore', 'Fishing',
          'Ranged', 'Thieving', 'Cooking', 'Prayer', 'Crafting', 'Firemaking', 'Magic', 'Fletching', 'Woodcutting',
          'Runecraft', 'Slayer', 'Farming', 'Construction', 'Hunter', 'Sailing')


# ------------------------------------------------------------------ what the account was doing
RESTS = ('short_break', 'afk', 'distracted')        # logged as they start, with their length


def repaint(stretches, start, end, old, new):
    """The same stretches, with what is `old` between start and end turned into `new`."""
    out = []
    for state, a, b in stretches:
        lo, hi = max(a, start), min(b, end)
        if state != old or hi <= lo:
            out.append([state, a, b])
        else:
            out += [x for x in ([old, a, lo], [new, lo, hi], [old, hi, b]) if x[2] > x[1]]
    return out


class Timeline:
    """Turns session log events into stretches of time: 'playing' (working), 'break' (in the
    game doing nothing: breaks, AFK moments, distracted pauses), 'paused' (you took over) and
    'offline' (logged out). A break while a batch was still being made counts as playing for as
    long as the batch went on. Works for a live run and for reading back an old log."""

    def __init__(self, start, state='playing'):
        self.done = []                      # finished stretches: [state, start, end]
        self.state = state
        self.since = start
        self.back_at = None                 # a short break ends by itself at this time
        self.rested_at = None               # when the last break started
        self.break_marked = False           # a long_break_start was seen

    def change(self, state, at):
        self.back_at = None
        if state == self.state:
            return
        at = max(at, self.since)
        if at > self.since:
            self.done.append([self.state, self.since, at])
        self.state, self.since = state, at
        if state == 'break':
            self.rested_at = at

    def _short_break_over(self, now):
        if self.back_at is not None and now >= self.back_at:
            self.change('playing', self.back_at)

    def event(self, event, value, at):
        self._short_break_over(at)
        if event in ('login', 'resume'):
            self.change('playing', at)
        elif event in ('logout', 'logged_out_detected'):
            self.change('offline', at)
        elif event in ('seen_in_game', 'trip_start') and self.state == 'offline':
            self.change('playing', at)
        elif event == 'pause':
            self.change('paused', at)
        elif event in RESTS and self.state == 'playing':
            self.change('break', at)
            self.back_at = at + number(value)
        elif event == 'batch_ran' and self.rested_at is not None:   # this long into the last break
            self._repaint(self.rested_at, min(at, self.rested_at + number(value)), 'break', 'playing')
        elif event == 'long_break_start':
            self.break_marked = True
            if self.state != 'offline':
                self.change('break', at)
        elif event == 'long_break':
            if not self.break_marked:       # older logs only say it once the break is over
                self._repaint(at - number(value), at, 'playing', 'break')
            elif self.state == 'break':
                self.change('playing', at)
            self.break_marked = False

    def _repaint(self, start, end, old, new):
        if end > self.since:                # close the current stretch
            self.done.append([self.state, self.since, end])
            self.since = end
        self.done = repaint(self.done, start, end, old, new)

    def asleep(self, start, end):
        """The VM was suspended from start to end."""
        self._short_break_over(start)
        before = 'playing' if self.state == 'break' else self.state
        self.change('offline', start)
        self.change(before, end)

    def stretches(self, now):
        self._short_break_over(now)
        out = [list(x) for x in self.done]
        if now > self.since:
            out.append([self.state, self.since, now])
        return out


def number(value):
    try:
        return max(0.0, float(value))
    except (TypeError, ValueError):
        return 0.0


def name_key(name):
    """For comparing account names. The game treats capitals, spaces, - and _ as the same, and
    its fonts draw 0 and O alike, so a name read off the screen can't tell those two apart."""
    return re.sub(r'[\s_-]', '', str(name)).lower().replace('0', 'o')


# ------------------------------------------------------------------ sending
class Refused(Exception):
    """The dashboard answered, but didn't accept what we sent."""


def load_config():
    """The settings `setup` saved, or None on a VM that was never set up."""
    try:
        with open(CONFIG, encoding='utf-8') as f:
            config = json.load(f)
        if config['addresses'] and config['key'] and config['vm']:
            return config
    except (OSError, ValueError, KeyError, TypeError):
        pass
    return None


def split_address(address):
    host, _, port = address.partition(':')
    return host, int(port or DEFAULT_PORT)


def send(config, address, path, data, limit=2000):
    """Send to one address and return the answer's text. The key only signs the message, it is
    never sent. Raises Refused, OSError or HTTPException."""
    body = json.dumps(dict(data, sent_at=time.time())).encode()
    signature = hmac.new(config['key'].encode(), body, hashlib.sha256).hexdigest()
    connection = http.client.HTTPConnection(*split_address(address), timeout=TIMEOUT)
    try:
        connection.request('POST', path, body, {'Content-Type': 'application/json',
                                                'X-Signature': signature})
        answer = connection.getresponse()
        text = answer.read(limit).decode('utf-8', 'replace')
    finally:
        connection.close()
    if answer.status != 200:
        raise Refused(f'{answer.status} {text}')
    return text


def ask(config, path, data, limit=2000):
    """Send to the first address that answers (it's tried first from then on). Returns that
    address and the answer's text."""
    last = None
    for address in list(config['addresses']):
        try:
            text = send(config, address, path, data, limit)
        except (OSError, http.client.HTTPException, Refused) as error:
            last = error
            continue
        if config['addresses'][0] != address:
            config['addresses'].remove(address)
            config['addresses'].insert(0, address)
        return address, text
    raise last or OSError('no address to send to')


def post(config, path, data):
    """Send, when only the address that answered matters."""
    return ask(config, path, data)[0]


def unsent_path(run_id):
    return os.path.join(UNSENT, re.sub(r'[^\w.-]', '_', run_id) + '.json')


def keep(run):
    os.makedirs(UNSENT, exist_ok=True)
    path = unsent_path(run['id'])
    with open(path + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(run, f)
    os.replace(path + '.tmp', path)


def forget(run):
    try:
        os.remove(unsent_path(run['id']))
    except OSError:
        pass


def send_kept(config):
    """Send runs that couldn't be sent before. Returns how many went out."""
    sent = 0
    for path in sorted(glob.glob(os.path.join(UNSENT, '*.json'))):
        try:
            with open(path, encoding='utf-8') as f:
                run = json.load(f)
        except (OSError, ValueError):
            continue
        try:
            post(config, '/api/run', {'run': run})
        except Refused:
            continue                        # try the others; this one stays on disk
        try:
            os.remove(path)
        except OSError:
            pass
        sent += 1
    return sent


# ------------------------------------------------------------------ what it prints
class Console:
    """Sends everything this program prints, errors too, to the dashboard ("Show log" there).
    It still shows up here as well, line by line. Nothing in here may print."""
    LINES = 500                             # kept here, in case the dashboard has to catch up
    EVERY, WATCHED_EVERY = 10, 2            # seconds; the second while somebody has the log open
    OLD_DASHBOARD = 300                     # seconds to wait when it doesn't know about logs

    def __init__(self, config, run_id):
        self.config = dict(config, addresses=list(config['addresses']))     # ask() reorders them
        self.run_id, self.started = run_id, time.time()
        self.lock = threading.Lock()
        self.lines = collections.deque(maxlen=self.LINES)
        self.count = 0                      # lines printed so far
        self.sent = 0                       # of those, how many the dashboard has
        self.part = {}                      # the line each stream is in the middle of
        self.reachable = True
        self.over = threading.Event()
        self.sending = threading.Lock()
        sys.stdout, sys.stderr = _Copied(sys.stdout, self), _Copied(sys.stderr, self)
        threading.Thread(target=self._loop, daemon=True).start()
        atexit.register(self._close)

    def add(self, stream, text):
        with self.lock:
            *whole, self.part[stream] = (self.part.get(stream, '') + text).split('\n')
            self.lines += [line.rstrip()[:500] for line in whole]
            self.count += len(whole)

    def _send(self):
        """Returns whether somebody is watching."""
        with self.sending:
            for _ in range(2):              # twice if the dashboard was restarted and lost the log
                with self.lock:
                    oldest = self.count - len(self.lines)
                    first = max(self.sent, oldest)
                    lines = list(self.lines)[first - oldest:]
                _, text = ask(self.config, '/api/console', {
                    'vm': self.config['vm'], 'run': self.run_id, 'started': self.started,
                    'oldest': oldest, 'first': first, 'lines': lines})
                answer = json.loads(text)
                self.sent = int(answer['next'])
                if self.sent >= first:
                    break
            return bool(answer['watched'])

    def _loop(self):
        wait = self.WATCHED_EVERY
        while not self.over.wait(wait):
            try:
                wait = self.WATCHED_EVERY if self._send() else self.EVERY
                self.reachable = True
            except Exception as error:      # the script goes on whatever happens here
                self.reachable = False
                old = isinstance(error, Refused) and str(error).startswith('404')
                wait = self.OLD_DASHBOARD if old else self.EVERY

    def _close(self):
        """The last lines, maybe about a crash."""
        self.over.set()
        if self.reachable:
            try:
                self._send()
            except Exception:
                pass


class _Copied:
    """sys.stdout or sys.stderr, with a copy of everything for the Console."""

    def __init__(self, stream, console):
        self._stream, self._console = stream, console

    def write(self, text):
        self._console.add(id(self), text)
        if self._stream is not None:        # None when started without a window
            self._stream.write(text)
            if '\n' in text:
                self._stream.flush()
        return len(text)

    def flush(self):
        if self._stream is not None:
            self._stream.flush()

    def __getattr__(self, name):
        return getattr(self._stream, name)


# ------------------------------------------------------------------ a live run
class Reporter:
    """Follows one run. The session log passes its events on; a background thread sends."""

    def __init__(self, config, run_id, script, account, online, progress=lambda: None,
                 skills=lambda: None):
        self.config = config
        self.account = account              # function: the account's name, or None if unknown
        self.progress = progress            # function: run_progress.Progress.snapshot, or None
        self.skills = skills                # function: what functions2.check_skills() last saw, or None
        self.lock = threading.Lock()
        self.timeline = Timeline(time.time(), 'playing' if online else 'offline')
        self.last_tick = time.time()
        self.reachable = True
        self.over = threading.Event()
        self.wake = threading.Event()       # send now instead of at the next minute
        self.run = {'id': f"{config['vm']}/{run_id}", 'vm': config['vm'], 'script': script,
                    'preset': os.environ.get('OSRS_PRESET') or '', 'account': None,
                    'started': time.time(), 'ended': None, 'reason': None, 'trips': 0}
        self.thread = threading.Thread(target=self._loop, daemon=True)
        self.thread.start()
        atexit.register(self.finish, 'script closed')

    def event(self, event, value=''):
        with self.lock:
            self.timeline.event(event, value, time.time())
            if event == 'trip_end':
                self.run['trips'] += 1
        if event == 'account':              # don't lose the name if the script is killed soon
            self.wake.set()

    def _snapshot(self):
        with self.lock:
            now = self.run['ended'] or time.time()
            if now - self.last_tick > ASLEEP_AFTER:
                self.timeline.asleep(self.last_tick, now)
            self.last_tick = now
            try:
                progress = self.progress()
                problem = None
            except Exception as error:      # the run itself matters more
                progress, problem = None, repr(error)
            return dict(self.run, account=self.account() or None, as_of=now, progress=progress, progress_problem=problem,
                        skills=self.skills(),
                        stretches=self.timeline.stretches(now))

    def _tick(self):
        run = self._snapshot()
        if run['ended']:
            keep(run)                       # safe on disk before the script exits
        try:
            post(self.config, '/api/run', {'run': run})
        except (OSError, http.client.HTTPException, Refused) as error:
            keep(run)
            if self.reachable:
                print(f'Dashboard not reachable ({error}) - keeping this run here until it is', flush=True)
            self.reachable = False
            return
        if not self.reachable:
            print('Dashboard reachable again', flush=True)
        self.reachable = True
        forget(run)
        send_kept(self.config)

    def _loop(self):
        while True:
            self.wake.clear()
            over = self.over.is_set()
            try:
                self._tick()
            except Exception as error:      # reporting must never get in a script's way
                if self.reachable:
                    print(f'Dashboard update failed: {error!r}', flush=True)
                self.reachable = False
            if over:
                return
            self.wake.wait(EVERY_SECONDS)

    def finish(self, reason, stop=None):
        """stop: {'lines': [...], 'picture': base64 JPEG or None} of an unexpected stop."""
        with self.lock:
            if self.run['ended']:
                return
            self.run['ended'] = time.time()
            self.run['reason'] = reason
            self.run['stop'] = stop
        self.over.set()
        self.wake.set()
        self.thread.join(15)


def start(run_id, script, account, online, progress, skills):
    """Called by functions2.start_session_log. Returns a Reporter, or None if this VM isn't
    set up. online: function, is the character in the game right now?"""
    config = load_config()
    if not config:
        return None
    try:
        try:
            in_game = online()
        except Exception:
            in_game = True
        reporter = Reporter(config, run_id, script, account, in_game, progress, skills)
        Console(config, reporter.run['id'])
        return reporter
    except Exception as error:
        print(f'Not reporting to the dashboard: {error!r}')
        return None


# ------------------------------------------------------------------ runs from before
def rotation_sessions():
    """[(start, end or None, account, script and preset)] from logs/rotation_*.csv."""
    out = []
    for path in sorted(glob.glob(os.path.join(LOG_DIR, 'rotation_*.csv'))):
        day = os.path.basename(path)[len('rotation_'):-len('.csv')]
        with open(path, newline='', encoding='utf-8', errors='replace') as f:
            for row in csv.reader(f):
                if len(row) < 4:
                    continue
                try:
                    at = dt.datetime.strptime(f'{day} {row[0]}', '%Y-%m-%d %H:%M:%S').timestamp()
                except ValueError:
                    continue
                if row[1] == 'session_start':
                    out.append([at, None, row[2], row[3]])
                elif row[1] == 'session_end' and out and out[-1][2] == row[2]:
                    out[-1][1] = at
    return out


def old_run(path, vm, sessions):
    """The run in one session log, or None if it isn't one (or is still going)."""
    run_id = os.path.splitext(os.path.basename(path))[0]
    m = re.fullmatch(r'(.+)_(\d{4}-\d\d-\d\d_\d{6})', run_id)
    if not m:
        return None
    start = dt.datetime.strptime(m[2], '%Y-%m-%d_%H%M%S').timestamp()
    with open(path, newline='', encoding='utf-8', errors='replace') as f:
        rows = [r for r in csv.DictReader(f) if r.get('event')]
    if not rows or 'elapsed_min' not in rows[0]:
        return None
    reason = next((r.get('detail') for r in rows if r['event'] == 'stop'), None)
    if reason is None and time.time() - os.path.getmtime(path) < 1800:
        return None
    first = next((r['event'] for r in rows if r['event'] in (
        'login', 'logged_out_detected', 'trip_start', 'logout', 'long_break_start', *RESTS)), '')
    timeline = Timeline(start, 'offline' if first in ('login', 'logged_out_detected') else 'playing')
    at = start
    for r in rows:
        at = max(at, start + number(r['elapsed_min']) * 60)
        timeline.event(r['event'], r.get('value'), at)
    account = next((r.get('detail') for r in rows if r['event'] == 'account'), None)
    preset = ''
    for s_start, s_end, name, what in sessions:
        # the rotation starts the script, whose log opens a few seconds later
        if (s_start - 2 <= start <= (s_end or s_start + 300)
                and what.lower().startswith(m[1].lower() + '.py')):
            account, preset = name, what.partition(' ')[2]
    return {'id': f'{vm}/{run_id}', 'from_log': True, 'vm': vm, 'script': m[1],
            'preset': preset, 'account': account, 'started': start, 'ended': at, 'as_of': at,
            'reason': reason or 'the log just ends (window closed or crash)',
            'trips': sum(r['event'] == 'trip_end' for r in rows), 'stretches': timeline.stretches(at)}


def import_logs(config):
    sessions = rotation_sessions()
    sent = unknown = 0
    for path in sorted(glob.glob(os.path.join(LOG_DIR, '*.csv'))):
        if os.path.basename(path).startswith('rotation_'):
            continue
        try:
            run = old_run(path, config['vm'], sessions)
        except (OSError, ValueError, csv.Error) as error:
            print(f'  skipped {os.path.basename(path)}: {error}')
            continue
        if run:
            post(config, '/api/run', {'run': run})
            sent += 1
            unknown += not run['account']
    print(f'Sent {sent} old run(s).'
          + (f' {unknown} have no account name; pick it on the dashboard.' if unknown else ''))


# ------------------------------------------------------------------ clearing logs
def log_files():
    return glob.glob(os.path.join(LOG_DIR, '*.csv')) + glob.glob(os.path.join(LOG_DIR, '*.png'))


def drop_old_logs():
    """Delete logs and screenshots older than LOGS_KEEP_DAYS. Every script does this when it starts."""
    oldest = time.time() - LOGS_KEEP_DAYS * 86400
    deleted = 0
    for path in log_files():
        try:
            if os.path.getmtime(path) < oldest:
                os.remove(path)
                deleted += 1
        except OSError:
            pass                    # in use, or another script just deleted it
    if deleted:
        print(f'Deleted {deleted} log file(s) older than {LOGS_KEEP_DAYS} days')


def clear_logs():
    """Delete the session logs, rotation logs and screenshots in logs/. A run that is going on
    keeps its files: Windows won't delete an open log, and anything from the last few minutes
    is left alone. Today's hours in the rotation are not in logs/, so they stay."""
    old, recent = [], 0
    for path in log_files():
        if time.time() - os.path.getmtime(path) < CLEAR_KEEP_SECONDS:
            recent += 1
        else:
            old.append(path)
    if old:
        size = sum(os.path.getsize(p) for p in old) / 1e6
        answer = input(f'Delete {len(old)} files ({size:.1f} MB) from {LOG_DIR}? This cannot be undone. (y/n): ')
        if answer.strip().lower() not in ('y', 'yes'):
            print('Nothing deleted.')
            return
    deleted = 0
    for path in old:
        try:
            os.remove(path)
            deleted += 1
        except OSError:
            recent += 1
    print(f'Deleted {deleted} file(s).' + (f' Kept {recent} that are in use or only minutes old.' if recent else ''))


# ------------------------------------------------------------------ trades asked for on the dashboard
def trade_word(config, trade_id, state, text=''):
    """Tell the dashboard about a trade. state: 'claim' (may this VM start it?), 'running', 'done',
    'failed' or 'cancelled'. Returns True if it has to stop. Raises Refused, OSError or HTTPException."""
    _, answer = ask(config, '/api/trade/update', {'vm': config['vm'], 'id': trade_id, 'state': state, 'text': text})
    return bool(json.loads(answer)['cancel'])


def trade_over(config, trade, text):
    """A trade that didn't get to report its own end. If it did, this changes nothing."""
    try:
        trade_word(config, trade['id'], 'failed', text)
    except (OSError, http.client.HTTPException, Refused, ValueError, KeyError):
        pass                                # the dashboard notices that nothing comes any more


def trade_environment(trade):
    """For supply_trade.py."""
    return dict(os.environ, OSRS_TRADE=json.dumps(trade), OSRS_ACCOUNT=trade['account'], PYTHONUNBUFFERED='1')


def start_trade(config, trade):
    """Nothing else runs on this VM: start supply_trade.py in a window of its own. Returns it, or None."""
    if trade_word(config, trade['id'], 'claim', 'Starting on the VM'):
        return None
    try:
        python = os.path.join(os.path.dirname(sys.executable), 'python.exe') if os.name == 'nt' else sys.executable
        return subprocess.Popen([python, 'supply_trade.py'], cwd=HERE, env=trade_environment(trade),
                                creationflags=getattr(subprocess, 'CREATE_NEW_CONSOLE', 0))
    except OSError as error:
        trade_over(config, trade, f'could not start supply_trade.py: {error}')
        return None


# ------------------------------------------------------------------ "this VM is on"
def say_here():
    """Runs in the background, for as long as this VM is on."""
    lock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    try:
        lock.bind(('127.0.0.1', HERE_PORT))
    except OSError:
        return                              # already running
    child = trade = None
    while True:
        config = load_config()              # every time: setup may have been run again
        try:
            if config:
                if child and child.poll() is not None:
                    trade_over(config, trade, f'the trade script ended with code {child.returncode}')
                    child = None
                _, text = ask(config, '/api/here', {'vm': config['vm'], 'trades': not child}, 100_000)
                trade = json.loads(text).get('trade') or trade      # none from an older dashboard
                if json.loads(text).get('trade'):
                    child = start_trade(config, trade)
        except (OSError, http.client.HTTPException, Refused, ValueError, KeyError, AttributeError):
            pass                            # the main PC is off or updating: keep trying
        time.sleep(HERE_SECONDS)


def autostart():
    if os.name != 'nt':
        print('Starting with Windows only works on Windows; elsewhere run: python run_report.py here')
        return
    python = os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')       # no window
    program = os.path.join(HERE, 'run_report.py')
    path = os.path.join(os.environ['APPDATA'], r'Microsoft\Windows\Start Menu\Programs\Startup',
                        'osrs_vm_is_on.bat')
    with open(path, 'w') as f:
        f.write(f'@start "" "{python}" "{program}" here\n')
    # a copy from before an update would keep running until the next restart of Windows
    subprocess.run(['powershell', '-NoProfile', '-Command',
                    "Get-CimInstance Win32_Process -Filter \"Name='pythonw.exe'\" | "
                    "Where-Object { $_.CommandLine -like '*run_report.py* here*' } | "
                    "ForEach-Object { Stop-Process -Id $_.ProcessId -Force }"], capture_output=True)
    subprocess.Popen([python, program, 'here'], cwd=HERE,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    print('The dashboard now sees when this VM is on, also with nothing running. It starts with '
          f'Windows (delete {path} to undo).')


# ------------------------------------------------------------------ command line
def main():
    parser = argparse.ArgumentParser(description='Report runs to the dashboard on the main PC')
    commands = parser.add_subparsers(dest='command', required=True)
    s = commands.add_parser('setup')
    s.add_argument('addresses', help='addresses of the main PC, separated by commas')
    s.add_argument('key')
    s.add_argument('--vm', default=socket.gethostname(), help='a different name for every VM')
    commands.add_parser('test')
    commands.add_parser('import')
    commands.add_parser('autostart')
    commands.add_parser('here')
    commands.add_parser('clear-logs')
    args = parser.parse_args()
    if args.command == 'clear-logs':
        return clear_logs()
    if args.command == 'here':
        return say_here()

    if args.command == 'setup':
        config = {'addresses': [a.strip() for a in args.addresses.split(',') if a.strip()],
                  'key': args.key.strip(), 'vm': args.vm.strip()}
    else:
        config = load_config()
        if not config:
            sys.exit('This VM is not set up yet: run the setup line that dashboard.py shows on the main PC.')
    try:
        address = post(config, '/api/ping', {'vm': config['vm']})
    except Refused as error:
        sys.exit(f'The dashboard answered but said no: {error}')
    except (OSError, http.client.HTTPException) as error:
        sys.exit(f"Can't reach the dashboard ({error}). Is dashboard.py running on the main PC, "
                 f"and did you allow it through the firewall (python dashboard.py setup)?\n"
                 f"Tried: {', '.join(config['addresses'])}")
    print(f"Connected to the dashboard at {address} as {config['vm']}.")
    if args.command == 'setup':
        with open(CONFIG, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
        print('Saved. Scripts on this VM report from their next start.')
        autostart()
        print('To send the runs already in logs/: python run_report.py import')
    elif args.command == 'autostart':
        autostart()
    elif args.command == 'import':
        import_logs(config)
    kept = send_kept(config)
    if kept:
        print(f'Also sent {kept} run(s) that were waiting here.')


if __name__ == '__main__':
    main()
