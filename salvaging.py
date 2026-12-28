"""
Sailing salvaging (drop-only for now).

Loop: click the salvaging hook while the wreck is highlighted, wait while salvage fills
the inventory, sort it all at the sorting station, shift-drop everything except the
keep slots, repeat. When the wreck is gone, hop worlds (wreck timers are per world).

Alching and a keep-by-item list are planned for later.
"""
import random
import time

import win32gui
import yaml

import core
import functions2 as f2
import salvaging_box as m   # shows the settings window when imported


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
WRECK_BGR = getattr(f2, f"{s['wreck_color']}_BGR")
HOOK_BGR = getattr(f2, f"{s['hook_color']}_BGR")
STATION_BGR = getattr(f2, f"{s['station_color']}_BGR")
# Your highlights come out at 65-80% brightness on screen (measured on your screenshots:
# hook (0,165,165), station (165,0,0), wreck ~(193,0,205)), darker still where they
# overlap, so darker shades of each colour always count.
DARK = True
KEEP = s['keep_slots']
FULL = len(f2.inventory_spots)          # 28
# Game view, left of the minimap/inventory and above the private-message lines
REGION = [0, 40, 600, 610]
f2.set_ge_color(None)                    # no Grand Exchange at sea


# ------------------------------------------------------------------ helpers
def wreck_visible():
    return f2.click_color_bgr_in_region(target_bgr=WRECK_BGR, region=REGION, click=False,
                                        max_tries=1, dark_ok=DARK)[0]


def click_hook(label='salvaging hook'):
    return f2.click_object(HOOK_BGR, region=REGION, label=label, dark_ok=DARK)


def click_station(label='sorting station'):
    return f2.click_object(STATION_BGR, region=REGION, label=label, dark_ok=DARK)


STUCK = set()   # slots holding something that wouldn't drop (treated like keep slots)


def salvage_slots():
    return [slot for slot in f2.occupied_slots() if slot not in KEEP and slot not in STUCK]


def react():
    """The pause before a person notices something changed: quick when watching,
    a few seconds when not, now and then a longer distracted moment."""
    if random.random() < 0.04:
        t = f2.hwait(8, 0.5, lo=3, hi=30)
        f2.log_event('distracted', round(t, 1))
    elif f2.attention() == 'focused':
        f2.hwait(0.6, 0.45, lo=0.25, hi=2.0)
    else:
        f2.hwait(2.5, 0.55, lo=0.8, hi=10)


def salvage_until_full():
    """
    Wait while the hook works, idling like a person (still / fidget / wander / other
    screen, by attention). Returns (result, gained):
      'full'     - inventory is full (or the "too full" message showed twice)
      'no_wreck' - the wreck highlight is gone (checked twice)
      'stalled'  - no new salvage for the set time
      'dialog'   - some other 'Click here to continue' (e.g. a level-up)
    """
    count0 = len(f2.occupied_slots())
    st = {'count': count0, 'changed': time.time(), 'no_wreck': 0, 'next': 0.0, 'result': None}

    def check():
        now = time.time()
        if f2.pause_requested():                          # pause now, not after the whole inventory
            st['result'] = 'paused'
            return True
        if now < st['next']:
            return False
        st['next'] = now + random.uniform(1.5, 3.0)       # don't stare: look every couple of seconds
        if not f2.inventory_tab_open():
            f2.ensure_inventory()
        count = len(f2.occupied_slots())
        if count != st['count']:
            st['count'], st['changed'] = count, now
        if count >= FULL:
            st['result'] = 'full'
            return True
        if wreck_visible():
            st['no_wreck'] = 0
        else:
            st['no_wreck'] += 1
            if st['no_wreck'] >= 2:
                st['result'] = 'no_wreck'
                return True
        if f2.dialog_open():
            time.sleep(random.uniform(0.5, 0.8))            # the last item may still be landing
            st['count'] = len(f2.occupied_slots())
            st['result'] = 'full' if st['count'] >= FULL else 'dialog'
            return True
        if now - st['changed'] >= s['stall_secs']:
            st['result'] = 'stalled'
            return True
        return False

    premoved = False
    while True:
        att = f2.attention()
        moods = f2.IDLE_MOODS[att]
        mood = random.choices(list(moods), weights=list(moods.values()))[0]
        span = f2.human_wait(12, 0.5, lo=4, hi=40, mood=False)
        if mood == 'away':
            f2._move_off_client()
            f2.log_event('away')
            if f2.idle_wait(span, done_check=check, mode='away'):
                break
            if random.random() < f2.REFOCUS_CLICK_CHANCE:
                f2._refocus_click()
            else:
                f2._wander()
        elif f2.idle_wait(span, done_check=check, mode=mood):
            break
        if not premoved and FULL - st['count'] <= 2 and random.random() < f2.PREMOVE_CHANCE[att]:
            f2.drift_toward_color(STATION_BGR, region=REGION, dark_ok=DARK,
                                  onto=random.random() < f2.HOVER_ONTO_CHANCE[att])
            premoved = True
    return st['result'], st['count'] - count0


SORT = {'nothing_left': False}   # set once the game says there's no salvage to sort


def resume_sort():
    """After a level-up (or a message left open): continue, then click the station again.
    Once the game has said there's nothing to sort, just close the message."""
    if f2.dialog_open():
        f2.press_space('continue')
        f2.hwait(0.4, 0.4, lo=0.15, hi=1.2)
    if SORT['nothing_left']:
        return
    click_station('sorting station (again)')
    if f2.wait_for(no_salvage_message, timeout=random.uniform(1.8, 2.6), poll=(0.25, 0.4)):
        SORT['nothing_left'] = True
        f2.say('Game says there is no salvage left to sort')


NO_SALVAGE_IMAGE = 'msg_no_salvage.png'   # "...not have any salvage..." crop, in images/
_unchanged_saved = [0]


def no_salvage_message():
    """True if the chatbox says 'You do not have any salvage to sort through.'"""
    score = f2._template_score(NO_SALVAGE_IMAGE, f2.CHATBOX_REGION)
    return score is not None and score >= 0.85


def save_unchanged(watch, left):
    """Keep a few before/after pictures of slots that never looked changed, to see why."""
    if _unchanged_saved[0] >= 3 or not left:
        return
    _unchanged_saved[0] += 1
    try:
        import numpy as np
        from PIL import Image
        img, l0, t0 = f2._inventory_shot()
        rows = []
        for slot in left:
            x1, x2, y1, y2 = f2.inventory_spots[slot]
            now = img[int(y1) - t0:int(y2) - t0, int(x1) - l0:int(x2) - l0]
            before = watch.before.get(slot)
            before = np.zeros_like(now) if before is None else before.astype(np.uint8)
            rows.append(np.hstack([before, np.full((now.shape[0], 4, 3), 255, np.uint8), now]))
        pic = Image.fromarray(np.vstack(rows))
        path = f"logs/sort_unchanged_{time.strftime('%H%M%S')}.png"
        pic.resize((pic.width * 4, pic.height * 4), Image.NEAREST).save(path)
        f2.say(f'Saved before/after pictures of those slots: {path}')
    except Exception as error:
        print(f'Could not save slot pictures: {error!r}')


def sort_inventory():
    """Sort all salvage at the station. Returns (result, slots, how many got sorted):
    result is 'done', 'not_started', 'nothing' or 'no_station'."""
    f2.ensure_inventory()
    slots = salvage_slots()
    if not slots:
        return 'nothing', [], 0
    if f2.dialog_open() and random.random() < 0.6:          # close "too full" first, or just click on
        f2.press_space('continue')
        f2.hwait(0.4, 0.4, lo=0.15, hi=1.2)
    done = f2.inv_change_watch(slots, 'all')                  # every salvage slot turns into loot
    per = s['ticks_per_sort'] * f2.TICK

    def sorting_stopped():
        """All slots changed, or some did and then nothing new for a while, or the game
        said there's nothing left to sort."""
        if done() or SORT['nothing_left']:
            return True
        return done.last_change is not None and time.time() - done.last_change > per * 2.5 + 2
    SORT['nothing_left'] = False
    if not click_station():
        return 'no_station', slots, 0
    # Nothing to sort (e.g. it's all loot already): the game says so within a tick or two
    if f2.wait_for(no_salvage_message, timeout=random.uniform(1.8, 2.6), poll=(0.25, 0.4)):
        f2.say('No salvage to sort - going straight to dropping')
        f2.log_event('sort_nothing_to_sort', len(slots))
        f2.hwait(0.5, 0.4, lo=0.2, hi=1.5)
        if random.random() < 0.5:
            f2.press_space('continue')
        return 'nothing', slots, 0
    f2.log_event('sort', len(slots))
    f2.say(f'Sorting {len(slots)} salvage')
    t0 = time.time()
    expected = len(slots) * per
    # The timer is only a backstop (the inventory check ends it), so give it room
    result = f2.wait_processing(expected, done_check=sorting_stopped, slack=3 + 0.08 * expected,
                                resume=resume_sort, start_slots=slots, restart=resume_sort,
                                action_secs=per + 2 * f2.TICK,   # + a couple of ticks to walk over
                                start_watch=lambda sl: f2.inv_change_watch(sl, 'any'),
                                confirm_quiet=False)    # sorting_stopped already waits for quiet
    nothing_left = SORT['nothing_left']
    if result == 'done' and not done() and not nothing_left:
        # Sorting stopped (or the timer ran out) but some slots never looked different.
        # Click the station once more: "You do not have any salvage..." means it's done.
        left = [x for x in done.slots if x not in done.changed]
        f2.log_event('sort_unchanged', len(left), f'slots {left} shares {[done.shares.get(x) for x in left]}')
        save_unchanged(done, left)
        f2.say(f'{len(left)} slot(s) never changed - clicking the station to check')
        resume_sort()
        if f2.wait_for(no_salvage_message, timeout=random.uniform(3, 4.5), poll=(0.3, 0.5)):
            f2.say('Nothing left to sort')
            f2.log_event('sort_nothing_left')
            nothing_left = True
            f2.hwait(0.5, 0.4, lo=0.2, hi=1.5)
            if random.random() < 0.5:
                f2.press_space('continue')
        else:
            f2.log_event('sort_reclick', len(left))
            f2.idle_wait(len(left) * per * 1.3 + 6, done_check=sorting_stopped, mode='fidget')
    secs = time.time() - t0
    n = len(slots) if nothing_left else len(done.changed)
    if result == 'done' and n:
        f2.say(f'Sorted {n}/{len(slots)} in {secs:.0f}s ({secs / n:.1f}s each, '
               f'~{secs / n / f2.TICK:.1f} ticks incl. walking)')
    f2.log_event('sort_done', n, f'{result} {secs:.0f}s')
    return result, slots, n


# ------------------------------------------------------------------ main
if __name__ == "__main__":
    log = f2.start_session_log('salvaging')
    total = s['total_salvage']
    print(f"Running for {s['run_hours']} hours" + (f", {total} salvage this run" if total else ''))
    print(f"This session's habits: {f2.describe_habits()}")
    log.event('settings', detail=f"run_hours={s['run_hours']} keep={KEEP} habits: {f2.describe_habits()}")

    t_end = time.time() + 60 * 60 * s['run_hours']
    f2.start_real_clock()                    # hard stop on real time (game logs out at 6h)
    long_breaks = f2.BreakScheduler(s['long_break_every'], s['long_break_length'])
    f2.PROGRESS.begin(total, t_end, 'salvage sorted')
    run = {'sorted': 0, 'trip_open': False}
    world = None
    hops_in_row = 0
    reclicks = 0
    dialogs_in_row = 0
    hook_missing = 0
    station_missing = 0
    not_started = 0
    drop_failed = 0
    force_hop = False
    keep_start = None
    reason = 'finished'

    def finish_inventory():
        """Sort, drop, count, breaks. Returns None or a reason to stop."""
        global not_started, station_missing, drop_failed
        result, slots, sorted_n = sort_inventory()
        if not f2.in_game():                                 # the login screen isn't the inventory
            return None                                      # the loop top logs back in, then it's sorted again
        if result == 'no_station':
            station_missing += 1
            f2.say('Sorting station not found')
            f2.log_event('station_missing')
            if station_missing >= 3:
                return 'sorting station highlight not found 3 times'
            f2.hwait(2, 0.4, lo=1, hi=5)
            return None
        station_missing = 0
        if result == 'not_started':
            not_started += 1
            f2.say('Sorting never started - dropping what is there')
            if not_started >= 3:
                return 'sorting never started 3 times in a row'
        elif result == 'done':
            not_started = 0
            run['sorted'] += sorted_n
        STUCK.intersection_update(f2.occupied_slots())       # forget slots that emptied
        left = f2.shift_drop(set(KEEP) | STUCK)
        if not f2.in_game():
            return None
        if left:
            # Something shift-click won't drop (e.g. an item whose shift-click isn't Drop):
            # leave it where it is instead of clicking it every inventory
            STUCK.update(left)
            f2.say(f'Slots {left} would not drop - leaving them alone from now on')
            f2.log_event('undroppable', len(left), f'slots {sorted(left)}')
            if drop_failed == 0:
                f2._save_unknown_screen('undroppable')
            drop_failed += 1
            if len(STUCK) > 6:
                return f'too many items that will not drop (slots {sorted(STUCK)})'
        lost = [k for k in keep_start if k not in f2.occupied_slots()]
        if lost:
            return f'a keep slot is empty now (slots {lost}) - stopping to be safe'
        if run['trip_open']:
            log.end_trip()
            run['trip_open'] = False
        f2.say(f"{run['sorted']} salvage sorted" + (f'/{total}' if total else ''))
        f2.random_afk_roll(s['break_every'])
        return None

    try:
        if f2.in_game():
            f2.open_inventory()
            f2.reset_camera()                     # north, top-down, set zoom (if set)
        while True:
            paused = f2.pause_point()            # Ctrl+Shift+P: you take over for a while
            if paused:
                t_end += paused
                keep_start = None                 # you may have moved things
            if time.time() >= t_end:
                reason = 'run time reached'
                break
            if f2.real_time_up():
                reason = f'real-time limit ({f2.MAX_REAL_HOURS}h incl. breaks) reached'
                break
            if total and run['sorted'] >= total:
                reason = 'all salvage sorted'
                break
            problem = f2.ensure_logged_in()        # logged out / disconnected: get back in
            if problem:
                reason = problem
                break

            if not f2.ensure_inventory():           # e.g. the world list after a hop
                if not f2.in_game():
                    continue                        # logged out just now
                reason = 'could not get the inventory to show'
                break
            occupied = f2.occupied_slots()
            if keep_start is None:
                keep_start = [k for k in KEEP if k in occupied]
                empty = [k for k in KEEP if k not in occupied]
                if empty:
                    print(f'Note: keep slots {empty} are empty - anything that lands there is kept.')

            # Full: sort and drop
            if len(occupied) >= FULL:
                problem = finish_inventory()
                if problem:
                    reason = problem
                    break
                f2.PROGRESS.update(run['sorted'], t_end)
                t_end += long_breaks.maybe_break()   # natural stopping point; run time = active time
                continue

            # No wreck here: maybe sort first, then hop
            if force_hop or not wreck_visible():
                force_hop = False
                n = len([x for x in occupied if x not in KEEP and x not in STUCK])
                room = max(1, FULL - len(KEEP) - len(STUCK))
                if n and 100 * n / room >= s['sort_before_hop']:
                    f2.say(f'Wreck gone with {n} salvage - sorting before hopping')
                    problem = finish_inventory()
                    if problem:
                        reason = problem
                        break
                if hops_in_row >= s['max_hops']:
                    reason = f"no wreck found after {s['max_hops']} hops in a row (highlight off? camera moved?)"
                    break
                f2.hwait(1.2, 0.6, lo=0.3, hi=6)          # look around, then hop
                if f2.dialog_open():                      # typing doesn't reach the chat under a message
                    f2.press_space('continue')
                    f2.hwait(0.5, 0.4, lo=0.2, hi=1.5)
                world = f2.hop_worlds(world)
                hops_in_row += 1
                f2.hwait(6, 0.25, lo=4, hi=11)            # loading
                f2.ensure_inventory()                     # hopping leaves the world list showing
                if f2.wait_for(wreck_visible, timeout=random.uniform(3, 6), poll=(0.4, 0.9)):
                    hops_in_row = 0
                    reclicks = 0
                    f2.log_event('wreck_found', world)
                    f2.say('Wreck here')
                    react()
                else:
                    f2.say('No wreck on this world')
                continue

            # Wreck here: start (or restart) salvaging
            if not run['trip_open']:
                log.start_trip()
                run['trip_open'] = True
            if f2.dialog_open():                          # e.g. "no salvage to sort" left open
                f2.press_space('continue')
                f2.hwait(0.4, 0.4, lo=0.15, hi=1.2)
            if not click_hook():
                hook_missing += 1
                f2.say('Salvaging hook not found')
                f2.log_event('hook_missing')
                if hook_missing >= 3:
                    reason = 'salvaging hook highlight not found 3 times'
                    break
                f2.hwait(2, 0.4, lo=1, hi=5)
                continue
            hook_missing = 0

            result, gained = salvage_until_full()
            if gained > 0:
                reclicks = 0
            if result != 'dialog':
                dialogs_in_row = 0
            if result == 'full':
                react()                                   # the loop top sorts and drops
            elif result == 'no_wreck':
                f2.say('Wreck is gone')
                react()
            elif result == 'dialog':
                dialogs_in_row += 1
                react()
                if dialogs_in_row >= 2 and gained == 0 and len(f2.occupied_slots()) >= FULL - 1:
                    # "too full" keeps coming back with (nearly) full slots: treat it as full
                    f2.say('Message keeps coming back - treating the inventory as full')
                    dialogs_in_row = 0
                    problem = finish_inventory()
                    if problem:
                        reason = problem
                        break
                else:
                    f2.press_space('continue')            # close it before clicking the hook again
            elif result == 'stalled':
                reclicks += 1
                f2.log_event('hook_reclick', reclicks)
                f2.say(f"No new salvage for {s['stall_secs']}s - clicking the hook again")
                react()
                if reclicks >= 3:
                    f2.say('Still nothing after 3 tries - hopping')
                    reclicks = 0
                    force_hop = True
    except KeyboardInterrupt:
        reason = 'stopped by you (Ctrl+C)'
    except Exception as error:
        reason = f'error: {error!r}'
        raise
    finally:
        f2.picture_of_stop(reason)
        try:
            import pyautogui
            pyautogui.keyUp('shift')               # never leave shift held down
        except Exception:
            pass
        if f2.LOGOUT_WHEN_DONE and not reason.startswith('stopped by you'):
            try:
                if f2.in_game():
                    f2.logout()
            except Exception as error:
                print(f'Could not log out: {error!r}')
        log.event('total', run['sorted'], 'salvage sorted')
        log.close(reason)
