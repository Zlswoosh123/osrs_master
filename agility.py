from random import randint

import win32gui
import numpy as np
import cv2
import pyautogui
import random
import time
import functions
import core
import yaml
import functions2 as f2
from functions2 import PURPLE_BGR, DARK_YELLOW_BGR, expanding_color_search, SEARCH_REGION_WEST, random_wait
import runtime_vars as v

# Variables
global hwnd
timer_log = 0
runelite = functions.runelite
window = functions.window


class bcolors:
    OK = '\033[92m' #GREEN
    WARNING = '\033[93m' #YELLOW
    FAIL = '\033[91m' #RED
    RESET = '\033[0m' #RESET COLOR

# Funcs
def gfindWindow(data):  # find window name returns PID of the window
    global hwnd
    global window
    hwnd = win32gui.FindWindow(None, data)
    win32gui.SetActiveWindow(hwnd)
    win = win32gui.GetForegroundWindow()
    win32gui.MoveWindow(hwnd, 0, 0, 865, 830, True)

    # window 1: (hwnd, 0, 0, 865, 830, True)
    # window 2: (hwnd, 875, 0, 1000, 830, True)

with open("pybot-config.yaml", "r") as yamlfile:
    data = yaml.load(yamlfile, Loader=yaml.FullLoader)

try:
    gfindWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()
    print(BaseException)
    pass

try:
    x_win, y_win, w_win, h_win = core.getWindow(data[0]['Config']['client_title'])
except BaseException:
    print("Unable to find window:", data[0]['Config']['client_title'], "| Please see list of window names below:")
    core.printWindows()
    print(BaseException)
    pass

def click_next_step(color = f2.BLUE_BGR, obstacle = 1):
    print('We are looking for obstacle: ', obstacle, '. Color is: ', color)
    if f2.click_color_bgr_in_region(target_bgr= f2.YELLOW_BGR, region=f2.SEARCH_REGION_1, click=False)[0] == True and obstacle != 1:
        f2.click_color_multi(target_bgr=f2.YELLOW_BGR, region=f2.SEARCH_REGION_1,min_clicks=2, max_clicks=3)
        time.sleep(3.6)
        if f2.click_color_bgr_in_region(target_bgr=f2.YELLOW_BGR, region=f2.SEARCH_REGION_1, click=False)[0] == False:
            print('Successful Click! Advancing color')
            if obstacle == 5:
                color, obstacle = advance_color(color, obstacle)
            color, obstacle = advance_color(color, obstacle)
            time.sleep(.6)
            return color, obstacle
        return color, obstacle
    else:
        if f2.expanding_color_search(color, min_clicks=2, max_clicks=3):
            roll = random.randint(1,15)
            if roll == 1:
                wait = random.uniform(3,8)
            elif roll in [2,3,4,5]:
                wait = random.uniform(.6, 1.8)
            else:
                wait = 0.0001
            print('Roll is: ', roll, '. We are waiting for: ', wait)
            print('We found and clicked the obstacle: ', color)
            # f2.random_wait(obstacle_wait[obstacle], obstacle_wait[obstacle] + wait)
            time.sleep(obstacle_wait[obstacle] + wait)
            color, obstacle = advance_color(color, obstacle) # remove if needed
            # if f2.click_color_bgr_in_region(target_bgr= color, region=f2.SEARCH_REGION_ZOOMED, click=False)[0] == False:
            #     print('Successful Click! Advancing color')
            #     color, obstacle = advance_color(color, obstacle)
            # else:
            #     print('Uhoh I think we misclicked, not advancing color')
            return color, obstacle
        else:
            print('Warning! No obstacle found! Retrying')
            # obstacle = obstacle - 3
            # color = color_dict[obstacle]
            return False
            # return color, obstacle

def reset():
    print('Fell on 3! Resetting!')
    next = f2.BLUE_BGR
    obstacle = 1
    return next, obstacle

def click_portal():
    pass

def advance_color(current_color = f2.BLUE_BGR, obstacle = 1):
    print('Advancing obstacle and color. Before value is: ', obstacle)
    obstacle += 1
    if obstacle == 13:
        obstacle = 1
        f2.random_afk_roll(15, 45, 140)
    current_color = color_dict[obstacle]
    return current_color, obstacle
    # if current_color == f2.BLUE_BGR:
    #     current_color = f2.PINK_BGR
    #     print('New Color and obstacle are: ', obstacle,'. Color: ', current_color)
    #     return current_color, obstacle
    # if current_color == f2.PINK_BGR:
    #     current_color = f2.GREEN_BGR
    #     print('New Color and obstacle are: ', obstacle, '. Color: ', current_color)
    #     return current_color, obstacle
    # if current_color == f2.GREEN_BGR:
    #     current_color = f2.ORANGE_BGR
    #     print('New Color and obstacle are: ', obstacle, '. Color: ', current_color)
    #     return current_color, obstacle
    # if current_color == f2.ORANGE_BGR:
    #     current_color = f2.BLUE_BGR
    #     print('New Color and obstacle are: ', obstacle, '. Color: ', current_color)
    #     return current_color, obstacle


obstacle_wait = [0, 7.2, 11.4, 3.6, 3, 3, 2.4, 7.2, 4.8, 6, 6, 5.4, 7.2]
color_dict = {1: f2.BLUE_BGR,
              2: f2.PINK_BGR,
              3: f2.GREEN_BGR,
              4: f2.ORANGE_BGR,
              5: f2.GREEN_BGR,
              6: f2.PINK_BGR,
              7: f2.GREEN_BGR,
              8: f2.ORANGE_BGR,
              9: f2.BLUE_BGR,
              10: f2.PINK_BGR,
              11: f2.GREEN_BGR,
              12: f2.ORANGE_BGR,
              }
# blue, pink, green, orange, fail on 3 and 8
t_end = time.time() + (60 * 60 * v.run_duration_hours)
if __name__ == "__main__":
    next = f2.BLUE_BGR
    obstacle = 1
    while time.time() < t_end:
        if obstacle in [2, 3, 4] and f2.click_color_bgr_in_region(f2.PURPLE_BGR, click=False, region=f2.SEARCH_REGION, tol=10)[0] == True:
            time.sleep(1)
            next, obstacle = reset()
            time.sleep(3)
            f2.click_color_multi(f2.RED_BGR, region= SEARCH_REGION_WEST, min_clicks=2, max_clicks=3)
            # expanding_color_search(f2.RED_BGR)
            time.sleep(6)

        if obstacle in [9] and f2.click_color_bgr_in_region(f2.PURPLE_BGR, region = f2.SEARCH_REGION_2)[0] == True:
            print('We fell! Going back up the ladder')
            time.sleep(3)
            f2.click_color_multi(f2.PURPLE_BGR, min_clicks=2, max_clicks=3)
            # expanding_color_search(f2.PURPLE_BGR)
            time.sleep(5)
        next, obstacle = click_next_step(next, obstacle)
        f2.random_afk_roll(100, 10, 45)




