"""
Try out the login/logout functions on their own.

    python test_login.py state     # print which screen the game is on (5 times, 1s apart)
    python test_login.py logout    # log out (X above the minimap, then 'Click here to logout')
    python test_login.py login     # log in (Play Now, then CLICK HERE TO PLAY)
    python test_login.py cycle     # log out, wait a few seconds, log back in

Needs these in images/: ingame_wiki.png, logout_button.png, login_play_now.png,
welcome_click_to_play.png
"""
import sys
import time

import functions2 as f2

action = sys.argv[1] if len(sys.argv) > 1 else 'state'

if action == 'state':
    for _ in range(5):
        print('Game state:', f2.game_state())
        time.sleep(1)
elif action == 'logout':
    print('Result:', f2.logout())
elif action == 'login':
    print('Result:', f2.login())
elif action == 'cycle':
    ok = f2.logout()
    print('Logout:', ok)
    if ok:
        time.sleep(5)
        print('Login:', f2.login())
else:
    print(__doc__)