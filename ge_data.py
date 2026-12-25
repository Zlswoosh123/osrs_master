"""Price data for the Grand Exchange finder (ge_finder.py).

Everything comes from the OSRS Wiki real-time price API (https://osrs.wiki/RS:PRICES) and is
kept in a local SQLite file, so each run only downloads what is new. One request returns every
item for one period, so items are never looped over one by one.

What the two prices mean:
    high = someone bought instantly, so this is what a SELL offer was filled at
    low  = someone sold instantly (a dump), so this is what a waiting BUY offer paid
"""
import calendar
import os
import re
import sqlite3
import time

import requests

API = "https://prices.runescape.wiki/api/v2/osrs"
WIKI = "https://oldschool.runescape.wiki/api.php"
# The wiki blocks the default python-requests name and asks for one that says what the tool does
HEADERS = {"User-Agent": "ge-dump-finder/1.0 (personal price research tool)"}
HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "ge_data", "prices.sqlite")
STEPS = {"5m": 300, "1h": 3600}
PAUSE = 0.5         # seconds between requests while filling in history, to go easy on the wiki

session = requests.Session()
session.headers.update(HEADERS)


def get_json(url, params=None, tries=4):
    for attempt in range(tries):
        try:
            reply = session.get(url, params=params, timeout=30)
            if reply.status_code == 200:
                return reply.json()
            problem = f"HTTP {reply.status_code}"
            if reply.status_code in (400, 401, 403, 404):
                break       # asking again won't help
        except (requests.RequestException, ValueError) as error:
            problem = str(error)
        if attempt < tries - 1:
            time.sleep(2 ** (attempt + 1))
    raise RuntimeError(f"Could not read {url} {params or ''}: {problem}")


def open_db(path=DB_PATH):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    db = sqlite3.connect(path)
    db.executescript("""
        CREATE TABLE IF NOT EXISTS candles(step INTEGER, ts INTEGER, id INTEGER,
            high REAL, high_vol INTEGER, low REAL, low_vol INTEGER,
            PRIMARY KEY(step, ts, id)) WITHOUT ROWID;
        CREATE TABLE IF NOT EXISTS periods(step INTEGER, ts INTEGER, PRIMARY KEY(step, ts));
        CREATE TABLE IF NOT EXISTS updates(title TEXT PRIMARY KEY, ts INTEGER, body TEXT);
    """)
    return db


def items():
    """{item id: {name, limit, members, ...}} for everything tradeable."""
    return {row["id"]: row for row in get_json(f"{API}/mapping")}


def latest():
    return {int(k): v for k, v in get_json(f"{API}/latest")["data"].items()}


def fill_history(db, step_name, days, say=print):
    """Download every finished period of the last `days` days that isn't stored yet."""
    step = STEPS[step_name]
    # the newest period is still filling up, and the one before can take a moment to settle
    last = int(time.time()) // step * step - 2 * step
    first = last - int(days * 86400)
    have = {ts for (ts,) in db.execute("SELECT ts FROM periods WHERE step=? AND ts>=?", (step, first))}
    todo = [ts for ts in range(last, first, -step) if ts not in have]
    if len(todo) > 20:
        say(f"Downloading {len(todo)} x {step_name} of prices, about {len(todo) * 0.7 / 60:.0f} min "
            f"(only this long the first time)...")
    for ts in todo:
        rows = get_json(f"{API}/{step_name}", {"timestamp": ts})["data"]
        db.executemany("INSERT OR REPLACE INTO candles VALUES(?,?,?,?,?,?,?)",
                       [(step, ts, int(k), v["avgHighPrice"], v["highPriceVolume"] or 0,
                         v["avgLowPrice"], v["lowPriceVolume"] or 0) for k, v in rows.items()])
        db.execute("INSERT OR REPLACE INTO periods VALUES(?,?)", (step, ts))
        db.commit()
        time.sleep(PAUSE)


def prune(db, days=30):
    db.execute("DELETE FROM candles WHERE ts<?", (int(time.time()) - days * 86400,))
    db.execute("DELETE FROM periods WHERE ts<?", (int(time.time()) - days * 86400,))
    db.commit()


def fill_updates(db, days=21):
    """Store the text of recent official game update posts from the wiki."""
    found = get_json(WIKI, {"action": "query", "list": "recentchanges", "rcnamespace": 112,
                            "rctype": "new", "rclimit": 50, "rcprop": "title|timestamp",
                            "format": "json"})["query"]["recentchanges"]
    cutoff = time.time() - days * 86400
    for page in found:
        ts = calendar.timegm(time.strptime(page["timestamp"], "%Y-%m-%dT%H:%M:%SZ"))
        if ts < cutoff:
            continue
        if db.execute("SELECT 1 FROM updates WHERE title=?", (page["title"],)).fetchone():
            continue
        text = get_json(WIKI, {"action": "parse", "page": page["title"], "prop": "wikitext",
                               "redirects": 1, "format": "json"})
        body = text.get("parse", {}).get("wikitext", {}).get("*", "")
        db.execute("INSERT OR REPLACE INTO updates VALUES(?,?,?)", (page["title"], ts, body))
        db.commit()
        time.sleep(PAUSE)


def recent_updates(db, days):
    return db.execute("SELECT title, ts, body FROM updates WHERE ts>=? ORDER BY ts DESC",
                      (int(time.time()) - days * 86400,)).fetchall()


def names_in_updates(names, updates):
    """{item name: update title} for every item name that a recent update post mentions."""
    hits = {}
    # Plurals count, and dose/charge endings like (4) are ignored
    bases = {}
    for name in names:
        base = re.sub(r"\s*\(.*\)$", "", name).lower()
        if len(base) >= 4:
            bases.setdefault(base, []).append(name)
    for title, _ts, body in updates:
        words = re.findall(r"[a-z0-9'+-]+", body.lower())
        longest = max((len(b.split()) for b in bases), default=0)
        for size in range(1, min(longest, 7) + 1):
            for start in range(len(words) - size + 1):
                phrase = " ".join(words[start:start + size])
                for key in (phrase, phrase[:-1] if phrase.endswith("s") else phrase):
                    for name in bases.get(key, ()):
                        hits.setdefault(name, title.replace("Update:", ""))
    return hits
