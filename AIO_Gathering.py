"""AIO gathering: the original woodcutting and fishing scripts behind one settings window.

The window (gathering_box) fills in runtime_vars (v.log_basket, v.chop_delay, ...),
so the code below reads settings exactly like the original scripts did.
"""
import random
import time

import pyautogui

import functions2 as f2
import gathering_box
import runtime_vars as v


# ----------------------------------------------------------------- woodcutting
def find_tree():
    print('Looking for tree')
    result = f2.click_color_bgr_in_region(target_bgr=f2.BLUE_BGR)
    print('  tree result:', result)


def click_basket():
    f2.move_mouse(*f2.inventory_spots[0], min_wait=.1, max_wait=.2, click=True, type='left')


def banking_wc():
    failsafe = 0
    f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR)
    while f2.icon_check() < 1 and failsafe < 20:
        time.sleep(1)
        failsafe += 1
    time.sleep(.7)
    if f2.icon_check():
        f2.move_mouse(*f2.special_spots['empty'], click=True)  # empty all
        f2.random_wait(.7, 1.5)
        if v.log_basket:
            click_basket()
            time.sleep(.6)
    pyautogui.press('escape')


def run_woodcutting(t_end):
    if v.log_basket:
        print('Plank Sack is enabled! Must be in slot 1')
    print('Tag trees as blue and banker as pink')

    spec_timer = time.time() - 1
    last_count = -1
    last_change_time = time.time()
    stuck = 0
    exclude = v.exclude
    while time.time() < t_end and stuck <= 6:
        f2.screen_Image(18, 48, 142, 71, 'wc_action.png')
        time.sleep(.1)
        empty_count = f2.Image_count('empty_slot.png')
        text_local = f2.Image_to_Text('thresh', 'wc_action.png')
        print('empty_count is: ', empty_count)
        print('text_local is: ', text_local)

        if time.time() > spec_timer and v.wc_spec:
            print('Spec time!')
            spec_wait = random.randint(310, 400)
            f2.move_mouse(*f2.special_spots['spec_orb'], click=True)
            time.sleep(.6)
            f2.click_color_bgr_in_region(target_bgr=f2.BLUE_BGR)
            spec_timer = time.time() + spec_wait

        if empty_count == 0:
            f2.open_inventory_menu()
            time.sleep(.6)
            empty_count = f2.Image_count('empty_slot.png')

        if text_local.strip().lower().replace(",", "") not in ('woodcutting', 'woodcuttin'):
            find_tree()
            time.sleep(10)

        if empty_count != last_count:
            last_count = empty_count
            last_change_time = time.time()
            stuck = 0

        # only click the tree if nothing changed for chop_delay seconds OR inventory is empty
        if (time.time() - last_change_time >= v.chop_delay) or empty_count == (28 - len(exclude)):
            print("Delay met — clicking tree")
            find_tree()
            last_change_time = time.time()  # reset timer after clicking
            stuck += 1
            time.sleep(15)

        if empty_count == 0:
            if v.log_basket:
                click_basket()
                time.sleep(1)
                empty_count = f2.Image_count('empty_slot.png')
            if empty_count == 0 or empty_count == 1:
                banking_wc()
                empty_count = f2.Image_count('empty_slot.png')
                if empty_count == 0:
                    f2.open_inventory_menu()
                time.sleep(10)


# --------------------------------------------------------------------- fishing
def banking_fishing():
    print('Banking start')
    time.sleep(1)
    failsafe = 0
    f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR)
    if f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR, click=False)[0]:
        f2.open_inventory_menu()
    pyautogui.moveTo(300, 300)
    while f2.icon_check() < 1 and failsafe < 20:
        time.sleep(1)
        failsafe += 1
    if failsafe >= 19:
        f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR)
        time.sleep(7)
    time.sleep(.7)
    if f2.icon_check():
        f2.move_mouse(*f2.special_spots['empty'], click=True)  # empty all
        f2.random_wait(.7, 1.5)
        if v.fish_barrel:
            f2.move_mouse(*f2.inventory_spots[0], click=True)
            time.sleep(1)
    pyautogui.press('escape')


def manage_fish(action=None):  # action can be 'drop', 'eel' (hammer fish), or 'bank'
    action = action or v.fishing_action
    f2.open_inventory_menu()
    print('manage_fish start:', action)
    if action == 'drop':
        f2.drop_loot(exclude=v.exclude)
    if action == 'eel':
        f2.move_mouse(*f2.inventory_spots[0], click=True)
        time.sleep(.2)
        f2.move_mouse(*f2.inventory_spots[1], click=True)
        time.sleep(5)  # todo fix wait time for this
    if action == 'bank':
        while not f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR, click=False)[0]:
            pyautogui.press('space')
            time.sleep(1)
            f2.open_inventory_menu()
            time.sleep(1)
            f2.move_mouse(*f2.inventory_spots[27], click=True)  # tele to bank
            time.sleep(7)
        banking_fishing()
        time.sleep(1)
        f2.move_mouse(*f2.inventory_spots[26], click=True)  # tele to fairy ring
        time.sleep(7.5)
        while not f2.click_color_bgr_in_region(target_bgr=f2.DARK_PINK, click=False)[0]:
            f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR)
            time.sleep(7.5)


def find_fish():
    print('find_fish start')
    result = f2.click_color_bgr_in_region(f2.PINK_BGR, click=True)
    print('  fish result:', result)
    time.sleep(random.randint(11, 19))


def run_fishing(t_end):
    print('If banking, ensure fish barrel is in inv slot 1, quest cape in 27, bank tele in in slot 28')
    print('Fish and fishing vessel in slots 1/2. All locked to ensure clean banking')
    while time.time() < t_end:
        empty_count = f2.Image_count('empty_slot.png')
        print('empty count is: ', empty_count)
        f2.screen_Image(18, 48, 142, 71, 'fishing_action.png')
        if empty_count == 0:
            f2.open_inventory_menu()
            time.sleep(.6)
            empty_count = f2.Image_count('empty_slot.png')

        fishing_text = f2.Image_to_Text('thresh', 'fishing_action.png')
        print('fishing text is: ', fishing_text)
        if fishing_text.strip().lower().replace(",", "") not in ('fishing', 'fishin'):
            find_fish()
        if empty_count == 0:
            if v.fish_barrel:
                f2.move_mouse(*f2.inventory_spots[0], click=True)
                time.sleep(1)
                empty_count = f2.Image_count('empty_slot.png')
            if empty_count == 0:
                manage_fish()


# ------------------------------------------------------------------------ main
ACTIVITIES = {
    "Woodcutting": run_woodcutting,
    "Fishing": run_fishing,
}


def main():
    settings = gathering_box.get_settings()
    for key, value in settings.items():  # fill in runtime_vars from the window
        if key != "activity":
            setattr(v, key, value)
    print(f"Starting {settings['activity']}: {settings}")

    f2.startup()
    t_end = time.time() + 60 * 60 * v.run_duration_hours
    ACTIVITIES[settings["activity"]](t_end)


if __name__ == "__main__":
    main()
