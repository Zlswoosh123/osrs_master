"""Fill baskets with fruit to sell: oranges, cooking apples, bananas, strawberries or tomatoes
(members, no skill needed). 5 fruit and 1 basket make 1 full basket, 8 of them per trip.

Before you press Start:
  - next to the bank. The fruit and the empty baskets are in the bank tab and the bank slots you set
    (0-7 = first row, 8-15 = second...). It opens the bank and that tab by itself
  - banker highlighted pink
  - "Fill" is the left-click option of an empty basket (it is, unless you swapped it)
The script sets Withdraw-X to 20 by itself.

Each trip: withdraw 20 fruit, then 8 baskets, which fill up the inventory. Click 4 baskets, check that the
fruit is gone, withdraw 20 more fruit, click the other 4 baskets, deposit everything. It ends when the fruit or the baskets run out.

It is all clicking, so it does nothing more often than the other scripts: AFK moments on their own
timer, anywhere in a trip, on top of short breaks, long breaks and lapses in attention.
"""
import bot_run as b
import fruit_basket_box as m
import functions2 as f2
from activity import Stop
from fruit_activity import FruitBaskets

b.place_window()
s = m.ask()                     # the settings window
work = FruitBaskets(s)


def step():
    """One trip. None = carry on, else the reason to stop."""
    try:
        if work.trip(f2.LOG):
            f2.LOG.end_trip()
            f2.say(f"{work.made}{'/' + str(s['total']) if s['total'] else ''} baskets filled")
    except Stop as stop:
        return str(stop)


def begin():
    if s['bank_tab']:               # None: a preset from before this was asked for, stay on the open tab
        f2.use_bank_tab(s['bank_tab'])


def rest(breaks):
    """The trips take the breaks themselves, at different places. The seconds of the long ones."""
    work.breaks = breaks
    return work.take_waited()


if __name__ == "__main__":
    b.run('fruit_basket', s, step, begin=begin, fresh=work.afk.plan, goal=s['total'], rest=rest,
          totals=lambda: [(work.made, 'baskets filled')],
          finished=lambda: 'all baskets done' if s['total'] and work.made >= s['total'] else None,
          about=f"Bank tab: {f2.bank_tab_name(s['bank_tab']) if s['bank_tab'] else 'the open one'}. Fruit from bank slot {s['fruit_slot']}, baskets from bank slot {s['basket_slot']}")
