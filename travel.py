"""
Getting the account from the bank to an activity's spot and back. For now it asks you to walk
in a popup; the script can't walk by itself yet.
"""
import time

import functions2 as f2
from activity import Stop

ARRIVE_CHECK = 6        # seconds to look for the place's highlight before asking (again)
ANSWER_WITHIN = 15      # minutes a popup waits for you: nobody may be there (overnight, rotation)


class NobodyAnswered(Stop):
    """The popup timed out: you're not there to walk."""


def ask_you(text, title, what, done):
    """Pop up and wait for you: 'Resume' or 'Stop'. what: for the log. Returns (choice, seconds
    waited). No answer for ANSWER_WITHIN minutes: 'Resume' if done() says you did it anyway and
    only forgot the popup, else 'Timeout'."""
    import pyautogui
    f2.log_event(f'{what}_wait')
    try:
        import winsound
        winsound.MessageBeep()
    except Exception:
        pass
    started = time.time()
    choice = pyautogui.confirm(text=text, title=title, buttons=['Resume', 'Stop'],
                               timeout=ANSWER_WITHIN * 60 * 1000)
    if choice == 'Timeout' and f2.wait_for(done, timeout=3, poll=(0.4, 0.8)):
        choice = 'Resume'
    waited = time.time() - started
    f2.PROGRESS.was_away(waited)
    f2.log_event(f'{what}_done', round(waited), str(choice))
    return choice, waited


def popup_stop(choice, name):
    """Why the run ends when a popup's answer wasn't Resume."""
    if choice == 'Timeout':
        return f'nobody answered the {name} popup for {ANSWER_WITHIN} min'
    return f'stopped at the {name} popup'


def go(there, place, highlight):
    """Be at `place`. there(): is its highlight on screen? Returns the seconds spent waiting for
    you, or None if the game logged out."""
    total = 0.0
    hint = ''
    while not f2.wait_for(there, timeout=ARRIVE_CHECK, poll=(0.4, 0.9)):
        if not f2.in_game():
            return None
        if f2.clear_view() and there():              # the hover text covered it
            break
        f2.say(f'Waiting for you to walk to {place} (see the popup)')
        choice, waited = ask_you(f'{hint}Walk to {place}, then:\n- Resume: carry on there\n- Stop: end the run',
                                 'Routine - time to walk', 'walk', done=there)
        total += waited
        if choice != 'Resume':
            raise (NobodyAnswered if choice == 'Timeout' else Stop)(popup_stop(choice, 'walking'))
        f2.focus_game()
        f2.hwait(0.8, 0.4, lo=0.3, hi=2.0)
        hint = f"I can't see the {highlight} highlight there yet.\n\n"
    return total


def leave_bank():
    """Close the bank if it's open. With it open, inventory clicks would deposit things."""
    if not f2.bank_is_open():
        return True
    f2.close_bank()
    if f2.wait_for(lambda: not f2.bank_is_open(), timeout=2.5, poll=(0.3, 0.5)):
        return True
    f2.focus_game()
    f2.say('Bank still open - pressing Escape')
    f2.pyautogui.press('escape')
    return f2.wait_for(lambda: not f2.bank_is_open(), timeout=2.5, poll=(0.3, 0.5))
