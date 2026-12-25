"""Find Grand Exchange items that keep getting dumped far below their normal price.

    python ge_finder.py            rank the best items to leave cheap buy offers on
    python ge_finder.py watch      the same, then beep when a watched item is cheap right now
    python ge_finder.py --f2p      free-to-play items and 3 offer slots (add to any mode)
    python ge_finder.py --budget 5m      gold on the account, 1m if left out
    python ge_finder.py backtest   pick items using older data, then score the picks on the
                                   newest 2 days, which the picking never saw

It only reads prices. It never touches the game.

A dump goes to the best buy offer that is ALREADY waiting, so by the time a 1gp trade shows up
in the price feed it is gone. The report is therefore a list of offers to have waiting, and
"watch" is the extra: it catches dumps that are still going on.
"""
import argparse
import csv
import html
import os
import time
import webbrowser

import numpy as np

import ge_data

# ------------------------------------------------------------------ settings
DISCOUNT = 0.20         # "cheap" = at least this far under the resale price, after tax
MY_SHARE = 0.25         # share of the dumped items we expect to win from other buyers
SELL_SHARE = 0.10       # never plan to resell more than this share of what the market buys
MIN_DAILY_SALES = 200   # units bought from sell offers per day; fewer = low volume, skipped
MIN_ACTIVE_HOURS = 16   # hours of the last 24 with at least one such sale
MIN_EACH = 3            # gp profit per item; on 2gp items a 1gp gap is just the normal spread
MIN_DUMPS = 6           # separate 5 minute periods with a dump
MIN_DUMP_DAYS = 0.6     # share of the days that had a dump, so one-off accidents don't count
QUIET_DAY = 35          # plan on a quiet day: 0 = the worst day seen, 50 = the middle one
MAX_DROP = 0.08         # last 24h against the days before: falling more than this = skipped
MAX_RISE = 0.15         # rising more than this = skipped (a pump, or an update)
HOUR_DAYS = 14          # days of hourly prices, for the normal price
DUMP_DAYS = 4           # days of 5 minute prices, for finding dumps
UPDATE_DAYS = 14        # an item named in an update post this recent is marked
TEST_DAYS = 2           # newest days held back by the backtest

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


# ------------------------------------------------------------------- loading
def load(db, step_name, start, end):
    """{item id: array with columns ts, high, high_vol, low, low_vol}, prices nan when missing."""
    rows = np.array(db.execute(
        "SELECT id, ts, high, high_vol, low, low_vol FROM candles WHERE step=? AND ts>=? AND ts<?",
        (ge_data.STEPS[step_name], int(start), int(end))).fetchall(), dtype=float)
    if not len(rows):
        return {}
    rows = rows[np.lexsort((rows[:, 1], rows[:, 0]))]
    ids, starts = np.unique(rows[:, 0], return_index=True)
    return {int(i): part[:, 1:] for i, part in zip(ids, np.split(rows, starts[1:]))}


def percentile(prices, volumes, q):
    """Volume-weighted percentile, so a few odd trades can't move it."""
    ok = ~np.isnan(prices) & (volumes > 0)
    if not ok.any():
        return None
    prices, volumes = prices[ok], volumes[ok]
    order = np.argsort(prices)
    total = np.cumsum(volumes[order])
    return float(prices[order][np.searchsorted(total, q * total[-1])])


# ------------------------------------------------------------------ analysis
def normal_price(hours, now):
    """(numbers, None) for an item with a price we can trust, or (None, why not)."""
    day = hours[hours[:, 0] >= now - 86400]
    before = hours[hours[:, 0] < now - 86400]
    sold = day[:, 2]
    if sold.sum() < MIN_DAILY_SALES or (sold > 0).sum() < MIN_ACTIVE_HOURS:
        return None, "low volume"
    mid_now = percentile(day[:, 1], day[:, 2], 0.5)
    mid_before = percentile(before[:, 1], before[:, 2], 0.5)
    if mid_before is None:
        return None, "no history"
    change = mid_now / mid_before - 1
    if change < -MAX_DROP:
        return None, "price falling"
    if change > MAX_RISE:
        return None, "price spiking"
    week = hours[hours[:, 0] >= now - 7 * 86400]
    # Careful on purpose: a price that three quarters of buyers paid or beat, today AND this week
    resale = min(percentile(day[:, 1], day[:, 2], 0.25), percentile(week[:, 1], week[:, 2], 0.25))
    # Daily sales: the slower of today and the usual day
    days = max((hours[-1, 0] - hours[0, 0]) / 86400, 1)
    sales = min(sold.sum(), hours[:, 2].sum() / days)
    return {"resale": int(resale), "change": change, "sales": sales}, None


def fills(dumps, bid, limit, days):
    """(units a waiting offer at `bid` would have won per day, the dumps that filled it).
    Keeps to the 4 hour buy limit, and counts a quiet day rather than the average one, so one
    huge dump can't make an item look good."""
    hit = dumps[(dumps[:, 3] < bid) & (dumps[:, 4] > 0)]     # nan < bid is False
    if not len(hit):
        return 0, hit
    window = (hit[:, 0] // 14400).astype(int)
    won = np.minimum(np.bincount(window - window.min(), weights=hit[:, 4] * MY_SHARE), limit)
    # Whole days counted back from the newest price
    day = ((dumps[-1, 0] - (np.arange(len(won)) + window.min()) * 14400) // 86400).astype(int)
    per_day = np.bincount(np.clip(day, 0, None), weights=won, minlength=int(days))[:int(days)]
    # Dumps can simply stop, so the newest day (day 0) also has to support the number
    return float(min(np.percentile(per_day, QUIET_DAY), per_day[0])), hit


def best_bid(dumps, days, name, limit, normal):
    """The offer price that would have earned the most per day, or None if dumps are too rare."""
    income = after_tax(normal["resale"], name)
    ceiling = min(income * (1 - DISCOUNT), income - MIN_EACH)
    cheap = dumps[(dumps[:, 3] + 1 <= ceiling) & (dumps[:, 4] > 0)]
    if len(cheap) < MIN_DUMPS:
        return None
    best = None
    prices = np.unique(np.ceil(cheap[:, 3]))
    if len(prices) > 40:
        prices = np.unique(np.quantile(prices, np.linspace(0, 1, 40)).astype(int))
    for price in prices:
        bid = int(price) + 1        # one over the dump price, to be ahead of that buyer
        if bid > ceiling:
            continue
        units, hit = fills(dumps, bid, limit, days)
        dump_days = len(np.unique(hit[:, 0] // 86400))
        if len(hit) < MIN_DUMPS or dump_days < MIN_DUMP_DAYS * days:
            continue
        per_day = min(units, normal["sales"] * SELL_SHARE)
        profit = per_day * (income - bid)
        if per_day >= 1 and (best is None or profit > best["profit_day"]):
            best = {"bid": bid, "units_day": per_day, "profit_day": profit,
                    "profit_each": income - bid, "dumps_day": len(hit) / days,
                    "lowest": float(np.nanmin(hit[:, 3]))}
    return best


def find(db, catalog, now, dump_days=DUMP_DAYS):
    """(ranked picks, normal prices of every trusted item, how many were skipped and why)."""
    hours = load(db, "1h", now - HOUR_DAYS * 86400, now)
    dumps = load(db, "5m", now - dump_days * 86400, now)
    picks, trusted, skipped = [], {}, {}
    for item, rows in hours.items():
        info = catalog.get(item)
        if info is None:
            continue
        normal, reason = normal_price(rows, now)
        if normal is None:
            skipped[reason] = skipped.get(reason, 0) + 1
            continue
        trusted[item] = normal
        # An unknown buy limit is treated as a small one
        found = item in dumps and best_bid(dumps[item], dump_days, info["name"],
                                           info.get("limit") or 50, normal)
        if found:
            picks.append({"id": item, "name": info["name"], "limit": info.get("limit") or 50,
                          "members": info["members"], **normal, **found})
    picks.sort(key=lambda p: -p["profit_day"])
    return picks, trusted, skipped


def plan(picks, budget, slots):
    """Share one account's gold over its offer slots. Adds "quantity" and "cost" to each pick."""
    share = budget * 1.5 / slots        # most gold in one item, so one bad item can't sink the rest
    options = []
    for pick in picks:
        # About a day of expected dumps, but never more than one 4 hour buy limit
        quantity = min(int(pick["units_day"]), pick["limit"], int(share // pick["bid"]))
        if quantity >= 1:
            options.append({**pick, "quantity": quantity, "cost": quantity * pick["bid"]})
    options.sort(key=lambda p: -p["quantity"] * p["profit_each"])
    chosen, left = [], budget
    for pick in options:
        if len(chosen) < slots and pick["cost"] <= left:
            chosen.append(pick)
            left -= pick["cost"]
    return chosen


# ------------------------------------------------------------------ backtest
def backtest(db, catalog, budget, slots, train_days, now=None):
    now = now or db.execute("SELECT MAX(ts) FROM periods WHERE step=300").fetchone()[0] + 300
    split = now - TEST_DAYS * 86400
    picks, _, _ = find(db, catalog, split, train_days)
    later5 = load(db, "5m", split, now)
    results = []
    for pick in plan(picks, budget, slots):
        rows = later5.get(pick["id"])
        if rows is None:
            results.append({**pick, "bought": 0, "sold": 0, "left": 0, "spent": 0, "profit": 0})
            continue
        # Walk forward: buy on dumps, sell only when buyers later pay our asking price
        income = after_tax(pick["resale"], pick["name"])
        window, room, held, bought, sold, part = None, 0, 0, 0, 0, 0.0
        for ts, high, high_vol, low, low_vol in rows:
            if held and high >= pick["resale"]:
                n = min(held, int(high_vol * SELL_SHARE))
                held, sold = held - n, sold + n
            if ts // 14400 != window:
                window, room = ts // 14400, pick["limit"]
            if low < pick["bid"] and held < pick["quantity"]:
                part += low_vol * MY_SHARE
                n = min(int(part), room, pick["quantity"] - held)     # gold is tied up until resold
                part -= int(part)
                held, bought, room = held + n, bought + n, room - n
        # Whatever is left is thrown at the best buy offer, at the last day's usual dump price
        last = rows[rows[:, 0] >= now - 86400]
        exit_price = percentile(last[:, 3], last[:, 4], 0.5) or 0
        spent = bought * pick["bid"]
        profit = sold * income + held * after_tax(exit_price, pick["name"]) - spent
        results.append({**pick, "bought": bought, "sold": sold, "left": held,
                        "spent": spent, "profit": profit})
    return results


# ------------------------------------------------------------------- reports
def gp(value):
    for size, letter in ((1e9, "b"), (1e6, "m"), (1e4, "k")):
        if abs(value) >= size:
            return f"{value / (1e3 if letter == 'k' else size):,.1f}{letter}"
    return f"{value:,.0f}"


COLUMNS = [("Item", "name"), ("Offer to leave", "bid"), ("Resell at", "resale"),
           ("Profit each", "profit_each"), ("Units/day", "units_day"),
           ("Est. profit/day", "profit_day"), ("Dumps/day", "dumps_day"),
           ("Lowest seen", "lowest"), ("Market sales/day", "sales"), ("Buy limit", "limit"),
           ("24h change", "change"), ("Named in update", "update")]


def cell(key, value):
    if key == "change":
        return f"{value:+.1%}"
    if key == "dumps_day":
        return f"{value:.1f}"
    return value if isinstance(value, str) else gp(value)


def save_report(picks, skipped, name):
    folder = os.path.dirname(ge_data.DB_PATH)
    csv_path, page_path = (os.path.join(folder, f"{name}.{kind}") for kind in ("csv", "html"))
    with open(csv_path, "w", newline="", encoding="utf-8") as file:
        writer = csv.writer(file)
        writer.writerow([title for title, _ in COLUMNS])
        writer.writerows([[p[key] if isinstance(p[key], str) else round(p[key], 3)
                           for _, key in COLUMNS] for p in picks])
    head = "".join(f"<th>{html.escape(title)}</th>" for title, _ in COLUMNS)
    body = "".join("<tr>" + "".join(
        f'<td data-v="{html.escape(str(p[key]))}">' +
        (f'<a href="https://prices.runescape.wiki/osrs/item/{p["id"]}">{html.escape(p["name"])}</a>'
         if key == "name" else html.escape(cell(key, p[key]))) + "</td>"
        for _, key in COLUMNS) + "</tr>" for p in picks)
    why = ", ".join(f"{n} {reason}" for reason, n in sorted(skipped.items()))
    with open(page_path, "w", encoding="utf-8") as file:
        file.write(f"""<!DOCTYPE html><meta charset="utf-8"><title>GE dump finder</title>
<style>body{{font:15px system-ui;margin:24px;background:#fff;color:#1d1d1f}}
table{{border-collapse:collapse}}th,td{{padding:6px 12px;text-align:right;white-space:nowrap;
border-bottom:1px solid #ddd}}th{{cursor:pointer;position:sticky;top:0;background:#f3f3f5}}
th:first-child,td:first-child,th:last-child,td:last-child{{text-align:left}}</style>
<h1>GE dump finder</h1><p>{time.strftime("%d %b %Y %H:%M")}. {len(picks)} items. Skipped: {why}.
Click a heading to sort. Profit is an estimate that assumes you win {MY_SHARE:.0%} of the dumps.</p>
<table><thead><tr>{head}</tr></thead><tbody>{body}</tbody></table>
<script>document.querySelectorAll("th").forEach((th,i)=>{{let down=false;th.onclick=()=>{{
down=!down;const b=document.querySelector("tbody");[...b.rows].sort((x,y)=>{{
const p=x.cells[i].dataset.v,q=y.cells[i].dataset.v,n=p-q;
return (isNaN(n)?p.localeCompare(q):n)*(down?-1:1)}}).forEach(r=>b.append(r))}}}})</script>""")
    return csv_path, page_path


def show(picks, top):
    print(f"\n{'Item':<34}{'Offer':>9}{'Resell':>9}{'Units/d':>9}{'Profit/d':>10}{'Dumps/d':>9}  Update")
    for p in picks[:top]:
        print(f"{p['name'][:33]:<34}{gp(p['bid']):>9}{gp(p['resale']):>9}{gp(p['units_day']):>9}"
              f"{gp(p['profit_day']):>10}{p['dumps_day']:>9.1f}  {p['update'][:40]}")


# --------------------------------------------------------------------- watch
def cheap_now(prices, trusted, catalog, seen, now, budget=1_000_000, max_age=300, min_profit=10_000):
    """New alerts from one look at the live prices."""
    alerts = []
    for item, normal in trusted.items():
        live, info = prices.get(item), catalog[item]
        if not live:
            continue
        income = after_tax(normal["resale"], info["name"])
        most = min(info.get("limit") or 50, int(normal["sales"] * SELL_SHARE))
        for kind, price, when in (("cheap offers for sale", live["high"], live["highTime"]),
                                  ("being dumped", live["low"], live["lowTime"])):
            if not price or not when or now - when > max_age or seen.get((item, kind), 0) >= when:
                continue
            amount = min(most, budget // price)
            if (price <= income * (1 - DISCOUNT) and income - price >= MIN_EACH
                    and (income - price) * amount >= min_profit):
                # Stay quiet about the same item for 10 minutes
                if when - seen.get((item, kind), 0) > 600:
                    alerts.append({"name": info["name"], "kind": kind, "price": price,
                                   "resale": normal["resale"], "age": now - when,
                                   "amount": amount, "profit": (income - price) * amount, "id": item})
                    seen[(item, kind)] = when
    return sorted(alerts, key=lambda a: -a["profit"])


def parse_gold(text):
    """'1m' -> 1000000, '750k' -> 750000, '1,000,000' -> 1000000."""
    text = text.lower().replace(",", "").strip()
    size = {"k": 1_000, "m": 1_000_000, "b": 1_000_000_000}.get(text[-1:], 1)
    try:
        value = int(float(text.rstrip("kmb")) * size)
    except ValueError:
        value = 0
    if value < 1:
        raise argparse.ArgumentTypeError("gold must look like 1m, 750k or 1000000")
    return value


def beep():
    try:
        import winsound
        winsound.MessageBeep()
    except (ImportError, RuntimeError):
        print("\a", end="")


def watch(trusted, catalog, every, budget):
    print(f"\nWatching {len(trusted)} trusted items, checking every {every}s. Ctrl+C stops.")
    seen = {}
    while True:
        try:
            alerts = cheap_now(ge_data.latest(), trusted, catalog, seen, time.time(), budget)
        except RuntimeError as error:
            print(error)
            alerts = []
        for a in alerts:
            print(f"{time.strftime('%H:%M:%S')}  {a['name']}: {a['kind']} at {gp(a['price'])}, "
                  f"resells at {gp(a['resale'])} ({a['age']:.0f}s ago, up to {a['amount']:,} for "
                  f"{gp(a['profit'])} profit)")
        if alerts:
            beep()
        time.sleep(every)


def main():
    parser = argparse.ArgumentParser(description="Find items dumped below their normal GE price.")
    parser.add_argument("mode", nargs="?", default="report", choices=("report", "watch", "backtest"))
    parser.add_argument("--top", type=int, default=30, help="how many items to show")
    parser.add_argument("--f2p", action="store_true", help="free-to-play items only")
    parser.add_argument("--budget", type=parse_gold, default=1_000_000, help="gold on the account, like 1m")
    parser.add_argument("--every", type=int, default=60, help="watch: seconds between checks (60+)")
    parser.add_argument("--no-browser", action="store_true", help="don't open the report page")
    args = parser.parse_args()

    db = ge_data.open_db()
    catalog = ge_data.items()
    if args.f2p:
        catalog = {i: row for i, row in catalog.items() if not row["members"]}
    slots = 3 if args.f2p else 8
    ge_data.fill_updates(db)
    ge_data.fill_history(db, "1h", HOUR_DAYS + (TEST_DAYS if args.mode == "backtest" else 0))
    ge_data.fill_history(db, "5m", DUMP_DAYS + (TEST_DAYS if args.mode == "backtest" else 0))
    ge_data.prune(db)

    if args.mode == "backtest":
        results = backtest(db, catalog, args.budget, slots, DUMP_DAYS)
        for r in results:
            print(f"{r['name'][:33]:<34} offer {gp(r['bid']):>8}  bought {r['bought']:>7}  "
                  f"sold {r['sold']:>7}  profit {gp(r['profit']):>9}")
        print(f"\n{len(results)} picks over {TEST_DAYS} days: profit {gp(sum(r['profit'] for r in results))}, "
              f"{sum(r['profit'] > 0 for r in results)} made money, {sum(r['profit'] < 0 for r in results)} "
              f"lost, {sum(r['bought'] == 0 for r in results)} never filled")
        return

    picks, trusted, skipped = find(db, catalog, time.time())
    named = ge_data.names_in_updates({p["name"] for p in picks}, ge_data.recent_updates(db, UPDATE_DAYS))
    for pick in picks:
        pick["update"] = named.get(pick["name"], "")
    show(picks, args.top)
    offers = plan(picks, args.budget, slots)
    print(f"\nOffers to leave with {gp(args.budget)} gold and {slots} slots:")
    for p in offers:
        print(f"  Buy {p['quantity']:>6,} {p['name'][:33]:<34} at {gp(p['bid']):>8}, costs {gp(p['cost']):>7}, "
              f"resell at {gp(p['resale']):>8}  {'(named in: ' + p['update'] + ')' if p['update'] else ''}")
    csv_path, page_path = save_report(picks, skipped, "finder_f2p" if args.f2p else "finder")
    print(f"\n{len(picks)} items. Saved {csv_path} and {page_path}")
    if not args.no_browser:
        webbrowser.open("file://" + page_path)
    if args.mode == "watch":
        try:
            watch(trusted, catalog, max(args.every, 60), args.budget)
        except KeyboardInterrupt:
            print("Stopped.")


if __name__ == "__main__":
    main()
