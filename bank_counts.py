"""
Read how many of each item are left in the bank, off the numbers on the stacks.

    python bank_counts.py             # what does it read on the screen right now? (bank open)
    python bank_counts.py shot.png    # ...or on a full-screen screenshot

The game draws these numbers with a fixed pixel font at a fixed place, so they are compared
pixel by pixel with name_fonts.json, like the account names in name_reader.py. Anything that
doesn't fit exactly (something in front of it, another window size) is not reported at all.
Yellow is an exact number, white is thousands ("176K") and green is millions ("58M"), both
rounded down by the game. A lone item has no number, so it can't be read either.
"""
import sys

import cv2
import numpy as np

from name_reader import font

# Measured on the bank screenshots, relative to bank_spots (which is 5px inside each slot)
TEXT_LEFT, TEXT_TOP = -4, -5
TEXT_WIDTH, TEXT_HEIGHT = 40, 8
# The mouse pointer or its tooltip could hide the last digits, which would still leave a
# number: don't read while it is this close (left, top, right on the screen, and below the slots).
POINTER_AREA = (60, 40, 570, 87)


def _digits(ink):
    """The characters in ink, starting exactly at its left edge, or None if any pixel is off."""
    letters = font('stack')
    text, x, width = '', 0, ink.shape[1]
    while x < width and ink[:, x:].any():
        for c, g in letters.items():
            w = g.shape[1]
            if (x + w < width and (ink[:, x:x + w] == g).all() and not ink[:, x + w].any()):
                text += c
                x += w + 1
                x += not ink[:, x:x + 1].any()      # the gap is 1 or 2 wide
                break
        else:
            return None
    return text or None


def read_count(crop):
    """(count, rounded) from the text area of one bank or inventory slot (RGB array), or None. An emptied
    slot shows a dimmed 0."""
    r, g, b = (crop[..., i].astype(int) for i in range(3))
    yellow = (r > 240) & (g > 240) & (b < 20)
    white = (r > 240) & (g > 240) & (b > 240)
    green = (r < 20) & (g > 240) & (abs(b - 128) < 20)
    # In the inventory, the top line of the number was once a little paler (255, 255, 60)
    pale = (r > 240) & (g > 240) & (b < 90)
    if _digits(yellow) is None:
        yellow = pale
    for ink, unit, worth in ((yellow, '', 1), (white, 'K', 1000), (green, 'M', 1_000_000)):
        text = _digits(ink)
        if text:
            number = text[:len(text) - len(unit)]
            if text.endswith(unit) and number.isdigit() and (number[0] != '0'):
                return int(number) * worth, bool(unit)
            return None
    dimmed = (abs(r - g) < 20) & (r > 130) & (r < 200) & (b < 60)
    return (0, False) if _digits(dimmed) == '0' else None


def text_box(spot):
    """Where the number of a bank slot is: (left, top, right, bottom). spot: from bank_spots."""
    left, top = spot[0] + TEXT_LEFT, spot[2] + TEXT_TOP
    return left, top, left + TEXT_WIDTH, top + TEXT_HEIGHT


def read_slots(slots, spots):
    """{slot: (count, rounded) or None}, bank open. Only looks, never moves the mouse."""
    import pyautogui
    x, y = pyautogui.position()
    left, top, right, below = POINTER_AREA
    if left <= x <= right and top <= y <= max(spots[slot][3] for slot in slots) + below:
        return {slot: None for slot in slots}
    boxes = {slot: text_box(spots[slot]) for slot in slots}
    left, top = min(b[0] for b in boxes.values()), min(b[1] for b in boxes.values())
    right, bottom = max(b[2] for b in boxes.values()), max(b[3] for b in boxes.values())
    shot = np.array(pyautogui.screenshot(region=(left, top, right - left, bottom - top)).convert('RGB'))
    return {slot: read_count(shot[b[1] - top:b[3] - top, b[0] - left:b[2] - left])
            for slot, b in boxes.items()}


def main():
    if len(sys.argv) > 1:
        shot = cv2.cvtColor(cv2.imread(sys.argv[1]), cv2.COLOR_BGR2RGB)
    else:
        import pyautogui
        shot = np.array(pyautogui.screenshot().convert('RGB'))
    for slot in range(16):                  # the first two rows
        spot = (127 + 48 * (slot % 8), 152 + 48 * (slot % 8), 112 + 36 * (slot // 8), 133 + 36 * (slot // 8))
        left, top, right, bottom = text_box(spot)
        found = read_count(shot[top:bottom, left:right])
        print(f'Bank slot {slot}:', 'no number' if found is None
              else f"{found[0]:,}" + (' or a bit more (rounded)' if found[1] else ''))


if __name__ == '__main__':
    main()
