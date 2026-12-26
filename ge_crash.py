"""Scan supplies (logs, ores, herbs, bolts, food...) for sudden price crashes and beep.

    python ge_crash.py                scan until you press Ctrl+C
    python ge_crash.py --f2p          free-to-play items only
    python ge_crash.py history        which supplies crashed lately, how deep and for how long
    python ge_crash.py history --days 7

A crash is a sudden drop: sellers dump at any price while the item was trading at its normal
price just before. A slow slide is not a crash, and buying those lost money in the tests.

Two kinds of alert:
    EARLY      two separate sales far below normal, seen within about a minute. Fast, less sure
    CONFIRMED  the last finished 5 minutes sold far below normal, with real gold behind it

It only reads prices. It never touches the game. Every alert is saved to ge_data/crashes.csv.
"""
import argparse
import csv
import os
import time

import numpy as np

import ge_data
from ge_data import after_tax, beep, gp, load

# ------------------------------------------------------------------ settings
CUT = 0.12              # this far below normal is a crash
STEADY = 0.96           # just before, it must have traded at 96% of normal or more
MIN_GOLD = 100_000      # gold sold in the 5 minutes, so one odd sale doesn't count
MIN_LIMIT = 2_000       # a supply = an item with a buy limit of at least this
MIN_GOLD_DAY = 100_000_000      # and at least this much gold traded per day
MIN_PRICE = 50
BID_OVER = 1.03         # suggested offer: a little over the dump price, to be first in line
SELL_AT = 0.97          # suggested sale: a little under the normal selling price
EVERY = 60              # seconds between looks at the live prices
QUIET = 1800            # seconds before the same item may beep again


def middle(values):
    values = values[~np.isnan(values)]
    return float(np.median(values)) if len(values) else None


def baseline(rows, now, info):
    """Normal prices of one item from its last day of 5 minute prices, or None if not a supply."""
    if (info.get("limit") or 0) < MIN_LIMIT:
        return None
    day = rows[(rows[:, 0] >= now - 86400) & (rows[:, 0] < now - 1800)]
    if len(day) < 100:
        return None
    low, high = middle(day[:, 3]), middle(day[:, 1])
    gold = float(np.nansum(day[:, 1] * day[:, 2]) + np.nansum(day[:, 3] * day[:, 4]))
    if not low or not high or low < MIN_PRICE or gold < MIN_GOLD_DAY:
        return None
    before = middle(rows[(rows[:, 0] >= now - 90 * 60) & (rows[:, 0] < now - 15 * 60), 3])
    return {"low": low, "high": high, "steady": before is not None and before >= STEADY * low}


def crashed(row, normal):
    """Is this finished 5 minute row a crash, given the normal prices before it?"""
    return (normal["steady"] and row[4] > 0 and row[3] <= (1 - CUT) * normal["low"]
            and row[3] * row[4] >= MIN_GOLD)


def advice(price, normal, info):
    bid, sell = int(np.ceil(price * BID_OVER)), int(normal["high"] * SELL_AT)
    each = after_tax(sell, info["name"]) - bid
    return {"bid": bid, "sell": sell, "each": each, "limit": info["limit"], "most": each * info["limit"]}


# ---------------------------------------------------------------------- scan
def baselines(db, catalog, now):
    found = {}
    for item, rows in load(db, "5m", now - 86400 - 3600, now + 1).items():
        info = catalog.get(item)
        normal = info and baseline(rows, now, info)
        if normal:
            found[item] = {**normal, "last": rows[-1]}
    return found


def early(live, normals, lows, now):
    """Items with two separate sales far below normal in the last 10 minutes.
    `lows` remembers the cheap sales seen so far: {item: {time of sale: price}}."""
    hits = []
    for item, normal in normals.items():
        price, when = (live.get(item) or {}).get("low"), (live.get(item) or {}).get("lowTime")
        if not price or not when or not normal["steady"]:
            continue
        seen = lows.setdefault(item, {})
        if price > (1 - CUT) * normal["low"]:
            if when not in seen:
                seen.clear()        # a sale at a normal price: it's over, or it was a one-off
            continue
        if now - when <= 600:
            seen[when] = price
        for old in [t for t in seen if now - t > 600]:
            del seen[old]
        if len(seen) >= 2:
            hits.append((item, price))
    return hits


def scan(db, catalog):
    path = os.path.join(os.path.dirname(ge_data.DB_PATH), "crashes.csv")
    normals, lows, beeped, checked = {}, {}, {}, 0
    print("Scanning. A beep means a supply is crashing. Ctrl+C stops.")
    while True:
        alerts, now = [], time.time()
        try:
            if now - checked >= 300 or not normals:
                ge_data.fill_history(db, "5m", 1.1)
                first, checked = not normals, now
                normals = baselines(db, catalog, now)
                print(f"{time.strftime('%H:%M:%S')}  {len(normals)} supplies scanned") if first else None
                newest = db.execute("SELECT MAX(ts) FROM periods WHERE step=300").fetchone()[0]
                alerts += [("CONFIRMED", i, n["last"][3]) for i, n in normals.items()
                           if n["last"][0] == newest and crashed(n["last"], n)]
            alerts += [("EARLY", i, p) for i, p in early(ge_data.latest(), normals, lows, now)]
        except RuntimeError as error:
            print(error)
        rang = False
        for kind, item, price in alerts:
            if now - beeped.get((kind, item), 0) < QUIET:
                continue
            tip = advice(price, normals[item], catalog[item])
            if tip["each"] < 1:
                continue
            beeped[(kind, item)], rang = now, True
            drop = 1 - price / normals[item]["low"]
            print(f"{time.strftime('%H:%M:%S')}  {kind:<9} {catalog[item]['name']}: {gp(price)}, {drop:.0%} below normal. "
                  f"Offer {gp(tip['bid'])}, resell {gp(tip['sell'])}, {gp(tip['each'])} each, "
                  f"limit {tip['limit']:,} (up to {gp(tip['most'])})")
            new = not os.path.exists(path)
            with open(path, "a", newline="", encoding="utf-8") as file:
                writer = csv.writer(file)
                if new:
                    writer.writerow(["time", "alert", "item", "price", "normal", "below", "offer", "resell", "limit"])
                writer.writerow([time.strftime("%Y-%m-%d %H:%M:%S"), kind, catalog[item]["name"], round(price),
                                 round(normals[item]["low"]), round(drop, 3), tip["bid"], tip["sell"], tip["limit"]])
        if rang:
            beep()
        time.sleep(EVERY)


# ------------------------------------------------------------------- history
def past_crashes(db, catalog, days):
    """Every CONFIRMED crash in the stored prices: [{name, time, price, normal, minutes}]."""
    end = db.execute("SELECT MAX(ts) FROM periods WHERE step=300").fetchone()[0] + 300
    start, found = end - days * 86400, []
    for item, rows in load(db, "5m", start - 86400, end).items():
        info = catalog.get(item)
        if not info or (info.get("limit") or 0) < MIN_LIMIT:
            continue
        usual, skip = middle(rows[:, 3]), 0
        if usual is None:
            continue
        # Only rows that could pass get the full check
        for row in rows[(rows[:, 0] >= start) & (rows[:, 3] * rows[:, 4] >= MIN_GOLD) & (rows[:, 3] <= usual)]:
            if row[0] < skip:
                continue
            normal = baseline(rows[rows[:, 0] < row[0]], row[0], info)
            if normal and crashed(row, normal):
                after = rows[(rows[:, 0] >= row[0]) & ~np.isnan(rows[:, 3])]
                back = after[after[:, 3] > 0.95 * normal["low"]]
                until = back[0, 0] if len(back) else after[-1, 0] + 300
                part = after[after[:, 0] < until]
                found.append({"name": info["name"], "time": row[0], "normal": normal["low"], "minutes": (until - row[0]) / 60,
                              "price": float(part[:, 3].min()), "gold": float((part[:, 3] * part[:, 4]).sum())})
                skip = until + 1800
    return found


def show_history(db, catalog, days):
    ge_data.fill_history(db, "5m", days + 1)
    found, names = past_crashes(db, catalog, days), {}
    for c in found:
        names.setdefault(c["name"], []).append(c)
    print(f"{len(found)} crashes on {len(names)} supplies in {days} days ({len(found) / days:.0f} a day)\n\n"
          f"{'Item':<32}{'Crashes':>8}{'Normal':>9}{'Lowest':>9}{'Typical':>9}{'Lasts':>8}{'Gold sold':>11}")
    for name, x in sorted(names.items(), key=lambda n: -len(n[1]))[:40]:
        print(f"{name[:31]:<32}{len(x):>8}{gp(x[-1]['normal']):>9}{gp(min(c['price'] for c in x)):>9}"
              f"{np.median([1 - c['price'] / c['normal'] for c in x]):>9.0%}{np.median([c['minutes'] for c in x]):>5.0f}min"
              f"{gp(np.median([c['gold'] for c in x])):>11}")


def main():
    parser = argparse.ArgumentParser(description="Beep when a supply suddenly crashes on the Grand Exchange.")
    parser.add_argument("mode", nargs="?", default="scan", choices=("scan", "history"))
    parser.add_argument("--f2p", action="store_true", help="free-to-play items only")
    parser.add_argument("--days", type=int, default=3, help="history: days to look back")
    args = parser.parse_args()
    db, catalog = ge_data.open_db(), ge_data.items()
    if args.f2p:
        catalog = {i: row for i, row in catalog.items() if not row["members"]}
    if args.mode == "history":
        show_history(db, catalog, args.days)
        return
    try:
        scan(db, catalog)
    except KeyboardInterrupt:
        print("Stopped.")


if __name__ == "__main__":
    main()
