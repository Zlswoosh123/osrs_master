"""
Record how YOU use the mouse and a few keys while playing, so the scripts can be tuned
to match you. Run it, play normally by hand for 20-30 minutes, then press F12 to stop.

What it records (to recordings/me_<date>.csv):
  - mouse position (sampled up to ~250 times a second), button presses/releases, scrolls
  - presses/releases of: space, escape, enter and the number keys 1-9
  - every other key is recorded only as "other", never which key it was,
    so nothing you type (chat, passwords) is ever saved

Run it on the same computer the game runs on (inside the VM).
Needs pynput:   pip install pynput
Afterwards:     python analyze_recording.py
"""
import csv
import os
import queue
import threading
import time

from pynput import keyboard, mouse

STOP_KEY = keyboard.Key.f12
MOVE_MIN_INTERVAL = 0.004                    # seconds between recorded move samples
NAMED_KEYS = {keyboard.Key.space: 'space', keyboard.Key.esc: 'escape',
              keyboard.Key.enter: 'enter'}

os.makedirs('recordings', exist_ok=True)
PATH = os.path.join('recordings', f"me_{time.strftime('%Y-%m-%d_%H%M%S')}.csv")

rows = queue.Queue()
t0 = time.perf_counter()
last_move = [0.0]
counts = {'clicks': 0, 'keys': 0}
stop = threading.Event()


def now():
    return round(time.perf_counter() - t0, 4)


def key_name(key):
    if key in NAMED_KEYS:
        return NAMED_KEYS[key]
    char = getattr(key, 'char', None)
    if char is not None and char in '123456789':
        return char
    return 'other'


def on_move(x, y):
    t = time.perf_counter()
    if t - last_move[0] >= MOVE_MIN_INTERVAL:
        last_move[0] = t
        rows.put((now(), 'move', x, y, ''))


def on_click(x, y, button, pressed):
    rows.put((now(), 'down' if pressed else 'up', x, y, button.name))
    if pressed:
        counts['clicks'] += 1


def on_scroll(x, y, dx, dy):
    rows.put((now(), 'scroll', x, y, dy))


def on_press(key):
    if key == STOP_KEY:
        stop.set()
        return False
    rows.put((now(), 'key_down', '', '', key_name(key)))
    counts['keys'] += 1


def on_release(key):
    if key != STOP_KEY:
        rows.put((now(), 'key_up', '', '', key_name(key)))


def writer():
    with open(PATH, 'w', newline='', encoding='utf-8') as f:
        w = csv.writer(f)
        w.writerow(['t', 'event', 'x', 'y', 'detail'])
        while not (stop.is_set() and rows.empty()):
            try:
                w.writerow(rows.get(timeout=0.5))
            except queue.Empty:
                f.flush()


def main():
    print(f'Recording to {PATH}')
    print('Play normally. Press F12 to stop (or Ctrl+C here).')
    wt = threading.Thread(target=writer, daemon=True)
    wt.start()
    ml = mouse.Listener(on_move=on_move, on_click=on_click, on_scroll=on_scroll)
    kl = keyboard.Listener(on_press=on_press, on_release=on_release)
    ml.start()
    kl.start()
    try:
        next_status = time.time() + 60
        while not stop.is_set():
            time.sleep(0.5)
            if time.time() >= next_status:
                mins = (time.perf_counter() - t0) / 60
                print(f'  recording... {mins:.0f} min, {counts["clicks"]} clicks, {counts["keys"]} key presses')
                next_status += 60
    except KeyboardInterrupt:
        stop.set()
    ml.stop()
    kl.stop()
    wt.join(timeout=15)                          # let the writer finish
    mins = (time.perf_counter() - t0) / 60
    print(f'Stopped after {mins:.1f} min. Saved {PATH}')
    print('Next: python analyze_recording.py')


if __name__ == '__main__':
    main()