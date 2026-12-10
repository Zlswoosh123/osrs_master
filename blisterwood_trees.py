import pyautogui
import win32gui
import time
import yaml
import core
import functions2 as f2
import runtime_vars as v
import random

from functions2 import BLUE_BGR, GREEN_BGR, inventory_spots


def gfindWindow(data):  # find window name returns PID of the window
    global hwnd
    hwnd = win32gui.FindWindow(None, data)
    # hwnd = win32gui.GetForegroundWindow()860
    # print('findWindow:', hwnd)
    win32gui.SetActiveWindow(hwnd)
    # win32gui.ShowWindow(hwnd)
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)


print('test')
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


def click_tree():
    print('Looking for tree')
    f2.click_color_bgr_in_region(target_bgr=f2.BLUE_BGR)


def pull_axe():
    f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR)


def wound_tree():
    pull_axe()
    time.sleep(random.uniform(.1,.4))
    pull_axe()
    time.sleep(random.uniform(1.2, 1.5))
    click_tree()
    time.sleep(random.uniform(.6, .8))

def bleed_tree():
    f2.click_color_bgr_in_region(target_bgr=f2.BLUE_BGR)

if __name__ == "__main__":
    print('Startup Directions: Tag tree as blue and tile as pink')
    # Colors (B, G, R)
    Run_Duration_hours = v.run_duration_hours
    t_end = time.time() + (60 * 60 * Run_Duration_hours)
    sap = f2.Image_count('bloodwood_sap.png', threshold=.99)
    buckets = f2.Image_count('bucket.png', threshold=.99)
    print('Count is:', buckets)
    while time.time() < t_end and buckets > 0:
        buckets = f2.Image_count('bucket.png', threshold=.99)
        print(buckets, ' more buckets to go')
        for i in range(25):
            wound_tree()
        sap = f2.Image_count('bloodwood_sap.png', threshold=.99)
        buckets = f2.Image_count('bucket.png', threshold=.99)
        new_count = sap
        safety = time.time() + (60 * 2)
        while sap == new_count and time.time() < safety:
            bleed_tree()
            time.sleep(random.randint(6,10))
            new_count = f2.Image_count('bloodwood_sap.png', threshold=.99)
            buckets = f2.Image_count('bucket.png', threshold=.99)
        f2.random_afk_roll(15,30,170)
        if time.time() > safety:
            buckets = 0
            break
