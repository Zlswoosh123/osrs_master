"""Fill baskets with fruit to sell: oranges, cooking apples, bananas, strawberries or tomatoes
(members, no skill needed). 5 fruit and 1 basket make 1 full basket, 4 of them per trip.

Before you press Start:
  - bank open on the tab with the fruit and the empty baskets, both unnoted, in the bank slots you set
    (0-7 = first row, 8-15 = second...)
  - banker highlighted pink
  - "Fill" is the left-click option of an empty basket (it is, unless you swapped it)
The script sets Withdraw-X to 20 by itself.

Each trip: withdraw 20 fruit, then baskets, which fill up the inventory. Click 4 baskets, check that the
fruit is gone, deposit everything. It ends when the fruit or the baskets run out.

It is all clicking, so it does nothing more often than the other scripts: AFK moments on their own
timer, anywhere in a trip, on top of short breaks, long breaks and lapses in attention.
"""
import bot_run as b
import fruit_basket_box as m    # shows the settings window when imported
import functions2 as f2
from activity import Stop
from fruit_activity import FruitBaskets

b.place_window()
s = m.settings
work = FruitBaskets(s)


def step():
    """One trip. None = carry on, else the reason to stop."""
    try:
        if work.trip(f2.LOG):
            f2.LOG.end_trip()
            f2.say(f"{work.made}{'/' + str(s['total']) if s['total'] else ''} baskets filled")
    except Stop as stop:
        return str(stop)


def rest(breaks):
    """The trips take the breaks themselves, at different places. The seconds of the long ones."""
    work.breaks = breaks
    return work.take_waited()


if __name__ == "__main__":
    b.run('fruit_basket', s, step, fresh=work.afk.plan, goal=s['total'], rest=rest,
          totals=lambda: [(work.made, 'baskets filled')],
          finished=lambda: 'all baskets done' if s['total'] and work.made >= s['total'] else None,
          about=f"Fruit from bank slot {s['fruit_slot']}, baskets from bank slot {s['basket_slot']}")
