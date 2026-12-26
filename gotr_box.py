"""Settings window for gotr.py (Guardians of the Rift).

Importing this module shows the window; the chosen settings end up in `settings`.
"""
import os
import sys
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from ui_common import load_presets, parse_count, parse_hours, parse_minutes_range, parse_slots, parse_zoom, save_presets

HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(HERE, "gotr_presets.json")
MAX_BREAK_MIN = 14  # in-game logout timer is 15 min; long breaks stay under it
SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 460

POUCH_TYPES = ["Colossal", "Small to giant", "None"]
POUCH_CLICKS = ["Left-click (fills empty / empties full)", "Shift-click empties"]
REGULAR_POUCHES = [("small", 1, 3), ("medium", 25, 6), ("large", 50, 9), ("giant", 75, 12)]  # name, level, holds
QUESTS = [("lost_city", "Lost City (cosmic)"), ("troll_stronghold", "Troll Stronghold (law)"),
          ("mournings_end_2", "Mourning's End Part II (death)"),
          ("sins_of_the_father", "Sins of the Father (blood)")]


def colossal_capacity(level):
    """Colossal pouch capacity by Runecraft level (wiki: 8 / 16 / 27 / 40)."""
    if level >= 85:
        return 40
    if level >= 75:
        return 27
    if level >= 50:
        return 16
    return 8


DEFAULTS = {
    # Account
    "rc_level": "76",
    "lost_city": True,
    "troll_stronghold": True,
    "mournings_end_2": True,
    "sins_of_the_father": True,
    # Pouches
    "pouch_type": "Colossal",
    "pouch_slots": "0",
    "pouch_click": "Left-click (fills empty / empties full)",
    "small": True,
    "medium": True,
    "large": True,
    "giant": True,
    "repair": True,
    "repair_every": "3",
    "keep_slots": "26,27",
    # Game plan
    "use_cells": True,
    "mine_until": "85",
    "skip_altar_secs": "5",
    "use_portal": True,
    "portal_min_secs": "8",
    "mine_more_secs": "40-60",
    # Run
    "games": "",
    "run_hours": "1-5.5",
    "long_break_every": "10-35",
    "long_break_length": "5-13",
    "door_chance": "50",
    "camera_zoom": "",
}


def get_user_inputs():
    result = {}
    presets, last_used = load_presets(PRESETS_FILE)

    window = tk.Tk()
    window.title("Guardians of the Rift Settings")
    window.resizable(False, False)

    form = {key: (tk.BooleanVar() if isinstance(value, bool) else tk.StringVar())
            for key, value in DEFAULTS.items()}
    preset_var = tk.StringVar()

    def apply_values(values):
        for key, var in form.items():
            var.set(values.get(key, DEFAULTS[key]))
        show_pouch_frame()

    def snapshot():
        return {key: var.get() for key, var in form.items()}

    # ------------------------------------------------------------ validation
    def parse_form():
        def to_int(key, label, lo=None, hi=None):
            try:
                value = int(form[key].get().strip())
            except ValueError:
                raise ValueError(f"{label} must be a whole number.")
            if lo is not None and value < lo:
                raise ValueError(f"{label} must be at least {lo}.")
            if hi is not None and value > hi:
                raise ValueError(f"{label} must be at most {hi}.")
            return value

        def range_secs(key, label):
            text = form[key].get().replace(" ", "")
            try:
                if "-" in text:
                    a, b = (float(v) for v in text.split("-", 1))
                    lo, hi = min(a, b), max(a, b)
                else:
                    lo = hi = float(text)
            except ValueError:
                raise ValueError(f"{label} must be seconds like 50 or a range like 40-60.")
            if lo <= 0:
                raise ValueError(f"{label} must be more than 0.")
            return lo, hi

        level = to_int("rc_level", "Runecraft level", 27, 99)
        quests = {key: form[key].get() for key, _ in QUESTS}

        keep_text = form["keep_slots"].get().strip()
        try:
            keep = parse_slots(keep_text) if keep_text else []
        except ValueError:
            raise ValueError("Other keep slots must be numbers 0-27, like 26,27 (or blank).")

        pouch_type = form["pouch_type"].get()
        pouches = []                                   # [(slot, name, capacity)]
        if pouch_type != "None":
            try:
                slots = parse_slots(form["pouch_slots"].get().strip())
            except ValueError:
                raise ValueError("Pouch slots must be inventory slots 0-27, like 0 or 0-3.")
            if pouch_type == "Colossal":
                if level < 25:
                    raise ValueError("The colossal pouch needs 25 Runecraft.")
                if len(slots) != 1:
                    raise ValueError("A colossal pouch takes one slot - give one pouch slot.")
                pouches = [(slots[0], "colossal", colossal_capacity(level))]
            else:
                owned = [(name, need, holds) for name, need, holds in REGULAR_POUCHES if form[name].get()]
                if not owned:
                    raise ValueError("Tick the pouches you carry, or set pouches to None.")
                too_high = [name for name, need, _ in owned if level < need]
                if too_high:
                    raise ValueError(f"Your Runecraft level is too low for: {', '.join(too_high)}.")
                if len(slots) != len(owned):
                    raise ValueError(f"You ticked {len(owned)} pouches, so give {len(owned)} pouch slots "
                                     "(in order: small, medium, large, giant).")
                pouches = [(slot, name, holds) for slot, (name, _, holds) in zip(slots, owned)]
            clash = sorted(set(keep) & {p[0] for p in pouches})
            if clash:
                raise ValueError(f"Slot(s) {clash} are listed as both pouch and keep slots.")

        games_text = form["games"].get().strip()
        games = parse_count(games_text, "Games to play") if games_text else None
        try:
            run_hours = parse_hours(form["run_hours"].get())
        except ValueError:
            raise ValueError("Run duration must be a number like 3, or a range like 1-5.5.")
        break_every = parse_minutes_range(form["long_break_every"].get(), "Long break every")
        break_length = parse_minutes_range(form["long_break_length"].get(), "Long break length", MAX_BREAK_MIN)
        if (break_every is None) != (break_length is None):
            raise ValueError("Fill in both long break boxes, or leave both blank to turn them off.")

        return dict(
            rc_level=level,
            quests=quests,
            pouches=pouches,
            pouch_click="shift" if form["pouch_click"].get().startswith("Shift") else "left",
            repair=form["repair"].get() and bool(pouches),
            repair_every=to_int("repair_every", "Repair every (games)", 0, 50),
            keep_slots=keep,
            use_cells=form["use_cells"].get(),
            mine_until=to_int("mine_until", "Stop opening mining at (s)", 20, 115),
            skip_altar_secs=to_int("skip_altar_secs", "Skip an altar closing within (s)", 0, 15),
            use_portal=form["use_portal"].get(),
            portal_min_secs=to_int("portal_min_secs", "Skip the portal with less than (s)", 0, 24),
            mine_more_secs=range_secs("mine_more_secs", "Mining when out of fragments"),
            games=games,
            run_hours=run_hours,
            long_break_every=break_every,
            long_break_length=break_length,
            door_chance=to_int("door_chance", "Breaks outside the door (%)", 0, 100) / 100,
            camera_zoom=parse_zoom(form["camera_zoom"].get()),
        )

    # --------------------------------------------------------------- actions
    def refresh_preset_list():
        preset_box["values"] = sorted(presets, key=str.lower)

    def on_preset_selected(_event=None):
        name = preset_var.get()
        if name in presets:
            apply_values(presets[name])

    def save_preset():
        try:
            parse_form()
        except ValueError as error:
            messagebox.showerror("Invalid input", str(error), parent=window)
            return
        name = simpledialog.askstring("Save preset", "Preset name (e.g. the account):",
                                      initialvalue=preset_var.get(), parent=window)
        if name is None or not name.strip():
            return
        name = name.strip()
        if name in presets and not messagebox.askyesno(
                "Overwrite preset", f'A preset named "{name}" already exists. Overwrite it?', parent=window):
            return
        presets[name] = snapshot()
        save_presets(PRESETS_FILE, presets, name)
        refresh_preset_list()
        preset_var.set(name)

    def delete_preset():
        name = preset_var.get()
        if name not in presets:
            return
        if not messagebox.askyesno("Delete preset", f'Delete the preset "{name}"?', parent=window):
            return
        del presets[name]
        save_presets(PRESETS_FILE, presets, "")
        refresh_preset_list()
        preset_var.set("")

    def submit(_event=None):
        try:
            result.update(parse_form())
        except ValueError as error:
            messagebox.showerror("Invalid input", str(error), parent=window)
            return
        name = preset_var.get()
        save_presets(PRESETS_FILE, presets, name if name in presets else "")
        window.destroy()

    # ---------------------------------------------------------------- layout
    outer = ttk.Frame(window, padding=16)
    outer.pack(fill="both", expand=True)

    def make_section(title, parent=None, pack=True):
        frame = ttk.LabelFrame(parent or outer, text=title, padding=10)
        if pack:
            frame.pack(fill="x", pady=(0, 8))
        frame.columnconfigure(0, weight=1)
        return frame

    def add_row(parent, row, label, var, width=10):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 16), pady=3)
        entry = ttk.Entry(parent, textvariable=var, width=width)
        entry.grid(row=row, column=1, sticky="e", pady=3)
        return entry

    def add_check(parent, row, label, var, column=0, span=2):
        ttk.Checkbutton(parent, text=label, variable=var).grid(row=row, column=column, columnspan=span,
                                                              sticky="w", pady=2)

    preset_frame = make_section("Presets (one per account is handy)")
    preset_box = ttk.Combobox(preset_frame, textvariable=preset_var, state="readonly")
    preset_box.grid(row=0, column=0, sticky="ew", padx=(0, 8))
    preset_box.bind("<<ComboboxSelected>>", on_preset_selected)
    ttk.Button(preset_frame, text="Save...", command=save_preset, width=8).grid(row=0, column=1, padx=(0, 6))
    ttk.Button(preset_frame, text="Delete", command=delete_preset, width=8).grid(row=0, column=2)
    refresh_preset_list()

    acc = make_section("Account")
    level_entry = add_row(acc, 0, "Runecraft level:", form["rc_level"])
    for i, (key, label) in enumerate(QUESTS):
        add_check(acc, 1 + i, f"Quest done: {label}", form[key])

    pf = make_section("Essence pouches")
    ttk.Label(pf, text="Pouches:").grid(row=0, column=0, sticky="w", pady=3)
    pouch_box = ttk.Combobox(pf, textvariable=form["pouch_type"], values=POUCH_TYPES, state="readonly", width=14)
    pouch_box.grid(row=0, column=1, sticky="e", pady=3)
    pouch_detail = ttk.Frame(pf)
    pouch_detail.columnconfigure(0, weight=1)
    add_row(pouch_detail, 0, "Pouch slot(s) (colossal: one slot; others in order small..giant):",
            form["pouch_slots"])
    regular = ttk.Frame(pouch_detail)
    for i, (name, need, holds) in enumerate(REGULAR_POUCHES):
        ttk.Checkbutton(regular, text=f"{name} ({holds})", variable=form[name]).grid(row=0, column=i, sticky="w",
                                                                                     padx=(0, 10))
    ttk.Label(pouch_detail, text="Emptying:").grid(row=2, column=0, sticky="w", pady=3)
    ttk.Combobox(pouch_detail, textvariable=form["pouch_click"], values=POUCH_CLICKS, state="readonly",
                 width=34).grid(row=2, column=1, sticky="e", pady=3)
    add_check(pouch_detail, 3, "Repair pouches with NPC Contact (Lunar spellbook, rune pouch)", form["repair"])
    add_row(pouch_detail, 4, "...also repair every N games (0 = only when one degrades):", form["repair_every"])
    ttk.Label(pouch_detail, justify="left", foreground="#555",
              text="Set NPC Contact's left-click to Dark Mage in RuneLite first -\n"
                   "the script just left-clicks the spell.").grid(
        row=5, column=0, columnspan=2, sticky="w", pady=(4, 0))

    def show_pouch_frame(_event=None):
        kind = form["pouch_type"].get()
        if kind == "None":
            pouch_detail.grid_forget()
        else:
            pouch_detail.grid(row=1, column=0, columnspan=2, sticky="ew")
            if kind == "Small to giant":
                regular.grid(row=1, column=0, columnspan=2, sticky="w", pady=2)
            else:
                regular.grid_forget()
        window.update_idletasks()

    pouch_box.bind("<<ComboboxSelected>>", show_pouch_frame)

    inv = make_section("Inventory")
    add_row(inv, 0, "Other slots to leave alone (chisel, rune pouch, cells...):", form["keep_slots"])

    plan = make_section("Game plan (mass world)")
    add_check(plan, 0, "Cells: take uncharged cells, place charged ones on the cell tiles", form["use_cells"])
    add_row(plan, 1, "Opening: stop mining at (s into the game):", form["mine_until"])
    add_row(plan, 2, "Skip an altar that switches within (s):", form["skip_altar_secs"])
    add_check(plan, 3, "Use the huge remains portal when it opens", form["use_portal"])
    add_row(plan, 4, "...unless it closes within (s):", form["portal_min_secs"])
    add_row(plan, 5, "Out of fragments, no portal: mine the large remains for (s):", form["mine_more_secs"])

    run = make_section("Run settings")
    games_entry = add_row(run, 0, "Games to play (number, range 20-30, or blank):", form["games"])
    add_row(run, 1, "Run duration (hours, or range 1-5.5):", form["run_hours"])
    add_row(run, 2, "Long break every (min, e.g. 10-35; between games):", form["long_break_every"])
    add_row(run, 3, "Long break length (min, e.g. 5-13):", form["long_break_length"])
    add_row(run, 4, "Breaks spent outside the door (%):", form["door_chance"])
    add_row(run, 5, "Camera zoom (ctrl = Camera plugin reset, or notches out; blank = off):", form["camera_zoom"])

    ttk.Button(outer, text="Start", command=submit).pack(fill="x", ipady=4)

    apply_values(DEFAULTS)
    if last_used in presets:
        preset_var.set(last_used)
        apply_values(presets[last_used])

    window.bind("<Return>", submit)
    window.update_idletasks()
    width = max(window.winfo_reqwidth(), MIN_WINDOW_WIDTH)
    height = window.winfo_reqheight()
    x = window.winfo_screenwidth() - width - SCREEN_MARGIN
    y = max((window.winfo_screenheight() - height) // 2, 0)
    window.geometry(f"+{x}+{y}")
    level_entry.focus_set()

    # Started by the rotation runner: load the named preset and go, no window
    auto_preset = os.environ.get("OSRS_PRESET")
    if auto_preset:
        if auto_preset not in presets:
            print(f'Preset "{auto_preset}" not found in {PRESETS_FILE}')
            window.destroy()
            sys.exit(2)
        apply_values(presets[auto_preset])
        try:
            result.update(parse_form())
        except ValueError as error:
            print(f'Preset "{auto_preset}" is not valid: {error}')
            window.destroy()
            sys.exit(2)
        window.destroy()
        print(f'Using preset "{auto_preset}"')
        return result

    window.mainloop()
    if not result:
        sys.exit(0)
    return result


settings = get_user_inputs()

for key, value in settings.items():
    print(f"{key}: {value}")
