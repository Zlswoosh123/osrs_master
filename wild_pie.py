import time
import pyautogui
import win32gui
import core
import yaml
import functions2 as f2
import runtime_vars as v

f2.startup()

print("Window bounds:", win32gui.GetWindowRect(f2.hwnd))
print("Client bounds:", win32gui.GetClientRect(f2.hwnd))
print("Client origin:", win32gui.ClientToScreen(f2.hwnd, (0, 0)))

type = v.potion_mixing_type # 1 for creating unf, 2 for creating potions
Run_Duration_hours = v.run_duration_hours
t_end = time.time() + (60 * 60 * Run_Duration_hours)

if __name__ == "__main__":
    print('Start in Bank screen. Order: Pie Shell, Beef, Chompy, Rabbit')
    print('Ensure banker is tagged as pink and inventory is opened. Withdraw X=7')
    t = (4000 //7) + 1
    while t > 0 and time.time() < t_end:
        f2.move_mouse(*f2.bank_spots[0], click=True) # move to first item in bank
        f2.random_wait(.2, .3)

        f2.move_mouse(*f2.bank_spots[1], click=True) # move to 2nd item in bank
        f2.random_wait(.05, .2)

        f2.move_mouse(*f2.bank_spots[2], click=True) # move to 3rd item in bank
        f2.random_wait(.05, .2)

        f2.move_mouse(*f2.bank_spots[3], click=True) # move to 4th item in bank
        f2.random_wait(.05, .2)

        pyautogui.press('escape')
        f2.random_wait(.05, .1)

        # Start combine logic here
        l = [10, 14, 22]
        for i in l:
            f2.move_mouse(*f2.inventory_spots[6], click=True)  # Click shell
            f2.random_wait(.05, .2)

            f2.move_mouse(*f2.inventory_spots[i], click=True)  # Click item
            f2.random_wait(1, 1.2)
            pyautogui.press('space')
            f2.random_wait(7*1.2, 9*1.2)  # Wait for processing


        if v.breaks:
            f2.random_afk_roll(100)

        f2.click_color_bgr_in_region(target_bgr=f2.PINK_BGR, region=(0, 180, 600, 635),click=True) # click banker (pink)
        f2.random_wait(.6, 4)

        f2.move_mouse(*f2.special_spots['empty'], click=True)  # empty all
        f2.random_wait(.7, 3)

        t -= 1
        print(f'{t} actions remaining')
        if v.breaks:
            f2.random_afk_roll(100)
