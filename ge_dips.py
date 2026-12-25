"""Find Grand Exchange items that are far below their own average price.

    python ge_dips.py                 what is cheap right now
    python ge_dips.py --f2p           free-to-play items only
    python ge_dips.py watch           the same, then beep when another item drops
    python ge_dips.py backtest        run a pretend account through the stored history
    python ge_dips.py backtest --budget 100m --days 200

An item counts as cheap when it sells below BOTH its 7 day and its 30 day average. How far
below depends on how much gold you can put in it in 4 hours (buy limit x price, but never more
than a tenth of what really trades), not on the price of one item: see TIERS.

The plan for each item: buy the dip, offer it for sale at its 7 day average, and give up after
14 days. It only reads prices. It never touches the game.
"""
import argparse
import csv
import os
import time

import numpy as np

import ge_data
from ge_data import after_tax, beep, gp, load, parse_gold

# ------------------------------------------------------------------ settings
# (gold per 4 hours from, up to, least drop, deepest drop). A bigger drop than the deepest one
# is a crash: in the tests those kept falling as often as they came back.
TIERS = [
    (1_000_000, 5_000_000, 0.20, 0.60),
    (5_000_000, 20_000_000, 0.10, 0.20),
]
# Bigger items (ranarr weed, whips...) are listed for you to judge, but the backtest and the
# alerts leave them out: over 8 months, buying their dips lost a little money on average
BIG = (20_000_000, float("inf"), 0.10, 0.60)
MY_SHARE = 0.10         # share of the market's trades we expect to get
SLIDE = -0.10           # already this far under the 30 day average in the days before = "sliding"
SPIKE = 0.05            # this far above it in the days before = "spike ending"
GIVE_UP_DAYS = 14
STEP = 21600            # the averages are built from 6 hour prices
NOT_FOR_RESALE = {"Old school bond"}


def average(rows, now, days, skip_days=0):
    """Average instant-sell price by volume: what waiting buy offers really paid."""
    part = rows[(rows[:, 0] >= now - days * 86400) & (rows[:, 0] < now - skip_days * 86400)
                & (rows[:, 4] > 0)]
    if not len(part):
        return None
    return float(np.sum(part[:, 3] * part[:, 4]) / part[:, 4].sum())


def normal(rows, now, info, tiers=None):
    """The averages and size of one item, or None when it doesn't trade enough to judge."""
    month = rows[(rows[:, 0] >= now - 30 * 86400) & (rows[:, 0] < now)]
    if len(month) < 90 or info["name"] in NOT_FOR_RESALE:       # 120 periods when always traded
        return None
    week, all30, before = average(rows, now, 7), average(rows, now, 30), average(rows, now, 4, 1)
    if not week or not all30 or not before:
        return None
    last7 = month[month[:, 0] >= now - 7 * 86400]
    gold_day = float(np.nansum(last7[:, 1] * last7[:, 2]) + np.nansum(last7[:, 3] * last7[:, 4])) / 7
    units = min(info.get("limit") or 50, gold_day / 6 * MY_SHARE / week)
    tier = next((t for t in tiers or TIERS if t[0] <= units * week < t[1]), None)
    if not tier or units < 1:
        return None
    trend = before / all30 - 1
    return {"avg7": week, "avg30": all30, "units": int(units), "move": units * week, "tier": tier,
            "flag": "sliding" if trend <= SLIDE else "spike ending" if trend > SPIKE else ""}


def drop(price, n):
    """How far `price` is below the nearer of the two averages: 0.2 = 20% below both."""
    return 1 - price / min(n["avg7"], n["avg30"])


def is_dip(price, n):
    return n["tier"][2] <= drop(price, n) and 1 - price / n["avg7"] <= n["tier"][3]


# ------------------------------------------------------------------ backtest
def backtest(db, catalog, budget, slots, days):
    """Buy each dip at the NEXT 6 hour price, then sell at the 7 day average it had when found.
    One slot per item until it is sold. Returns (profit, finished trades)."""
    end = db.execute("SELECT MAX(ts) FROM periods WHERE step=?", (STEP,)).fetchone()[0] + STEP
    first = db.execute("SELECT MIN(ts) FROM periods WHERE step=?", (STEP,)).fetchone()[0]
    start = max(end - days * 86400, first + 30 * 86400)
    history = {i: r for i, r in load(db, "6h", start - 30 * 86400, end).items() if i in catalog}
    at = {i: {int(r[0]): r for r in rows} for i, rows in history.items()}
    cash, held, done, blocked = budget, [], [], {}
    for now in range(int(start), int(end), STEP):       # `now` = the period being traded
        for p in list(held):
            row = at[p["id"]].get(now)
            if row is not None and row[2] > 0:
                p["last"] = row[1]
                if row[1] >= p["target"]:
                    n = min(p["left"], int(row[2] * MY_SHARE))
                    p["left"] -= n
                    p["income"] += n * after_tax(p["target"], p["name"])
                    cash += n * after_tax(p["target"], p["name"])
            if p["left"] and now - p["since"] >= GIVE_UP_DAYS * 86400:
                p["income"] += p["left"] * after_tax(p["last"], p["name"])
                cash += p["left"] * after_tax(p["last"], p["name"])
                p["left"] = 0
            if not p["left"]:
                held.remove(p)
                done.append({**p, "end": now, "result": p["income"] - p["cost"]})
        if len(held) >= slots:
            continue
        found = []
        for item, rows in history.items():
            seen, fill = at[item].get(now - STEP), at[item].get(now)
            if seen is None or fill is None or not seen[4] or not fill[4] or now < blocked.get(item, 0):
                continue
            n = normal(rows, now - STEP, catalog[item])
            if n and is_dip(seen[3], n):
                found.append((drop(seen[3], n), item, n, fill[3]))
        for _, item, n, price in sorted(found, key=lambda f: -f[0]):
            amount = min(n["units"], int(min(cash, budget * 1.5 / slots) // price))
            if len(held) >= slots or amount < 1 or price >= n["avg7"]:
                continue
            cost = int(np.ceil(price)) * amount
            cash -= cost
            blocked[item] = now + 7 * 86400
            held.append({"id": item, "name": catalog[item]["name"], "target": int(n["avg7"]), "left": amount,
                         "amount": amount, "cost": cost, "income": 0, "since": now, "last": price,
                         "tier": n["tier"][0], "flag": n["flag"]})
    value = sum(p["left"] * after_tax(p["last"], p["name"]) for p in held)
    return cash + value - budget, done, (end - start) / 86400


# -------------------------------------------------------------------- report
def todays(db, catalog):
    """({id: normal} for every item we follow, the ones that are cheap right now)."""
    now = time.time()
    history, hours = load(db, "6h", now - 31 * 86400, now), load(db, "1h", now - 86400, now)
    newest = db.execute("SELECT MAX(ts) FROM periods WHERE step=3600").fetchone()[0] + 3600
    followed, cheap = {}, []
    for item, rows in history.items():
        info = catalog.get(item)
        n = info and normal(rows, now, info, TIERS + [BIG])
        if not n:
            continue
        if n["tier"] != BIG:
            followed[item] = n
        price = average(hours[item], newest, 3 / 24) if item in hours else None     # last 3 hours
        if price and is_dip(price, n):
            target = int(n["avg7"])
            cheap.append({"id": item, "name": info["name"], "price": price, "target": target, **n,
                          "drop7": 1 - price / n["avg7"], "drop30": 1 - price / n["avg30"],
                          "profit": n["units"] * (after_tax(target, info["name"]) - price)})
    return followed, sorted(cheap, key=lambda c: (c["tier"] == BIG, -c["profit"]))


def live_dips(prices, followed, catalog, seen, now, max_age=300):
    """Items whose latest trades BOTH ways are far below average, so one odd sale isn't enough."""
    alerts = []
    for item, n in followed.items():
        live = prices.get(item) or {}
        low, high = live.get("low"), live.get("high")
        if not low or not high or now - min(live["lowTime"], live["highTime"]) > max_age:
            continue
        if is_dip(low, n) and drop(high, n) >= n["tier"][2] / 2 and now - seen.get(item, 0) > 6 * 3600:
            seen[item] = now
            alerts.append({"name": catalog[item]["name"], "low": low, "high": high, "drop": drop(low, n), **n})
    return alerts


def watch(db, catalog, every=60):
    print("\nWatching. A beep means an item just dropped far below its averages. Ctrl+C stops.")
    seen, followed, listed = {}, {}, 0
    while True:
        try:
            if time.time() - listed > 3600:
                ge_data.fill_history(db, "6h", 31)
                ge_data.fill_history(db, "1h", 1)
                (followed, _), listed = todays(db, catalog), time.time()
            alerts = live_dips(ge_data.latest(), followed, catalog, seen, time.time())
        except RuntimeError as error:
            print(error)
            alerts = []
        for a in alerts:
            print(f"{time.strftime('%H:%M:%S')}  {a['name']}: {gp(a['low'])}-{gp(a['high'])}, {a['drop']:.0%} below "
                  f"average ({gp(a['avg7'])} over 7 days), up to {a['units']:,} per 4 hours. {a['flag']}")
        if alerts:
            beep()
        time.sleep(every)


def main():
    parser = argparse.ArgumentParser(description="Find items far below their average GE price.")
    parser.add_argument("mode", nargs="?", default="report", choices=("report", "watch", "backtest"))
    parser.add_argument("--f2p", action="store_true", help="free-to-play items only")
    parser.add_argument("--budget", type=parse_gold, default=1_000_000, help="backtest: gold on the account")
    parser.add_argument("--days", type=int, default=60, help="backtest: days to run through")
    args = parser.parse_args()
    db, catalog = ge_data.open_db(), ge_data.items()
    if args.f2p:
        catalog = {i: row for i, row in catalog.items() if not row["members"]}
    ge_data.fill_history(db, "6h", 31 + (args.days if args.mode == "backtest" else 0))
    if args.mode == "backtest":
        slots = 3 if args.f2p else 8
        profit, done, days = backtest(db, catalog, args.budget, slots, args.days)
        won = sum(d["result"] > 0 for d in done)
        print(f"{gp(args.budget)} gold, {days:.0f} days: profit {gp(profit)} ({gp(profit / days / slots)} per slot per "
              f"day), {len(done)} trades, {won} made money, {len(done) - won} didn't")
        return
    ge_data.fill_history(db, "1h", 1)
    ge_data.fill_updates(db)
    followed, cheap = todays(db, catalog)
    named = ge_data.names_in_updates({c["name"] for c in cheap}, ge_data.recent_updates(db, 14))
    for c in cheap:
        c["note"] = ", ".join(x for x in (c["tier"] == BIG and "big item: judge yourself", c["flag"], named.get(c["name"]) and f"in update: {named[c['name']]}") if x)
    print(f"{len(followed)} items followed, {sum(c['tier'] != BIG for c in cheap)} far below average now, plus {sum(c['tier'] == BIG for c in cheap)} big ones\n\n{'Item':<34}{'Now':>9}{'7d avg':>9}"
          f"{'30d avg':>9}{'vs 7d':>7}{'vs 30d':>7}{'Units':>8}{'Gold/4h':>9}{'Profit':>9}  Note")
    path = os.path.join(os.path.dirname(ge_data.DB_PATH), f"dips{'_f2p' if args.f2p else ''}.csv")
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["item", "price now", "7 day average", "30 day average", "below 7 day", "below 30 day",
                         "units per 4h", "gold per 4h", "profit if it returns to the 7 day average", "note"])
        for c in cheap:
            print(f"{c['name'][:33]:<34}{gp(c['price']):>9}{gp(c['avg7']):>9}{gp(c['avg30']):>9}{c['drop7']:>7.0%}"
                  f"{c['drop30']:>7.0%}{c['units']:>8,}{gp(c['units'] * c['price']):>9}{gp(c['profit']):>9}  {c['note'][:60]}")
            writer.writerow([c["name"], round(c["price"]), round(c["avg7"]), round(c["avg30"]), round(c["drop7"], 3),
                             round(c["drop30"], 3), c["units"], round(c["units"] * c["price"]), round(c["profit"]), c["note"]])
    print(f"\nSaved {path}. Profit is for one 4 hour batch, only if the price returns to its 7 day average.")
    if args.mode == "watch":
        try:
            watch(db, catalog)
        except KeyboardInterrupt:
            print("Stopped.")


if __name__ == "__main__":
    main()
