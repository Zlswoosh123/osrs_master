"""
Measure the game's real click areas: inventory slots, the first bank row, and the
deposit-inventory button, plus the gaps between them. Prints ready-to-paste lines
for functions2.py (spot tables and misclick zones).

It never clicks. It moves the mouse a pixel at a time and watches the hover text in
the top-left of the game view ("Use Jug", "Withdraw-1 ...", "Deposit inventory").
Text = over something clickable; no text = gap.

How to run:
  1. Stand at the bank with a FULL inventory (28 items, any items).
  2. Open the bank, on a tab with at least 5 items in its first row.
  3. Run:  python calibrate_gaps.py   and don't touch the mouse (about 2-3 minutes).
     Or:   python calibrate_gaps.py bank   to measure only the bank row (about 1 minute).
It saves calibration.png showing everything it measured.
"""
import sys
import time

import cv2
import numpy as np
import pyautogui

import functions2 as f2

# Where the hover text appears (top-left of the game view). Kept left of x=185 so the
# remote-desktop bar at the top of the screen isn't included.
TEXT_REGION = (14, 28, 185, 54)        # left, top, right, bottom
SETTLE = 0.09                          # seconds for the game to redraw after each move
INSET = 5                              # keep normal clicks this many px inside each edge
BANK_COLUMNS = 8                       # the bank shows 8 items per row
BANK_PITCH = 48                        # px from one bank column to the next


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


def runs(values, flags, want):
    """Runs of consecutive values where flag == want, as (start, end)."""
    out, start, prev = [], None, None
    for v, f in zip(values, flags):
        if f == want and start is None:
            start = v
        if f != want and start is not None:
            out.append((start, prev))
            start = None
        prev = v
    if start is not None:
        out.append((start, prev))
    return out


def slot_runs(found, lo=28, hi=40):
    """Keep only runs the size of a real slot; drops other hoverable bits (tabs, edges)."""
    return [(a, b) for a, b in found if lo <= b - a + 1 <= hi]


def bank_row_runs(found):
    """Slot-sized runs that follow the bank's 48px column spacing, starting from the first."""
    found = slot_runs(found)
    for i, first in enumerate(found):
        row = [first]
        for nxt in found[i + 1:]:
            if abs(nxt[0] - row[-1][0] - BANK_PITCH) <= 2:
                row.append(nxt)
        if len(row) >= 5:
            return row
    return []


def sweep_x(x_from, x_to, y, baseline, log):
    xs = list(range(x_from, x_to + 1))
    flags = [hover_has_text(x, y, baseline) for x in xs]
    log.append(('h', y, xs, flags))
    return xs, flags


def sweep_y(y_from, y_to, x, baseline, log):
    ys = list(range(y_from, y_to + 1))
    flags = [hover_has_text(x, y, baseline) for y in ys]
    log.append(('v', x, ys, flags))
    return ys, flags


def main():
    pyautogui.FAILSAFE = True
    bank_only = len(sys.argv) > 1 and sys.argv[1].lower() == 'bank'
    print('Calibrating' + (' the bank row' if bank_only else '') + '... do not touch the mouse.')
    log = []

    # Baseline: hover the empty stone at the top-left corner of the inventory panel
    pyautogui.moveTo(630, 478, _pause=False)
    time.sleep(0.3)
    baseline = text_pixels(grab_text_area())

    probe = f2.bank_spots[0] if bank_only else f2.inventory_spots[0]
    if not f2.icon_check():
        print('Open the bank first, then run this again.')
        return
    if not hover_has_text(sum(probe[:2]) / 2, sum(probe[2:]) / 2, baseline):
        cv2.imwrite('calibration_textarea.png', grab_text_area())
        print('Could not see hover text when pointing at ' + ('bank slot 1.' if bank_only else 'inventory slot 1.'))
        print('Check TEXT_REGION at the top of this file; calibration_textarea.png shows what was captured.')
        return
    if bank_only:
        inv_cols = inv_rows = None
    else:
        # ---------------- inventory: columns (two rows must agree) and rows
        col_sets = []
        for row in (0, 3):
            y = sum(f2.inventory_spots[row * 4][2:]) / 2
            xs, flags = sweep_x(630, 811, y, baseline, log)
            col_sets.append(slot_runs(runs(xs, flags, True)))
        if len(col_sets[0]) != 4 or col_sets[0] != col_sets[1]:
            print(f'Inventory columns unclear: {col_sets}. Is the inventory full?')
            return
        inv_cols = col_sets[0]
        ys, flags = sweep_y(470, 745, (inv_cols[0][0] + inv_cols[0][1]) / 2, baseline, log)
        inv_rows = slot_runs(runs(ys, flags, True), 26, 36)
        if len(inv_rows) != 7:
            print(f'Inventory rows unclear: {inv_rows}. Is the inventory full?')
            return

    # ---------------- bank: first row columns and height
    bank0 = f2.bank_spots[0]
    by = sum(bank0[2:]) / 2
    xs, flags = sweep_x(100, 400, by, baseline, log)
    found = runs(xs, flags, True)
    bank_cols = bank_row_runs(found)
    if len(bank_cols) < 5:
        print(f'Bank row unclear: {found}. Use a tab with at least 5 items in the first row.')
        return
    ys, flags = sweep_y(85, 160, (bank_cols[0][0] + bank_cols[0][1]) / 2, baseline, log)
    bank_rows = [r for r in slot_runs(runs(ys, flags, True), 26, 36) if r[0] <= by <= r[1]]
    if not bank_rows:
        print('Bank slot height unclear.')
        return
    bank_top, bank_bottom = bank_rows[0]

    # ---------------- deposit-inventory button
    dep = f2.special_spots['empty']
    dx, dy = sum(dep[:2]) / 2, sum(dep[2:]) / 2
    ys, flags = sweep_y(585, 665, dx, baseline, log)
    dep_rows = [r for r in runs(ys, flags, True) if r[0] <= dy <= r[1]]
    xs, flags = sweep_x(420, 560, dy, baseline, log)
    dep_cols = [r for r in runs(xs, flags, True) if r[0] <= dx <= r[1]]
    if not dep_rows or not dep_cols:
        print('Deposit button unclear: is the bank open?')
        return
    (d_top, d_bottom), (d_left, d_right) = dep_rows[0], dep_cols[0]

    pyautogui.moveTo(630, 478, _pause=False)

    # ---------------- turn measurements into settings
    def inset(x1, x2, y1, y2):
        return (x1 + INSET, x2 - INSET, y1 + INSET, y2 - INSET)

    inv_spots = [inset(c[0], c[1], r[0], r[1]) for r in inv_rows for c in inv_cols] if inv_cols else []
    bank_spots = [inset(c[0], c[1], bank_top, bank_bottom) for c in bank_cols[:len(f2.bank_spots)]]
    inv_gaps = [round((a[1] + b[0]) / 2, 1) for a, b in zip(inv_cols, inv_cols[1:])] if inv_cols else []
    bank_gaps = [round((a[1] + b[0]) / 2, 1) for a, b in zip(bank_cols, bank_cols[1:])][:len(f2.bank_spots)]

    # Miss zones for deposit-all: just below the button, and just above it but only in
    # the empty strip right of the last bank column (no item can ever be there).
    below = (d_left + 2, d_right - 2, d_bottom + 2, d_bottom + 5)
    last_col_right = bank_cols[0][0] + BANK_PITCH * (BANK_COLUMNS - 1) + (bank_cols[0][1] - bank_cols[0][0])
    above_left = max(d_left + 2, last_col_right + 4)
    above = (above_left, d_right - 2, d_top - 5, d_top - 2)

    print('\nMeasured:')
    if inv_cols:
        print(f'  inventory columns {inv_cols}')
        print(f'  inventory rows    {inv_rows}')
    print(f'  bank columns      {bank_cols}, slot height y={bank_top}-{bank_bottom}')
    print(f'  deposit button    x={d_left}-{d_right}, y={d_top}-{d_bottom}')

    print('\n# ---- paste into functions2.py (replace the existing lines) ----')
    if inv_spots:
        print('inventory_spots = [')
        for i, s in enumerate(inv_spots, start=1):
            print(f'    {s},  # Spot {i}')
        print(']')
    print('bank_spots = [')
    for i, s in enumerate(bank_spots, start=1):
        print(f'    {s},  # Spot {i}')
    print(']')
    print(f"# in special_spots:   'empty': {inset(d_left, d_right, d_top, d_bottom)},")
    if inv_gaps:
        print(f'INV_GAP_X = {inv_gaps}')
    print(f'BANK_GAP_X = {bank_gaps}')
    print(f'DEPOSIT_MISS_ZONES = [{below}, {above}]   # below, above')
    if above_left > d_right - 4:
        print('# (no room for the above zone: the bank grid reaches over the button; use only the first zone)')

    # ---------------- picture
    shot = cv2.cvtColor(np.array(pyautogui.screenshot(region=(0, 0, 865, 830))), cv2.COLOR_RGB2BGR)
    for kind, fixed, values, flags in log:
        for v, f in zip(values, flags):
            px, py = (v, int(fixed)) if kind == 'h' else (int(fixed), v)
            shot[py, px] = (0, 255, 0) if f else (0, 0, 255)
    for x1, x2, y1, y2 in inv_spots + bank_spots + [inset(d_left, d_right, d_top, d_bottom)]:
        cv2.rectangle(shot, (int(x1), int(y1)), (int(x2), int(y2)), (255, 255, 0), 1)
    for x1, x2, y1, y2 in (below, above):
        cv2.rectangle(shot, (int(x1), int(y1)), (int(x2), int(y2)), (0, 0, 255), -1)
    cv2.imwrite('calibration.png', shot)
    print('\nSaved calibration.png: cyan = new click boxes, red = misclick zones, '
          'green/red dots = where the sweep found items/gaps.')


if __name__ == '__main__':
    main()
