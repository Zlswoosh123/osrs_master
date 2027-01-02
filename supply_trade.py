"""
Trade with your main, asked for on the "Trades" tab of the dashboard. You don't start this by
hand: rotate.py does it between two runs, or the background program of run_report.py when nothing
else runs on the VM.

It logs the account in, hops to the world you gave, takes the items you typed out of the bank (by
searching for their names, as notes), and waits for your main next to it. Then it accepts your
trade request, or sends you one if it can see your main (see below), offers the items, and presses
Accept on both screens. You check and accept on your side. What it got goes into the bank, and it
logs out.

It only ever accepts when the trade screen names the account you picked. Anyone else is declined.
Locked inventory slots stay as they are and are never offered.

So that it can send the request itself, once per account on the VM:
  - add your main as a friend
  - RuneLite's Player Indicators: highlight friends, colour #8000FF, and draw tiles under players
Without that, trade the VM's character from your main.
"""
import json
import os
import random
import re
import sys
import threading
import time

import numpy as np
import pyautogui

import functions2 as f2
import game_text
import run_report
import trade_all

WAIT_MINUTES = 10                       # for your main, from when the items are ready
TRADE_MINUTES = 10                      # for you to accept, once a trade is open
BLACKOUT_MARGIN = 8                     # minutes before the blackout it stops waiting
ASK_EVERY = (11, 17)                    # seconds between two trade requests
REPORT_EVERY = 4                        # seconds between two words to the dashboard
SEARCH_BUTTON = (348, 380, 610, 630)    # the magnifying glass in the bank (x1, x2, y1, y2)
SEARCH_PROMPT = 'contain the following text'
SEARCH_LOOKS = 24                       # how many of the found items it checks
# What the search finds is listed per bank tab: a thin line across the bank, a heading ("Tab 1"), then
# its items. Measured on screenshots; the numbers are from a line to the first item spot under it.
LINES_AREA = (160, 105, 496, 600)       # where such a line shows (left, top, right, bottom)
LINE_GREY, HEADING_RGB = 52, (228, 218, 162)
UNDER_HEADING, UNDER_LINE = 27, 12      # with and without a heading
CHAT_AREA = (12, 650, 512, 776)         # the chat lines (left, top, right, bottom)
TRADE_AREA = (55, 180, 562, 500)        # both trade screens
WISHES = 'wishes to trade with you.'
MAIN_BGR = f2.VIOLET_BGR                # highlight of your main
NORMAL_SPOTS = list(f2.inventory_spots)


class Failed(Exception):
    """Why the trade can't be done, for the dashboard."""


class Cancelled(Exception):
    """You pressed Cancel on the dashboard."""


# ------------------------------------------------------------------ the dashboard
class Job:
    """What was asked for, and telling the dashboard how it goes."""

    def __init__(self, asked):
        self.id, self.account = asked['id'], asked['account']
        self.partner, self.world = asked['partner'], asked.get('world')
        self.items = asked['items']             # [{'name', 'amount': number, or None for all of it}]
        self.config = run_report.load_config()
        self.text, self.cancelled, self.over = 'Starting', False, False
        self._wake = threading.Event()
        threading.Thread(target=self._loop, daemon=True).start()

    def _loop(self):
        while not self.over:
            self._send('running', self.text)
            self._wake.wait(REPORT_EVERY)
            self._wake.clear()

    def _send(self, state, text):
        try:
            self.cancelled = run_report.trade_word(self.config, self.id, state, text) or self.cancelled
            return True
        except Exception:                       # not reachable just now: the trade goes on
            return False

    def tell(self, text):
        if text != self.text:
            f2.say(text)
            self.text = text
            self._wake.set()
        self.check()

    def check(self):
        if self.cancelled:
            raise Cancelled()
        if f2.playable_minutes() < BLACKOUT_MARGIN:
            raise Failed('the blackout starts in a few minutes')

    def end(self, state, text):
        self.over = True
        for wait in (0, 2, 5):
            time.sleep(wait)
            if self._send(state, text):
                return


def amount_text(item):
    return f"{'all' if item['amount'] is None else format(item['amount'], ',')} {item['name']}"


# ------------------------------------------------------------------ looking at the screen
def look(area):
    left, top, right, bottom = area
    return np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB'))


def open_menu():
    """The lines of the right-click menu that is open, in screen coordinates."""
    return game_text.menu_lines(look((0, 0, 865, 830)))


def click_line(box):
    x1, x2, y1, y2 = box
    f2.human_move(random.uniform(x1 + 8, min(x2 - 8, x1 + 90)), random.uniform(y1 + 4, y2 - 4), .15, .35)
    f2.human_click()


def leave_menu():
    """Moving well away from a menu closes it."""
    x, y = pyautogui.position()
    f2.human_move(x + 330 if x < 430 else x - 330, min(780, max(60, y + random.uniform(-30, 30))), .15, .35)
    f2.hwait(0.4, 0.3, lo=0.25, hi=0.9)


# ------------------------------------------------------------------ the bank
def chat_line_showing():
    """The line you type chat on ("Name: *"). A question in the chat box takes its place."""
    return f2.read_account_name('chat') is not None


def search_open():
    """The bank asks what to search for. Only then is it safe to type: not into the chat."""
    shot = look(CHAT_AREA)
    dark = shot.max(axis=2) < 60
    if any(game_text.find(dark, SEARCH_PROMPT, font, 0.85) for font in ('bold', 'plain')):
        return True
    return f2._quantity_selected(SEARCH_BUTTON[0] - 4, SEARCH_BUTTON[1] + 4, 606, 635) and not chat_line_showing()


def open_search():
    for _ in range(4):                          # the first click may only end the search before this one
        if not f2.bank_is_open():
            raise Failed('the bank closed while looking for the items')
        f2.move_mouse(*SEARCH_BUTTON, click=True)
        x, y = random.uniform(120, 460), random.uniform(560, 590)
        f2.hwait(0.3, 0.3, lo=0.2, hi=0.7)
        f2.human_move(x, y, .15, .35)           # its hover text could cover the button
        if f2.wait_for(search_open, timeout=2.0, poll=(0.25, 0.4)):
            return
    raise Failed(f"the bank's search did not open - see {f2._save_unknown_screen('bank_search')}")


def type_search(text):
    """False if the search closed on the way."""
    for c in text:
        f2.focus_game()
        if not f2._game_has_keyboard() or not f2.wait_for(search_open, timeout=1.0, poll=(0.1, 0.2)):
            return False
        pyautogui.write(c, _pause=False)
        time.sleep(f2.human_wait(0.11, 0.35, lo=0.05, hi=0.35, mood=False))
    return True


def search_bank(text):
    for _ in range(3):
        open_search()
        if type_search(text):
            f2.hwait(1.0, 0.3, lo=0.7, hi=1.8)      # the bank shows what fits
            return
        f2.say('The bank search closed while typing - once more')
    raise Failed(f"the bank search closed while typing - see {f2._save_unknown_screen('bank_search')}")


def found_spots(shot):
    """Spots like f2.bank_spots, for every place where the bank can show an item now: on a search the
    headings of the tabs push the items down. shot: the whole game as an RGB array."""
    left, top, right, bottom = LINES_AREA
    grey = shot[top:bottom, left:right].mean(axis=2)
    line = (np.abs(grey - LINE_GREY) < 4).mean(axis=1) > 0.8
    lines = [top + y for y in np.flatnonzero(line[1:] & ~line[:-1]) + 1]
    first = f2.bank_spots[0][2]
    starts = [(first, 0)]
    for y in lines:
        below = shot[y + 5:y + 18, 118:152].astype(int)
        heading = (np.abs(below - HEADING_RGB).max(axis=2) < 25).sum() >= 15
        starts.append((y + (UNDER_HEADING if heading else UNDER_LINE), y))
    height, pitch = f2.bank_spots[0][3] - first, f2.BANK_PITCH[1]
    out = []
    for (y, _), end in zip(starts, [line for _, line in starts[1:]] + [bottom]):
        while y + height <= end:
            out += [(x1, x2, y, y + height) for x1, x2, _, _ in f2.bank_spots[:f2.BANK_COLUMNS]]
            y += pitch
    return out


def found_items():
    """The spots that hold an item: one that is in the bank has a black outline, a placeholder hasn't."""
    f2.human_move(random.uniform(120, 460), random.uniform(680, 760), .15, .35)     # hover text could cover some
    time.sleep(random.uniform(0.15, 0.3))
    shot = look((0, 0, 865, 830))
    dark = shot.max(axis=2) < 25
    return [(x1, x2, y1, y2) for x1, x2, y1, y2 in found_spots(shot) if dark[y1 - 1:y2 + 2, x1 - 3:x2 + 3].sum() >= 20]


def item_at(spot):
    """Right-click it: (its name, {'Withdraw-All': box, 'Withdraw-X': box}), and the menu stays open. The
    name is None if the menu did not show or could not be read."""
    for _ in range(2):
        f2._right_click(*spot)
        lines = open_menu()
        if lines:
            break
    name, options = None, {}
    for text, box in lines:
        found = re.match(r'(Withdraw-All|Withdraw-X) ?(.+)$', text, re.IGNORECASE)
        if found and not found[2].startswith('-'):      # "Withdraw-All-but-1" is another option
            name, options[found[1].lower()] = found[2], box
    return name, options


def find_item(asked):
    """Search for it and right-click what was found until the menu has that name. A part of the name will
    do if only one item has it. Returns (name, options) with the menu open, or (None, why not)."""
    spots, singular = [], asked[:-1] if len(asked) > 3 and asked.lower().endswith('s') else asked
    for text in (asked, singular, asked):       # again: a key can get lost, or the game says "arrow", not "arrows"
        search_bank(text)
        spots = found_items()
        if spots:
            break
    if not spots:
        return None, f'no {asked} in the bank: the search found nothing - see {f2._save_unknown_screen("bank_item")}'
    seen = {}
    for spot in spots[:SEARCH_LOOKS]:
        name, options = item_at(spot)
        if name and game_text.same(name, asked):
            return name, options
        leave_menu()
        if name:
            seen.setdefault(name, spot)
    if len(seen) == 1 and len(spots) == 1 and singular.lower() in next(iter(seen)).lower():
        name, options = item_at(spots[0])
        if name in seen:
            f2.say(f'"{asked}" is {name} in the bank')
            return name, options
        leave_menu()
    if not seen:
        return None, f"no {asked} in the bank: could not read what the search found - see {f2._save_unknown_screen('bank_item')}"
    return None, f"no {asked} in the bank, but {', '.join(list(seen)[:5])}{' and more' if len(seen) > 5 else ''}: type the full name"


def take_out(item, used):
    """Find it in the bank and take it out. used: how many inventory slots are full. Returns None, or why not."""
    name, options = find_item(item['name'])
    if name is None:
        return options
    amount, item['name'] = item['amount'], name     # from here on as the game writes it
    option = 'Withdraw-All' if amount is None else 'Withdraw-X'
    if option.lower() not in options:
        leave_menu()
        return f'no "{option}" in the menu of {name}'
    click_line(options[option.lower()])
    if amount is not None:
        if not f2.wait_for(f2.enter_amount_prompt, timeout=3, poll=(0.25, 0.4)) or not f2._type_amount(amount):
            return f'could not type the amount of {name}'
    if f2.wait_for(lambda: len(f2.occupied_slots()) > used, timeout=3.5, poll=(0.25, 0.45)):
        return None
    return f'{name} did not come out of the bank'


def prepare(job):
    """Empty the inventory and take out what was asked for. Returns (slots that stay, problems)."""
    job.tell('Getting the items out of the bank' if job.items else 'Emptying the inventory')
    if not f2.open_bank():
        if f2.bank_pin_screen():
            raise Failed(f'the bank asks for a PIN that this VM does not have: run "python bank_pin.py set {job.account}" on it')
        raise Failed('the bank did not open')
    keep = sorted(set(f2.locked_slots()) & set(f2.occupied_slots()))
    if not f2.deposit_all(keep=keep):
        raise Failed('could not empty the inventory')
    problems = []
    if job.items:
        had_placeholders = f2.placeholders_on()
        # presets count bank slots, so the place of an item that's all taken out has to stay
        if not f2.keep_placeholders(True) or not f2.withdraw_notes(True):
            raise Failed('could not set the bank to placeholders and notes')
        try:
            for item in job.items:
                used = len(f2.occupied_slots())
                if used >= f2.INVENT_CAPACITY:
                    problems.append(f'no room for {item["name"]}')
                    item['missed'] = True
                    continue
                job.tell(f'Getting {amount_text(item)} out of the bank')
                problem = take_out(item, used)
                if problem:
                    f2.say(problem)
                    problems.append(problem)
                    item['missed'] = True
        finally:
            if f2.bank_is_open():
                f2.withdraw_notes(False)
                if not had_placeholders:
                    f2.keep_placeholders(False)
        if len(problems) == len(job.items):
            raise Failed('; '.join(problems))
    f2.close_bank()
    f2.wait_for(lambda: not f2.bank_is_open(), timeout=3, poll=(0.3, 0.5))
    f2.ensure_inventory()
    return keep, problems


def put_away(keep):
    """Everything into the bank, notes too."""
    f2.inventory_spots = list(NORMAL_SPOTS)
    if not set(f2.occupied_slots()) - set(keep):
        return
    if f2.open_bank():
        f2.withdraw_notes(False)
        f2.deposit_all(keep=keep)
        f2.close_bank()


# ------------------------------------------------------------------ finding each other
def request_from(partner):
    """Where to click on "NAME wishes to trade with you." of your main, or None."""
    ink = game_text.purple(look(CHAT_AREA))
    for x, y in reversed(game_text.find(ink, WISHES, 'plain', 0.88)):
        line = ink[y:y + 15]
        if (game_text.find(line, f'{partner} {WISHES}', 'plain', alone=True)
                or game_text.same(game_text.read(line[:, :max(0, x - 2)], 'plain'), partner)):
            left, top = CHAT_AREA[:2]
            return left + 10, left + x + 120, top + y + 1, top + y + 11
    return None


def ask_partner(partner):
    """Right-click your main (highlighted as a friend) and choose "Trade with". False if it isn't seen."""
    found = f2._find_highlight(MAIN_BGR, f2.SEARCH_REGION, False, 'your main')
    if found is None:
        return False
    x0, y0 = f2.get_client_origin()
    x, y = x0 + found['click_x'], y0 + found['click_y']
    f2._right_click(x, x, y, y)
    for text, box in open_menu():
        who = re.match(r'Trade with (.+?) ?\(level', text, re.IGNORECASE)
        if who and game_text.same(who[1], partner):
            click_line(box)
            f2.log_event('trade_request')
            f2.say(f'Asked {partner} to trade')
            return True
    leave_menu()
    return False


def wait_for_trade(job, until):
    """True once a trade screen is open."""
    f2.clear_view()
    trade_all.screen['scale'] = 1               # the VMs draw the game at its normal size
    clicked = asked = 0
    closed = time.time()                        # when no trade was open last
    while time.time() < until:
        job.check()
        if trade_all.trade_open():
            return True
        if second_open():                       # a click in the chat would close it
            time.sleep(0.5)
            if time.time() - closed > 15:
                f2.say('A trade is open that it did not follow - declining')
                decline()
            continue
        closed = time.time()
        if not f2.in_game() and f2.ensure_logged_in(look_at_skills=False):
            raise Failed('logged out while waiting, and could not log in again')
        box = request_from(job.partner)
        if box and time.time() - clicked > 6:
            f2.say(f'{job.partner} wants to trade - accepting')
            f2.move_mouse(*box, click=True)
            clicked = time.time()
        elif time.time() > max(asked, clicked + 6):
            ask_partner(job.partner)
            asked = time.time() + random.uniform(*ASK_EVERY)
        time.sleep(random.uniform(0.4, 0.7))
    return False


# ------------------------------------------------------------------ the two trade screens
def buttons():
    """{'Accept': box, 'Decline': box} of the trade screen that is open, as far as they're seen."""
    left, top = TRADE_AREA[:2]
    shot = look(TRADE_AREA).astype(int)
    r, g, b = shot[..., 0], shot[..., 1], shot[..., 2]
    ink = {'Accept': (g > 110) & (r < 90) & (b < 90), 'Decline': (r > 100) & (g < 70) & (b < 70)}
    out = {}
    for word, letters in ink.items():
        for font in ('plain', 'bold'):
            found = game_text.find(letters, word, font, 0.85)
            if found:
                height, width = 10, game_text.render(word, font).shape[1]
                x, y = left + found[0][0], top + found[0][1]
                out[word] = (x, x + width, y, y + height)
                break
    return out


def names(ink, name, fonts=('plain', 'bold')):
    """Is this name on the screen, as a whole and maybe after "Trading with:"?"""
    return any(game_text.find(ink, before + name, font, 0.92, alone=True)
               for font in fonts for before in ('', 'Trading with: ', 'Trading With: '))


def second_open():
    """The "are you sure" screen: Decline, but not where the first screen has it. Accept may still be
    counting down."""
    return 'Decline' in buttons() and not trade_all.trade_open()


def traded_account(partner):
    """The name in the title of the first screen, or None. partner: who it should be."""
    ink = game_text.bright(look(TRADE_AREA))[:45, :468]     # up to the X button
    if names(ink, partner, ('bold',)):
        return partner
    found = game_text.find(ink, 'Trading', 'bold')
    if not found:
        return None
    x, y = found[0]
    text = game_text.read(ink[y:y + 15, max(0, x - 1):], 'bold')
    name = re.match(r'Trading with: ?(.+)$', text or '', re.IGNORECASE)
    return name and name[1]


def says(text):
    return any(game_text.find(game_text.bright(look(TRADE_AREA)), text, font) for font in ('plain', 'bold'))


def press(word):
    box = buttons().get(word)
    if box is None:
        return False
    x1, x2, y1, y2 = box
    f2.move_mouse(x1 - 8, x2 + 8, y1 - 4, y2 + 4, click=True)
    f2.log_event('trade_' + word.lower())
    time.sleep(random.uniform(0.15, 0.3))
    f2.human_move(random.uniform(150, 460), random.uniform(530, 630), .15, .35)      # the pointer hides the button
    return True


def decline():
    for _ in range(3):
        if not trade_all.trade_open() and not second_open():
            return
        press('Decline')
        f2.hwait(1.0, 0.2, lo=0.7, hi=1.5)


def first_screen(job, slots, keep):
    """Offer, then accept until the next screen comes. Returns the name on the screen, or None if the
    trade was closed or was with somebody else."""
    until, unread_since, offered, accepted, name = time.time() + 60 * TRADE_MINUTES, time.time(), False, 0, None
    while time.time() < until:
        job.check()
        if not trade_all.trade_open():
            if not f2.wait_for(trade_all.trade_open, timeout=0.8, poll=(0.1, 0.2)):     # not just a redraw
                return name if accepted else None
        seen = traded_account(job.partner)
        if seen is None:
            if time.time() - unread_since > 8:
                path = f2._save_unknown_screen('trade_name')
                decline()
                raise Failed(f'could not read who the trade is with, so it was declined - see {path}')
            time.sleep(0.3)
            continue
        unread_since = time.time()
        if not game_text.same(seen, job.partner):
            f2.say(f'This trade is with {seen}, not {job.partner} - declining')
            f2.log_event('trade_stranger')
            decline()
            return None
        name = seen
        if slots and not offered:
            if not trade_all.measure_inventory():
                path = f2._save_unknown_screen('trade_layout')
                decline()
                raise Failed(f'could not find the inventory next to the trade - see {path}')
            why, left = trade_all.offer_everything(slots, keep)
            if why != 'done':
                return None
            if left:
                f2.say(f'{len(left)} item(s) could not be offered')
            offered = True
            continue                            # look at the name again before accepting
        job.tell(f'Trade open with {name}: check it on your main and accept')
        # a change on either side takes an Accept back, so press it again then. The button reads
        # "Check offer! 3..." first, so there is nothing to press for 3 seconds
        if time.time() - accepted > 3 and not says('Waiting for') and press('Accept'):
            accepted = time.time()
        time.sleep(random.uniform(0.3, 0.5))
    decline()
    return None


def second_screen(job, name):
    """Accept once the screen names your main. Returns when it has closed."""
    job.tell('Second screen: check it on your main and accept')
    until, unread_since, accepted = time.time() + 60 * TRADE_MINUTES, time.time(), 0
    while time.time() < until:
        job.check()
        if not second_open():
            if not f2.wait_for(second_open, timeout=0.8, poll=(0.1, 0.2)):
                return
        ink = game_text.bright(look(TRADE_AREA))
        if names(ink, job.partner) or names(ink, name):
            unread_since = time.time()
            if time.time() - accepted > 4 and not says('Waiting for') and press('Accept'):
                accepted = time.time()
        elif time.time() - unread_since > 8:
            path = f2._save_unknown_screen('trade_second')
            decline()
            raise Failed(f'could not find {job.partner} on the second trade screen, so it was declined - see {path}')
        time.sleep(random.uniform(0.3, 0.5))
    decline()


def last_word():
    """True or False: how the trade that just closed ended, by the chat. None if it doesn't say."""
    shot = look(CHAT_AREA)
    dark, latest, answer = shot.max(axis=2) < 60, -1, None
    for text, good in (('Accepted trade.', True), ('declined trade.', False)):
        for _, y in game_text.find(dark, text, 'plain', 0.88):
            if y > latest:
                latest, answer = y, good
    return answer


def trade(job, keep):
    """Until one trade went through. Returns how many inventory slots came in."""
    f2.inventory_spots = list(NORMAL_SPOTS)
    slots = [slot for slot in f2.occupied_slots() if slot not in keep]
    if job.items and not slots:
        raise Failed('the items to give are not in the inventory')
    world = f' on world {job.world}' if job.world else ''
    until = time.time() + 60 * WAIT_MINUTES
    while True:
        job.tell(f'Waiting for {job.partner}{world}, next to {job.account}: send a trade request or accept its request')
        if not wait_for_trade(job, until):
            raise Failed(f'{job.partner} did not trade within {WAIT_MINUTES} minutes')
        before = f2.inventory_pictures()
        name = first_screen(job, slots, keep)
        f2.inventory_spots = list(NORMAL_SPOTS)
        second = name and f2.wait_for(second_open, timeout=4, poll=(0.1, 0.2))
        if name and not second and last_word() is not False:
            path = f2._save_unknown_screen('trade_second')
            pyautogui.press('escape')           # whatever is open there, it isn't accepted
            raise Failed(f'the second trade screen was not recognized, so nothing was accepted - see {path}')
        if second:
            second_screen(job, name)
            time.sleep(1.2)                     # the items and the chat line arrive
            went = last_word()
            changed = f2.changed_slots(before)
            f2.log_event('trade_closed', len(changed), str(went))
            if went is None:
                went = bool(changed)
            if went:
                now = [slot for slot in f2.occupied_slots() if slot not in keep]
                left = len(set(now) & set(slots) - set(changed))
                return len(now) - left
        f2.say('The trade did not go through - waiting for the next one')


# ------------------------------------------------------------------ the whole thing
def pick_client(account):
    """Nothing else runs on this VM: find the client of this account and bring it to the front."""
    import rotate
    windows = rotate.runelite_windows()
    others, mine = [], None
    for window in windows:
        rotate.bring_to_front(window, windows)
        f2.CLIENT_HWND = window
        f2.wait_for(lambda: f2.game_state() != 'unknown', timeout=6, poll=(0.4, 0.8))
        online = f2.in_game()
        name = f2.read_account_name('chat' if online else 'login')
        if name and run_report.name_key(name) == run_report.name_key(account):
            mine = window
        elif online:
            others.append(name or 'another account')
    if mine is None:
        raise Failed(f'no RuneLite window of {account} is open on this VM: open it there from the Jagex launcher')
    if others:
        raise Failed(f'{others[0]} is logged in on this VM - log it out first')
    rotate.bring_to_front(mine, windows)
    f2.CLIENT_HWND = mine


def run(job):
    """Returns what was done, in words."""
    problem = f2.ensure_logged_in(look_at_skills=False)
    if problem:
        raise Failed(problem)
    if job.world:
        job.tell(f'Hopping to world {job.world}')
        f2.ensure_inventory()
        f2.hop_worlds(to=job.world)
        f2.hwait(8, 0.2, lo=6, hi=12)           # loading
        problem = f2.ensure_logged_in(look_at_skills=False)
        if problem:
            raise Failed(problem)
        f2.ensure_inventory()
    keep, problems = None, []
    try:
        keep, problems = prepare(job)
        got = trade(job, keep)
        job.tell('Traded, putting everything in the bank')
    finally:
        decline()
        if keep is not None and f2.in_game():
            put_away(keep)
    gave = [amount_text(item) for item in job.items if not item.get('missed')]
    done = ([f"gave {', '.join(gave)}"] if gave else []) + ([f'got {got} inventory slot(s) of items'] if got > 0 else [])
    return '; '.join(done + problems) or 'nothing changed hands'


def main():
    if not os.environ.get('OSRS_TRADE'):
        sys.exit(__doc__)
    job = Job(json.loads(os.environ['OSRS_TRADE']))
    state, text, log = 'failed', 'stopped', None
    try:
        if os.environ.get('OSRS_ROTATION') != '1':
            pick_client(job.account)
        problem = f2.blackout_problem()
        if problem:
            raise Failed(problem)
        log = f2.start_session_log('supply_trade')
        f2.start_real_clock()
        text = run(job)
        state = 'done'
    except Cancelled:
        state, text = 'cancelled', 'cancelled from the dashboard'
    except Failed as error:
        text = str(error)
    except KeyboardInterrupt:
        text = f2.end_run.reason()
    except Exception as error:
        text = f'error: {error!r}'
        raise
    finally:
        reason = {'done': 'finished: ' + text, 'cancelled': f2.end_run.TEXT + ' (trade cancelled)'}.get(state, text)
        if log:
            f2.picture_of_stop(reason)
            if f2.in_game():
                try:
                    f2.logout()
                except Exception as error:
                    print(f'Could not log out: {error!r}')
        print(f'Trade {state}: {text}')
        job.end(state, text)
        if log:
            log.close(reason)


if __name__ == '__main__':
    main()
