"""Find Grand Exchange items worth a buy slot, using live and past prices from the OSRS Wiki.

    python ge_flip.py                 today's candidates for a P2P account
    python ge_flip.py --f2p           free-to-play items and 3 offer slots
    python ge_flip.py --budget 5m     gold on the account, 1m if left out
    python ge_flip.py watch           the same, then beep when one can be bought cheap right now
    python ge_flip.py backtest        run a pretend account through the last 6 days, choosing
                                      items only from prices older than the moment it chooses

Four groups (change the numbers in GROUPS below to taste):
    alch      gear whose price sits just under its High Alchemy value. Buy it, alch it: that
              pays no Grand Exchange tax and the exit price never moves
    player    gear bought on the Grand Exchange and sold straight to players, so no tax
    bulk      ores, bars, runes, logs... huge volume, a thin margin on each item
    standing  other steady items with a bigger margin, sold back on the Grand Exchange

It only reads prices. It never touches the game.
"""
import argparse
import csv
import os
import re
import time

import numpy as np

import ge_data
from ge_data import after_tax, beep, gp, load, parse_gold

# ------------------------------------------------------------------ settings
# sales      units per day on the SLOWER side (instant buys or instant sells)
# margin     profit after tax as a share of the buy price
# each       alch only: least profit per cast, in gold
# gain       player only: least profit as a share of the buy price, with no tax taken off
# max_gain   player only: a wider gap than this is a broken price, not a bargain
# price      player only: skip items cheaper than this, not worth trading by hand
# steady     share of the last 3 days' hours in which the margin was above zero
GROUPS = {
    "alch": {"sales": 300, "each": 400},
    "player": {"sales": 300, "gain": 0.002, "max_gain": 0.10, "price": 1_000, "steady": 0.60},
    "bulk": {"sales": 100_000, "max_sales": None, "margin": 0.01, "steady": 0.85, "gold_day": 0},
    "standing": {"sales": 300, "max_sales": 100_000, "margin": 0.03, "steady": 0.85,
                 "gold_day": 5_000_000},
}
MAX_MARGIN = 0.25       # wider than this is usually a thin or broken market (not for prices under 50)
MAX_MOVE = 0.06         # today's price against the 3 days before; more than this either way = skipped
MY_SHARE = 0.10         # share of the trades at our price that we expect to get
QUEUE_SHARE = 0.04      # the same when the gap is 1-2gp: no room to beat others, so we queue
CHECK_HOURS = 1         # backtest: how often the offers are looked at
GIVE_UP_HOURS = 8       # backtest: an unsold batch is dumped at the going low price after this
TEST_DAYS = 6
MIN_SLOT_DAY = 50_000   # least expected profit per slot per day; lower it for a small budget
BATCHES_DAY = {"alch": 6, "player": 3, "bulk": 3, "standing": 3}     # 4h to buy, plus 4h to sell again if not alched
ALCHS_DAY = 1200        # most casts per day the backtest may use, about an hour's worth
PLAYER_PRICE = 0.0      # what players pay: 0 = the usual GE price, 1 = the full alch value, 0.5 = halfway
# Gear players buy from each other by name. Add your own with | between them
PLAYER_ITEMS = re.compile(
    r"^(((green|blue|red|black) d'hide|dragon|rune|adamant) "
    r"(body|chaps|vambraces|shield|platebody|platelegs|plateskirt|chainbody|med helm|full helm|sq shield"
    r"|kiteshield|boots|2h sword|scimitar|longsword|battleaxe|warhammer|mace|dagger|halberd|spear|pickaxe"
    r"|axe|crossbow)|abyssal whip|dragonfire shield|toxic blowpipe.*|amulet of (glory|fury|torture).*"
    r"|berserker ring|archers ring|seers ring|warrior ring|mystic (robe top|robe bottom|hat|boots|gloves))$", re.I)
NOT_FOR_RESALE = {"Old school bond"}    # untradeable once bought, 10% fee to undo


def measure(rows, now, name):
    """Prices, margin and steadiness of one item from hourly prices, or None."""
    recent = rows[(rows[:, 0] >= now - 3 * 86400) & (rows[:, 0] < now)]
    both = recent[(recent[:, 2] > 0) & (recent[:, 4] > 0)]
    fresh = both[both[:, 0] >= now - 7 * 3600]
    if len(both) < 48 or len(fresh) < 4:
        return None         # not traded both ways in most hours
    low, high = round(float(np.median(fresh[:, 3]))), round(float(np.median(fresh[:, 1])))
    small_gap = high - low <= 2
    bid, ask = (low, high) if small_gap else (low + 1, high - 1)    # one better than the usual offer
    if bid < 1 or ask <= bid:
        return None
    each = after_tax(ask, name) - bid
    past = [after_tax(round(h), name) - round(l) > 0 for h, l in both[:, [1, 3]]]
    day = both[:, 0] >= now - 86400
    if not day.any() or day.all():
        return None
    middle = (both[:, 1] + both[:, 3]) / 2
    days = 3
    return {"bid": bid, "ask": ask, "each": each, "margin": each / bid, "steady": float(np.mean(past)),
            "move": float(np.median(middle[day]) / np.median(middle[~day]) - 1),
            "sales": float(min(recent[:, 2].sum(), recent[:, 4].sum()) / days), "queue": small_gap}


def measure_alch(rows, now, info, nature):
    """The same for buying to alch. `nature` is the price of the rune each cast uses up."""
    fresh = rows[(rows[:, 0] >= now - 7 * 3600) & (rows[:, 0] < now) & (rows[:, 4] > 0)]
    recent = rows[(rows[:, 0] >= now - 3 * 86400) & (rows[:, 0] < now) & (rows[:, 4] > 0)]
    if len(fresh) < 4 or len(recent) < 48 or not info.get("highalch"):
        return None
    bid, value = round(float(np.median(fresh[:, 3]))) + 1, info["highalch"] - nature
    each = value - bid
    return {"bid": bid, "ask": info["highalch"], "each": each, "margin": each / bid, "queue": False,
            "steady": float(np.mean(value - recent[:, 3] > 0)), "sales": float(recent[:, 4].sum() / 3)}


def measure_player(rows, now, info):
    """The same for selling straight to players: no tax, at the price set by PLAYER_PRICE."""
    recent = rows[(rows[:, 0] >= now - 3 * 86400) & (rows[:, 0] < now) & (rows[:, 2] > 0) & (rows[:, 4] > 0)]
    fresh = recent[recent[:, 0] >= now - 7 * 3600]
    if len(recent) < 48 or len(fresh) < 4:
        return None
    bid, usual = round(float(np.median(fresh[:, 3]))) + 1, round(float(np.median(fresh[:, 1])))
    ask = usual + int(max((info.get("highalch") or 0) - usual, 0) * PLAYER_PRICE)
    extra = ask - usual
    return {"bid": bid, "ask": ask, "each": ask - bid, "margin": (ask - bid) / bid, "queue": False,
            "steady": float(np.mean(recent[:, 1] + extra - recent[:, 3] > 0)),
            "sales": float(min(recent[:, 2].sum(), recent[:, 4].sum()) / 3)}


def nature_price(hours, catalog, now):
    """What a nature rune costs, or a safe guess when it isn't in the data."""
    for item, rows in hours.items():
        if catalog_name(catalog, item) == "Nature rune":
            seen = rows[(rows[:, 0] < now) & (rows[:, 0] >= now - 86400), 1]
            if (~np.isnan(seen)).any():
                return int(np.ceil(np.nanmedian(seen)))
    return 200


def catalog_name(catalog, item):
    return catalog.get(item, {}).get("name")


def passes(m, rules):
    if "each" in rules:         # the alch group
        return m["sales"] >= rules["sales"] and m["each"] >= rules["each"]
    if "gain" in rules:         # the player group
        return (m["sales"] >= rules["sales"] and m["bid"] >= rules["price"] and m["each"] >= 1
                and rules["gain"] <= m["margin"] <= rules["max_gain"] and m["steady"] >= rules["steady"])
    return (m["each"] >= 1 and m["sales"] >= rules["sales"]
            and (rules["max_sales"] is None or m["sales"] < rules["max_sales"])
            and m["sales"] * m["bid"] >= rules["gold_day"]
            and rules["margin"] <= m["margin"] and (m["margin"] <= MAX_MARGIN or m["ask"] < 50)
            and m["steady"] >= rules["steady"] and abs(m["move"]) <= MAX_MOVE)


def candidates(hours, catalog, now, group, gold_each, least=MIN_SLOT_DAY):
    """Items that pass, best first, when each may use `gold_each`."""
    found, rules = [], GROUPS[group]
    nature = nature_price(hours, catalog, now) if group == "alch" else 0
    for item, rows in hours.items():
        info = catalog.get(item)
        if not info or info["name"] in NOT_FOR_RESALE:
            continue
        if group == "alch":
            m = measure_alch(rows, now, info, nature)
        elif group == "player":
            m = measure_player(rows, now, info) if PLAYER_ITEMS.match(info["name"]) else None
        else:
            m = measure(rows, now, info["name"])
        if not m or not passes(m, rules):
            continue
        limit = info.get("limit") or 50
        share = QUEUE_SHARE if m["queue"] else MY_SHARE
        amount = int(min(limit, m["sales"] / 6 * share, gold_each // m["bid"]))
        day = amount * m["each"] * BATCHES_DAY[group]
        if amount >= 1 and day >= least:
            found.append({"id": item, "name": info["name"], "limit": limit, **m, "amount": amount,
                          "cost": amount * m["bid"], "profit": amount * m["each"], "day": day})
    # Casting is what runs out when alching, so there the profit per cast decides
    return sorted(found, key=lambda c: -c["each" if group == "alch" else "profit"])


def backtest(db, catalog, group, budget, slots, days=TEST_DAYS, least=MIN_SLOT_DAY):
    """A pretend account: every slot buys a batch, resells it, then picks again.
    Returns (profit, [each finished batch], gold still tied up at the end)."""
    end = db.execute("SELECT MAX(ts) FROM periods WHERE step=300").fetchone()[0] + 300
    start = end - days * 86400
    hours = load(db, "1h", start - 4 * 86400, end)
    fine = {i: {int(r[0]): r for r in rows} for i, rows in load(db, "5m", start, end).items()}
    cash, jobs, done, bought_at, choices, casts = budget, [], [], {}, [], 0
    for now in range(int(start), int(end), 300):
        if (now - start) % (CHECK_HOURS * 3600) == 0:
            for job in list(jobs):      # collect and move on
                info = catalog[job["id"]]
                waited = now - job["since"]
                if job["side"] == "buy" and (job["got"] >= job["amount"] or waited >= 4 * 3600):
                    cash += (job["amount"] - job["got"]) * job["bid"]
                    if not job["got"]:
                        jobs.remove(job)
                        done.append({**job, "result": 0})
                        continue
                    if group == "alch":
                        cash += job["got"] * (job["each"] + job["bid"])
                        jobs.remove(job)
                        done.append({**job, "result": job["got"] * job["each"]})
                        continue
                    job.update(side="sell", since=now, left=job["got"])
                elif job["side"] == "sell" and (not job["left"] or waited >= GIVE_UP_HOURS * 3600):
                    if job["left"]:
                        old = hours[job["id"]]
                        old = old[(old[:, 0] < now) & ~np.isnan(old[:, 3])]
                        income = job["left"] * after_tax(old[-1, 3], info["name"])
                        cash, job["income"] = cash + income, job["income"] + income
                    jobs.remove(job)
                    done.append({**job, "result": job["income"] - job["got"] * job["bid"]})
            if len(jobs) < slots:
                if (now - start) % 3600 == 0:
                    choices = candidates(hours, catalog, now, group, budget // slots, least)
                for c in choices:
                    if len(jobs) >= slots:
                        break
                    busy = any(j["id"] == c["id"] for j in jobs)
                    # one batch per item per 4 hours, which also keeps to the buy limit
                    if busy or now - bought_at.get(c["id"], 0) < 4 * 3600 or c["cost"] > cash:
                        continue
                    if group == "alch":
                        if casts + c["amount"] > ALCHS_DAY * ((now - start) / 86400 + 1 / 6):
                            continue
                        casts += c["amount"]
                    cash -= c["cost"]
                    bought_at[c["id"]] = now
                    jobs.append({**c, "side": "buy", "since": now, "got": 0, "part": 0.0, "income": 0})
        for job in jobs:
            row = fine.get(job["id"], {}).get(now)
            if row is None:
                continue
            _, high, high_vol, low, low_vol = row
            share = QUEUE_SHARE if job["queue"] else MY_SHARE
            if job["side"] == "buy" and round(low if low == low else 1e18) <= job["bid"]:
                job["part"] += low_vol * share
                n = min(int(job["part"]), job["amount"] - job["got"])
                job["part"] -= int(job["part"])
                job["got"] += n
            elif job["side"] == "sell" and round(high if high == high else 0) >= job["ask"]:
                job["part"] += high_vol * share
                n = min(int(job["part"]), job["left"])
                job["part"] -= int(job["part"])
                job["left"] -= n
                income = n * after_tax(job["ask"], job["name"])
                cash, job["income"] = cash + income, job["income"] + income
    # Unfinished batches: count held items at what a quick sale would bring
    tied = 0
    for job in jobs:
        if job["side"] == "buy":
            cash += (job["amount"] - job["got"]) * job["bid"]
        held = job["got"] if job["side"] == "buy" else job["left"]
        old = hours[job["id"]]
        old = old[~np.isnan(old[:, 3])]
        tied += held * (job["each"] + job["bid"] if group == "alch" else after_tax(old[-1, 3], job["name"]))
    return cash + tied - budget, done, tied


def cheap_now(prices, found, seen, now, max_age=300):
    """Candidates that somebody is selling at or under our own offer price right now."""
    alerts = []
    for c in found:
        live = prices.get(c["id"]) or {}
        price, when = live.get("high"), live.get("highTime")
        if price and when and now - when <= max_age and price <= c["bid"] and when - seen.get(c["id"], 0) > 600:
            seen[c["id"]] = when
            alerts.append({**c, "price": price, "age": now - when, "gain": c["bid"] + c["each"] - price})
    return alerts


def watch(db, catalog, budget, slots, least, every=60):
    print("\nWatching. A beep means an item is for sale at or under its offer price. Ctrl+C stops.")
    seen, found, listed = {}, [], 0
    while True:
        try:
            if time.time() - listed > 3600:         # new offer prices every hour
                ge_data.fill_history(db, "1h", 4)
                found, listed = all_groups(db, catalog, budget, slots, least)[0], time.time()
            alerts = cheap_now(ge_data.latest(), found, seen, time.time())
        except RuntimeError as error:
            print(error)
            alerts = []
        for a in alerts:
            print(f"{time.strftime('%H:%M:%S')}  {a['name']} ({a['group']}): for sale at {gp(a['price'])}, "
                  f"{gp(a['gain'])} profit each ({a['age']:.0f}s ago)")
        if alerts:
            beep()
        time.sleep(every)


def all_groups(db, catalog, budget, slots, least):
    now = db.execute("SELECT MAX(ts) FROM periods WHERE step=3600").fetchone()[0] + 3600
    hours = load(db, "1h", now - 4 * 86400, now)
    return [{**c, "group": g} for g in GROUPS
            for c in candidates(hours, catalog, now, g, budget // slots, least)], now


def main():
    parser = argparse.ArgumentParser(description="Find items worth a Grand Exchange buy slot.")
    parser.add_argument("mode", nargs="?", default="report", choices=("report", "watch", "backtest"))
    parser.add_argument("--f2p", action="store_true", help="free-to-play items only")
    parser.add_argument("--budget", type=parse_gold, default=1_000_000, help="gold on the account, like 1m")
    parser.add_argument("--min-day", type=parse_gold, default=MIN_SLOT_DAY, help="least profit per slot per day")
    parser.add_argument("--top", type=int, default=20)
    args = parser.parse_args()
    slots = 3 if args.f2p else 8
    db, catalog = ge_data.open_db(), ge_data.items()
    if args.f2p:
        catalog = {i: row for i, row in catalog.items() if not row["members"]}
    ge_data.fill_history(db, "1h", 4 + (TEST_DAYS if args.mode == "backtest" else 0))
    if args.mode == "backtest":
        ge_data.fill_history(db, "5m", TEST_DAYS)
        for group in (g for g in GROUPS if g != "player"):      # no data on what players paid
            profit, done, _ = backtest(db, catalog, group, args.budget, slots, least=args.min_day)
            print(f"{group}: {gp(profit)} over {TEST_DAYS} days ({gp(profit / TEST_DAYS / slots)} per slot per day), "
                  f"{len(done)} batches, {sum(d['result'] > 0 for d in done)} made money, "
                  f"{sum(d['result'] < 0 for d in done)} lost, {sum(d['got'] == 0 for d in done)} never bought")
        return
    ge_data.fill_updates(db)
    found, _ = all_groups(db, catalog, args.budget, slots, args.min_day)
    named = ge_data.names_in_updates({c["name"] for c in found}, ge_data.recent_updates(db, 14))
    path = os.path.join(os.path.dirname(ge_data.DB_PATH), f"flips{'_f2p' if args.f2p else ''}.csv")
    with open(path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow(["group", "item", "buy at", "sell or alch at", "profit each", "margin", "steady",
                         "sales/day", "buy limit", "amount per batch", "gold needed", "est. profit per slot per day",
                         "named in update"])
        for group in GROUPS:
            rows = [c for c in found if c["group"] == group]
            print(f"\n{group}: {len(rows)} items\n{'Item':<34}{'Buy':>9}{'Exit':>9}{'Each':>8}{'Margin':>8}"
                  f"{'Steady':>8}{'Sales/d':>10}{'Amount':>8}{'Slot/day':>9}  Update")
            for c in rows[:args.top]:
                print(f"{c['name'][:33]:<34}{gp(c['bid']):>9}{gp(c['ask']):>9}{gp(c['each']):>8}{c['margin']:>8.1%}"
                      f"{c['steady']:>8.0%}{gp(c['sales']):>10}{c['amount']:>8,}{gp(c['day']):>9}  {named.get(c['name'], '')[:30]}")
            writer.writerows([[group, c["name"], c["bid"], c["ask"], c["each"], round(c["margin"], 4),
                               round(c["steady"], 2), round(c["sales"]), c["limit"], c["amount"], c["cost"],
                               c["day"], named.get(c["name"], "")] for c in rows])
    print(f"\nSaved {path}. Slot/day is an estimate that assumes you win {MY_SHARE:.0%} of the trades at your price.")
    if args.mode == "watch":
        try:
            watch(db, catalog, args.budget, slots, args.min_day)
        except KeyboardInterrupt:
            print("Stopped.")


if __name__ == "__main__":
    main()
