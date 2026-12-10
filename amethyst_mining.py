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

def find_resource():
    print('Looking for tree')
    if f2.click_color_bgr_in_region(target_bgr=f2.BLUE_BGR)[0] == False:
        f2.hop_worlds()
        time.sleep(10)
        f2.random_afk_roll(100)

# def click_basket():
#     f2.move_mouse(*f2.inventory_spots[0], min_wait=.1, max_wait=.2, click=True, type='left')

def chisel_amethyst():
    f2.open_inventory_menu()
    f2.move_mouse(*f2.inventory_spots[0], click=True)  # move to first obj in inv (next box)
    f2.random_wait(.05, .2)

    f2.move_mouse(*f2.inventory_spots[1], click=True)  # move to 2nd obj in inv (nests)
    f2.random_wait(1, 1.2)
    pyautogui.press('space')
    f2.random_wait(33, 41)
    f2.random_afk_roll(5)

def banking():
    failsafe = 0
    f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR)
    while f2.icon_check() < 1 and failsafe < 20:
        time.sleep(1)
        failsafe += 1
    time.sleep(.7)
    if f2.icon_check():
        f2.move_mouse(*f2.special_spots['empty'], click=True)  # empty all
        f2.random_wait(.7, 1.5)
    pyautogui.press('escape')

def bank_prompt():
    """
    Blocking pop-up: tells you to bank manually, then choose to continue or stop.
    Returns True to continue, False to stop.
    """
    # # Belt & suspenders: make sure Shift isn’t stuck down
    # try:
    #     release_drop_item()
    # except Exception:
    #     pass

    msg = ("Inventory full.\n\n"
           "Bank manually now, then choose:\n"
           "• Repeat: continue the script\n"
           "• Cancel: stop the script")
    choice = pyautogui.confirm(text=msg, title='Banking Needed', buttons=['Repeat', 'Cancel'])
    return choice

if __name__ == "__main__":
    print('Startup Directions: Tag rocks as blue and banker as pink')
    print()
    # Colors (B, G, R)
    Run_Duration_hours = v.run_duration_hours
    t_end = time.time() + (60 * 60 * Run_Duration_hours)
    failsafe = 0
    local_check = time.time() - 1
    spec_timer = time.time() - 1
    left, top, right, bottom = f2.SEARCH_REGION
    last_count = -1
    last_change_time = time.time()
    stuck = 0
    gem_exclude = v.gem_exclude
    choice = 'Repeat'
    while time.time() < t_end and stuck <= 6 and choice == 'Repeat':
        f2.screen_Image(18, 48, 142, 71, 'gem_action.png')
        time.sleep(.1)
        empty_count = f2.Image_count('empty_slot.png')
        text_local = f2.Image_to_Text('thresh', 'gem_action.png')
        print('empty_count is: ', empty_count)
        print('text_local is: ', text_local)

        gem_list = ['gem_icon.png', 'gem_icon2.png', 'gem_icon3.png', 'gem_icon4.png', ]
        for gem in gem_list:
            pyautogui.keyDown('shift')
            ok, info = f2.click_image(
                template_name=gem,
                threshold=0.65,
                region=[624, 465, 814, 737],  # inventory bbox (client-relative)
                debug=True
            )
            pyautogui.keyUp('shift')

        if time.time() > spec_timer and v.gem_spec:
            print('Spec time!')
            spec_wait = random.randint(310, 400)
            f2.move_mouse(*f2.special_spots['spec_orb'], click=True)
            time.sleep(.6)
            f2.click_color_bgr_in_region(target_bgr=BLUE_BGR)
            spec_timer = time.time() + spec_wait

        if empty_count == 0:
            f2.open_inventory_menu()
            time.sleep(.6)
            empty_count = f2.Image_count('empty_slot.png')

        if text_local.strip().lower().replace(",", "") not in ('mining', 'minin') and empty_count != 0:
            find_resource()
            time.sleep(random.uniform(5,7))

        if empty_count != last_count:
            last_count = empty_count
            last_change_time = time.time()
            stuck = 0

            # print('Mined text local is:', mined_text_local)
        # only salvage if stuck for 20 seconds OR count == 0
        # if (time.time() - last_change_time >= v.chop_delay) or empty_count == (28 - len(gem_exclude)):
        #     print("Delay met — clicking tree")
        #     find_resource()
        #     last_change_time = time.time()  # reset timer after clicking
        #     stuck += 1
        #     time.sleep(15)

        if empty_count == 0:
            if v.mode == 'chisel':
                if empty_count == 0 or empty_count == 1:
                    chisel_amethyst()
                    empty_count = f2.Image_count('empty_slot.png')
                    if empty_count == 0:
                        f2.open_inventory_menu()
                    time.sleep(3)
            if v.mode == 'bank':
                if empty_count == 0 or empty_count == 1:
                    banking()
                    empty_count = f2.Image_count('empty_slot.png')
                    if empty_count == 0:
                        f2.open_inventory_menu()
                    time.sleep(10)
            if v.mode == 'pause':
                choice = bank_prompt()
        # Chop wood
        # Click plank sack when full
        # Once inventory is full, drop or bank