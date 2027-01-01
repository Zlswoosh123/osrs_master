"""The modes of AIO_Magic.py that leave the bank (Teleport, Alch + teleport, Curse + alch + teleport) as a
step of routine.py.

It starts at the bank: staff on, all runes and items out (Alching.take_everything). From the first
teleport on it is somewhere else, so when its turn ends it has to get back:
  - the banker's highlight is in sight where the teleport lands (Varrock teleport set to the Grand
    Exchange, Camelot teleport set to Seers' Village bank): it goes there by itself
  - else a popup asks you to walk. If nobody answers, routine.py goes on with this step."""
import random
import time

import functions2 as f2
import travel
from activity import Stop, UsedUp, WrongSpellbook
from alch_activity import CASTS_PER_TRIP, Alching
from alch_box import CURSE_MODE
from alching import LAPSE_CHANCE, MAX_FAILS, MAX_UNCHANGED, Caster
from bot_run import hitpoints
from cursing import PACE, Curser
from gathering_activity import visible

CALM_SECS = (11, 14)            # the game wants 10 seconds without a fight before a logout
LAND_SECS = 4                   # a teleport is over after this long
HOUSE_SECS = 7                  # the house has to load
MORE_TELEPORTS = 4              # to land nearer to the bank, if it was in sight before


class Teleporting(Alching):
    name = 'Teleporting'
    break_places = {'between casts': 1}                 # trip() takes them: guards may be hitting you

    def __init__(self, settings, keep=None):
        super().__init__(settings, keep=())             # its runes don't get locked
        self.alching = settings['mode'] != 'Teleport'
        self.teleport = settings['teleport']
        self.caster = Caster(settings['spell'], item_warning=settings['item_warning'], teleport=self.teleport,
                             teleport_ticks=settings['teleport_ticks'])
        self.curser = None
        if settings['mode'] == CURSE_MODE:
            self.curser = Curser(settings['curse'], settings['target_color'])
            self.caster.before_item, self.caster.pace = self.curser.landed, PACE
        self.bank_seen = False          # the banker is in sight where the teleport lands
        self.fails = 0

    def begin(self):
        super().begin()
        self.away = self.bank_seen = False
        self.fails = 0
        if self.curser:
            self.curser.without = 0
        self.fresh_look()

    def after_pause(self):
        self.caster.items = {}                          # you may have moved things
        self.fresh_look()
        if self.curser:
            self.curser.without = 0
        if not self.away:
            self.loaded = False

    def fresh_look(self):
        self.caster.fresh_look()
        if self.curser:
            self.curser.fresh_look()

    # ------------------------------------------------------------ one trip
    def load(self):
        try:
            places = self.take_everything(self.settings['tools'], self.alching)
        finally:
            self.keep.clear()                           # nothing is locked: it all goes back into the bank
        if self.alching:
            self.caster.slots = places
        self.caster.items = {}
        self.fresh_look()
        self.loaded = True

    def low_health(self):
        """Stop if a guard got you too low."""
        limit = self.settings['stop_hp'] if self.curser else None
        hp = hitpoints() if limit else None
        if hp is not None and hp < limit:
            time.sleep(0.3)                             # look twice, something may have been in front of it
            hp = hitpoints()
            return hp is not None and hp < limit
        return False

    def cast(self):
        """One loop: (curse,) alch and teleport. Same results as Caster.cast_once()."""
        if self.low_health():
            return 'low on hitpoints'
        if self.curser and self.away and not self.fails:    # not at the bank, where others have that color
            problem = self.curser.curse(self.caster.last_teleport)
            if problem:
                return problem
        before = self.caster.teleports
        result = self.caster.cast_once() if self.alching else self.caster.teleport_once()
        if self.caster.teleports > before:
            self.away = True
        return result

    def cannot_go_on(self, why):
        self.caster.cancel_spell()
        if f2.on_arceuus():
            raise WrongSpellbook('not on the standard spellbook')
        raise UsedUp(why)

    def rest(self):
        """The break that is due, if any: away from the guards, and with an eye on your health."""
        if self.breaks is None or not (self.breaks.due() or self.breaks.short_due()):
            return
        if self.breaks.due():
            self.calm_down()
        self.waited += self.breaks.maybe_break(self.watch if self.curser else None, place='between casts')
        self.fresh_look()

    def watch(self, seconds):
        end = time.time() + seconds
        while time.time() < end and not (f2.in_game() and self.low_health()):
            time.sleep(min(random.uniform(4, 8), max(0.01, end - time.time())))

    def do_trip(self):
        if not self.loaded:
            self.load()
        self.rest()
        if not f2.in_game():
            return None
        if time.time() - self.last_done > 5:
            self.fresh_look()
        made = 0
        for _ in range(random.randint(*CASTS_PER_TRIP)):
            if self.alching and not self.caster.items:
                problem = self.caster.remember_items()
                if problem:
                    if not f2.in_game():
                        break
                    raise UsedUp(f'out of supplies: {problem}')
            result = self.cast()
            if result == 'ok':
                self.fails = 0
                made += 1
                self.made += 1
                f2.lapse(LAPSE_CHANCE)
            elif not f2.in_game():
                self.fresh_look()
                break
            elif result == 'failed':
                self.fails += 1
                f2.log_event('cast_failed', self.fails)
                if self.fails >= MAX_FAILS:
                    self.fails = 0
                    if not (self.alching and not made and self.caster.leave_out_item()):
                        path = f2._save_unknown_screen('alch_failed')
                        self.cannot_go_on(f'{MAX_FAILS} casts in a row did not work - see {path}')
                else:
                    f2.say('That cast did not go through - trying again')
            elif result == 'empty':
                self.cannot_go_on('out of supplies: all items alched')
            elif self.alching and self.caster.unchanged >= MAX_UNCHANGED and self.caster.leave_out_item():
                self.made -= MAX_UNCHANGED              # those casts did nothing
                made -= MAX_UNCHANGED
            else:
                self.cannot_go_on(result)
            if f2.pause_requested():
                break
        self.last_done = time.time()
        self.bank_seen = self.bank_seen or self.away and visible(self.bank_bgr)
        return True if made > 0 else None

    # ------------------------------------------------------------ getting away
    def land(self):
        time.sleep(max(0.0, self.caster.last_teleport + (HOUSE_SECS if self.teleport == 'House' else LAND_SECS)
                       - time.time()))

    def calm_down(self):
        """Get away from a guard that is hitting you and wait until the game lets you log out."""
        if not self.away or not f2.in_game():
            return
        self.caster.cancel_spell()                      # when it ended with the alch selected
        if self.curser:
            self.caster.fresh_look()
            self.caster.teleport_once()
            time.sleep(random.uniform(*CALM_SECS))

    before_logout = calm_down

    def give_back(self):
        """Its turn is over: back to the bank. False if the game logged out."""
        if not self.away:
            return f2.in_game()
        self.calm_down()
        self.land()
        for _ in range(MORE_TELEPORTS if self.bank_seen else 0):
            if visible(self.bank_bgr) or not f2.in_game() or self.caster.teleport_once() != 'ok':
                break
            self.land()
        waited = travel.go(lambda: visible(self.bank_bgr), 'the bank', self.bank_color)
        if waited is None:
            return False
        self.waited += waited
        self.away = False
        return f2.ensure_inventory() or f2.in_game()    # the spellbook is showing
