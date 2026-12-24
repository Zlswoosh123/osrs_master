"""Shared helpers for the settings windows (message_box.py, processing_box.py)."""
import json
import random
from tkinter import messagebox


# ------------------------------------------------------------------- parsing
def parse_slots(text, hi=27):
    """'0-3' or '1,2,5' or '0-2,5' -> list of ints, in the order typed, no duplicates.
    The first slot listed is the habit slot. hi=None means no upper limit."""
    slots = []
    for part in text.replace(" ", "").split(","):
        if not part:
            continue
        if "-" in part:
            a, b = part.split("-", 1)
            a, b = int(a), int(b)
            step = 1 if b >= a else -1
            slots.extend(range(a, b + step, step))
        else:
            slots.append(int(part))
    if not slots:
        raise ValueError
    for slot in slots:
        if slot < 0 or (hi is not None and slot > hi):
            raise ValueError
    return list(dict.fromkeys(slots))


def parse_count(text, label):
    """'2000' -> 2000, '1600-2400' -> a random whole number in that range (picked at Start)."""
    text = text.replace(" ", "").replace(",", "")
    try:
        if "-" in text:
            a, b = (int(v) for v in text.split("-", 1))
            lo, hi = min(a, b), max(a, b)
            value = random.randint(lo, hi)
        else:
            lo = value = int(text)
    except ValueError:
        raise ValueError(f"{label} must be a whole number like 2000, or a range like 1600-2400.")
    if lo < 1:
        raise ValueError(f"{label} must be at least 1.")
    return value


def parse_zoom(text):
    """Camera zoom setting: blank = leave the camera alone, "ctrl" = tap Ctrl (RuneLite
    Camera plugin, Control Function = reset zoom), else 0-80 notches out from fully in."""
    text = text.strip()
    if not text:
        return None
    if text.lower() == "ctrl":
        return "ctrl"
    try:
        value = int(text)
    except ValueError:
        raise ValueError("Camera zoom must be ctrl, a whole number of notches (like 18), or blank.")
    if not 0 <= value <= 80:
        raise ValueError("Camera zoom must be between 0 and 80 notches.")
    return value


def parse_hours(text):
    """'3' -> 3.0 (fixed), '1-5.5' -> random value in that range, rounded to 2 decimals."""
    text = text.replace(" ", "")
    if "-" in text:
        a, b = (float(v) for v in text.split("-", 1))
        lo, hi = min(a, b), max(a, b)
        if lo <= 0:
            raise ValueError
        return round(random.uniform(lo, hi), 2)
    value = float(text)
    if value <= 0:
        raise ValueError
    return value


def parse_minutes_range(text, label, max_value=None):
    """'25-70' -> (25.0, 70.0), '8' -> (8.0, 8.0), blank -> None (turned off)."""
    text = text.replace(" ", "")
    if not text:
        return None
    try:
        if "-" in text:
            a, b = (float(v) for v in text.split("-", 1))
            lo, hi = min(a, b), max(a, b)
        else:
            lo = hi = float(text)
    except ValueError:
        raise ValueError(f"{label} must be minutes like 8 or a range like 5-13, or blank for off.")
    if lo <= 0:
        raise ValueError(f"{label} must be greater than 0.")
    if max_value is not None and hi > max_value:
        raise ValueError(f"{label} can't go above {max_value} min (stays under the in-game logout timer).")
    return lo, hi


# ---------------------------------------------------------------- presets I/O
def load_presets(path):
    """Return (presets_dict, last_used_name). Never raises on a bad file."""
    try:
        with open(path, "r", encoding="utf-8") as file:
            data = json.load(file)
        presets = data.get("presets", {})
        last_used = data.get("last_used", "")
        if not isinstance(presets, dict):
            return {}, ""
        return presets, last_used
    except (OSError, ValueError, AttributeError):
        return {}, ""


def save_presets(path, presets, last_used=""):
    try:
        with open(path, "w", encoding="utf-8") as file:
            json.dump({"presets": presets, "last_used": last_used}, file, indent=4)
    except OSError as error:
        messagebox.showerror("Could not save presets", str(error))