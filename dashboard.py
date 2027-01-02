"""
Run dashboard for every account on every VM. Runs on the main PC; needs only Python.

    python dashboard.py setup     # once: firewall rule + start with Windows
    python dashboard.py           # start it (or restart it after an update) and open the page

On Windows it keeps running in the background, so the window can be closed.

The "Rotation" part of the page steers rotate.py on the VMs: script, preset, hold,
and the saved rotations: make, edit and switch them, on one VM or on all.
The "Trades" tab lets an account on a VM trade your main (supply_trade.py on the VM).
The VMs send their runs here (run_report.py). On start it prints the one line to paste on
each VM. The page is http://localhost:8765 on this PC. A phone opens this PC's address
instead and has to be let in once, with a code from "Use it on your phone" on the page.

Files (not in git): dashboard.json (settings and the key the VMs sign with) and
dashboard.db (all the history, the shared presets and what the page last
knew of the rotations: copy this file to back it up). "Start fresh" on the page empties
the history and leaves the old file beside it as dashboard.db.before-<date>.
When a script stops unexpectedly its VM also sends a picture of the game (about 100 KB). Those
are deleted after STOP_DAYS days, and only the newest STOP_LIMIT are kept.
item_names.json has the item names the Trades tab suggests, from the OSRS wiki's price list; it is
fetched again every week. Nothing about you goes out with that, and without internet it still works.
Settings in dashboard.json: "port" and "blackout" (hours shaded on the timeline,
Pacific; "auto" for the ones in blackout.py, null for none). All times on the page are Pacific. Hours are counted per
period: from the end of one blackout to the end of the next, like rotate.py does.
"""
import base64
import collections
import contextlib
import datetime as dt
import hashlib
import hmac
import http.client
import http.server
import json
import os
import re
import secrets
import signal
import socket
import sqlite3
import subprocess
import sys
import threading
import time
import urllib.parse
import urllib.request
import webbrowser

import blackout
import run_report
from run_report import name_key

HERE = os.path.dirname(os.path.abspath(__file__))
CONFIG = os.path.join(HERE, 'dashboard.json')
DATABASE = os.path.join(HERE, 'dashboard.db')
PAGE = os.path.join(HERE, 'dashboard.html')
DEFAULTS = {'port': 8765, 'key': '', 'blackout': 'auto'}
ROTATION_QUIET = 45             # seconds without a word before rotate.py counts as not running
ROTATION_FORGET = 14 * 86400    # a VM that hasn't rotated for this long leaves the page
HERE_QUIET = 100                # seconds without a word before a VM counts as off
VM_FORGET = 14 * 86400          # a VM not heard from for this long leaves the page
QUIET_AFTER = 200               # seconds without an update before a run counts as lost
CLOCK_SLACK = 90                # correct a VM's clock when it is off by more than this
MAX_BODY = 5_000_000
ITEMS = os.path.join(HERE, 'item_names.json')
ITEMS_FROM = 'https://prices.runescape.wiki/api/v1/osrs/mapping'
ITEMS_DAYS = 7                  # fetched again after this long
TRADE_WAITS = 4 * 3600          # a trade the VM didn't get to in this time is off
TRADE_QUIET = 150               # seconds without a word from the VM before a trade counts as lost
TRADE_LIMIT = 30                # how many the page shows
TRADE_SLOTS = 28
MOST = 2 ** 31 - 1              # the largest stack in the game
STATES = ('playing', 'break', 'paused', 'offline')
RUN_LIMIT = 300
STOP_DAYS = 14                  # how long the picture of an unexpected stop is kept
STOP_LIMIT = 200                # and how many at most
MAX_PICTURE = 1_000_000
CODE_SECONDS = 600              # how long the code that lets a phone in works
CODE_TRIES = 5                  # wrong codes before it stops working
COOKIE = 'osrs_dashboard'
COOKIE_DAYS = 400               # the most a browser allows; every visit starts it again
LOCK = threading.Lock()


def read_code():
    """The files this program runs from, to notice when an update has replaced them."""
    out = []
    for path in (os.path.abspath(__file__), os.path.abspath(run_report.__file__), os.path.abspath(blackout.__file__), PAGE):
        with open(path, 'rb') as f:
            out.append(f.read())
    return out


CODE = read_code()              # as it was at the start; the page is served from here too, so
                                # an update never pairs a new page with an old program


def outdated():
    try:
        return read_code() != CODE
    except OSError:                         # in the middle of an update
        return False


# ------------------------------------------------------------------ settings and storage
def load_config():
    config = dict(DEFAULTS)
    if os.path.exists(CONFIG):
        with open(CONFIG, encoding='utf-8') as f:
            config.update(json.load(f))
    if config['blackout'] == [2, 7]:             # the hours it used to write down by itself
        config['blackout'] = 'auto'
    if not config['key']:
        config['key'] = secrets.token_hex(16)
        with open(CONFIG, 'w', encoding='utf-8') as f:
            json.dump(config, f, indent=2)
    return config


@contextlib.contextmanager
def database():
    """One connection at a time; commits at the end."""
    with LOCK, contextlib.closing(sqlite3.connect(DATABASE)) as db, db:
        db.row_factory = sqlite3.Row
        yield db


def create_tables():
    with database() as db:
        db.executescript('''
            CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY, vm TEXT, script TEXT, preset TEXT,
                account TEXT,           -- as the VM reported it, NULL if it couldn't tell
                picked_account TEXT,    -- chosen on the page, wins over account
                started REAL, ended REAL, reason TEXT, trips INTEGER,
                as_of REAL,             -- how far this run is known
                progress TEXT);         -- JSON, see clean_progress; NULL for runs from old logs
            CREATE TABLE IF NOT EXISTS stretches (
                run_id TEXT, state TEXT, start REAL, end REAL);
            CREATE TABLE IF NOT EXISTS stops (              -- how the game looked at an unexpected stop
                run_id TEXT PRIMARY KEY, at REAL,
                lines TEXT,             -- JSON, the script's last status lines
                picture BLOB);          -- JPEG
            CREATE TABLE IF NOT EXISTS skills (             -- the skill levels a run saw last
                run_id TEXT PRIMARY KEY, at REAL,
                levels TEXT,            -- JSON {skill: level}, NULL if they couldn't be read
                picture BLOB);          -- JPEG of the skills tab, only if they couldn't be read
            CREATE TABLE IF NOT EXISTS listed_accounts (name TEXT);     -- your master list
            CREATE TABLE IF NOT EXISTS banned (key TEXT PRIMARY KEY, name TEXT, day TEXT);
            CREATE TABLE IF NOT EXISTS shared_presets (     -- shared_presets.py on the VMs
                script TEXT, name TEXT,
                settings TEXT,          -- JSON, NULL = deleted, so the VMs drop it too
                changed REAL, vm TEXT, PRIMARY KEY (script, name));
            CREATE TABLE IF NOT EXISTS vms (
                vm TEXT PRIMARY KEY, seen REAL,     -- the last word of any kind
                here REAL);             -- the last "this VM is on", NULL if it never says so
            CREATE TABLE IF NOT EXISTS rotations (          -- what rotate.py on each VM last said
                vm TEXT PRIMARY KEY, info TEXT, seen REAL);
            CREATE TABLE IF NOT EXISTS rotation_orders (    -- changes from the page, until the VM did them
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vm TEXT, account TEXT, action TEXT, value TEXT);
            CREATE TABLE IF NOT EXISTS trades (             -- asked for on the Trades tab
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                vm TEXT, account TEXT,
                partner TEXT,           -- your main
                world INTEGER,          -- NULL = where the account is
                items TEXT,             -- JSON [{name, amount: number or null for all}], what the account gives
                state TEXT,             -- waiting, running, done, failed, cancelled
                text TEXT,              -- what the VM last said about it
                cancel INTEGER,         -- you pressed Cancel while it was running
                created REAL, updated REAL);
            CREATE TABLE IF NOT EXISTS trade_vms (vm TEXT PRIMARY KEY, seen REAL);  -- last asked for trades
            CREATE TABLE IF NOT EXISTS phones (             -- devices let in with a code
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                token TEXT UNIQUE,      -- only its hash; the phone has the token itself
                name TEXT, added REAL, seen REAL);
            CREATE TABLE IF NOT EXISTS fresh_start (at REAL);           -- nothing before this counts
            CREATE INDEX IF NOT EXISTS stretches_run ON stretches (run_id);
            CREATE INDEX IF NOT EXISTS stretches_end ON stretches (end);
            CREATE INDEX IF NOT EXISTS runs_as_of ON runs (as_of);
        ''')
        if 'progress' not in [c['name'] for c in db.execute('PRAGMA table_info(runs)')]:
            db.execute('ALTER TABLE runs ADD COLUMN progress TEXT')     # a database from before


def clean_break(b):
    if not b or 'off' in b:
        return b and {'off': True}
    return {'on': bool(b['on']), 'seconds_left': max(0, int(b['seconds_left'])), 'seconds_done': max(0, int(b['seconds_done']))}


def clean_progress(run):
    """Exactly what the page expects (see run_progress.Progress.snapshot), as JSON. Without it:
    {'missing': why}, so the page can say so. A run is worth keeping either way."""
    if 'progress' not in run:
        return None if run.get('from_log') else json.dumps({'missing': 'old code'})
    p = run['progress']
    if p is None:
        return json.dumps({'missing': str(run.get('progress_problem') or 'not said')[:200]})
    def whole(value):
        return None if value is None else max(0, int(value))
    try:
        return json.dumps({
            'made': whole(p['made']) or 0, 'goal': whole(p['goal']), 'unit': str(p['unit'])[:40], 'step': str(p['step'])[:120],
            'seconds_left': whole(p['seconds_left']), 'limit': str(p['limit'] or ''),
            'at_most': bool(p.get('at_most')), 'seconds_done': whole(p.get('seconds_done')),
            'run_seconds_left': whole(p.get('run_seconds_left')), 'run_seconds_done': whole(p.get('run_seconds_done')),
            'break': clean_break(p.get('break')),
            'supplies': [{'slot': int(s['slot']), 'left': int(s['left']), 'rounded': bool(s['rounded'])}
                         for s in p['supplies'][:28]],
            'trips_left': whole(p['trips_left']), 'supply_seconds': whole(p['supply_seconds']),
            'left_out': [str(x)[:120] for x in p['left_out'][:20]]})
    except (TypeError, ValueError, KeyError, AttributeError, OverflowError) as error:
        return json.dumps({'missing': repr(error)[:200]})


def save_stop(db, run_id, at, stop):
    """Keep the picture and last lines of an unexpected stop."""
    try:
        lines = json.dumps([str(line)[:300] for line in stop['lines'][-30:]])
        picture = base64.b64decode(stop['picture'] or '', validate=True)
    except (TypeError, ValueError, KeyError):
        return
    if not picture.startswith(b'\xff\xd8') or len(picture) > MAX_PICTURE:
        picture = None
    db.execute('INSERT OR REPLACE INTO stops VALUES (?, ?, ?, ?)', (run_id, at, lines, picture))


def drop_old_stops(db):
    db.execute('DELETE FROM stops WHERE at < ? OR run_id NOT IN (SELECT run_id FROM stops ORDER BY at DESC LIMIT ?)',
               (time.time() - STOP_DAYS * 86400, STOP_LIMIT))


def save_skills(db, run_id, skills, shift):
    """Keep what the run's VM last saw on the skills tab: {'at', 'levels'} or {'at', 'picture'}."""
    try:
        at, levels, picture = float(skills['at']) + shift, None, None
        if skills.get('levels'):
            levels = {skill: int(skills['levels'][skill]) for skill in run_report.SKILLS}
            if not all(1 <= level <= 99 for level in levels.values()):
                return
            levels = json.dumps(levels)
        else:
            picture = base64.b64decode(skills['picture'], validate=True)
            if not picture.startswith(b'\xff\xd8') or len(picture) > MAX_PICTURE:
                return
    except (TypeError, ValueError, KeyError, AttributeError, OverflowError):
        return                              # the run itself is worth keeping either way
    db.execute('INSERT OR REPLACE INTO skills VALUES (?, ?, ?, ?)', (run_id, at, levels, picture))


def skills_data(db, listed):
    """{account: its newest skill levels}"""
    out = {}
    for row in db.execute('''SELECT s.*, r.account, r.picked_account, r.vm
                             FROM skills s JOIN runs r ON r.id = s.run_id ORDER BY s.at'''):
        out[account_of(row, listed)] = row
    return {name: {'at': row['at'], 'levels': row['levels'] and json.loads(row['levels']),
                   'picture': base64.b64encode(row['picture']).decode() if row['picture'] else None}
            for name, row in out.items()}


def load_stop(run_id):
    with database() as db:
        row = db.execute('SELECT * FROM stops WHERE run_id = ?', (run_id,)).fetchone()
    return row and {'lines': json.loads(row['lines']),
                    'picture': base64.b64encode(row['picture']).decode() if row['picture'] else None}


def save_run(run, sent_at):
    """Store a run as the VM sees it now, replacing what we had. Raises on bad data."""
    off = time.time() - float(sent_at)
    shift = off if abs(off) > CLOCK_SLACK else 0.0

    def text(key):
        return str(run.get(key) or '')[:300]
    run_id, as_of = text('id'), float(run['as_of']) + shift
    if not run_id:
        raise ValueError('no run id')
    stretches = []
    for state, start, end in run['stretches']:
        if state not in STATES or not float(start) <= float(end):
            raise ValueError('bad stretch')
        stretches.append((run_id, state, float(start) + shift, float(end) + shift))
    ended = float(run['ended']) + shift if run.get('ended') else None
    with database() as db:
        fresh = db.execute('SELECT MAX(at) AS at FROM fresh_start').fetchone()['at'] or 0
        if as_of <= fresh:
            return                          # from before the fresh start: a late update or an import
        stretches = [(i, state, max(a, fresh), b) for i, state, a, b in stretches if b > fresh]
        old = db.execute('SELECT as_of, ended FROM runs WHERE id = ?', (run_id,)).fetchone()
        if old and ended is None and (old['ended'] or old['as_of'] > as_of):
            return                          # an older update arriving late
        if old and old['ended'] and run.get('from_log'):
            # Reported live, which knows more than the old log, except for the short pauses:
            # those used to be reported as playing
            known = [tuple(r) for r in db.execute('SELECT state, start, end FROM stretches WHERE run_id = ? '
                                                  'ORDER BY start', (run_id,))]
            for _, state, a, b in stretches:
                if state == 'break':
                    known = run_report.repaint(known, a, b, 'playing', 'break')
            db.execute('DELETE FROM stretches WHERE run_id = ?', (run_id,))
            db.executemany('INSERT INTO stretches VALUES (?, ?, ?, ?)', [(run_id, *x) for x in known])
            return
        db.execute('''
            INSERT INTO runs (id, vm, script, preset, account, started, ended, reason, trips, as_of, progress)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ON CONFLICT (id) DO UPDATE SET
                account = COALESCE(excluded.account, account), ended = excluded.ended,
                started = excluded.started, reason = excluded.reason, trips = excluded.trips,
                as_of = excluded.as_of, 
                progress = CASE WHEN excluded.progress IS NULL OR (excluded.progress LIKE '{"missing"%'
                                AND progress NOT LIKE '{"missing"%') THEN progress ELSE excluded.progress END''',
                   (run_id, text('vm'), text('script'), text('preset'), text('account') or None,
                    max(float(run['started']) + shift, fresh), ended, text('reason') or None,
                    int(run.get('trips') or 0), as_of, clean_progress(run)))
        db.execute('DELETE FROM stretches WHERE run_id = ?', (run_id,))
        db.executemany('INSERT INTO stretches VALUES (?, ?, ?, ?)', stretches)
        if run.get('stop'):
            save_stop(db, run_id, ended or as_of, run['stop'])
        if run.get('skills'):
            save_skills(db, run_id, run['skills'], shift)
        drop_old_stops(db)


class Consoles:
    """What the scripts and rotate.py on the VMs print. Only in memory: after a restart the VMs
    send what they still have. See run_report.Console."""
    LINES, RUNS = 500, 60                   # kept per run, and of how many runs
    WATCHED = 10                            # seconds since the page last asked

    def __init__(self):
        self.lock = threading.Lock()
        self.runs = {}                      # run id -> log, the one heard from last at the end

    def receive(self, data):
        run_id, started = str(data['run'])[:300], float(data['started'])
        first, oldest = int(data['first']), int(data['oldest'])
        lines = [str(line)[:500] for line in data['lines']]
        if not run_id or not 0 <= oldest <= first:
            raise ValueError('bad log')
        with self.lock:
            log = self.runs.pop(run_id, None)
            if not log or log['started'] != started:        # new, or the program was started again
                log = {'started': started, 'next': 0, 'asked': log['asked'] if log else 0,
                       'lines': collections.deque(maxlen=self.LINES)}
            self.runs[run_id] = log
            while len(self.runs) > self.RUNS:
                del self.runs[next(iter(self.runs))]
            if first <= log['next'] or first == oldest:     # else some are missing: ask for them
                log['lines'] += lines[max(0, log['next'] - first):]
                log['next'] = max(log['next'], first + len(lines))
            return {'next': log['next'], 'watched': time.time() - log['asked'] < self.WATCHED}

    def show(self, run_id):
        with self.lock:
            log = self.runs.get(run_id)
            if log:
                log['asked'] = time.time()
            return log and {'lines': list(log['lines'])}

    def names(self):
        with self.lock:
            return list(self.runs)


CONSOLES = Consoles()


def heard_from(vm, here):
    """A VM sent something. here: it was only to say that it is on."""
    vm, now = str(vm or '').strip()[:300], time.time()
    if vm:
        with database() as db:
            db.execute('''INSERT INTO vms VALUES (?, ?, ?) ON CONFLICT (vm) DO UPDATE SET
                          seen = excluded.seen, here = COALESCE(excluded.here, here)''', (vm, now, now if here else None))


def pick_account(run_id, name):
    with database() as db:
        done = db.execute('UPDATE runs SET picked_account = ? WHERE id = ?',
                          (str(name).strip()[:60] or None, str(run_id)))
        return done.rowcount > 0


def save_list(names):
    """Replace the master list of account names. Two spellings of one name count once."""
    clean = {name_key(n): str(n).strip()[:60] for n in names if name_key(n)}
    with database() as db:
        db.execute('DELETE FROM listed_accounts')
        db.executemany('INSERT INTO listed_accounts VALUES (?)', [(n,) for n in clean.values()])


def load_list(db):
    return {name_key(r['name']): r['name'] for r in db.execute('SELECT name FROM listed_accounts')}


def set_banned(name, day):
    """day: 'YYYY-MM-DD', or None to take the ban back."""
    name = str(name).strip()[:60]
    if not name_key(name):
        raise ValueError('no name')
    with database() as db:
        db.execute('DELETE FROM banned WHERE key = ?', (name_key(name),))
        if day:
            db.execute('INSERT INTO banned VALUES (?, ?, ?)',
                       (name_key(name), name, dt.date.fromisoformat(day).isoformat()))


def shared_presets(script):
    """{name: settings, or None for a deleted one}"""
    with database() as db:
        rows = db.execute('SELECT name, settings FROM shared_presets WHERE script = ?', (str(script),))
        return {r['name']: json.loads(r['settings']) if r['settings'] else None for r in rows}


def save_shared_preset(script, name, settings, base, force, vm):
    """settings None deletes. False, and nothing changes, if the preset is no longer what the
    VM last saw (base) - unless force."""
    if not script or not name or not isinstance(settings, (dict, type(None))):
        raise ValueError('bad preset')
    with database() as db:
        row = db.execute('SELECT settings FROM shared_presets WHERE script = ? AND name = ?',
                         (str(script), str(name))).fetchone()
        now = json.loads(row['settings']) if row and row['settings'] else None
        if now is not None and now not in (base, settings) and not force:
            return False
        db.execute('INSERT OR REPLACE INTO shared_presets VALUES (?, ?, ?, ?, ?)',
                   (str(script), str(name), None if settings is None else json.dumps(settings),
                    time.time(), str(vm)[:300]))
        return True


# ------------------------------------------------------------------ steering the rotations
def rotation_exchange(vm, info, done, sent_at):
    """rotate.py on a VM says how things are (every few seconds) and which orders it carried
    out. Returns the orders still to do."""
    vm = str(vm).strip()[:300]
    if not vm:
        raise ValueError('no VM name')
    off = time.time() - float(sent_at)
    since = float(info['doing'].get('since') or sent_at) + (off if abs(off) > CLOCK_SLACK else 0)
    clean = {                               # exactly what the page expects, whatever was sent
        'doing': {'since': since, **{k: str(info['doing'].get(k) or '')
                                     for k in ('what', 'account', 'script', 'preset', 'run')}},
        'daily_hours': float(info['daily_hours']),
        'notes': {str(k): str(v)[:300] for k, v in info['notes'].items()},
        'accounts': [{'name': str(a['name']), 'script': str(a['script']), 'preset': str(a['preset']),
                      'hold': bool(a['hold']), 'hours': float(a['hours']),
                      'benched': str(a['benched'])[:300] if a['benched'] else None} for a in info['accounts']],
        'presets': {str(script): {'file': str(names['file']), 'here': [str(n) for n in names['here']],
                                  'linked': [str(n) for n in names['linked']]}
                    for script, names in info['presets'].items()}}
    if 'rotations' in info:                 # a VM from before saved rotations doesn't have them
        clean['rotation'] = str(info['rotation'])
        clean['rotations'] = [{'name': str(r['name']), 'accounts': clean_jobs(r['accounts'])}
                              for r in info['rotations']]
        clean['known'] = [str(n) for n in info['known']]
    with database() as db:
        db.execute('INSERT OR REPLACE INTO rotations VALUES (?, ?, ?)', (vm, json.dumps(clean), time.time()))
        db.executemany('DELETE FROM rotation_orders WHERE vm = ? AND id = ?', [(vm, int(i)) for i in done])
        return [{'id': r['id'], 'account': r['account'], 'action': r['action'], 'value': json.loads(r['value'])}
                for r in db.execute('SELECT * FROM rotation_orders WHERE vm = ? ORDER BY id', (vm,))]


def clean_jobs(accounts):
    return [{key: str(a[key]) for key in ('name', 'script', 'preset')} for a in accounts]


def expected_rotations(info, orders):
    """(the one that is on, {name: accounts}) once the VM has carried out these orders."""
    on, saved = info['rotation'], {r['name']: r['accounts'] for r in info['rotations']}
    for order in orders:
        value = json.loads(order['value'])
        if order['action'] == 'save':
            if value['was'] in saved:
                saved = {(value['name'] if n == value['was'] else n): a for n, a in saved.items()}
                on = value['name'] if on == value['was'] else on
            saved[value['name']] = value['accounts']
        elif order['action'] == 'forget' and value['name'] != on:
            saved.pop(value['name'], None)
        elif order['action'] == 'use' and value['name'] in saved:
            on = value['name']
    return on, saved


def order_rotation(vm, account, action, value):
    """A change made on the page. The VM fetches it within seconds, or when rotate.py starts
    there. A newer change of the same kind replaces one that wasn't fetched yet, except for
    saved and deleted rotations: those are all carried out, in order."""
    if action in ('use', 'save', 'forget'):
        return order_rotations(vm, action, value)
    if action == 'job':
        value = {'script': str(value['script']), 'preset': str(value['preset'])}
    elif action in ('hold', 'again'):
        value = bool(value)
    elif action == 'end':                   # run: which one, so a late order can't end the next
        value = {'run': str(value['run']), 'rest': bool(value['rest'])}
    else:
        raise ValueError('unknown action')
    with database() as db:
        row = db.execute('SELECT info FROM rotations WHERE vm = ?', (str(vm),)).fetchone()
        info = json.loads(row['info']) if row else {'accounts': [], 'doing': {}}
        # the one playing may not be in the rotation any more, after a switch
        if account not in [a['name'] for a in info['accounts']] and not (
                action == 'end' and account and account == info['doing'].get('account')):
            raise ValueError('no such account in the rotation')
        db.execute('DELETE FROM rotation_orders WHERE vm = ? AND account = ? AND action = ?', (vm, account, action))
        db.execute('INSERT INTO rotation_orders (vm, account, action, value) VALUES (?, ?, ?, ?)',
                   (vm, account, action, json.dumps(value)))


def order_rotations(vm, action, value):
    """A change to the saved rotations of a VM. Kept as an order without an account."""
    clean = {'name': str(value['name']).strip()[:60]}
    if action == 'use':
        clean['hold'] = bool(value['hold'])
    elif action == 'save':                  # was: the name it had, '' for a new one
        clean.update(was=str(value['was']), accounts=clean_jobs(value['accounts']))
    with database() as db:
        row = db.execute('SELECT info FROM rotations WHERE vm = ?', (str(vm),)).fetchone()
        info = json.loads(row['info']) if row else {}
        if 'rotations' not in info:
            raise ValueError('this VM has no saved rotations')
        _, saved = expected_rotations(info, db.execute(
            "SELECT action, value FROM rotation_orders WHERE vm = ? AND account = '' ORDER BY id", (vm,)).fetchall())
        if action == 'save':
            names = [a['name'] for a in clean['accounts']]
            if not clean['name'] or not names or len(set(names)) < len(names):
                raise ValueError('bad rotation')
            if clean['was'] and clean['was'] not in saved:
                raise ValueError('no such rotation')
            if clean['name'].casefold() in [n.casefold() for n in saved if n != clean['was']]:
                raise ValueError('that name is taken')
        elif clean['name'] not in saved:
            raise ValueError('no such rotation')
        if action == 'use':
            db.execute("DELETE FROM rotation_orders WHERE vm = ? AND action = 'use'", (vm,))
        db.execute('INSERT INTO rotation_orders (vm, account, action, value) VALUES (?, ?, ?, ?)',
                   (vm, '', action, json.dumps(clean)))


def rotation_data(db, now):
    out = []
    shared = {}
    for r in db.execute('SELECT script, name FROM shared_presets WHERE settings IS NOT NULL'):
        shared.setdefault(r['script'], []).append(r['name'])
    for row in db.execute('SELECT * FROM rotations WHERE seen > ? ORDER BY vm', (now - ROTATION_FORGET,)):
        info = json.loads(row['info'])
        jobs = []
        for script, names in info['presets'].items():
            # presets shared from another VM that this one hasn't fetched yet; it does when picked
            more = [n for n in shared.get(names['file'], [])
                    if n not in names['linked'] and n not in names['here']]
            jobs.append([script, sorted(names['here'] + more, key=str.lower)])
        waiting, changes = {}, []
        for o in db.execute('SELECT account, action, value FROM rotation_orders WHERE vm = ? ORDER BY id', (row['vm'],)):
            if not o['account']:
                changes.append(o)
                continue
            waiting.setdefault(o['account'], {})[o['action']] = json.loads(o['value'])
        for a in info['accounts']:
            a['waiting'] = waiting.get(a['name'], {})
            a['note'] = info['notes'].get(a['name'])
        out.append({'vm': row['vm'], 'seen': row['seen'], 'jobs': jobs, 'accounts': info['accounts'],
                    'doing': info['doing'], 'daily_hours': info['daily_hours'],
                    'saved': saved_rotations(info, changes), 'waiting': waiting,
                    'running': now - row['seen'] < ROTATION_QUIET and info['doing'].get('what') != 'stopped'})
    return out


def saved_rotations(info, changes):
    """The saved rotations as the page shows them: with the changes the VM doesn't have yet.
    None if the scripts on the VM are from before there were any."""
    if 'rotations' not in info:
        return None
    on, saved = expected_rotations(info, changes)
    return {'on': on, 'all': [{'name': name, 'accounts': accounts} for name, accounts in saved.items()],
            'known': info['known'], 'waiting': bool(changes), 'note': info['notes'].get(''),
            # the accounts the VM told us about are about to be replaced
            'changing': on != info['rotation'] or saved[on] != clean_jobs(info['accounts'])}


def vm_data(db, now, listed, rotations):
    """What every VM is doing. state: 'running' a script, 'rotation' (rotate.py is on, between
    sessions), 'free', 'off', or 'quiet': no script, and it can't tell us whether it is on."""
    vms = {r['vm']: dict(r) for r in db.execute('SELECT * FROM vms')}
    last_run = {}
    for row in db.execute('SELECT * FROM runs ORDER BY started'):
        old = last_run.get(row['vm'])
        if old is None or is_live(row, now) or not is_live(old, now):
            last_run[row['vm']] = row
        vm = vms.setdefault(row['vm'], {'vm': row['vm'], 'seen': 0, 'here': None})
        vm['seen'] = max(vm['seen'], row['as_of'])
    out = []
    for name, vm in vms.items():
        if now - vm['seen'] > VM_FORGET:
            continue
        run = last_run.get(name)
        rotation = next((r for r in rotations if r['vm'] == name and r['running']), None)
        if run and is_live(run, now):
            state = 'running'
        elif rotation:
            state = 'rotation'
        elif now - vm['seen'] < HERE_QUIET and vm['here']:
            state = 'free'
        else:
            state = 'off' if vm['here'] else 'quiet'
        out.append({'vm': name, 'state': state, 'seen': vm['seen'],
                    'run': describe(run, now, listed) if run else None,
                    'doing': rotation['doing'] if rotation else None})
    return sorted(out, key=lambda v: [int(p) if p.isdigit() else p.lower() for p in re.split(r'(\d+)', v['vm'])])


# ------------------------------------------------------------------ trades
def new_trade(data):
    """Asked for on the page. The VM fetches it within seconds if it has nothing else to do."""
    def text(key):
        value = str(data[key]).strip()[:60]
        if not value:
            raise ValueError(f'no {key}')
        return value
    vm, account, partner, items = text('vm'), text('account'), text('partner'), {}
    if name_key(account) == name_key(partner):
        raise ValueError('an account cannot trade itself')
    for item in data['items']:
        name, amount = ' '.join(str(item['name']).split())[:60], item['amount']
        if not name or not name.isascii() or not name.isprintable():
            raise ValueError('bad item name')
        if amount is not None and not 1 <= int(amount) <= MOST:
            raise ValueError('bad amount')
        old = items.get(name.casefold())        # the same item twice: together
        if old:
            both = None in (amount, old['amount'])
            old['amount'] = None if both else min(MOST, old['amount'] + int(amount))
        else:
            items[name.casefold()] = {'name': name, 'amount': None if amount is None else int(amount)}
    if len(items) > TRADE_SLOTS:
        raise ValueError('too many items')
    world = int(data['world']) if data.get('world') else None
    if world is not None and not 300 < world < 1000:
        raise ValueError('bad world')
    now = time.time()
    with database() as db:
        return db.execute("""INSERT INTO trades (vm, account, partner, world, items, state, text, cancel, created, updated)
                             VALUES (?, ?, ?, ?, ?, 'waiting', '', 0, ?, ?)""",
                          (vm, account, partner, world, json.dumps(list(items.values())), now, now)).lastrowid


def cancel_trade(trade_id):
    """One that hasn't started, or whose VM is gone, is off at once. Else the VM hears it in seconds."""
    now = time.time()
    with database() as db:
        db.execute("""UPDATE trades SET state = 'cancelled', updated = ? WHERE id = ?
                      AND (state = 'waiting' OR state = 'running' AND updated < ?)""", (now, int(trade_id), now - TRADE_QUIET))
        db.execute("UPDATE trades SET cancel = 1 WHERE id = ? AND state = 'running'", (int(trade_id),))


def trade_update(vm, trade_id, state, text):
    """The VM says how a trade goes. state 'claim': it wants to start it. Returns whether it has to stop."""
    if state not in ('claim', 'running', 'done', 'failed', 'cancelled'):
        raise ValueError('bad state')
    with database() as db:
        db.execute('INSERT OR REPLACE INTO trade_vms VALUES (?, ?)', (str(vm), time.time()))
        row = db.execute('SELECT * FROM trades WHERE id = ? AND vm = ?', (int(trade_id), str(vm))).fetchone()
        if not row or row['state'] not in ('waiting', 'running') or state == 'claim' and row['state'] != 'waiting':
            return True                         # over already, or somebody else does it
        db.execute('UPDATE trades SET state = ?, text = ?, updated = ? WHERE id = ?',
                   ('running' if state == 'claim' else state, str(text)[:500], time.time(), row['id']))
        return bool(row['cancel'])


def drop_old_trades(db, now):
    """You have long stopped waiting for these."""
    db.execute("""UPDATE trades SET state = 'failed', text = 'the VM did not get to it in time', updated = ?
                  WHERE state = 'waiting' AND created < ?""", (now, now - TRADE_WAITS))


def next_trade(vm, rotating):
    """The trade this VM has to do now, or None. rotating: rotate.py asks, which does it between two
    runs. Else the background program asks, and then nothing else may be using the mouse."""
    vm, now = str(vm), time.time()
    with database() as db:
        db.execute('INSERT OR REPLACE INTO trade_vms VALUES (?, ?)', (vm, now))
        drop_old_trades(db, now)
        if db.execute("SELECT 1 FROM trades WHERE vm = ? AND state = 'running' AND updated > ?",
                      (vm, now - TRADE_QUIET)).fetchone():
            return None
        rows = db.execute("SELECT * FROM trades WHERE vm = ? AND state = 'waiting' ORDER BY id", (vm,)).fetchall()
        playing = accounts_elsewhere(db, vm, now) if rows else set()
        row = next((r for r in rows if name_key(r['account']) not in playing), None)
        if not row:
            return None
        if not rotating:
            busy = db.execute('SELECT 1 FROM runs WHERE vm = ? AND ended IS NULL AND as_of > ?', (vm, now - QUIET_AFTER)).fetchone()
            rotation = db.execute('SELECT * FROM rotations WHERE vm = ? AND seen > ?', (vm, now - ROTATION_QUIET)).fetchone()
            if busy or rotation and json.loads(rotation['info'])['doing'].get('what') != 'stopped':
                return None
        return {'id': row['id'], 'account': row['account'], 'partner': row['partner'], 'world': row['world'],
                'items': json.loads(row['items'])}


def accounts_elsewhere(db, vm, now):
    """Accounts (name_key) in use on another VM than this one: logging in here would fail, or throw them out."""
    out = {name_key(r['picked_account'] or r['account'] or '') for r in db.execute(
        'SELECT * FROM runs WHERE vm != ? AND ended IS NULL AND as_of > ?', (vm, now - QUIET_AFTER))}
    for r in db.execute('SELECT info FROM rotations WHERE vm != ? AND seen > ?', (vm, now - ROTATION_QUIET)):
        doing = json.loads(r['info'])['doing']
        if doing.get('what') in ('playing', 'ending', 'trading'):
            out.add(name_key(doing['account']))
    return (out | {name_key(name) for name in trading_elsewhere(db, vm, now)}) - {''}


def trading_elsewhere(db, vm, now):
    return [r['account'] for r in db.execute("SELECT account FROM trades WHERE vm != ? AND state = 'running' AND updated > ?",
                                             (vm, now - TRADE_QUIET))]


def trades_data(now):
    with database() as db:
        drop_old_trades(db, now)
        rows = db.execute('SELECT * FROM trades ORDER BY id DESC LIMIT ?', (TRADE_LIMIT,)).fetchall()
        able = {r['vm']: r['seen'] for r in db.execute('SELECT * FROM trade_vms')}
    return {'trades': [{'id': r['id'], 'vm': r['vm'], 'account': r['account'], 'partner': r['partner'], 'world': r['world'],
                        'items': json.loads(r['items']), 'text': r['text'], 'cancel': bool(r['cancel']),
                        'created': r['created'], 'updated': r['updated'],
                        'state': 'lost' if r['state'] == 'running' and now - r['updated'] > TRADE_QUIET else r['state']}
                       for r in rows],
            'able': sorted(vm for vm, seen in able.items() if now - seen < HERE_QUIET)}


def item_names():
    """Names of everything that can be traded, [] as long as they were never fetched."""
    try:
        with open(ITEMS, encoding='utf-8') as f:
            return json.load(f)
    except (OSError, ValueError):
        return []


def fetch_item_names():
    """In the background, once a week."""
    while True:
        try:
            old = time.time() - os.path.getmtime(ITEMS) > ITEMS_DAYS * 86400
        except OSError:
            old = True
        if old:
            try:
                request = urllib.request.Request(ITEMS_FROM, headers={'User-Agent': 'item name list for a private page'})
                with urllib.request.urlopen(request, timeout=30) as answer:
                    names = {str(item['name']) for item in json.load(answer)} | {'Coins', 'Platinum token'}
                with open(ITEMS + '.tmp', 'w', encoding='utf-8') as f:
                    json.dump(sorted(names, key=str.lower), f)
                os.replace(ITEMS + '.tmp', ITEMS)
            except (OSError, ValueError, KeyError, TypeError, http.client.HTTPException):
                pass                            # no internet just now: the page does without
        time.sleep(3600)


def start_fresh():
    """Empty the run history. The account list, bans and shared presets stay; the old history is kept in a
    copy, whose name is returned. Pictures of stops are not kept, they'd only take up room. A run
    that is going on counts from now."""
    copy = f'{DATABASE}.before-{time.strftime("%Y-%m-%d_%H%M%S")}'
    with database() as db:
        db.execute('DELETE FROM stops')
        db.commit()
        with contextlib.closing(sqlite3.connect(copy)) as backup:
            db.backup(backup)
            backup.execute('VACUUM')        # or the copy keeps the empty room of the pictures
        db.execute('DELETE FROM runs')
        db.execute('DELETE FROM stretches')
        db.execute('DELETE FROM skills')
        db.execute('INSERT INTO fresh_start VALUES (?)', (time.time(),))
    return os.path.basename(copy)


# ------------------------------------------------------------------ letting phones in
class PairingCode:
    """The code this PC's page shows. It works once, for a short while, for a few tries."""
    def __init__(self):
        self.lock = threading.Lock()
        self.code, self.until, self.tries = None, 0, 0

    def new(self):
        with self.lock:
            self.code = f'{secrets.randbelow(10 ** 6):06d}'
            self.until, self.tries = time.monotonic() + CODE_SECONDS, CODE_TRIES
            return self.code

    def use(self, given):
        with self.lock:
            if self.code is None or time.monotonic() > self.until:
                return False
            good = hmac.compare_digest(self.code.encode(), given.encode())
            self.tries -= 1
            if good or not self.tries:
                self.code = None
            return good


PAIRING = PairingCode()


def token_hash(token):
    return hashlib.sha256(token.encode()).hexdigest()


def device_name(user_agent):
    for word, name in (('iPhone', 'iPhone'), ('iPad', 'iPad'), ('Android', 'Android phone'),
                       ('Windows', 'Windows PC'), ('Macintosh', 'Mac or iPad')):
        if word in user_agent:
            return name
    return 'Other device'


def add_phone(name):
    token = secrets.token_urlsafe(32)
    with database() as db:
        db.execute('INSERT INTO phones (token, name, added, seen) VALUES (?, ?, ?, ?)',
                   (token_hash(token), name, time.time(), time.time()))
    return token


def known_phone(token):
    with database() as db:
        return db.execute('UPDATE phones SET seen = ? WHERE token = ?',
                          (time.time(), token_hash(token))).rowcount > 0


def list_phones():
    with database() as db:
        return [dict(r) for r in db.execute('SELECT id, name, added, seen FROM phones ORDER BY added')]


def remove_phone(phone_id):
    with database() as db:
        db.execute('DELETE FROM phones WHERE id = ?', (int(phone_id),))


# What a device that isn't let in yet gets instead of the dashboard
CODE_PAGE = b"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>Account dashboard</title><style>
:root { color-scheme: light dark; }
body { font: 16px/1.5 system-ui, sans-serif; max-width: 340px; margin: 12vh auto 0; padding: 0 20px; }
h1 { font-size: 20px; }
input, button { font: inherit; width: 100%; box-sizing: border-box; padding: 12px; margin-top: 12px; border-radius: 8px; border: 1px solid #888; }
input { font-size: 24px; letter-spacing: 6px; text-align: center; }
button { background: #2370cd; border-color: #2370cd; color: #fff; }
</style></head><body><h1>Let this device in</h1>
<p>On the main PC, open the dashboard, go to "Use it on your phone" and press "Get a code". Type the code here. You only do this once.</p>
<form><input id="code" inputmode="numeric" autocomplete="one-time-code" maxlength="6" aria-label="Code" required><button>Open the dashboard</button></form>
<p id="note" role="status"></p>
<script>
document.querySelector('form').addEventListener('submit', async e => {
  e.preventDefault();
  const note = document.getElementById('note'), code = document.getElementById('code');
  try {
    const r = await fetch('/api/pair', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({code: code.value.trim()})});
    if (r.ok) return location.replace('/');
    note.textContent = "That code didn't work. Codes last 10 minutes and work once; get a new one on the PC if this keeps happening.";
    code.select();
  } catch (error) { note.textContent = "Can't reach the main PC. Is it on, and is this device on the same network?"; }
});
</script></body></html>
"""


# ------------------------------------------------------------------ what the page shows
# A period runs from the end of one blackout to the end of the next and goes by the day it starts on
# (blackout.period). Pacific time whatever this PC's own time zone is. Worked out here because Python on
# Windows comes without a list of time zones.
def pacific(at):
    """The date and time in Pacific at this moment (seconds since 1970)."""
    utc = dt.datetime(1970, 1, 1) + dt.timedelta(seconds=at)
    first = lambda month: dt.datetime(utc.year, month, 1)
    sunday = lambda d: d + dt.timedelta(days=(6 - d.weekday()) % 7)
    # daylight time: second Sunday of March to first Sunday of November, both at 2 AM Pacific
    summer = sunday(first(3)) + dt.timedelta(days=7, hours=10) <= utc < sunday(first(11)) + dt.timedelta(hours=9)
    return utc - dt.timedelta(hours=7 if summer else 8)


def period_start(day):
    """When the period that goes by this day starts, in seconds since 1970."""
    start = dt.datetime.combine(day, dt.time()) + dt.timedelta(minutes=blackout.END)
    at = (start - dt.datetime(1970, 1, 1)).total_seconds() + 7 * 3600
    return at if pacific(at) == start else at + 3600


def period_end(day):
    return period_start(day + dt.timedelta(days=1))


def parse_day(text):
    return dt.date.fromisoformat(text) if text else None


def account_of(row, listed):
    """The run's account, spelled as on the master list; one that isn't listed as it was read."""
    name = row['picked_account'] or row['account']
    return listed.get(name_key(name), name) if name else f"Unknown ({row['vm']})"


def is_live(row, now):
    return row['ended'] is None and now - row['as_of'] < QUIET_AFTER


def describe(row, now, listed):
    live = is_live(row, now)
    progress = json.loads(row['progress']) if row['progress'] else {'missing': None}
    missing = progress.get('missing')
    return {'id': row['id'], 'account': account_of(row, listed), 'vm': row['vm'], 'script': row['script'],
            'preset': row['preset'], 'start': row['started'], 'end': row['ended'] or row['as_of'],
            'live': live, 'trips': row['trips'],
            'known': bool(row['picked_account'] or row['account']),
            'picked': bool(row['picked_account']),
            'progress': None if 'missing' in progress else progress, 'no_progress': missing,
            'reason': None if live else row['reason'] or 'lost contact (script or VM closed)'}


def stretches_between(db, start, end):
    rows = db.execute('''SELECT s.state, s.start, s.end, r.account, r.picked_account, r.vm
                         FROM stretches s JOIN runs r ON r.id = s.run_id
                         WHERE s.end > ? AND s.start < ? ORDER BY s.start''', (start, end))
    listed = load_list(db)
    for row in rows:
        yield account_of(row, listed), row['state'], max(row['start'], start), min(row['end'], end)


def hours_by_account(db, start, end):
    out = {}
    listed = load_list(db)
    for row in db.execute('''SELECT s.state, SUM(MIN(s.end, ?) - MAX(s.start, ?)) AS secs, r.account, r.picked_account, r.vm
                             FROM stretches s JOIN runs r ON r.id = s.run_id
                             WHERE s.end > ? AND s.start < ? GROUP BY s.run_id, s.state''', (end, start, start, end)):
        hours = out.setdefault(account_of(row, listed), dict.fromkeys(STATES, 0.0))
        hours[row['state']] += row['secs'] / 3600
    return out


def simpler(stretches):
    """For drawing: without the pauses that are too short to see on a day."""
    out = []
    for state, a, b in stretches:
        if out and a - out[-1][2] < 1 and (state == out[-1][0] or b - a < 45):
            out[-1][2] = b
        else:
            out.append([state, a, b])
    return out


def page_data(day=None, days=14):
    """Everything the page needs. day: the period on the timeline, None = the one going on."""
    now = time.time()
    today = blackout.period(pacific(now))
    line_start, line_end = period_start(day or today), period_end(day or today)
    dates = [today - dt.timedelta(days=n) for n in range(days - 1, -1, -1)]
    with database() as db:
        listed = load_list(db)
        latest = {}                         # each account's newest run
        for row in db.execute('SELECT * FROM runs ORDER BY started'):
            name = account_of(row, listed)
            old = latest.get(name)
            if old is None or is_live(row, now) or not is_live(old, now):
                latest[name] = row
        banned = {r['key']: r for r in db.execute('SELECT * FROM banned')}
        everyone = {name_key(n): n for n in [r['name'] for r in banned.values()] + list(latest)}
        everyone.update(listed)             # accounts without any runs show up too
        names = sorted(everyone.values(), key=lambda n: (n.startswith('Unknown ('), name_key(n) in banned, n.lower()))
        states = {}
        for name, row in latest.items():
            if is_live(row, now):
                last = db.execute('SELECT state FROM stretches WHERE run_id = ? ORDER BY end DESC, start DESC LIMIT 1',
                                  (row['id'],)).fetchone()
                states[name] = last['state'] if last else 'playing'
        period_hours = hours_by_account(db, period_start(today), now)
        history = {name: [None] * days for name in names}
        for i, date in enumerate(dates):
            end = min(now, period_end(date))
            for name, hours in hours_by_account(db, period_start(date), end).items():
                history[name][i] = hours
        line = {name: [] for name in names}
        for name, state, a, b in stretches_between(db, line_start, line_end):
            line[name].append([state, a, b])
        line_hours = hours_by_account(db, line_start, line_end)
        line_runs = [describe(r, now, listed) for r in db.execute(
            'SELECT * FROM runs WHERE started < ? AND as_of > ? ORDER BY started', (line_end, line_start))]
        runs = [describe(r, now, listed) for r in db.execute(
            'SELECT * FROM runs ORDER BY started DESC LIMIT ?', (RUN_LIMIT,))]
        played = {}
        stops = [r['run_id'] for r in db.execute('SELECT run_id FROM stops')]
        skills = skills_data(db, listed)
        rotations = rotation_data(db, now)
        vms = vm_data(db, now, listed, rotations)
        for row in db.execute('SELECT run_id, state, SUM(end - start) AS secs FROM stretches '
                              'WHERE run_id IN (SELECT id FROM runs ORDER BY started DESC LIMIT ?) '
                              'GROUP BY run_id, state', (RUN_LIMIT,)):
            played.setdefault(row['run_id'], {})[row['state']] = row['secs'] / 3600
    for run in runs:
        run['hours'] = played.get(run['id'], {})
    config = load_config()
    return {
        'now': now, 'outdated': outdated(), 'list': sorted(listed.values(), key=str.lower),
        'blackout': [blackout.START / 60, blackout.END / 60] if config['blackout'] == 'auto' else config['blackout'],
        'blackout_end': blackout.in_words(blackout.END),
        'accounts': [{'name': n, 'state': states.get(n), 'listed': name_key(n) in listed,
                      'run': describe(latest[n], now, listed) if n in latest else None,
                      'banned': banned[name_key(n)]['day'] if name_key(n) in banned else None,
                      'skills': skills.get(n),
                      'period': period_hours.get(n, {})} for n in names],
        'period': {'day': today.isoformat(), 'start': period_start(today), 'end': period_end(today)},
        'timeline': {'start': line_start, 'end': line_end, 'runs': line_runs, 'hours': line_hours,
                     'stretches': {name: simpler(x) for name, x in line.items()}},
        'history': {'days': [d.isoformat() for d in dates], 'hours': history},
        'rotations': rotations, 'vms': vms, 'logs': CONSOLES.names(),
        'stops': stops, 'runs': runs, 'runs_cut': len(runs) == RUN_LIMIT,
    }


# ------------------------------------------------------------------ the web server
def my_addresses():
    """Addresses a VM can try, most likely first. The PC's name still works if the
    addresses change; 10.0.2.2 is how VirtualBox's default network reaches this PC."""
    found = []
    try:
        with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
            s.connect(('192.0.2.1', 9))     # sends nothing, only picks the outgoing address
            found.append(s.getsockname()[0])
    except OSError:
        pass
    try:
        found += socket.gethostbyname_ex(socket.gethostname())[2]
    except OSError:
        pass
    found = [a for a in found if not a.startswith(('127.', '169.254.'))]
    return list(dict.fromkeys(found + [socket.gethostname(), '10.0.2.2']))


class Handler(http.server.BaseHTTPRequestHandler):
    config = None
    timeout = 20

    def log_message(self, *args):
        pass

    def answer(self, status, body, kind='application/json', token=None):
        data = body if isinstance(body, bytes) else json.dumps(body).encode()
        self.send_response(status)
        self.send_header('Content-Type', f'{kind}; charset=utf-8')
        self.send_header('Content-Length', str(len(data)))
        self.send_header('Cache-Control', 'no-store')
        self.send_header('X-Frame-Options', 'DENY')
        if token:
            self.send_header('Set-Cookie', f'{COOKIE}={token}; Max-Age={COOKIE_DAYS * 86400}; '
                                           'Path=/; HttpOnly; SameSite=Lax')
        self.end_headers()
        self.wfile.write(data)

    def on_this_pc(self):
        """The Host check stops a website you visit from reading the page through your browser."""
        host = (self.headers.get('Host') or '').rsplit(':', 1)[0].lower()
        return self.client_address[0] == '127.0.0.1' and host in ('localhost', '127.0.0.1')

    def phone_token(self):
        """The token of a device that was let in, else None. Browsers keep it per address, so
        another website never gets to send it, and it works whatever address this PC has."""
        for part in (self.headers.get('Cookie') or '').split(';'):
            name, _, token = part.strip().partition('=')
            if name == COOKIE and known_phone(token):
                return token
        return None

    def may_view(self):
        """The page shows account names and steers the VMs: only this PC and devices you let in."""
        return self.on_this_pc() or self.phone_token() is not None

    def do_GET(self):
        url = urllib.parse.urlparse(self.path)
        here = self.on_this_pc()
        token = None if here else self.phone_token()
        if not here and not token:
            if url.path == '/':
                return self.answer(403, CODE_PAGE, 'text/html')
            return self.answer(403, {'error': 'this device is not let in'})
        if url.path == '/':
            return self.answer(200, CODE[-1], 'text/html', token)
        if url.path == '/api/data':
            query = dict(urllib.parse.parse_qsl(url.query))
            try:
                day, days = parse_day(query.get('day')), min(90, max(1, int(query.get('days', 14))))
            except ValueError:
                return self.answer(400, {'error': 'bad date'})
            # only this PC can let phones in or remove them
            return self.answer(200, {**page_data(day, days), 'phones': list_phones() if here else None})
        if url.path == '/api/stop':
            stop = load_stop(dict(urllib.parse.parse_qsl(url.query)).get('run'))
            return self.answer(200 if stop else 404, stop or {'error': 'not kept any more'})
        if url.path == '/api/trades':
            return self.answer(200, trades_data(time.time()))
        if url.path == '/api/items':
            return self.answer(200, {'names': item_names()})
        if url.path == '/api/log':
            log = CONSOLES.show(dict(urllib.parse.parse_qsl(url.query)).get('run'))
            return self.answer(200 if log else 404, log or {'error': 'not kept any more'})
        return self.answer(404, {'error': 'not found'})

    def do_POST(self):
        try:
            size = int(self.headers.get('Content-Length') or 0)
        except ValueError:
            size = -1
        if not 0 < size <= MAX_BODY:
            return self.answer(413, {'error': 'bad size'})
        body = self.rfile.read(size)
        try:
            if self.path in ('/api/pair', '/api/phone/code', '/api/phone/remove'):
                if self.headers.get('Content-Type') != 'application/json':
                    return self.answer(403, {'error': 'not allowed'})
                data = json.loads(body)
                if self.path == '/api/pair':
                    if not PAIRING.use(str(data['code'])):
                        return self.answer(403, {'error': 'wrong code'})
                    return self.answer(200, {}, token=add_phone(device_name(self.headers.get('User-Agent') or '')))
                if not self.on_this_pc():
                    return self.answer(403, {'error': 'only on the main PC'})
                if self.path == '/api/phone/remove':
                    remove_phone(data['id'])
                    return self.answer(200, {})
                return self.answer(200, {'code': PAIRING.new(), 'minutes': CODE_SECONDS // 60,
                                         'address': f"http://{my_addresses()[0]}:{self.config['port']}"})
            if self.path in ('/api/account', '/api/list', '/api/banned', '/api/fresh', '/api/order',
                             '/api/trade/new', '/api/trade/cancel'):      # from the page
                if not self.may_view() or self.headers.get('Content-Type') != 'application/json':
                    return self.answer(403, {'error': 'not allowed'})
                data = json.loads(body)
                if self.path == '/api/list':
                    save_list(data['names'])
                    return self.answer(200, {})
                if self.path == '/api/banned':
                    set_banned(data['account'], data['day'])
                    return self.answer(200, {})
                if self.path == '/api/order':
                    order_rotation(data['vm'], data['account'], data['action'], data['value'])
                    return self.answer(200, {})
                if self.path == '/api/trade/new':
                    return self.answer(200, {'id': new_trade(data)})
                if self.path == '/api/trade/cancel':
                    cancel_trade(data['id'])
                    return self.answer(200, {})
                if self.path == '/api/fresh':
                    return self.answer(200, {'copy': start_fresh()})
                return self.answer(200 if pick_account(data['run'], data['account']) else 404, {})
            signature = hmac.new(self.config['key'].encode(), body, hashlib.sha256).hexdigest()
            if not hmac.compare_digest(signature.encode(), (self.headers.get('X-Signature') or '').encode()):
                return self.answer(403, {'error': 'wrong key - run the setup line from dashboard.py again'})
            data = json.loads(body)
            heard_from(data['run'].get('vm') if self.path == '/api/run' else data.get('vm'), self.path == '/api/here')
            if self.path == '/api/console':
                return self.answer(200, CONSOLES.receive(data))
            if self.path == '/api/presets/list':
                return self.answer(200, {'presets': shared_presets(data['script'])})
            if self.path == '/api/presets/save':
                return self.answer(200, {'saved': save_shared_preset(
                    data['script'], data['name'], data['settings'], data['base'], data['force'], data['vm'])})
            if self.path == '/api/rotation':
                orders = rotation_exchange(data['vm'], data['rotation'], data['done'], data['sent_at'])
                with database() as db:
                    busy = trading_elsewhere(db, str(data['vm']), time.time())
                return self.answer(200, {'orders': orders, 'busy': busy,
                                         'trade': next_trade(data['vm'], True) if data.get('trades') else None})
            if self.path == '/api/trade/update':
                return self.answer(200, {'cancel': trade_update(data['vm'], data['id'], data['state'], data['text'])})
            if self.path == '/api/here' and data.get('trades'):
                return self.answer(200, {'trade': next_trade(data['vm'], False)})
            if self.path == '/api/run':
                save_run(data['run'], data['sent_at'])
            elif self.path not in ('/api/ping', '/api/here'):
                return self.answer(404, {'error': 'not found'})
            return self.answer(200, {'ok': True})
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            return self.answer(400, {'error': f'bad data: {error!r}'})


class Server(http.server.ThreadingHTTPServer):
    daemon_threads = True
    allow_reuse_address = os.name != 'nt'   # on Windows it would let two copies run at once

    def handle_error(self, request, client_address):
        if not isinstance(sys.exc_info()[1], OSError):      # a dropped connection is fine
            super().handle_error(request, client_address)


# ------------------------------------------------------------------ commands
def vm_line(config):
    port = '' if config['port'] == 8765 else f":{config['port']}"
    addresses = ','.join(a + port for a in my_addresses())
    return f"python run_report.py setup {addresses} {config['key']} --vm VM1"


def answers(config):
    """Is a dashboard with our key running on this PC?"""
    try:
        run_report.post({'addresses': [f"127.0.0.1:{config['port']}"], 'key': config['key']}, '/api/ping', {})
        return True
    except (OSError, http.client.HTTPException, run_report.Refused):
        return False


def listening_pids(netstat, port):
    """Process ids that listen on a port, from the output of `netstat -ano -p TCP`. The word
    LISTENING differs per Windows language, so go by the other side being empty."""
    pids = set()
    for line in netstat.splitlines():
        parts = line.split()
        if (len(parts) >= 5 and parts[0] == 'TCP' and parts[1].endswith(f':{port}')
                and parts[2] == '0.0.0.0:0' and parts[-1].isdigit()):
            pids.add(int(parts[-1]))
    return pids - {0, os.getpid()}


def stop_running(config):
    """Stop the copy that is running now, whatever its version. Only called when it answered to
    our key, so this can't hit another program. The database survives this at any moment."""
    out = subprocess.run(['netstat', '-ano', '-p', 'TCP'], capture_output=True, text=True, errors='replace').stdout
    for pid in listening_pids(out, config['port']):
        os.kill(pid, signal.SIGTERM)
    for _ in range(20):
        if not answers(config):
            return True
        time.sleep(0.25)
    return False


def pythonw():
    return os.path.join(os.path.dirname(sys.executable), 'pythonw.exe')


def start(config):
    """Windows: (re)start the dashboard in the background and open the page."""
    page = f"http://localhost:{config['port']}"
    if answers(config):
        print('Replacing the copy that is running...')
        if not stop_running(config):
            sys.exit('Could not stop it. End pythonw.exe in Task Manager (Details tab), then run this again.')
    program = os.path.join(HERE, 'dashboard.py')
    subprocess.Popen([pythonw(), program, '--no-browser'], cwd=HERE,
                     creationflags=subprocess.DETACHED_PROCESS | subprocess.CREATE_NEW_PROCESS_GROUP)
    for _ in range(40):
        if answers(config):
            break
        time.sleep(0.25)
    else:
        sys.exit('It did not start. To see why, run: python dashboard.py --no-browser')
    print(f'Dashboard: {page}  (it keeps running in the background)')
    print(f"\nOn each VM, once (change VM1 to that VM's own name):\n\n  {vm_line(config)}\n", flush=True)
    webbrowser.open(page)


def serve(config):
    """Be the dashboard, until stopped."""
    create_tables()
    Handler.config = config
    threading.Thread(target=fetch_item_names, daemon=True).start()
    for tries_left in range(9, -1, -1):         # the port can take a moment to come free
        try:
            server = Server(('', config['port']), Handler)
            break
        except OSError as error:
            if not tries_left or answers(config):
                sys.exit(f"Port {config['port']} is taken ({error}): another copy or another program uses it.")
            time.sleep(0.5)
    print(f"Dashboard: http://localhost:{config['port']}  (Ctrl+C to stop)")
    print(f"\nOn each VM, once (change VM1 to that VM's own name):\n\n  {vm_line(config)}\n", flush=True)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass


def setup(config):
    """Windows only: let the VMs in through the firewall and start at sign-in."""
    if os.name != 'nt':
        sys.exit('setup is for Windows; elsewhere just run dashboard.py')
    import ctypes
    rule = 'OSRS dashboard'
    commands = (f'netsh advfirewall firewall delete rule name="{rule}" & '
                f'netsh advfirewall firewall add rule name="{rule}" dir=in action=allow protocol=TCP '
                f"localport={config['port']} remoteip=localsubnet profile=any")
    print('Windows will ask for permission to add a firewall rule (devices on your own network only).')
    if ctypes.windll.shell32.ShellExecuteW(None, 'runas', 'cmd.exe', f'/c "{commands}"', None, 0) <= 32:
        print('Firewall rule NOT added (permission refused). VMs may not be able to connect.')
    startup = os.path.join(os.environ['APPDATA'], r'Microsoft\Windows\Start Menu\Programs\Startup')
    path = os.path.join(startup, 'osrs_dashboard.bat')
    with open(path, 'w') as f:
        f.write(f'@start "" "{pythonw()}" "{os.path.join(HERE, "dashboard.py")}" --no-browser\n')
    print(f'It will start with Windows, without a window (delete {path} to undo).')
    start(config)


def main():
    config = load_config()
    if sys.argv[1:] == ['setup']:
        return setup(config)
    if sys.argv[1:] not in ([], ['--no-browser']):
        sys.exit(__doc__)
    if os.name == 'nt' and '--no-browser' not in sys.argv:      # the autostart uses --no-browser
        return start(config)
    serve(config)


if __name__ == '__main__':
    main()
