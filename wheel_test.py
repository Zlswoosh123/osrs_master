"""
Find which kind of mouse-wheel turn makes RuneLite zoom, and save it for every script:

    python wheel_test.py

Have RuneLite open and logged in, somewhere you can see the camera change. For each
method the script puts the mouse over the game and turns the wheel 8 notches OUT, slowly.
Answer y if the game zoomed out, n if nothing happened. The first one that works is
saved in wheel_method.txt and used from then on (camera_test.py, every script).
"""
import time

import pyautogui

import functions2 as f2


def main():
    print(__doc__)
    f2.ensure_client_foreground()
    time.sleep(1)
    for method in f2.WHEEL_METHODS:
        f2.focus_game()
        f2.human_move(410, 330)                      # middle of the game view
        time.sleep(0.5)
        print(f'Trying "{method}": 8 notches out...')
        try:
            for _ in range(8):
                f2._wheel_once(False, method)
                time.sleep(0.25)
        except Exception as error:
            print(f'  {method} failed to run: {error!r}')
            continue
        answer = input('  Did the game zoom OUT? [y/n] ').strip().lower()
        if answer.startswith('y'):
            with open(f2.WHEEL_FILE, 'w', encoding='utf-8') as f:
                f.write(method)
            print(f'Saved: "{method}" in {f2.WHEEL_FILE}. Zooming back in 8 notches with it...')
            f2.focus_game()
            f2.human_move(410, 330)
            f2.wheel(8, method)
            print('Now try:  python camera_test.py 18')
            return
    print('None of them zoomed. In the game settings, check "Scroll wheel can change zoom distance"\n'
          '(Settings > Controls) is on, and that zooming with your own mouse works, then tell Claude.')


if __name__ == '__main__':
    main()
