"""Price data for the Grand Exchange finder (ge_flip.py).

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

import numpy as np
import requests

API = "https://prices.runescape.wiki/api/v2/osrs"
WIKI = "https://oldschool.runescape.wiki/api.php"
# The wiki blocks the default python-requests name and asks for one that says what the tool does
HEADERS = {"User-Agent": "ge-dump-finder/1.0 (personal price research tool)"}
HERE = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(HERE, "ge_data", "prices.sqlite")
STEPS = {"5m": 300, "1h": 3600, "6h": 21600}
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
    db = sqlite3.connect(path, timeout=60)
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


# Items without Grand Exchange tax (https://oldschool.runescape.wiki/w/Grand_Exchange#Tax)
TAX_FREE = {name.lower() for name in (
    "Old school bond", "Energy potion(1)", "Energy potion(2)", "Energy potion(3)",
    "Energy potion(4)", "Bronze arrow", "Iron arrow", "Steel arrow", "Bronze dart", "Iron dart",
    "Steel dart", "Mind rune", "Bass", "Bread", "Cake", "Cooked chicken", "Cooked meat",
    "Herring", "Lobster", "Mackerel", "Meat pie", "Pike", "Salmon", "Shrimps", "Tuna",
    "Ardougne teleport (tablet)", "Camelot teleport (tablet)",
    "Civitas illa fortis teleport", "Falador teleport (tablet)",
    "Kourend castle teleport (tablet)", "Lumbridge teleport (tablet)",
    "Varrock teleport (tablet)", "Teleport to house (tablet)", "Games necklace(8)",
    "Ring of dueling(8)", "Chisel", "Gardening trowel", "Glassblowing pipe", "Hammer", "Needle",
    "Pestle and mortar", "Rake", "Saw", "Secateurs", "Seed dibber", "Shears", "Spade",
    "Watering can")}


def after_tax(price, name=""):
    """What a seller receives per item: 2% off, rounded down, at most 5m."""
    price = int(price)
    if name.lower() in TAX_FREE:
        return price
    return price - min(price * 2 // 100, 5_000_000)


def load(db, step_name, start, end):
    """{item id: array with columns ts, high, high_vol, low, low_vol}, prices nan when missing."""
    rows = np.array(db.execute(
        "SELECT id, ts, high, high_vol, low, low_vol FROM candles WHERE step=? AND ts>=? AND ts<?",
        (STEPS[step_name], int(start), int(end))).fetchall(), dtype=float)
    if not len(rows):
        return {}
    rows = rows[np.lexsort((rows[:, 1], rows[:, 0]))]
    ids, starts = np.unique(rows[:, 0], return_index=True)
    return {int(i): part[:, 1:] for i, part in zip(ids, np.split(rows, starts[1:]))}


def gp(value):
    for size, letter in ((1e9, "b"), (1e6, "m"), (1e4, "k")):
        if abs(value) >= size:
            return f"{value / (1e3 if letter == 'k' else size):,.1f}{letter}"
    return f"{value:,.0f}"


def parse_gold(text):
    """'1m' -> 1000000, '750k' -> 750000, '1,000,000' -> 1000000."""
    text = text.lower().replace(",", "").strip()
    size = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}.get(text[-1:], 1)
    try:
        value = int(float(text.rstrip("kmb")) * size)
    except ValueError:
        value = 0
    if value < 1:
        raise ValueError("gold must look like 1m, 750k or 1000000")
    return value


def beep():
    try:
        import winsound
        winsound.MessageBeep()
    except (ImportError, RuntimeError):
        print("\a", end="")
