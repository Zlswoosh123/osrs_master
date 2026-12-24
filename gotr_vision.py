"""
Screen reading for Guardians of the Rift (gotr.py). Everything here takes one RGB
screenshot of the client (numpy array, the game window at 0,0, 865x830 - so pixel
positions are screen positions) and returns what it sees. No mouse, no keys: that keeps
it testable on saved screenshots (python gotr_vision.py some_screenshot.png).

What it reads:
  - the top-left GOTR box: Guardian's Power bar, which altars are open (icon matching),
    the altar timer, the huge-remains portal icon and its timer
  - the GOTR Helper box: "Time to start" = between games
  - the Mining plugin box: "Mining" (green) / "NOT mining" (red)
  - highlight outlines in the game view (colour blobs), with the UI boxes masked out
  - NPC Contact / Dark Mage dialogue bits for pouch repair
"""
import glob
import json
import os

import cv2
import numpy as np

HERE = os.path.dirname(os.path.abspath(__file__))
IMG_DIR = os.path.join(HERE, 'images', 'gotr')
ICON_DIR = os.path.join(IMG_DIR, 'icons')
NEW_ICON_DIR = os.path.join(IMG_DIR, 'new_icons')

# ------------------------------------------------------------------ fixed spots (screen)
POWER_BAR_ROW = 71                    # a row of the Guardian's Power bar under the % text
POWER_BAR_X = (22, 181)               # bar left/right
ELEM_ICON = (51, 92, 71, 114)         # inside of the elemental rune icon (left, top, right, bottom)
CATA_ICON = (131, 92, 151, 114)       # inside of the catalytic rune icon
TIMER_AREA = (82, 98, 124, 113)       # "0:15" between the two icons
PORTAL_ICON = (213, 123, 233, 143)    # swirl icon shown while the huge-remains portal is open
PORTAL_TEXT = (180, 154, 270, 169)    # "SW - 0:18" under it
HELPER_LABEL = (248, 39, 335, 53)     # "Time since portal:" / "Time to start:"
MINING_TITLE = (18, 180, 145, 198)    # Mining plugin: "Mining" / "NOT mining"
PLAYER = (411, 430)                   # where your character stands on screen (camera follows)

# Where highlights are searched, and the UI boxes cut out of it (left, top, right, bottom)
VIEW = (0, 30, 822, 830)
EXCLUDE = [
    (15, 50, 268, 174),     # GOTR box: power bar, rune icons, energy, portal icon/timer
    (244, 32, 378, 92),     # GOTR Helper box (green "Potential" text)
    (14, 174, 150, 234),    # Mining plugin box (red "NOT mining")
    (472, 30, 606, 68),     # XP tracker
    (604, 30, 822, 242),    # minimap and orbs
    (616, 466, 822, 830),   # inventory and tab buttons
    (8, 650, 534, 830),     # chatbox
]

# NPC Contact / pouch repair (screen)
MAGIC_TAB_SPOT = (792, 818, 750, 775)        # spellbook tab button (x1, x2, y1, y2)
NPC_CONTACT_SPOT = (632, 648, 514, 530)      # NPC Contact in the Lunar spellbook
NPC_CONTACT_AREA = (622, 504, 658, 540)      # around it, for the icon check
CHAT_AREA = (12, 655, 528, 792)              # dialogue box

# Rune levels / quest needs / cell tier (wiki: Guardians of the Rift/Strategies)
RUNES = {
    #  name      kind          level  quest                       tier
    'air':    ('elemental',  1,  None,                       1),
    'water':  ('elemental',  5,  None,                       2),
    'earth':  ('elemental',  9,  None,                       3),
    'fire':   ('elemental', 14,  None,                       4),
    'mind':   ('catalytic',  2,  None,                       1),
    'body':   ('catalytic', 20,  None,                       1),
    'cosmic': ('catalytic', 27,  'lost_city',                2),
    'chaos':  ('catalytic', 35,  None,                       2),
    'nature': ('catalytic', 44,  None,                       3),
    'law':    ('catalytic', 54,  'troll_stronghold',         3),
    'death':  ('catalytic', 65,  'mournings_end_2',          4),
    'blood':  ('catalytic', 77,  'sins_of_the_father',       4),
}
TIER_NAMES = {1: 'weak', 2: 'medium', 3: 'strong', 4: 'overcharged'}


# ------------------------------------------------------------------ helpers
def load_rgb(path):
    img = cv2.imread(path, cv2.IMREAD_COLOR)
    return None if img is None else cv2.cvtColor(img, cv2.COLOR_BGR2RGB)


def crop(img, box):
    l, t, r, b = box
    return img[t:b, l:r]


# ------------------------------------------------------------------ power bar
def power(img):
    """(percent 0-100, won) from the Guardian's Power bar. won = the bar turned cyan (100%)."""
    row = img[POWER_BAR_ROW, POWER_BAR_X[0]:POWER_BAR_X[1]].astype(int)
    r, g, b = row[:, 0], row[:, 1], row[:, 2]
    yellow = (r > 180) & (g > 150) & (b < 100)
    cyan = (b > 180) & (g > 180) & (r < 120)
    width = POWER_BAR_X[1] - POWER_BAR_X[0]
    if cyan.sum() > width * 0.8:
        return 100, True
    return round(100 * yellow.sum() / width), False


# ------------------------------------------------------------------ altar icons
_ICONS = {}


def _icons():
    if not _ICONS:
        for path in glob.glob(os.path.join(ICON_DIR, '*.png')):
            name = os.path.splitext(os.path.basename(path))[0]
            icon = load_rgb(path)
            if icon is not None:
                _ICONS[name] = icon.astype(int)
    return _ICONS


def match_icon(img, box, save_new=True):
    """Name of the rune icon in box ('fire', 'law'...), 'inactive' for the grey
    not-open-yet icons, or 'unknown' (saved to images/gotr/new_icons/ so you can name it)."""
    patch = crop(img, box).astype(int)
    best, best_diff = None, 1e9
    for name, icon in _icons().items():
        if icon.shape != patch.shape:
            continue
        diff = np.abs(icon - patch).mean()
        if diff < best_diff:
            best, best_diff = name, diff
    if best is not None and best_diff < 8:
        return best.split('_')[0]            # 'inactive_elemental' -> 'inactive'
    if save_new:
        os.makedirs(NEW_ICON_DIR, exist_ok=True)
        key = int(np.abs(patch).sum()) % 100000
        path = os.path.join(NEW_ICON_DIR, f'icon_{key}.png')
        if not os.path.exists(path):
            cv2.imwrite(path, cv2.cvtColor(patch.astype(np.uint8), cv2.COLOR_RGB2BGR))
    return 'unknown'


def altars(img, save_new=True):
    """(elemental, catalytic) icon names."""
    return match_icon(img, ELEM_ICON, save_new), match_icon(img, CATA_ICON, save_new)


# ------------------------------------------------------------------ small-font digits
_GLYPHS = {}


def _glyphs():
    if not _GLYPHS:
        try:
            with open(os.path.join(IMG_DIR, 'glyphs.json'), encoding='utf-8') as f:
                _GLYPHS.update(json.load(f))
        except OSError:
            pass
    return _GLYPHS


def glyph_key(mask):
    return '/'.join(''.join('1' if v else '0' for v in row) for row in mask)


def segment(img, box, thresh=180):
    """Split white text in box into glyph masks (left to right). Rows are trimmed to the
    text's own top/bottom so the same character always gives the same mask."""
    patch = crop(img, box)
    white = patch.min(axis=2) > thresh
    cols = np.where(white.any(axis=0))[0]
    if cols.size == 0:
        return []
    rows = np.where(white.any(axis=1))[0]
    top, bottom = rows.min(), rows.max() + 1
    groups, start = [], cols[0]
    for a, b in zip(cols, cols[1:]):
        if b != a + 1:
            groups.append((start, a + 1))
            start = b
    groups.append((start, cols[-1] + 1))
    return [white[top:bottom, a:b] for a, b in groups]


def read_glyph(mask):
    key = glyph_key(mask)
    glyphs = _glyphs()
    if key in glyphs:
        return glyphs[key]
    h, w = mask.shape
    if mask.sum() < 2:
        return ''                          # a stray pixel from the scene behind the text
    if w == 1 and mask.sum() == 2:
        return ':'
    if mask.any(axis=1).sum() == 1:
        return '-'
    # 3 and 7 weren't in the screenshots the font was learned from: 7 has a single
    # column at the bottom, 3 a curve
    if 3 <= w <= 6:
        return '7' if mask[-2:].sum() <= 2 else '3'
    return '?'


def read_text(img, box):
    return ''.join(read_glyph(g) for g in segment(img, box))


def _secs(text):
    """'1:10' -> 70 from the end of a string like 'SW - 0:18'. None if unreadable."""
    if ':' not in text:
        return None
    left, right = text.rsplit(':', 1)
    mins = left[-1:]                       # timers here stay under 10 minutes
    secs = right[:2]
    if not mins.isdigit() or len(secs) != 2 or not secs.isdigit():
        return None
    return int(mins) * 60 + int(secs)


def altar_timer(img):
    """Seconds on the altar timer (until the next switch, or until the first altars open),
    or None when no timer shows (between games)."""
    return _secs(read_text(img, TIMER_AREA))


# ------------------------------------------------------------------ portal
_PORTAL = {}


def portal(img):
    """(open, seconds left or None) for the huge-remains portal."""
    if 'icon' not in _PORTAL:
        _PORTAL['icon'] = load_rgb(os.path.join(IMG_DIR, 'portal_icon.png'))
    icon = _PORTAL['icon']
    if icon is None:
        return False, None
    diff = np.abs(crop(img, PORTAL_ICON).astype(int) - icon.astype(int)).mean()
    if diff > 20:
        return False, None
    return True, _secs(read_text(img, PORTAL_TEXT))


# ------------------------------------------------------------------ helper / mining boxes
_LABEL = {}


def between_games(img):
    """The GOTR Helper box says "Time to start:" (between games) instead of
    "Time since portal:"."""
    if 'mask' not in _LABEL:
        ref = load_rgb(os.path.join(IMG_DIR, 'label_time_to_start.png'))
        _LABEL['mask'] = None if ref is None else ref.min(axis=2) > 180
    ref = _LABEL['mask']
    if ref is None:
        return False
    now = crop(img, HELPER_LABEL).min(axis=2) > 180
    both = (ref & now).sum()
    either = (ref | now).sum()
    return either > 0 and both / either > 0.8


def mining_state(img):
    """'yes' (green "Mining"), 'no' (red "NOT mining") or None (box not showing)."""
    patch = crop(img, MINING_TITLE).astype(int)
    r, g, b = patch[..., 0], patch[..., 1], patch[..., 2]
    red = ((r > 200) & (g < 60) & (b < 60)).sum()
    green = ((g > 200) & (r < 60) & (b < 60)).sum()
    if red >= 15 and red > green:
        return 'no'
    if green >= 15:
        return 'yes'
    return None


# ------------------------------------------------------------------ highlights
def color_mask(img, rgb, tol=20):
    """Pixels close to a highlight colour (same HSV test as functions2's colour finder)."""
    hsv = cv2.cvtColor(img, cv2.COLOR_RGB2HSV)
    target = cv2.cvtColor(np.uint8([[list(rgb)]]), cv2.COLOR_RGB2HSV)[0, 0].astype(int)
    h, s, v = target
    s_lo, s_hi = max(0, s - tol), min(255, s + tol)
    v_lo, v_hi = max(0, v - tol), min(255, v + tol)
    hh = hsv[..., 0].astype(int)
    dh = np.minimum(np.abs(hh - h), 180 - np.abs(hh - h))
    return ((dh <= 10) & (hsv[..., 1] >= s_lo) & (hsv[..., 1] <= s_hi)
            & (hsv[..., 2] >= v_lo) & (hsv[..., 2] <= v_hi))


def blobs(img, rgb, min_pixels=12, outlines_only=False):
    """Highlights of one colour in the game view, UI boxes masked out.
    Each blob: dict(cx, cy, box=(x, y, w, h), pixels, fill, dist). Sorted nearest-first
    (distance from your character).
    outlines_only: drop small solid shapes - the GOTR Helper draws rune icons above the
    open guardians in the same green/red as the outlines."""
    l, t, r, b = VIEW
    view = img[t:b, l:r]
    mask = color_mask(view, rgb)
    for el, et, er, eb in EXCLUDE:
        mask[max(0, et - t):max(0, eb - t), max(0, el - l):max(0, er - l)] = False
    raw = mask.astype(np.uint8)
    joined = cv2.dilate(raw, np.ones((5, 5), np.uint8), iterations=1)   # rejoin broken outlines
    n, labels, stats, _ = cv2.connectedComponentsWithStats(joined, connectivity=8)
    out = []
    for i in range(1, n):
        x, y, w, h, _ = stats[i]
        comp = labels == i
        pixels = int((raw.astype(bool) & comp).sum())
        if pixels < min_pixels:
            continue
        fill = pixels / float(max(1, w * h))
        if outlines_only and max(w, h) < 26 and fill > 0.25:
            continue
        ys, xs = np.nonzero(raw.astype(bool) & comp)
        cx, cy = float(xs.mean()) + l, float(ys.mean()) + t
        out.append(dict(cx=cx, cy=cy, box=(int(x + l), int(y + t), int(w), int(h)), pixels=pixels,
                        fill=round(fill, 2),
                        dist=float(np.hypot(cx - PLAYER[0], cy - PLAYER[1]))))
    out.sort(key=lambda d: d['dist'])
    return out


def click_point(img, blob, rng=np.random):
    """A point inside the outlined object: the filled outline, centre-weighted. Small
    highlights (a portal ring) just get their middle."""
    x, y, w, h = blob['box']
    if max(w, h) < 18:
        return blob['cx'] + rng.uniform(-1.5, 1.5), blob['cy'] + rng.uniform(-1.5, 1.5)
    patch = img[y:y + h, x:x + w]
    # Rebuild the outline mask from the blob's own colour, fill it, shrink it a little
    rgb = tuple(int(v) for v in np.median(patch.reshape(-1, 3)[
        (patch.reshape(-1, 3).max(axis=1) > 150)], axis=0)) if (patch.max(axis=2) > 150).any() else None
    filled = np.zeros((h, w), np.uint8)
    if rgb is not None:
        m = color_mask(patch, rgb).astype(np.uint8)
        cnts, _ = cv2.findContours(cv2.dilate(m, np.ones((3, 3), np.uint8)), cv2.RETR_EXTERNAL,
                                   cv2.CHAIN_APPROX_SIMPLE)
        if cnts:
            cv2.drawContours(filled, cnts, -1, 1, thickness=-1)
            inner = cv2.erode(filled, np.ones((7, 7), np.uint8))
            if inner.sum() > 20:
                filled = inner
    if filled.sum() == 0:
        return blob['cx'], blob['cy']
    ys, xs = np.nonzero(filled)
    mx, my = xs.mean(), ys.mean()
    for _ in range(30):
        px = int(round(rng.normal(mx, w / 7)))
        py = int(round(rng.normal(my, h / 7)))
        if 0 <= px < w and 0 <= py < h and filled[py, px]:
            return x + px, y + py
    i = int(np.argmin((xs - mx) ** 2 + (ys - my) ** 2))
    return x + xs[i], y + ys[i]


# ------------------------------------------------------------------ dialogue / spellbook
_TPL = {}


def _template(name):
    if name not in _TPL:
        img = cv2.imread(os.path.join(IMG_DIR, name), cv2.IMREAD_GRAYSCALE)
        _TPL[name] = img
    return _TPL[name]


def find_template(img, name, area, threshold=0.85):
    """(score, (x, y) centre of the best match in screen coords) or (score, None)."""
    tpl = _template(name)
    if tpl is None:
        return 0.0, None
    gray = cv2.cvtColor(np.ascontiguousarray(crop(img, area)), cv2.COLOR_RGB2GRAY)
    if gray.shape[0] < tpl.shape[0] or gray.shape[1] < tpl.shape[1]:
        return 0.0, None
    res = cv2.matchTemplate(gray, tpl, cv2.TM_CCOEFF_NORMED)
    _, score, _, loc = cv2.minMaxLoc(res)
    if score < threshold:
        return float(score), None
    return float(score), (area[0] + loc[0] + tpl.shape[1] / 2, area[1] + loc[1] + tpl.shape[0] / 2)


def spellbook_open(img):
    return find_template(img, 'npc_contact.png', NPC_CONTACT_AREA, 0.9)[1] is not None


def dark_mage_talking(img):
    return find_template(img, 'dark_mage_name.png', CHAT_AREA)[1] is not None


def option_menu(img):
    """A "Select an option" menu is showing."""
    return find_template(img, 'select_option.png', CHAT_AREA)[1] is not None


def repair_option(img):
    """Screen point of "Can you repair my pouches?" in a Select-an-option menu, or None
    (your character saying the same words, with "Click here to continue", doesn't count)."""
    if not option_menu(img):
        return None
    return find_template(img, 'repair_option.png', CHAT_AREA)[1]


# ------------------------------------------------------------------ one look at everything
def read_ui(img):
    """Everything in the top-left boxes, as a dict. phase:
      'lobby'   - between games (Helper box says "Time to start")
      'opening' - rift active, altars not open yet (grey icons + countdown)
      'active'  - altars open (rune icons + timer)
      'ended'   - won (cyan bar) or the game just finished
      'outside' - no GOTR box at all (left the temple, logged out...)"""
    pct, won = power(img)
    timer = altar_timer(img)
    elem, cata = altars(img, save_new=timer is not None)   # only keep new icons from a live game
    portal_open, portal_secs = portal(img)
    lobby = between_games(img)
    if lobby:
        phase = 'lobby'
    elif elem == 'unknown' and cata == 'unknown' and timer is None:
        phase = 'outside'
    elif won:
        phase = 'ended'
    elif elem == 'inactive' and timer is not None:
        phase = 'opening'
    elif timer is not None:
        phase = 'active'
    else:
        phase = 'ended'
    return dict(phase=phase, power=pct, won=won, elemental=elem, catalytic=cata, timer=timer,
                portal=portal_open, portal_secs=portal_secs, mining=mining_state(img))


if __name__ == '__main__':
    import sys
    for path in sys.argv[1:]:
        shot = load_rgb(path)
        print(os.path.basename(path), read_ui(shot))
