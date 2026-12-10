import pyautogui
import win32gui
import time
import yaml
import core
import functions2 as f2
import runtime_vars as v
from functions2 import SEARCH_REGION, Image_count
import random


def gfindWindow(data):  # find window name returns PID of the window
    global hwnd
    hwnd = win32gui.FindWindow(None, data)
    # hwnd = win32gui.GetForegroundWindow()860
    #print('findWindow:', hwnd)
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

def apply_bone():
    f2.click_image('dragon_bones.png', region=f2.inv_region)
    f2.random_wait(.08,.2)
    f2.click_color_bgr_in_region(f2.PINK_BGR)

if __name__ == "__main__":
    val = f2.click_image('dragon_bones.png', region=f2.inv_region)[0]
    while val:
        apply_bone()
        val = f2.click_image('dragon_bones.png', region=f2.inv_region,clicks=0)[0]