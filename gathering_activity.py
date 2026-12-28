"""Gathering at one spot: click the highlighted resource, wait while it gathers, and when the
inventory is full drop, bank or process it (see FULL_ACTIONS at the bottom)."""
import random
import time

import functions2 as f2
from activity import Activity, Stop, ToolGone, UsedUp
from gathering_box import kept_slots
from travel import ask_you, leave_bank, popup_stop

REGION = [0, 40, 600, 610]                     # game view (client coords), above the chat lines
GEM_IMAGES = ['gem_icon.png', 'gem_icon2.png', 'gem_icon3.png', 'gem_icon4.png']
START_GRACE = 12                               # seconds to start gathering after a click
SPEC_EVERY = (310, 400)                        # seconds between special attacks
FULL = len(f2.inventory_spots)                 # 28
SOFT = 'soft:'        # prefix for problems worth one more try (a missed drop, processing not starting)


def visible(bgr):
    return f2.click_color_bgr_in_region(target_bgr=bgr, region=REGION, click=False,
                                        max_tries=1, dark_ok=True)[0]


def click_slot(slot, label):
    """Left-click an inventory item (container, teleport...)."""
    f2.ensure_inventory()
    f2.move_mouse(*f2.inventory_spots[slot], click=True)
    f2.say(f'Clicked {label} (slot {slot})')


def react():
    """The pause before noticing something changed: quick when focused, slower when not."""
    if random.random() < 0.04:
        t = f2.hwait(8, 0.5, lo=3, hi=30)
        f2.log_event('distracted', round(t, 1))
    elif f2.attention() == 'focused':
        f2.hwait(0.6, 0.45, lo=0.25, hi=2.0)
    else:
        f2.hwait(2.5, 0.55, lo=0.8, hi=10)


class Gathering(Activity):
    name = 'Gathering'
    unit = 'items gathered'
    at_bank = False

    def __init__(self, settings, keep=None):
        # bank_color: the bank a routine takes the tools from (not the one next to the spot)
        super().__init__(settings, settings.get('bank_color', settings['banker_color']),
                         kept_slots(settings) if keep is None else keep)
        self.resource_bgr = getattr(f2, f"{settings['resource_color']}_BGR")
        self.banker_bgr = getattr(f2, f"{settings['banker_color']}_BGR")
        path = settings.get('path_color')
        self.path_bgr = getattr(f2, f'{path}_BGR') if path else None
        self.world = None
        self.spec_due = time.time()
        self.begin()

    def begin(self):
        if self.settings['hop_list']:
            f2.worlds = list(self.settings['hop_list'])      # hop only between these worlds
        self.container_used = False
        self.teleported = False     # at the bank it teleported to
        self.trip_open = False
        self.soft_fails = 0
        self.hops_in_row = 0
        self.retries = 0            # clicks that didn't get gathering going / stalls, in a row
        self.resource_missing = 0
        self.keep_start = None      # the keep slots that held something at the start

    def after_pause(self):
        self.keep_start = None
        self.container_used = False

    def finish(self):
        """Its turn is over: when it drops what it gathers, don't take the last ones along."""
        if self.settings['full_action'] == 'Drop' and f2.in_game():
            f2.shift_drop(self.keep)

    def resource_visible(self):
        return visible(self.resource_bgr)

    def arrived(self):
        return self.resource_visible()

    def click_resource(self, label='resource'):
        return f2.click_object(self.resource_bgr, region=REGION, label=label, dark_ok=True)

    def drop_gems_now(self):
        gems = [x for x in f2.find_item_slots(GEM_IMAGES) if x not in self.keep]
        if gems:
            f2.say(f'Dropping {len(gems)} gem(s)')
            f2.log_event('drop_gems', len(gems))
            f2.drop_slots(gems)

    def use_spec(self):
        f2.say('Special attack')
        f2.log_event('spec')
        f2.move_mouse(*f2.special_spots['spec_orb'], click=True)
        f2.hwait(0.6, 0.3, lo=0.35, hi=1.4)
        self.click_resource('resource (after spec)')
        self.spec_due = time.time() + random.uniform(*SPEC_EVERY)

    # -------------------------------------------------------------- gathering
    def gather(self):
        """
        After clicking the resource: wait while it gathers, idling like a person.
        Returns (result, gained):
          'full'        - inventory full
          'stopped'     - the skill box went from green to red (resource gone / depleted)
          'not_started' - never started gathering after the click
          'stalled'     - no new item for the stall time
          'dialog'      - a 'Click here to continue' (e.g. level-up)
          'logged_out'  - the game isn't on screen any more
        Gems get dropped and specs used along the way without leaving this loop.
        """
        s = self.settings
        count0 = len(f2.occupied_slots())
        now = time.time()
        st = {'count': count0, 'changed': now, 'clicked': now, 'next': 0.0, 'result': None,
              'active': False, 'idle_looks': 0, 'gems': False, 'spec': False}

        def check():
            now = time.time()
            if f2.pause_requested():                          # pause now, not after the whole inventory
                st['result'] = 'paused'
                return True
            if now < st['next']:
                return False
            st['next'] = now + random.uniform(1.2, 2.5)       # look every couple of seconds
            if not f2.inventory_tab_open() and not f2.ensure_inventory() and not f2.in_game():
                st['result'] = 'logged_out'                   # don't count what the login screen shows
                return True
            count = len(f2.occupied_slots())
            if count > st['count']:
                self.made += count - st['count']
            if count != st['count']:
                st['count'], st['changed'] = count, now
            if count >= FULL:
                st['result'] = 'full'
                return True
            if f2.dialog_open():
                st['result'] = 'dialog'
                return True
            box = f2.skill_box_state() if s['use_skill_box'] else None
            if box == 'active':
                st['active'], st['idle_looks'] = True, 0
            elif box == 'idle':
                if st['active']:
                    st['idle_looks'] += 1
                    if st['idle_looks'] >= 2:                 # red twice in a row: really stopped
                        st['result'] = 'stopped'
                        return True
                elif now - st['clicked'] > START_GRACE:
                    st['result'] = 'not_started'
                    return True
            if now - st['changed'] >= s['stall_secs']:
                st['result'] = 'stalled'
                return True
            if s['drop_gems'] and count >= 2 and f2.find_item_slots(GEM_IMAGES):
                st['gems'] = True
                return True
            if s['use_spec'] and now >= self.spec_due and (st['active'] or not s['use_skill_box']):
                st['spec'] = True
                return True
            return False

        while True:
            att = f2.attention()
            moods = f2.IDLE_MOODS[att]
            mood = random.choices(list(moods), weights=list(moods.values()))[0]
            span = f2.human_wait(12, 0.5, lo=4, hi=40, mood=False)
            if mood == 'away':
                f2._move_off_client()
                f2.log_event('away')
                done = f2.idle_wait(span, done_check=check, mode='away')
                if not done:
                    if random.random() < f2.REFOCUS_CLICK_CHANCE:
                        f2._refocus_click()
                    else:
                        f2._wander()
            else:
                done = f2.idle_wait(span, done_check=check, mode=mood)
            if not done:
                continue
            if st['gems']:
                st['gems'] = False
                react()
                self.drop_gems_now()
                continue
            if st['spec']:
                st['spec'] = False
                react()
                self.use_spec()
                continue
            return st['result'], st['count'] - count0

    # -------------------------------------------------------------- full inventory
    def fill_container(self):
        """Container (log basket, gem bag, fish barrel): fill it once per trip, then keep
        gathering. Returns True if it took items."""
        slot = self.settings['container_slot']
        if slot is None or self.container_used:
            return False
        before = len(f2.occupied_slots())
        react()
        click_slot(slot, 'container')
        self.container_used = True
        took = f2.wait_for(lambda: len(f2.occupied_slots()) < before, timeout=2.5, poll=(0.3, 0.5))
        f2.log_event('container_fill', int(bool(took)))
        if took:
            f2.say('Container filled - gathering on')
        return took

    def bank_and_deposit(self):
        """Bank must be in reach. Deposit everything but the keep slots, empty the container,
        close. Returns None or a reason to stop."""
        s = self.settings
        if not f2.open_bank(self.banker_bgr):
            return 'bank did not open'
        if not f2.deposit_all(keep=self.keep, bank_bgr=self.banker_bgr):
            return 'could not empty the inventory'
        if s['container_slot'] is not None and self.container_used:
            f2.hwait(0.5, 0.4, lo=0.2, hi=1.5)
            f2.move_mouse(*f2.inventory_spots[s['container_slot']], click=True)   # empty it into the bank
            f2.say('Emptied the container into the bank')
            f2.log_event('container_empty')
            f2.hwait(0.6, 0.3, lo=0.35, hi=1.4)
            if not f2.deposit_all(keep=self.keep, bank_bgr=self.banker_bgr):   # in case it emptied into the inventory
                return 'could not empty the inventory'
            self.container_used = False
        if not leave_bank():
            return 'bank would not close'
        f2.hwait(0.5, 0.35, lo=0.2, hi=1.5)
        return None

    def full_drop(self):
        left = f2.shift_drop(self.keep)
        if left:
            return f'{SOFT}could not drop slots {left}'
        return None

    def full_bank_nearby(self):
        return self.bank_and_deposit()

    def full_teleport_bank(self):
        s = self.settings
        wait = s['tele_wait']
        for attempt in range(2):                               # a teleport click can fail to take
            click_slot(s['tele_out_slot'], 'teleport to bank')
            f2.jitter_sleep(wait * 0.7, rel=0.15)
            if f2.wait_for(lambda: visible(self.banker_bgr), timeout=wait * 1.5 + 4, poll=(0.4, 0.8)):
                break
            f2.say('No banker in sight after teleporting - trying the teleport again')
            f2.log_event('teleport_retry', 'out')
        else:
            return 'teleported, but no banker highlight in sight'
        self.teleported = True
        return self.bank_and_deposit() or self.teleport_back()

    def teleport_back(self):
        s = self.settings
        wait = s['tele_wait']
        for attempt in range(2):
            click_slot(s['tele_back_slot'], 'teleport back')
            f2.jitter_sleep(wait * 0.7, rel=0.15)
            # Back = the bank is out of sight (the resource may be depleted right now; the
            # main loop waits for the respawn or hops)
            if f2.wait_for(lambda: not visible(self.banker_bgr) or self.resource_visible(), timeout=wait * 1.5 + 4,
                           poll=(0.4, 0.8)):
                break
            f2.say('Still at the bank - trying the teleport back again')
            f2.log_event('teleport_retry', 'back')
        else:
            return 'teleport back did not work'
        if not f2.in_game():                                   # the banker is out of sight there too
            return 'logged out'
        self.teleported = False
        f2.ensure_inventory()
        if self.path_bgr is not None:
            for _ in range(6):                                 # e.g. a fairy ring, then the spot
                if self.resource_visible() or not visible(self.path_bgr):
                    break
                f2.click_object(self.path_bgr, region=REGION, label='path', dark_ok=True)
                f2.wait_for(lambda: self.resource_visible() or not visible(self.path_bgr), timeout=wait * 1.5 + 4,
                            poll=(0.4, 0.8))
        return None

    def full_process(self):
        """Use the tool (A) on the first resource (B), maybe press space, and wait until the
        inventory stops changing."""
        s = self.settings
        per = s['process_ticks'] * f2.TICK
        for attempt in range(2):
            if not f2.use_item_on_item([s['process_a']], [s['process_b']], 'process'):
                continue
            if s['process_space']:
                f2.answer_make_menu(0.7)
            started = f2.inv_change_watch([x for x in f2.occupied_slots() if x not in self.keep], 'any')
            if f2.wait_for(started, timeout=per * 3 + 4, poll=(0.3, 0.5)):
                f2.say('Processing')
                f2._wait_until_quiet(per, max_wait=FULL * per + 30)
                break
            f2.say('Processing did not start - trying again')
            f2.log_event('process_retry')
        if len(f2.occupied_slots()) >= FULL:
            return f'{SOFT}processing did not free any space'
        return None

    def full_manual(self):
        """Pop up and wait while you bank by hand, like amethyst_mining did. Resume carries on
        gathering; Stop ends the run (and logs out as usual)."""
        f2.say('Inventory full - waiting for you to bank (see the popup)')
        choice, waited = ask_you("Inventory full.\n\nBank by hand now, come back to the gathering spot, then:\n"
                                 "- Resume: carry on gathering\n- Stop: end the run",
                                 'AIO Gathering - bank now', 'manual_bank',
                                 done=lambda: f2.in_game() and len(f2.occupied_slots()) < FULL and self.resource_visible())
        self.waited += waited                               # doesn't count toward the run time
        if choice != 'Resume':
            raise Stop(popup_stop(choice, 'manual-banking'))
        f2.say(f'Resuming after {waited / 60:.1f} min of manual banking')
        self.after_pause()                  # you emptied the container, and may have moved things
        f2.focus_game()
        f2.hwait(0.8, 0.4, lo=0.3, hi=2.0)
        return None

    def handle_full(self):
        """Inventory full: maybe fill the container, else the chosen action. True if that worked,
        None if it's worth another go."""
        if self.fill_container():
            return None
        react()
        action = self.settings['full_action']
        f2.say(f'Inventory full - {action.lower()}')
        problem = self.FULL_ACTIONS[action](self)
        if problem and not f2.in_game():
            return None                 # that's why: log back in, then have another go
        if problem and problem.startswith(SOFT):
            # Worth another go next time round; only give up if it keeps happening
            self.soft_fails += 1
            problem = problem[len(SOFT):]
            f2.say(f'{problem} - will try again')
            f2.log_event('full_action_problem', self.soft_fails, problem)
            if self.soft_fails < 3:
                return None
        if problem:
            raise Stop(problem)
        self.soft_fails = 0
        self.trip_open = False
        return True

    # -------------------------------------------------------------- one trip
    def check_keep_slots(self, occupied):
        if self.keep_start is None:
            self.keep_start = [k for k in self.keep if k in occupied]
            missing = sorted(k for k in self.keep if k not in occupied)
            if missing:
                print(f'Note: keep slots {missing} are empty.')
        lost = [k for k in self.keep_start if k not in occupied]
        if lost:
            raise ToolGone(f'a keep slot is empty now (slots {lost}) - stopping to be safe')

    def find_resource(self):
        """Nothing highlighted, or gathering keeps not starting: wait for a respawn, then hop."""
        s = self.settings
        if self.retries < 3:
            f2.say(f"No resource in sight - waiting up to {s['respawn_wait']}s for a respawn")
            if f2.idle_wait(s['respawn_wait'], done_check=self.resource_visible, poll=(0.8, 1.6),
                            mode=random.choice(['still', 'fidget'])):
                react()
                return
        else:
            f2.say('Gathering keeps not starting - hopping')
        self.retries = 0
        if self.hops_in_row >= s['max_hops']:
            raise UsedUp(f"no resource after {s['max_hops']} hops in a row (highlight off? camera moved?)")
        if f2.dialog_open():
            f2.press_space('continue')
            f2.hwait(0.5, 0.4, lo=0.2, hi=1.5)
        self.world = f2.hop_worlds(self.world)
        self.hops_in_row += 1
        f2.hwait(6, 0.25, lo=4, hi=11)
        f2.ensure_inventory()
        if f2.wait_for(self.resource_visible, timeout=random.uniform(3, 6), poll=(0.4, 0.9)):
            self.hops_in_row = 0
            f2.log_event('resource_found', self.world)
            react()

    def trip(self, log):
        """One go: click the resource and gather until it stops, or deal with a full inventory.
        True once a full inventory is dealt with, otherwise None: call it again."""
        if not f2.ensure_inventory():
            if not f2.in_game():
                return None
            raise Stop('could not get the inventory to show')
        occupied = f2.occupied_slots()
        self.check_keep_slots(occupied)
        if len(occupied) >= FULL:
            return self.handle_full()
        if self.teleported and not self.resource_visible():    # logged out at the bank, before the way back
            problem = self.teleport_back()
            if problem and f2.in_game():
                raise Stop(problem)
            return None
        if not self.resource_visible() or self.retries >= 3:
            self.find_resource()
            return None

        if not self.trip_open:
            log.start_trip()
            self.trip_open = True
        if f2.dialog_open():
            f2.press_space('continue')
            f2.hwait(0.4, 0.4, lo=0.15, hi=1.2)
        if not self.click_resource():
            self.resource_missing += 1
            if self.resource_missing >= 3:
                raise UsedUp('resource highlight not found 3 times')
            f2.hwait(2, 0.4, lo=1, hi=5)
            return None
        self.resource_missing = 0

        result, gained = self.gather()
        if gained > 0:
            self.retries = 0
        if result in ('full', 'stopped'):
            self.hops_in_row = 0
            react()
        elif result == 'dialog':
            react()
            f2.press_space('continue')
        elif result in ('not_started', 'stalled'):
            self.retries += 1
            f2.log_event(result, self.retries)
            f2.say('Not gathering - clicking again' if result == 'not_started'
                   else f"No new item for {self.settings['stall_secs']}s - clicking again")
            react()
        return None

    FULL_ACTIONS = {                 # add new full-inventory actions here
        'Drop': full_drop,
        'Bank nearby': full_bank_nearby,
        'Teleport bank': full_teleport_bank,
        'Process in inventory': full_process,
        'Pause for manual banking': full_manual,
    }
