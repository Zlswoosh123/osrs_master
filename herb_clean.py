import random
import time
import pyautogui
import win32gui
import core
import yaml
import functions2 as f2
import runtime_vars as v


import functions
from functions import inventory_spots, move_mouse, click_object
from functions2 import special_spots

global hwnd
global iflag
global icoord
iflag = False
global newTime_break
newTime_break = False
global timer
global timer_break
global ibreak
import functions2 as f2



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

iflag = False

def random_wait(a=.1, b=.3):
    c = random.uniform(a, b)
    time.sleep(c)

def spell_check():
    functions.screen_Image(620, 470, 816, 730, 'spells.png')
    spell = functions.image_count('spells.png', 'degrime.png')
    if spell > 0:
        print('We see the spell, continuing script')
        return True
    if spell == 0:
        pyautogui.press('escape')
        random_wait(.1,.8)
        pyautogui.press('f6')
        functions.screen_Image(620, 470, 816, 730, 'spells.png')
        check2 = functions.image_count('spells.png', 'degrime.png')
        if check2 > 0:
            print('We see the spell, continuing script')
            return True
        elif check2 == 0:
            print('Check2 did not find spell, terminating script')
            return False
        else:
            print('Something weird with check2 happened, exiting')
            return False



t_end = time.time() + (60 * 60 * v.run_duration_hours)
mode = 'spell'  #manual or spell
failsafe= False

if __name__ == "__main__": # Fixed version for vm
    t = (10000//28) + 1
    while t > 0 and time.time() < t_end and failsafe == False:
        wait_roll = random.randint(1,100)
        wait_time_long = random.randint(45,260)
        wait_time_short = random.randint(15, 60)
        print(f'The anti-ban dice have been thrown! You rolled a {wait_roll}')
        if wait_roll <= 1:
            print(f'Weve initiated a long wait for anti-ban for {wait_time_long}s')
            time.sleep(wait_time_long)
            n = 5
        elif wait_roll >= 93:
            print(f'Weve initiated a short wait for anti-ban for {wait_time_short}s')
            time.sleep(wait_time_short)
            n = 5
        else:
            pass

        dur = random.uniform(0.1, 0.38)
        move_mouse(130, 140, 117, 127, dur)  # move to first obj in tab (nest)
        if wait_roll > 90:
            random_wait(.5, 2)
        else:
            random_wait(.05, .2)

        click_object() # withdraw nest
        if wait_roll > 90:
            random_wait(.5, 2)
        else:
            random_wait()
        pyautogui.press('escape')
        # click herbs here
        if mode == 'manual':
            nums = [0,1,4,5,8,9,12,13,16,17,20,21,24,25]
            for i in range(28):  # pattern 1
                if i in nums:
                    s = random.uniform(0, 0.07)
                    f2.move_mouse(*inventory_spots[i], min_wait=.05, max_wait=.2)
            for i in range(28):  # pattern 2
                if i not in nums:
                    s = random.uniform(0, 0.07)
                    f2.move_mouse(*inventory_spots[i], min_wait=.05, max_wait=.2)
        if mode == 'spell':
            check = spell_check()
            if check:
                random_wait(.1,.3)
                f2.move_mouse(*f2.special_spots['degrime'], click=True, min_wait=.05, max_wait=.2)
                random_wait(5.2, 6.1)
            else:
                print('Couldnt find spell, triggered failsafe')
                failsafe = True

        f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR, region=(0, 180, 600, 635),
                                     click=True)  # click banker (pink)
        f2.random_wait(.6, 4)

        f2.move_mouse(*f2.special_spots['empty'], click=True)  # empty all
        f2.random_wait(.7, 3)
        t -= 1
        print(f'{t} actions remaining')
