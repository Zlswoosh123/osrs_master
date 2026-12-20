import math
import random
import time
import pyautogui
import win32gui
import core
import yaml
global hwnd
import functions2 as f2
import runtime_vars as v
import message_box as m


def gfindWindow(data):  # find window name returns PID of the window
    global hwnd
    hwnd = win32gui.FindWindow(None, data)
    # hwnd = win32gui.GetForegroundWindow()860
    # print('findWindow:', hwnd)
    win32gui.SetActiveWindow(hwnd)
    # win32gui.ShowWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)


with open("pybot-config.yaml", "r") as yamlfile:
    data = yaml.load(yamlfile, Loader=yaml.FullLoader)

try:
    gfindWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()
    pass

try:
    x_win, y_win, w_win, h_win = core.getWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()
    pass


TICK = 0.6                                       # seconds per game tick
BANK_BGR = getattr(f2, f"{m.bank_color}_BGR")
BANK_CLOSE_X = f2.special_spots["BANK_CLOSE_X"]
BANK_REGION = (0, 180, 600, 635)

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
    """Loosely move the cursor toward the banker, like getting ready for the next click."""
    ok, info = f2.click_color_bgr_in_region(target_bgr=BANK_BGR, click=False, max_tries=1)
    if not ok or 'click_x' not in info:
        return
    x0, y0 = f2.get_client_origin()
    tx, ty = x0 + info['click_x'], y0 + info['click_y']
    cx, cy = pyautogui.position()
    frac = random.uniform(0.6, 0.95)  # stop short of the target, not on it
    f2.human_move(cx + (tx - cx) * frac + random.gauss(0, 20),
                  cy + (ty - cy) * frac + random.gauss(0, 15), .25, .6)


def close_bank():
    use_habit = random.random() < 0.8
    method = CLOSE_HABIT if use_habit else ('x' if CLOSE_HABIT == 'escape' else 'escape')
    if method == 'escape':
        pyautogui.press('escape')
    else:
        f2.move_mouse(*BANK_CLOSE_X, click=True)


def open_bank():
    """Click the banker and wait until the bank is open. Returns False if it never opens."""
    if f2.icon_check():
        return True                                  # already open
    failsafe = 0
    f2.click_color_bgr_in_region(target_bgr=BANK_BGR, region=BANK_REGION, click=True)
    while f2.icon_check() < 1 and failsafe < 20:
        f2.hwait(1.0, 0.3, lo=0.6, hi=2.0)          # poll while walking to bank
        failsafe += 1
        if failsafe == 10:
            f2.click_color_bgr_in_region(target_bgr=BANK_BGR, region=BANK_REGION, click=True)
    f2.hwait(0.6, 0.35, lo=0.3, hi=2.0)             # react to bank opening
    return bool(f2.icon_check())


def withdraw():
    """Bank is open: withdraw each bank slot in order, then close the bank."""
    for slot in m.bank_slots:
        f2.move_mouse(*f2.bank_spots[slot], click=True)
        f2.hwait(0.25, 0.4, lo=0.08, hi=1.2)
    f2.hwait(0.3, 0.4, lo=0.1, hi=1.2)
    close_bank()
    f2.hwait(0.5, 0.35, lo=0.2, hi=1.5)


def deposit():
    """Open the bank and deposit everything. Returns False if the bank never opened."""
    if not open_bank():
        return False
    f2.move_mouse(*f2.special_spots['empty'], click=True)   # deposit all
    f2.hwait(0.55, 0.35, lo=0.25, hi=1.8)
    return True


def run_step(step, drift):
    """Use slot A on slot B, press space, then wait out the processing like a person."""
    f2.move_mouse(*f2.inventory_spots[pick_inv_slot(step['a'])], click=True)
    f2.hwait(0.12, 0.4, lo=0.05, hi=0.6)
    f2.move_mouse(*f2.inventory_spots[pick_inv_slot(step['b'])], click=True)
    f2.hwait(1.0, 0.3, lo=0.6, hi=2.5)               # wait for the make prompt, then react
    pyautogui.press('space')

    expected = step['actions'] * step['ticks'] * TICK
    total = expected * random.gauss(1.0, 0.04) + 1.5
    if drift and random.random() < 0.5:
        # About half the time, drift toward the bank near the end of the last step
        early = expected * random.uniform(0.8, 0.9)
        f2.idle_wait(early)
        drift_toward_bank()
        f2.idle_wait(max(0.0, total - early))
    else:
        f2.idle_wait(total)

    if random.random() < 0.04:                       # occasionally "distracted"
        f2.hwait(6, 0.5, lo=3, hi=20)
    else:
        f2.hwait(0.9, 0.5, lo=0.3, hi=4)             # notice it's finished


if __name__ == "__main__":
    missing = [s for s in m.bank_slots if s >= len(f2.bank_spots)]
    if missing:
        print(f"Bank slot(s) {missing} have no coordinates yet. functions2.bank_spots "
              f"defines {len(f2.bank_spots)} spots (0-{len(f2.bank_spots) - 1}). Add them and rerun.")
        raise SystemExit(1)

    if m.banking:
        print('Startup: start with the bank OPEN, banker highlighted, items in the bank slots you set.')
    else:
        print('Startup: banking is off, so start with the bank closed and your inventory loaded.')
    print(f"Running for {m.run_hours} hours, closing bank mostly with {CLOSE_HABIT}")
    for i, step in enumerate(m.steps, start=1):
        print(f"Step {i}: {step['a']} on {step['b']}, {step['actions']} x {step['ticks']} ticks")

    t_end = time.time() + 60 * 60 * m.run_hours
    long_breaks = f2.BreakScheduler(m.long_break_every, m.long_break_length)
    trips = math.ceil(m.object_count / m.steps[0]['actions'])

    while trips > 0 and time.time() < t_end:
        if m.banking:
            if not open_bank():                      # normally already open
                print('Could not open the bank, stopping')
                break
            withdraw()

        for i, step in enumerate(m.steps):
            last = i == len(m.steps) - 1
            run_step(step, drift=m.banking and last)

        if v.breaks:
            f2.random_afk_roll(m.break_every)

        if m.banking and not deposit():
            print('Could not open the bank, stopping')
            break

        trips -= 1
        print(f'{trips} trips remaining')

        # Natural stopping point: end of a trip (at the bank, if banking)
        t_end += long_breaks.maybe_break()       # run time counts active time only

        if v.breaks:
            f2.random_afk_roll(m.break_every)