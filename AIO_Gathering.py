"""
AIO gathering: woodcutting, mining, fishing, amethyst... one script, one settings window.

Loop: click the highlighted resource, wait like a person while it gathers (the RuneLite
skill box says green = gathering / red = stopped; the inventory filling is the backup),
and when the inventory is full do the chosen action: drop, bank nearby, teleport to a
bank and back, or process in the inventory (chisel, hammer...). No resource in sight:
wait for a respawn, then hop.

Built so more full-inventory actions (and route-based spots like Motherlode Mine) can be
added later: see FULL_ACTIONS at the bottom.
"""
import random
import time

import win32gui
import yaml

import core
import functions2 as f2
import gathering_box as m   # shows the settings window when imported


def gfindWindow(data):  # find window name returns PID of the window
    global hwnd
    hwnd = f2.client_window()      # the window the rotation runner picked, else by title
    win32gui.SetActiveWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)


with open("pybot-config.yaml", "r") as yamlfile:
    data = yaml.load(yamlfile, Loader=yaml.FullLoader)

try:
    gfindWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()

s = m.settings
f2.CAMERA_ZOOM = s['camera_zoom']
RESOURCE_BGR = getattr(f2, f"{s['resource_color']}_BGR")
BANKER_BGR = getattr(f2, f"{s['banker_color']}_BGR")
PATH_BGR = getattr(f2, f"{s['path_color']}_BGR") if s.get('path_color') else None
FULL = len(f2.inventory_spots)                 # 28
REGION = [0, 40, 600, 610]                     # game view (client coords), above the chat lines
GEM_IMAGES = ['gem_icon.png', 'gem_icon2.png', 'gem_icon3.png', 'gem_icon4.png']
START_GRACE = 12                               # seconds to start gathering after a click
SPEC_EVERY = (310, 400)                        # seconds between special attacks

# Slots that are never dropped or deposited: your keep slots plus the container,
# teleport items and processing tool the settings point at
KEEP = set(s['keep_slots'])
if s['container_slot'] is not None:
    KEEP.add(s['container_slot'])
for key in ('tele_out_slot', 'tele_back_slot', 'process_a'):
    if s.get(key) is not None:
        KEEP.add(s[key])
if s['hop_list']:
    f2.worlds = list(s['hop_list'])              # hop only between these worlds
f2.set_ge_color(None)

run = {'items': 0, 'container_used': False, 'trip_open': False, 'spec_due': time.time(), 'soft_fails': 0,
       'paused': 0.0, 'recheck_keep': False}
SOFT = 'soft:'        # prefix for problems worth one more try (a missed drop, processing not starting)


# ------------------------------------------------------------------ helpers
def visible(bgr):
    return f2.click_color_bgr_in_region(target_bgr=bgr, region=REGION, click=False,
                                        max_tries=1, dark_ok=True)[0]


def resource_visible():
    return visible(RESOURCE_BGR)


def click_resource(label='resource'):
    return f2.click_object(RESOURCE_BGR, region=REGION, label=label, dark_ok=True)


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


def drop_gems_now():
    gems = [x for x in f2.find_item_slots(GEM_IMAGES) if x not in KEEP]
    if gems:
        f2.say(f'Dropping {len(gems)} gem(s)')
        f2.log_event('drop_gems', len(gems))
        f2.drop_slots(gems)


def use_spec():
    f2.say('Special attack')
    f2.log_event('spec')
    f2.move_mouse(*f2.special_spots['spec_orb'], click=True)
    f2.hwait(0.6, 0.3, lo=0.35, hi=1.4)
    click_resource('resource (after spec)')
    run['spec_due'] = time.time() + random.uniform(*SPEC_EVERY)


# ------------------------------------------------------------------ gathering
def gather():
    """
    After clicking the resource: wait while it gathers, idling like a person.
    Returns (result, gained):
      'full'        - inventory full
      'stopped'     - the skill box went from green to red (resource gone / depleted)
      'not_started' - never started gathering after the click
      'stalled'     - no new item for the stall time
      'dialog'      - a 'Click here to continue' (e.g. level-up)
    Gems get dropped and specs used along the way without leaving this loop.
    """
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
        if not f2.inventory_tab_open():
            f2.ensure_inventory()
        count = len(f2.occupied_slots())
        if count > st['count']:
            run['items'] += count - st['count']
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
        if s['use_spec'] and now >= run['spec_due'] and (st['active'] or not s['use_skill_box']):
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
            drop_gems_now()
            continue
        if st['spec']:
            st['spec'] = False
            react()
            use_spec()
            continue
        return st['result'], st['count'] - count0


# ------------------------------------------------------------------ full inventory
def fill_container():
    """Container (log basket, gem bag, fish barrel): fill it once per trip, then keep
    gathering. Returns True if it took items."""
    slot = s['container_slot']
    if slot is None or run['container_used']:
        return False
    before = len(f2.occupied_slots())
    react()
    click_slot(slot, 'container')
    run['container_used'] = True
    took = f2.wait_for(lambda: len(f2.occupied_slots()) < before, timeout=2.5, poll=(0.3, 0.5))
    f2.log_event('container_fill', int(bool(took)))
    if took:
        f2.say('Container filled - gathering on')
    return took


def bank_and_deposit():
    """Bank must be in reach. Deposit everything but the keep slots, empty the container,
    close. Returns None or a reason to stop."""
    if not f2.open_bank(BANKER_BGR):
        return 'bank did not open'
    if not f2.deposit_all(keep=KEEP):
        return 'could not empty the inventory'
    if s['container_slot'] is not None and run['container_used']:
        f2.hwait(0.5, 0.4, lo=0.2, hi=1.5)
        f2.move_mouse(*f2.inventory_spots[s['container_slot']], click=True)   # empty it into the bank
        f2.say('Emptied the container into the bank')
        f2.log_event('container_empty')
        f2.hwait(0.6, 0.3, lo=0.35, hi=1.4)
        if not f2.deposit_all(keep=KEEP):                 # in case it emptied into the inventory
            return 'could not empty the inventory'
        run['container_used'] = False
    f2.close_bank()
    # Inventory clicks with the bank still open would deposit the item (e.g. a teleport)
    if not f2.wait_for(lambda: not f2.bank_is_open(), timeout=2.5, poll=(0.3, 0.5)):
        f2.focus_game()
        f2.say('Bank still open - pressing Escape')
        import pyautogui
        pyautogui.press('escape')
        if not f2.wait_for(lambda: not f2.bank_is_open(), timeout=2.5, poll=(0.3, 0.5)):
            return 'bank would not close'
    f2.hwait(0.5, 0.35, lo=0.2, hi=1.5)
    return None


def full_drop():
    left = f2.shift_drop(KEEP)
    if left:
        return f'{SOFT}could not drop slots {left}'
    return None


def full_bank_nearby():
    return bank_and_deposit()


def full_teleport_bank():
    wait = s['tele_wait']
    for attempt in range(2):                               # a teleport click can fail to take
        click_slot(s['tele_out_slot'], 'teleport to bank')
        f2.jitter_sleep(wait * 0.7, rel=0.15)
        if f2.wait_for(lambda: visible(BANKER_BGR), timeout=wait * 1.5 + 4, poll=(0.4, 0.8)):
            break
        f2.say('No banker in sight after teleporting - trying the teleport again')
        f2.log_event('teleport_retry', 'out')
    else:
        return 'teleported, but no banker highlight in sight'
    problem = bank_and_deposit()
    if problem:
        return problem
    for attempt in range(2):
        click_slot(s['tele_back_slot'], 'teleport back')
        f2.jitter_sleep(wait * 0.7, rel=0.15)
        # Back = the bank is out of sight (the resource may be depleted right now; the
        # main loop waits for the respawn or hops)
        if f2.wait_for(lambda: not visible(BANKER_BGR) or resource_visible(), timeout=wait * 1.5 + 4,
                       poll=(0.4, 0.8)):
            break
        f2.say('Still at the bank - trying the teleport back again')
        f2.log_event('teleport_retry', 'back')
    else:
        return 'teleport back did not work'
    f2.ensure_inventory()
    if PATH_BGR is not None:
        for _ in range(6):                                 # e.g. a fairy ring, then the spot
            if resource_visible() or not visible(PATH_BGR):
                break
            f2.click_object(PATH_BGR, region=REGION, label='path', dark_ok=True)
            f2.wait_for(lambda: resource_visible() or not visible(PATH_BGR), timeout=wait * 1.5 + 4,
                        poll=(0.4, 0.8))
    return None


def full_process():
    """Use the tool (A) on the first resource (B), maybe press space, and wait until the
    inventory stops changing."""
    per = s['process_ticks'] * f2.TICK
    for attempt in range(2):
        if not f2.use_item_on_item([s['process_a']], [s['process_b']], 'process'):
            continue
        if s['process_space']:
            f2.hwait(1.0, 0.3, lo=0.6, hi=2.5)
            f2.press_space()
        started = f2.inv_change_watch([x for x in f2.occupied_slots() if x not in KEEP], 'any')
        if f2.wait_for(started, timeout=per * 3 + 4, poll=(0.3, 0.5)):
            f2.say('Processing')
            f2._wait_until_quiet(per, max_wait=FULL * per + 30)
            break
        f2.say('Processing did not start - trying again')
        f2.log_event('process_retry')
    if len(f2.occupied_slots()) >= FULL:
        return f'{SOFT}processing did not free any space'
    return None


def full_manual():
    """Pop up and wait while you bank by hand, like amethyst_mining did. Resume carries on
    gathering; Stop ends the run (and logs out as usual)."""
    import pyautogui
    f2.say('Inventory full - waiting for you to bank (see the popup)')
    f2.log_event('manual_bank_wait')
    try:
        import winsound
        winsound.MessageBeep()
    except Exception:
        pass
    started = time.time()
    choice = pyautogui.confirm(
        text="Inventory full.\n\nBank by hand now, come back to the gathering spot, then:\n"
             "- Resume: carry on gathering\n- Stop: end the run",
        title='AIO Gathering - bank now', buttons=['Resume', 'Stop'])
    waited = time.time() - started
    f2.PROGRESS.was_away(waited)
    run['paused'] += waited                             # doesn't count toward the run time
    f2.log_event('manual_bank_done', round(waited), str(choice))
    if choice != 'Resume':
        return 'stopped at the manual-banking popup'
    f2.say(f'Resuming after {waited / 60:.1f} min of manual banking')
    run['container_used'] = False                       # you emptied it at the bank
    run['recheck_keep'] = True                          # you may have moved things around
    f2.focus_game()
    f2.hwait(0.8, 0.4, lo=0.3, hi=2.0)
    return None


FULL_ACTIONS = {                 # add new full-inventory actions here
    'Drop': full_drop,
    'Bank nearby': full_bank_nearby,
    'Teleport bank': full_teleport_bank,
    'Process in inventory': full_process,
    'Pause for manual banking': full_manual,
}


def handle_full(log):
    """Inventory full: maybe fill the container, else the chosen action. Returns None or a
    reason to stop."""
    if fill_container():
        return None
    react()
    f2.say(f"Inventory full - {s['full_action'].lower()}")
    problem = FULL_ACTIONS[s['full_action']]()
    if problem and problem.startswith(SOFT):
        # Worth another go next time round; only give up if it keeps happening
        run['soft_fails'] += 1
        problem = problem[len(SOFT):]
        f2.say(f'{problem} - will try again')
        f2.log_event('full_action_problem', run['soft_fails'], problem)
        return problem if run['soft_fails'] >= 3 else None
    if problem:
        return problem
    run['soft_fails'] = 0
    if run['trip_open']:
        log.end_trip()
        run['trip_open'] = False
    f2.say(f"{run['items']} items gathered" + (f"/{s['total_items']}" if s['total_items'] else ''))
    f2.random_afk_roll(s['break_every'])
    return None


# ------------------------------------------------------------------ main
if __name__ == "__main__":
    log = f2.start_session_log('AIO_Gathering')
    total = s['total_items']
    print(f"Running for {s['run_hours']} hours" + (f", {total} items this run" if total else ''))
    print(f"Full inventory: {s['full_action']}; keep slots {sorted(KEEP)}")
    print(f"This session's habits: {f2.describe_habits()}")
    log.event('settings', detail=f"run_hours={s['run_hours']} action={s['full_action']} keep={sorted(KEEP)} "
                                 f"habits: {f2.describe_habits()}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()
    long_breaks = f2.BreakScheduler(s['long_break_every'], s['long_break_length'])
    f2.PROGRESS.begin(total, t_end, 'items gathered')
    world = None
    hops_in_row = 0
    retries = 0            # clicks that didn't get gathering going / stalls, in a row
    resource_missing = 0
    keep_start = None
    reason = 'finished'

    try:
        if f2.in_game():
            f2.open_inventory()
            f2.reset_camera()                     # north, top-down, set zoom (if set)
        while True:
            paused = f2.pause_point()            # Ctrl+Shift+P: you take over for a while
            if paused:
                t_end += paused
                keep_start = None                 # you may have moved things
                run['container_used'] = False
            if time.time() >= t_end:
                reason = 'run time reached'
                break
            if f2.real_time_up():
                reason = f'real-time limit ({f2.MAX_REAL_HOURS}h incl. breaks) reached'
                break
            if total and run['items'] >= total:
                reason = 'all items gathered'
                break
            problem = f2.ensure_logged_in()
            if problem:
                reason = problem
                break
            if not f2.ensure_inventory():
                reason = 'could not get the inventory to show'
                break

            occupied = f2.occupied_slots()
            if keep_start is None:
                keep_start = [k for k in KEEP if k in occupied]
                missing = sorted(k for k in KEEP if k not in occupied)
                if missing:
                    print(f'Note: keep slots {missing} are empty.')
            lost = [k for k in keep_start if k not in occupied]
            if lost:
                reason = f'a keep slot is empty now (slots {lost}) - stopping to be safe'
                break

            if len(occupied) >= FULL:
                problem = handle_full(log)
                if problem:
                    reason = problem
                    break
                t_end += run['paused']                    # manual banking time doesn't count
                run['paused'] = 0.0
                if run['recheck_keep']:
                    run['recheck_keep'] = False
                    keep_start = None                     # take a fresh look at the keep slots
                f2.PROGRESS.update(run['items'], t_end)
                t_end += long_breaks.maybe_break()
                continue

            # Nothing highlighted: wait for a respawn, then hop
            if not resource_visible() or retries >= 3:
                if retries < 3:
                    f2.say(f"No resource in sight - waiting up to {s['respawn_wait']}s for a respawn")
                    if f2.idle_wait(s['respawn_wait'], done_check=resource_visible, poll=(0.8, 1.6),
                                    mode=random.choice(['still', 'fidget'])):
                        react()
                        continue
                else:
                    f2.say('Gathering keeps not starting - hopping')
                retries = 0
                if hops_in_row >= s['max_hops']:
                    reason = f"no resource after {s['max_hops']} hops in a row (highlight off? camera moved?)"
                    break
                if f2.dialog_open():
                    f2.press_space('continue')
                    f2.hwait(0.5, 0.4, lo=0.2, hi=1.5)
                world = f2.hop_worlds(world)
                hops_in_row += 1
                f2.hwait(6, 0.25, lo=4, hi=11)
                f2.ensure_inventory()
                if f2.wait_for(resource_visible, timeout=random.uniform(3, 6), poll=(0.4, 0.9)):
                    hops_in_row = 0
                    f2.log_event('resource_found', world)
                    react()
                continue

            # Gather
            if not run['trip_open']:
                log.start_trip()
                run['trip_open'] = True
            if f2.dialog_open():
                f2.press_space('continue')
                f2.hwait(0.4, 0.4, lo=0.15, hi=1.2)
            if not click_resource():
                resource_missing += 1
                if resource_missing >= 3:
                    reason = 'resource highlight not found 3 times'
                    break
                f2.hwait(2, 0.4, lo=1, hi=5)
                continue
            resource_missing = 0

            result, gained = gather()
            if gained > 0:
                retries = 0
            if result in ('full', 'stopped'):
                hops_in_row = 0
                react()
            elif result == 'dialog':
                react()
                f2.press_space('continue')
            elif result in ('not_started', 'stalled'):
                retries += 1
                f2.log_event(result, retries)
                f2.say('Not gathering - clicking again' if result == 'not_started'
                       else f"No new item for {s['stall_secs']}s - clicking again")
                react()
    except KeyboardInterrupt:
        reason = 'stopped by you (Ctrl+C)'
    except Exception as error:
        reason = f'error: {error!r}'
        raise
    finally:
        f2.picture_of_stop(reason)
        try:
            import pyautogui
            pyautogui.keyUp('shift')
        except Exception:
            pass
        if f2.LOGOUT_WHEN_DONE and not reason.startswith('stopped by you'):
            try:
                if f2.in_game():
                    f2.logout()
            except Exception as error:
                print(f'Could not log out: {error!r}')
        log.event('total', run['items'], 'items gathered')
        log.close(reason)
