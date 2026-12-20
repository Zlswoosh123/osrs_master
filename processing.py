import pyautogui
import win32gui
import time
import yaml
import core
import functions2 as f2
import random
import processing_box as m   # shows the settings window when imported


def gfindWindow(data):  # find window name returns PID of the window
    global hwnd
    hwnd = win32gui.FindWindow(None, data)
    win32gui.SetActiveWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)


with open("pybot-config.yaml", "r") as yamlfile:
    data = yaml.load(yamlfile, Loader=yaml.FullLoader)

try:
    gfindWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()

try:
    x_win, y_win, w_win, h_win = core.getWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()

s = m.settings
PROCESSOR_BGR = getattr(f2, f"{s['processor_color']}_BGR")
TICK = 0.6                          # seconds per game tick
BANK_CLOSE_X = f2.special_spots["BANK_CLOSE_X"]  # bank window's X button (x1, x2, y1, y2)

# Each session leans toward one way of closing the bank, like a real habit
CLOSE_HABIT = 'escape' if random.random() < 0.7 else 'x'


def pick_inv_slot(slots):
    """First slot is the habit (~75%); otherwise a safe slot, preferring ones near the habit."""
    habit = slots[0]
    if len(slots) == 1 or random.random() < 0.75:
        return habit
    others = slots[1:]

    def grid_dist(a, b):  # inventory is 4 columns wide
        return abs(a % 4 - b % 4) + abs(a // 4 - b // 4)

    weights = [1 / grid_dist(habit, o) for o in others]
    return random.choices(others, weights=weights)[0]


def drift_toward_bank():
    """Loosely move the cursor toward the bank booth, like getting ready for the next click."""
    ok, info = f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR, click=False, max_tries=1)
    if not ok or 'click_x' not in info:
        return
    x0, y0 = f2.get_client_origin()
    tx, ty = x0 + info['click_x'], y0 + info['click_y']
    cx, cy = pyautogui.position()
    frac = random.uniform(0.6, 0.95)  # stop short of the target, not on it
    f2.human_move(cx + (tx - cx) * frac + random.gauss(0, 20),
                  cy + (ty - cy) * frac + random.gauss(0, 15), .25, .6)


def close_bank():
    use_habit = random.random() < 0.2
    method = CLOSE_HABIT if use_habit else ('x' if CLOSE_HABIT == 'escape' else 'escape')
    if method == 'escape':
        pyautogui.press('escape')
    else:
        f2.move_mouse(*BANK_CLOSE_X, click=True)


def interact_processor(walk_ticks, actions, ticks_per_action, done_check=None):
    print('Looking for object')
    f2.click_color_bgr_in_region(target_bgr=PROCESSOR_BGR)

    f2.jitter_sleep(walk_ticks * TICK, rel=0.1)     # walk to the processor
    f2.hwait(0.55, 0.4, lo=0.2, hi=2.5)             # notice the prompt
    pyautogui.press('space')

    # Processing: wait in slices with idle fidgets; return early when done
    expected = actions * ticks_per_action * TICK
    total = expected * random.gauss(1.0, 0.04) + 2
    if random.random() < 0.5:
        # About half the time, drift toward the bank near the end of processing
        early = expected * random.uniform(0.8, 0.9)
        f2.idle_wait(early, done_check=done_check)
        if done_check is None or not done_check():
            drift_toward_bank()
            f2.idle_wait(max(0.0, total - early), done_check=done_check)
    else:
        f2.idle_wait(total, done_check=done_check)

    if random.random() < 0.04:                      # occasionally "distracted"
        f2.hwait(6, 0.5, lo=3, hi=20)
    else:
        f2.hwait(0.9, 0.5, lo=0.3, hi=4)            # notice it's finished


def banking():
    failsafe = 0
    f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR)
    while f2.icon_check() < 1 and failsafe < 20:
        f2.hwait(1.0, 0.3, lo=0.6, hi=2.0)         # poll while walking to bank
        failsafe += 1
        if failsafe == 10:
            f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR)
    f2.hwait(0.6, 0.35, lo=0.3, hi=2.0)            # react to bank opening
    if f2.icon_check():
        f2.move_mouse(*f2.special_spots['empty'], click=True)          # empty all
        f2.hwait(0.55, 0.35, lo=0.25, hi=1.8)
        f2.move_mouse(*f2.bank_spots[s['bank_slot']], click=True)      # withdraw item
        f2.hwait(0.5, 0.35, lo=0.2, hi=1.5)
        close_bank()
    return failsafe < 20


if __name__ == "__main__":
    if s['use_done_check']:
        image = s['done_image']
        done_check = lambda: f2.Image_count(image) == 0
    else:
        done_check = None

    print(f"Running for {s['run_hours']} hours, closing bank mostly with {CLOSE_HABIT}")
    t_end = time.time() + 60 * 60 * s['run_hours']
    long_breaks = f2.BreakScheduler(s['long_break_every'], s['long_break_length'])
    stuck = 0
    count = 0
    while time.time() < t_end and stuck <= 6 and count < s['total_actions']:
        if not banking():
            stuck += 1
        else:
            stuck = 0
            f2.random_afk_roll(s['break_every'])
        f2.hwait(0.5, 0.4, lo=0.2, hi=2.5)          # between bank and next action
        if stuck < 1:
            if s['use_inv_slot']:
                slot = pick_inv_slot(s['inv_slots'])
                f2.move_mouse(*f2.inventory_spots[slot], click=True)
                f2.hwait(0.35, 0.35, lo=0.15, hi=1.2)
            interact_processor(s['walk_ticks'], s['actions_per_trip'],
                               s['ticks_per_action'], done_check)
            count += s['actions_per_trip']
            print(f"{count}/{s['total_actions']} actions done")
            # Natural stopping point: a batch just finished
            t_end += long_breaks.maybe_break()   # run time counts active time only
            f2.random_afk_roll(s['break_every'])