"""
"End run" on the dashboard: ends the script that rotate.py is running on this VM.

rotate.py makes the file below; the script (functions2 calls watch()) sees it within a second and
is interrupted the way Ctrl+C does it, whatever it is waiting for. So it still finishes its log
and logs out, and rotate.py goes on with the next account.
"""
import os
import signal
import threading
import time

FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'end_run_request')
TEXT = 'ended from the dashboard'
BY_HAND = 'stopped by you (Ctrl+C)'
AGAIN = 5                       # seconds; a settings or question window can swallow an interrupt
_asked = False
_stopping = threading.Event()   # the script is on its way out already


# ------------------------------------------------------------------ rotate.py's side
def request():
    """Raises OSError."""
    with open(FILE, 'w'):
        pass


def clear():
    try:
        os.remove(FILE)
    except FileNotFoundError:
        pass


# ------------------------------------------------------------------ the script's side
def watch():
    """Call once when a script starts. Does nothing for a script you started by hand."""
    if os.environ.get('OSRS_ROTATION') == '1':
        threading.Thread(target=_loop, daemon=True).start()


def _loop():
    global _asked
    while not _stopping.wait(0.5):
        if os.path.exists(FILE):
            if not _asked:
                print(f"[{time.strftime('%H:%M:%S')}] End run pressed on the dashboard", flush=True)
            _asked = True
            signal.raise_signal(signal.SIGINT)      # wakes the main thread even from a sleep on Windows
            _stopping.wait(AGAIN)


def stopping():
    """The script is ending: don't interrupt its last steps (logging out, the log)."""
    _stopping.set()


def reason():
    """Why there was a KeyboardInterrupt."""
    return TEXT if _asked else BY_HAND
