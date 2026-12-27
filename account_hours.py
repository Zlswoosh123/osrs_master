"""
Playable hours: when each account may be logged in.

    python account_hours.py               # show the plan for the next 7 days
    python account_hours.py add NAME ...  # give accounts a window, offset from the others
    python account_hours.py exempt NAME   # leave an account out (no window, no blackout)

Every account gets its own daily window. Nothing on the list may be online during the
blackout (2 AM - 7 AM). All times are Pacific, whatever this PC's clock is set to.
Each day an account's start and end move a little, some days are short and a few are off;
the plan for a day is always the same however often you ask, so rotate.py and scripts
started by hand agree on it.

rotate.py adds its accounts by itself. Accounts that are not on the list (your mains) are
never held back. Edit account_hours.json to change anything; it's per VM, not in git.
Playing outside the hours on purpose: set OSRS_IGNORE_HOURS=1 before starting a script by
hand (rotate.py ignores that setting).
"""
import datetime as dt
import json
import os
import random
import re
import sys
import time

HERE = os.path.dirname(os.path.abspath(__file__))
FILE = os.path.join(HERE, 'account_hours.json')
DEFAULTS = {
    'blackout': ['02:00', '07:00'],
    'window_hours': 8,              # for accounts added from now on
    'daily_cap_hours': 5,           # for accounts added from now on
    'shift_minutes': 30,            # start and end each move by up to this much per day
    'short_day_chance': 0.2,        # these days get 40-75% of the usual cap
    'day_off_chance': 0.07,
    'accounts': {},
}
BEFORE_BLACKOUT_MIN = (15, 35)      # stop this long before it: scripts only stop between trips
GRID_MIN = 15                       # new windows start on a quarter hour


# ------------------------------------------------------------------ time
def pacific(epoch):
    """Pacific wall-clock time. Worked out here because Python on Windows has no time zone
    data of its own. Daylight saving: 2nd Sunday of March to 1st Sunday of November."""
    utc = dt.datetime.fromtimestamp(epoch, dt.timezone.utc).replace(tzinfo=None)

    def sunday(month, nth, utc_hour):
        first = dt.datetime(utc.year, month, 1, utc_hour)
        return first + dt.timedelta(days=(6 - first.weekday()) % 7 + 7 * (nth - 1))
    summer = sunday(3, 2, 10) <= utc < sunday(11, 1, 9)
    return utc - dt.timedelta(hours=7 if summer else 8)


def now():
    return pacific(time.time())


def parse_time(text):
    """'08:00', '8:30 PM' or '8 pm' -> minutes after midnight."""
    m = re.fullmatch(r'\s*(\d{1,2})(?::(\d{2}))?\s*([ap]m)?\s*', str(text), re.I)
    if m:
        hour, minute, half = int(m[1]), int(m[2] or 0), (m[3] or '').lower()
        if minute < 60 and (1 <= hour <= 12 if half else hour < 24):
            return ((hour % 12 + 12 * (half == 'pm')) if half else hour) * 60 + minute
    raise ValueError(f'"{text}" is not a time (use 08:00 or 8:00 PM)')


def clock(when):
    return when.strftime('%I:%M %p').lstrip('0')


# ------------------------------------------------------------------ the file
_LAST_GOOD = [None]


def load():
    """The settings. If the file has a mistake in it (say, you're halfway through editing),
    the last good ones this program read; ValueError if there are none."""
    try:
        _LAST_GOOD[0] = read_file()
    except ValueError:
        if _LAST_GOOD[0] is None:
            raise
    return _LAST_GOOD[0]


def read_file():
    """The settings in the file (defaults if there's no file). ValueError if it has a mistake."""
    config = dict(DEFAULTS, accounts={})
    try:
        with open(FILE, encoding='utf-8-sig') as f:         # -sig: Notepad may add a marker
            config.update(json.load(f))
    except FileNotFoundError:
        return config
    except (TypeError, ValueError) as error:
        raise ValueError(f'account_hours.json has a mistake in it: {error}') from None
    try:
        blackout_minutes(config)
        for key, default in DEFAULTS.items():
            if isinstance(default, (int, float)):
                config[key] = float(config[key])
        for entry in config['accounts'].values():
            if not entry.get('exempt'):
                parse_time(entry['start'])
                if float(entry['hours']) <= 0 or float(entry['daily_cap']) < 0:
                    raise ValueError('hours must be above 0')
    except (KeyError, TypeError, AttributeError, ValueError) as error:
        raise ValueError(f'account_hours.json has a mistake in it: {error!r}') from None
    return config


def save(config):
    with open(FILE + '.tmp', 'w', encoding='utf-8') as f:
        json.dump(config, f, indent=2)
    os.replace(FILE + '.tmp', FILE)


def find(name, config):
    """This account's entry, or None if it isn't on the list or is exempt."""
    for listed, entry in config['accounts'].items():
        if name and listed.casefold() == name.casefold():
            return None if entry.get('exempt') else entry
    return None


# ------------------------------------------------------------------ the plan
def blackout_minutes(config):
    """(start, length) of the blackout in minutes."""
    start, end = (parse_time(t) for t in config['blackout'])
    return start, (end - start) % 1440


def play_day(when=None, config=None):
    """The playing day a moment belongs to. It starts when the blackout ends, so an evening
    that runs past midnight still counts as the same day."""
    config = config or load()
    start, length = blackout_minutes(config)
    return ((when or now()) - dt.timedelta(minutes=(start + length) % 1440)).date()


def day_start(day, config):
    start, length = blackout_minutes(config)
    return dt.datetime.combine(day, dt.time()) + dt.timedelta(minutes=(start + length) % 1440)


def plan(name, day, config):
    """(start, end, cap in hours) for a listed account on that playing day; None = day off."""
    entry = find(name, config)
    rng = random.Random(f'{name.casefold()}|{day.isoformat()}')     # same answer every time
    rolls = [rng.random() for _ in range(6)]                        # always drawn, fixed order
    if rolls[0] < config['day_off_chance']:
        return None
    opens = day_start(day, config)
    margin = BEFORE_BLACKOUT_MIN[0] + rolls[1] * (BEFORE_BLACKOUT_MIN[1] - BEFORE_BLACKOUT_MIN[0])
    closes = opens + dt.timedelta(minutes=1440 - blackout_minutes(config)[1] - margin)

    start = dt.datetime.combine(day, dt.time()) + dt.timedelta(minutes=parse_time(entry['start']))
    if start < opens:                                               # e.g. a 12:30 AM start
        start += dt.timedelta(days=1)
    end = start + dt.timedelta(hours=float(entry['hours']))
    shift = float(config['shift_minutes'])
    start += dt.timedelta(minutes=(2 * rolls[2] - 1) * shift)
    end += dt.timedelta(minutes=(2 * rolls[3] - 1) * shift)
    if start < opens:                                               # don't always start on the dot
        start = opens + dt.timedelta(minutes=rolls[2] * shift)
    end = min(end, closes)
    if end <= start:
        return None
    cap = float(entry['daily_cap'])
    if rolls[4] < config['short_day_chance']:
        cap *= 0.4 + 0.35 * rolls[5]
    return start, end, cap


def minutes_left(name, when=None, config=None):
    """Minutes until this account has to be offline: 0 = not now, inf = not on the list."""
    config = config or load()
    if find(name, config) is None:
        return float('inf')
    when = when or now()
    today = plan(name, play_day(when, config), config)
    if today is None or not today[0] <= when < today[1]:
        return 0.0
    return (today[1] - when).total_seconds() / 60


def minutes_to_blackout(name, when=None, config=None):
    """Minutes until the next blackout starts, 0 during it (inf if not on the list)."""
    config = config or load()
    length = blackout_minutes(config)[1]
    if not length or find(name, config) is None:
        return float('inf')
    when = when or now()
    starts = day_start(play_day(when, config), config) + dt.timedelta(minutes=1440 - length)
    return max(0.0, (starts - when).total_seconds() / 60)


def cap_today(name, when=None, config=None):
    """Hours this account may play this playing day (inf if not on the list)."""
    config = config or load()
    if find(name, config) is None:
        return float('inf')
    today = plan(name, play_day(when, config), config)
    return today[2] if today else 0.0


def next_open(name, when=None, config=None, skip_today=False):
    """When this account may next log in. skip_today: it's done for this playing day.
    None if nothing opens in the next month (e.g. a window entirely inside the blackout)."""
    config = config or load()
    when = when or now()
    day = play_day(when, config)
    if find(name, config) is None:
        return day_start(day + dt.timedelta(days=1), config) if skip_today else when
    for ahead in range(1 if skip_today else 0, 31):
        p = plan(name, day + dt.timedelta(days=ahead), config)
        if p and p[1] > when:
            return max(p[0], when)
    return None


def problem(name):
    """None if this account may be online now, else the reason it can't."""
    try:
        config = load()
        if minutes_left(name, config=config) > 0:
            return None
        opens = next_open(name, config=config)
    except ValueError as error:
        return str(error)
    return f'outside playable hours ({name}' + (f', next {opens:%a} {clock(opens)} PT)' if opens else ')')


# ------------------------------------------------------------------ adding accounts
def add(names):
    """Give accounts that aren't on the list a window that starts as far as possible from
    the others' starts. The first one is random, so VMs don't all get the same hours."""
    config = read_file()
    listed = {n.casefold() for n in config['accounts']}
    begin, blackout = blackout_minutes(config)
    begin = (begin + blackout) % 1440
    length = min(float(config['window_hours']) * 60, 1440 - blackout)
    choices = range(0, int(1440 - blackout - length) + 1, GRID_MIN)       # minutes after it ends
    added = []
    for name in names:
        if name.casefold() in listed:
            continue
        taken = [(parse_time(e['start']) - begin) % 1440
                 for e in config['accounts'].values() if not e.get('exempt')]
        room = {c: min((abs(c - t) for t in taken), default=0) for c in choices}
        start = random.choice([c for c in choices if room[c] == max(room.values())]) + begin
        config['accounts'][name] = {'start': f'{start // 60 % 24:02d}:{start % 60:02d}',
                                    'hours': round(length / 60, 2),
                                    'daily_cap': config['daily_cap_hours']}
        listed.add(name.casefold())
        added.append(name)
    if added:
        save(config)
    return added


def exempt(name):
    config = read_file()
    config['accounts'] = {n: e for n, e in config['accounts'].items() if n.casefold() != name.casefold()}
    config['accounts'][name] = {'exempt': True}
    save(config)


def show(days=7):
    config = read_file()
    print(f"Now {now():%a} {clock(now())} PT. Blackout {' to '.join(config['blackout'])} PT.")
    if not config['accounts']:
        print('No accounts yet - rotate.py adds its own, or: python account_hours.py add NAME')
    today = play_day(config=config)
    for name, entry in config['accounts'].items():
        if entry.get('exempt'):
            print(f'\n{name}: exempt')
            continue
        print(f"\n{name}: from {entry['start']} for {entry['hours']}h, up to {entry['daily_cap']}h a day")
        for ahead in range(days):
            day = today + dt.timedelta(days=ahead)
            p = plan(name, day, config)
            print(f'  {day:%a %b %d}  ' + (f'{clock(p[0]):>8} - {clock(p[1]):>8}  up to {p[2]:.1f}h'
                                           if p else 'day off'))


if __name__ == '__main__':
    command, names = (sys.argv[1] if len(sys.argv) > 1 else 'show'), sys.argv[2:]
    try:
        if command == 'add' and names:
            done = add(names)
            print(f"Added {', '.join(done)}\n" if done else 'Already on the list\n')
        elif command == 'exempt' and len(names) == 1:
            exempt(names[0])
        elif command != 'show':
            sys.exit(__doc__)
        show()
    except ValueError as error:
        sys.exit(str(error))
