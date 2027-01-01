"""
Blackout: nobody is online from 2:30 AM to 10:30 AM Pacific, whatever this PC's clock is set to.

    python blackout.py                 # what the time is, and who the blackout doesn't apply to
    python blackout.py exempt NAME     # leave an account out on this VM (a main, say)
    python blackout.py include NAME    # put it back

Every script on functions2's session log keeps to it: it stops 15-35 minutes before (they
only stop between trips), logs out, and won't start or log in until the blackout is over.
rotate.py waits and goes on in the morning by itself; a script started by hand just ends.
To play through it on purpose: set OSRS_IGNORE_BLACKOUT=1 before starting a script by hand
(rotate.py ignores that).
"""
import datetime as dt
import json
import os
import random
import sys
import time

START, END = 2 * 60 + 30, 10 * 60 + 30     # minutes after midnight, Pacific (the dashboard uses these too)
STOP_BEFORE = (15, 35)              # minutes; differs per account and day
BACK_AFTER = (0, 20)                # rotate.py: minutes after the end before an account is back


def in_words(minutes):
    return f"{minutes // 60 % 12 or 12}:{minutes % 60:02d} {'PM' if minutes // 60 % 24 >= 12 else 'AM'}"


TEXT = f'blackout (nobody online from {in_words(START)} to {in_words(END)} Pacific)'
FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'blackout.json')   # not in git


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


def in_minutes(minutes):
    return now() + dt.timedelta(minutes=minutes)


def clock(when):
    return when.strftime('%I:%M %p').lstrip('0')


# ------------------------------------------------------------------ who it applies to
def _same(name):
    return ' '.join(name.replace('_', ' ').split()).casefold()


def exempt_names():
    try:
        with open(FILE, encoding='utf-8-sig') as f:         # -sig: Notepad may add a marker
            return [str(n) for n in json.load(f)['exempt']]
    except (OSError, ValueError, KeyError, TypeError):
        return []                                           # can't tell: it applies to everyone


def applies(name):
    """An account we can't name keeps to the blackout too."""
    return not name or _same(name) not in {_same(n) for n in exempt_names()}


# ------------------------------------------------------------------ when
def _next_end(when):
    end = dt.datetime.combine(when.date(), dt.time()) + dt.timedelta(minutes=END)
    return end if when < end else end + dt.timedelta(days=1)


def period(when=None):
    """The day a moment belongs to when a day runs from the end of one blackout to the end of the
    next: 1 AM still belongs to the day before. rotate.py counts daily hours by it."""
    return (_next_end(when or now()) - dt.timedelta(days=1)).date()


def next_period(when=None):
    """When the next one of those days starts."""
    return _next_end(when or now())


def _vary(name, day, span, what):
    """Somewhere in span, the same every time you ask about this account and day."""
    return random.Random(f"{what}|{_same(name or '')}|{day}").uniform(*span)


def minutes_to_start(name, when=None):
    """Minutes until the blackout itself: 0 during it, inf for an exempt account."""
    if not applies(name):
        return float('inf')
    when = when or now()
    start = _next_end(when) - dt.timedelta(minutes=END - START)
    return max(0.0, (start - when).total_seconds() / 60)


def minutes_left(name, when=None):
    """Minutes this account may still play before the next blackout, 0 if it has to be offline."""
    when = when or now()
    early = _vary(name, _next_end(when).date(), STOP_BEFORE, 'stop')
    return max(0.0, minutes_to_start(name, when) - early)


def back_at(name, when=None):
    """When rotate.py lets this account play again after the blackout that is on or coming."""
    end = _next_end(when or now())
    return end + dt.timedelta(minutes=_vary(name, end.date(), BACK_AFTER, 'back'))


def resting(name, need=0, when=None):
    """For rotate.py: when this account can play again, or None if it can play now for at
    least `need` minutes."""
    if not applies(name):
        return None
    when = when or now()
    last_end = _next_end(when) - dt.timedelta(days=1)
    this_morning = last_end + dt.timedelta(minutes=_vary(name, last_end.date(), BACK_AFTER, 'back'))
    if when < this_morning:
        return this_morning
    return back_at(name, when) if minutes_left(name, when) < max(need, 0.01) else None


if __name__ == '__main__':
    command, name = (sys.argv[1:2] or ['show'])[0], ' '.join(sys.argv[2:])
    if command in ('exempt', 'include') and name:
        names = [n for n in exempt_names() if _same(n) != _same(name)] + [name] * (command == 'exempt')
        with open(FILE, 'w', encoding='utf-8') as f:
            json.dump({'exempt': names}, f, indent=2)
    elif command != 'show':
        sys.exit(__doc__)
    to_go = minutes_to_start(None)
    print(f'It is {now():%a} {clock(now())} Pacific. {TEXT[0].upper() + TEXT[1:]}: '
          + (f'starts in {to_go / 60:.1f}h.' if to_go else 'ON NOW.'))
    print('Not for: ' + (', '.join(exempt_names()) or 'nobody is exempt on this VM'))
