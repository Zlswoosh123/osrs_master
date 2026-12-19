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
TICK = 0.6  # seconds per game tick


def interact_processor(walk_ticks, actions, ticks_per_action, done_check=None):
    print('Looking for object')
    f2.click_color_bgr_in_region(target_bgr=PROCESSOR_BGR)

    f2.jitter_sleep(walk_ticks * TICK, rel=0.1)     # walk to the processor
    f2.hwait(0.55, 0.4, lo=0.2, hi=2.5)             # notice the prompt
    pyautogui.press('space')

    # Processing: wait in slices with idle fidgets; return early when done
    expected = actions * ticks_per_action * TICK
    f2.idle_wait(expected * random.gauss(1.0, 0.04) + 2, done_check=done_check)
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
        pyautogui.press('escape')
    return failsafe < 20


if __name__ == "__main__":
    if s['use_done_check']:
        image = s['done_image']
        done_check = lambda: f2.Image_count(image) == 0
    else:
        done_check = None

    t_end = time.time() + 60 * 60 * s['run_hours']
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
                f2.move_mouse(*f2.inventory_spots[s['inv_slot']], click=True)
                f2.hwait(0.35, 0.35, lo=0.15, hi=1.2)
            interact_processor(s['walk_ticks'], s['actions_per_trip'],
                               s['ticks_per_action'], done_check)
            count += s['actions_per_trip']
            print(f"{count}/{s['total_actions']} actions done")
            f2.random_afk_roll(s['break_every'])