"""
Measure the safe gaps between items, so misclicks can land between items without
ever grabbing one. It never clicks: it only moves the mouse and watches the hover
text in the top-left of the game view ("Use Jug", "Withdraw-1 ...", "Deposit inventory").
Where that text disappears, the mouse is over a gap.

How to run:
  1. Stand at the bank with a FULL inventory (28 items, any items).
  2. Open the bank, with at least 5 items in the first row of the current tab.
  3. Run:  python calibrate_gaps.py   and don't touch the mouse for ~30 seconds.
It prints the values to paste into functions2.py and saves calibration.png.
"""
import time

import cv2
import numpy as np
import pyautogui

import functions2 as f2

# Where the hover text appears (top-left of the game view). Kept left of x=185 so the
# remote-desktop bar at the top of the screen isn't included.
TEXT_REGION = (14, 28, 185, 54)        # left, top, right, bottom
SETTLE = 0.09                          # seconds for the game to redraw after each move


def grab_text_area():
    left, top, right, bottom = TEXT_REGION
    shot = pyautogui.screenshot(region=(left, top, right - left, bottom - top))
    return cv2.cvtColor(np.array(shot), cv2.COLOR_RGB2BGR)


def text_pixels(img):
    """Count bright text pixels (white/yellow/orange/cyan hover text)."""
    b, g, r = img[..., 0].astype(int), img[..., 1].astype(int), img[..., 2].astype(int)
    bright = ((r > 200) & (g > 200)) | ((r > 200) & (g > 120) & (b < 60)) | ((g > 200) & (b > 200))
    return int(bright.sum())


def hover_has_text(x, y, baseline):
    pyautogui.moveTo(x, y, _pause=False)
    time.sleep(SETTLE)
    return text_pixels(grab_text_area()) > baseline + 12


def sweep(xs, y, baseline):
    return [(x, hover_has_text(x, y, baseline)) for x in xs]


def empty_runs(results):
    """Runs of x with no hover text, as (start, end)."""
    runs, start = [], None
    for x, has_text in results:
        if not has_text and start is None:
            start = x
        if has_text and start is not None:
            runs.append((start, x - 1))
            start = None
    if start is not None:
        runs.append((start, results[-1][0]))
    return runs


def inner_gaps(runs, lo, hi):
    """Gaps that sit between two items (not the empty margin at either end)."""
    return [(a, b) for a, b in runs if a > lo and b < hi]


def main():
    pyautogui.FAILSAFE = True
    print('Calibrating... do not touch the mouse.')

    # Baseline: hover the empty stone at the top-left corner of the inventory panel
    pyautogui.moveTo(630, 478, _pause=False)
    time.sleep(0.3)
    baseline = text_pixels(grab_text_area())

    # Sanity check: hovering an inventory item must show hover text
    cx = sum(f2.inventory_spots[0][:2]) / 2
    cy = sum(f2.inventory_spots[0][2:]) / 2
    if not hover_has_text(cx, cy, baseline):
        cv2.imwrite('calibration_textarea.png', grab_text_area())
        print('Could not see hover text when pointing at inventory slot 1.')
        print('Check TEXT_REGION at the top of this file; calibration_textarea.png shows what was captured.')
        return

    results = {}
    report = []

    # Inventory: sweep across rows 1 and 4 (both should agree)
    inv_gaps = []
    for row in (0, 3):
        y = sum(f2.inventory_spots[row * 4][2:]) / 2
        r = sweep(range(630, 812), y, baseline)
        gaps = inner_gaps(empty_runs(r), 630, 811)
        inv_gaps.append(gaps)
        results[f'inv row {row + 1}'] = (y, r)
        report.append(f'Inventory row {row + 1}: gaps {gaps}')

    bank_open = bool(f2.icon_check())
    bank_gaps = []
    dep = None
    if bank_open:
        y = sum(f2.bank_spots[0][2:]) / 2
        r = sweep(range(112, 400), y, baseline)
        bank_gaps = inner_gaps(empty_runs(r), 112, 399)
        results['bank row 1'] = (y, r)
        report.append(f'Bank row 1: gaps {bank_gaps}')

        # Deposit-inventory button: find its bottom edge at its centre column
        x1, x2, y1, y2 = f2.special_spots['empty']
        dx = (x1 + x2) / 2
        col = [(yy, hover_has_text(dx, yy, baseline)) for yy in range(600, 662)]
        on = [yy for yy, t in col if t]
        if on:
            bottom = max(yy for yy in on if yy >= y1)
            below = [yy for yy, t in col if yy > bottom and not t]
            if len(below) >= 4:
                dep = (bottom + 2, min(bottom + 6, below[-1]))
        report.append(f'Deposit button: hover text from y={min(on) if on else "?"} '
                      f'to {max(on) if on else "?"}')
    else:
        report.append('Bank was not open, so bank gaps and the deposit zone were skipped.')

    pyautogui.moveTo(630, 478, _pause=False)
    print('\n'.join(report))

    # Turn the measurements into settings (gap centres, only gaps at least 4px wide)
    def centres(gaps):
        return [round((a + b) / 2, 1) for a, b in gaps if b - a + 1 >= 4]

    inv_a, inv_b = (centres(g) for g in inv_gaps)
    print()
    if len(inv_a) == 3 and len(inv_b) == 3 and all(abs(p - q) <= 1.5 for p, q in zip(inv_a, inv_b)):
        inv = [round((p + q) / 2, 1) for p, q in zip(inv_a, inv_b)]
        print(f'INV_GAP_X = {inv}')
    else:
        print('# Inventory gaps were not consistent between rows; INV_GAP_X not suggested.')
        print(f'#   row 1: {inv_a}   row 4: {inv_b}')
    if bank_open:
        bank = centres(bank_gaps)
        if len(bank) >= 3:
            print(f'BANK_GAP_X = {bank}')
        else:
            print(f'# Bank gaps unclear ({bank}); BANK_GAP_X not suggested.')
        if dep:
            x1, x2, _, _ = f2.special_spots['empty']
            print(f'DEPOSIT_MISS_ZONE = ({x1 - 4}, {x2 + 14}, {dep[0]}, {dep[1]})')
        else:
            print('# Deposit miss zone unclear; DEPOSIT_MISS_ZONE not suggested.')

    # Picture of what was measured
    shot = cv2.cvtColor(np.array(pyautogui.screenshot(region=(0, 0, 865, 830))), cv2.COLOR_RGB2BGR)
    for name, (y, r) in results.items():
        for x, has_text in r:
            shot[int(y), x] = (0, 255, 0) if has_text else (0, 0, 255)
    cv2.imwrite('calibration.png', shot)
    print('\nSaved calibration.png (green = over an item, red = gap). Paste the lines above into functions2.py.')


if __name__ == '__main__':
    main()