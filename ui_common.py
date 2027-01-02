"""Shared helpers for the settings windows (the *_box.py files)."""
import os
import random
import sys
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

import shared_presets


LAST_BANK_SLOT = 47         # 6 rows of 8 (functions2.bank_spots), with the bank scrolled to the top


# ------------------------------------------------------------------- parsing
BANK_TABS = ["Main tab"] + [f"Tab {n}" for n in range(1, 10)]     # as the bank's title bar says it


def parse_bank_tab(text):
    """A name from BANK_TABS -> what functions2.use_bank_tab takes (1 = main tab). Blank -> None:
    stay on the tab that is open at the start."""
    return BANK_TABS.index(text) + 1 if text in BANK_TABS else None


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


def parse_minutes_range(text, label, max_value=None, unit="minutes", example="5-13"):
    """'10-35' -> (10.0, 35.0), '8' -> (8.0, 8.0), blank -> None (turned off)."""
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
        raise ValueError(f"{label} must be {unit} like {example.split('-')[0]} or a range like {example}, "
                         "or blank for off.")
    if lo <= 0:
        raise ValueError(f"{label} must be greater than 0.")
    if max_value is not None and hi > max_value:
        raise ValueError(f"{label} can't go above {max_value} {unit} (stays under the in-game logout timer).")
    return lo, hi


# ------------------------------------------------------------------- started by rotate.py
def cannot_start(why):
    """The preset rotate.py asked for can't be used. End the script; rotate.py and the dashboard say why."""
    print(f"Can't start: {why}", flush=True)
    path = os.environ.get("OSRS_WHY_FILE")
    if path:
        try:
            with open(path, "w", encoding="utf-8") as f:
                f.write(" ".join(why.split()))
        except OSError:
            pass
    sys.exit(2)


# ------------------------------------------------------------------- breaks
MAX_BREAK_MIN = 14        # in-game logout timer is 15 min; breaks stay under it
BREAK_DEFAULTS = {
    "short_break_every": "4-12",        # minutes
    "short_break_length": "20-90",      # seconds
    "long_break_every": "45-100",       # minutes
    "long_break_length": "5-13",        # minutes
}
OLD_LONG_BREAKS = ("10-35", "25-70")    # what "long break every" was filled in with before
OLD_SHORT_LENGTH = "20-150"             # the same for "short break length"
SAVED_SINCE = "break_defaults"          # in presets saved since the short breaks got shorter


def parse_breaks(values):
    """The break boxes of a settings window -> the settings functions2.BreakScheduler takes."""
    breaks = {
        "short_break_every": parse_minutes_range(values["short_break_every"], "Short break every", example="4-12"),
        "short_break_length": parse_minutes_range(values["short_break_length"], "Short break length",
                                                  MAX_BREAK_MIN * 60, "seconds", "20-90"),
        "long_break_every": parse_minutes_range(values["long_break_every"], "Long break every", example="45-100"),
        "long_break_length": parse_minutes_range(values["long_break_length"], "Long break length", MAX_BREAK_MIN),
    }
    for kind in ("short", "long"):
        if (breaks[f"{kind}_break_every"] is None) != (breaks[f"{kind}_break_length"] is None):
            raise ValueError(f"Fill in both {kind} break boxes, or leave both blank to turn them off.")
    return breaks


def add_break_rows(parent, row, form):
    """The two break lines of a settings window, from this grid row on. Takes up two rows."""
    for i, (kind, unit) in enumerate((("short", "s"), ("long", "min"))):
        line = ttk.Frame(parent)            # across the columns, so it doesn't make the window wider
        line.grid(row=row + i, column=0, columnspan=3, sticky="ew", pady=3)
        line.columnconfigure(0, weight=1)
        ttk.Label(line, text=f"{kind.capitalize()} breaks (blank = off):").grid(row=0, column=0, sticky="w")
        for column, (text, key) in enumerate((("every", f"{kind}_break_every"), ("min, for", f"{kind}_break_length"))):
            ttk.Label(line, text=text).grid(row=0, column=1 + 2 * column)
            ttk.Entry(line, textvariable=form[key], width=7).grid(row=0, column=2 + 2 * column, padx=4)
        ttk.Label(line, text=unit, width=4).grid(row=0, column=5)


def add_bank_tab_row(parent, row, var):
    """The bank tab line of a settings window, in this grid row."""
    ttk.Label(parent, text="Bank tab (blank = the one open at the start):").grid(
        row=row, column=0, sticky="w", padx=(0, 16), pady=3)
    ttk.Combobox(parent, textvariable=var, values=[""] + BANK_TABS, state="readonly", width=8).grid(
        row=row, column=1, columnspan=2, sticky="e", pady=3)


def with_new_breaks(preset):
    """An older preset: break times that were at an old default go to today's default. A range
    you picked yourself stays."""
    def was(key, *old):
        return str(preset.get(key)).replace(" ", "") in old

    new = {}
    if "short_break_every" not in preset and was("long_break_every", *OLD_LONG_BREAKS):
        new["long_break_every"] = BREAK_DEFAULTS["long_break_every"]
    if SAVED_SINCE not in preset and was("short_break_length", OLD_SHORT_LENGTH):
        new["short_break_length"] = BREAK_DEFAULTS["short_break_length"]
    return {**preset, **new}


# ------------------------------------------------------------------- presets
class PresetBar:
    """The Presets section of a settings window: pick, save, delete, share with all VMs."""

    def __init__(self, path, title="Presets", name_prompt="Preset name:"):
        self.path, self.title, self.name_prompt = path, title, name_prompt
        self.offline = shared_presets.sync(path)    # None, or why shared presets can't be reached
        self._read()
        if self.offline and self.shared:
            print(f"Shared presets not updated: {self.offline}. Using the copies on this VM.")

    def _read(self):
        data = shared_presets.read_file(self.path)
        self.presets = {name: with_new_breaks(preset) for name, preset in data["presets"].items()}
        self.last_used, self.shared = data["last_used"], data["shared"]

    def build(self, window, make_section, snapshot, apply_values, parse_form):
        """Add the section. The other arguments are the window's own functions."""
        self.window, self.snapshot = window, snapshot
        self.apply_values, self.parse_form = apply_values, parse_form
        self.name = tk.StringVar()
        self.share_ticked = tk.BooleanVar()
        frame = make_section(self.title)
        self.box = ttk.Combobox(frame, textvariable=self.name, state="readonly")
        self.box.grid(row=0, column=0, sticky="ew", padx=(0, 8))
        self.box.bind("<<ComboboxSelected>>", self._selected)
        ttk.Button(frame, text="Save...", command=self._save, width=8).grid(row=0, column=1, padx=(0, 6))
        ttk.Button(frame, text="Delete", command=self._delete, width=8).grid(row=0, column=2)
        self.share_box = ttk.Checkbutton(frame, text="Share with all VMs", variable=self.share_ticked,
                                         command=self._share_clicked)
        self.share_box.grid(row=0, column=3, padx=(10, 0))   # same row: gotr's window fills the screen
        self._refresh("")
        if shared_presets.load(self.path) is None:
            messagebox.showwarning("Presets can't be read", f"{os.path.basename(self.path)} has a mistake in it (a "
                                   "typo?), so no presets are shown. Nothing is lost: Start leaves the file as it is. "
                                   "Saving a preset here puts it aside under another name first.", parent=window)

    def _refresh(self, name):
        """Show what the file holds now, with this preset selected ("" = none)."""
        self._read()
        self.box["values"] = sorted(self.presets, key=str.lower)
        self.name.set(name)
        self.share_ticked.set(name in self.shared)
        self.share_box.config(state="normal" if name in self.presets else "disabled")

    def select_last_used(self):
        if self.last_used in self.presets:
            self._refresh(self.last_used)
            self.apply_values(self.presets[self.last_used])

    def remember_choice(self):
        """Start was pressed: open with this preset next time."""
        if shared_presets.load(self.path) is None:
            return                          # can't be read: leave it for you to repair
        data = shared_presets.read_file(self.path)
        data["last_used"] = self.name.get() if self.name.get() in data["presets"] else ""
        self._try(lambda: shared_presets.write_file(self.path, data))

    def _try(self, action):
        """(True, what it returned), or (False, None) after telling the user what went wrong."""
        try:
            return True, action()
        except shared_presets.Unavailable as error:
            messagebox.showerror("Can't reach the shared presets", f"Nothing was changed: {error}.",
                                 parent=self.window)
        except OSError as error:
            messagebox.showerror("Could not save presets", str(error), parent=self.window)
        return False, None

    def _selected(self, _event=None):
        name = self.name.get()
        self._refresh(name)
        if name in self.presets:
            self.apply_values(self.presets[name])

    def _save(self):
        try:
            self.parse_form()  # don't save a preset that couldn't be run
        except ValueError as error:
            messagebox.showerror("Invalid input", str(error), parent=self.window)
            return
        name = simpledialog.askstring("Save preset", self.name_prompt, initialvalue=self.name.get(),
                                      parent=self.window)
        if name is None or not name.strip():
            return
        name = name.strip()
        self._read()
        where = " It changes on all VMs." if name in self.shared else ""
        if name in self.presets and not messagebox.askyesno(
                "Overwrite preset", f'A preset named "{name}" already exists. Overwrite it?{where}',
                parent=self.window):
            return
        done, problem = self._try(lambda: shared_presets.save(self.path, name, {**self.snapshot(), SAVED_SINCE: "20-90"}))
        if not done:
            return
        self._refresh(name)
        if problem:
            messagebox.showwarning("Saved on this VM only for now",
                                   f"Saved here, but {problem}.\n\nThe other VMs get it once a script "
                                   "opens here while the main PC is on.", parent=self.window)

    def _delete(self):
        name = self.name.get()
        if name not in self.presets:
            return
        where = " from ALL VMs" if name in self.shared else ""
        if not messagebox.askyesno("Delete preset", f'Delete the preset "{name}"{where}?', parent=self.window):
            return
        done, _ = self._try(lambda: shared_presets.unshare(self.path, name, keep=False))
        self._refresh("" if done else name)

    def _share_clicked(self):
        name = self.name.get()
        if self.share_ticked.get():
            done, shared = self._try(lambda: shared_presets.share(self.path, name))
            if done and not shared and messagebox.askyesno(
                    "Already shared", f'Another VM already shares a different "{name}". Replace that one on '
                    "all VMs with this one?", parent=self.window):
                self._try(lambda: shared_presets.share(self.path, name, force=True))
        elif messagebox.askyesno("Stop sharing", f'Remove "{name}" from the other VMs? It stays on this one.',
                                 parent=self.window):
            self._try(lambda: shared_presets.unshare(self.path, name, keep=True))
        self._refresh(name)
