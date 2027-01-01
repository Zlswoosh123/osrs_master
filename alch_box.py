import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from ui_common import (BREAK_DEFAULTS, LAST_BANK_SLOT, PresetBar, add_break_rows,
                       parse_breaks, parse_count, parse_hours, parse_slots)

HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(HERE, "alch_presets.json")

SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 420

# Names must match the *_BGR constants in functions2.py
CURSE_MODE = "Curse + alch + teleport"
MODE_OPTIONS = ["Alch", "Teleport", "Alch + teleport (max XP)", CURSE_MODE]
TELEPORT_OPTIONS = ["Varrock", "Lumbridge", "Falador", "Camelot", "House", "Ardougne"]   # images/tele_<name>.png
SPELL_OPTIONS = ["High alch", "Low alch"]          # names must match SPELLS in alching.py
CURSE_OPTIONS = ["Confuse", "Weaken", "Curse", "Vulnerability", "Enfeeble", "Stun"]      # images/curse_<name>.png
# No green: the health bars over everyone's heads are that same green
TARGET_COLORS = ["PINK", "BLUE", "RED", "YELLOW", "TEAL", "ORANGE", "VIOLET"]
COLOR_OPTIONS = ["GREEN", "PINK", "BLUE", "RED", "YELLOW", "TEAL", "ORANGE", "PURPLE"]

# Raw form values (strings for text fields, bools for checkboxes).
DEFAULTS = {
    "mode": "Alch",
    "spell": "High alch",
    "teleport": "Varrock",
    "teleport_ticks": "4",
    "curse": "Curse",
    "target_color": "PINK",
    "stop_hp": "10",
    "item_slots": "",
    "item_warning": False,
    # the next three are for routine.py only
    "bank_slots": "0",
    "keep_places": True,
    "staff": False,
    "ge_check": False,
    "ge_color": "BLUE",
    "total_casts": "",
    "run_hours": "1-5.5",
    **BREAK_DEFAULTS,
}


def fill_in(preset):
    """The raw form values of a preset, with defaults for settings it doesn't have yet."""
    return {key: preset.get(key, default) for key, default in DEFAULTS.items()}


def parse_values(values):
    """Validate a preset (raw form values) and return the cleaned result dict.
    Raises ValueError with a user-friendly message."""

    def to_int(key, label, lo=None, hi=None):
        try:
            value = int(values[key].strip())
        except ValueError:
            raise ValueError(f"{label} must be a whole number.")
        if lo is not None and value < lo:
            raise ValueError(f"{label} must be at least {lo}.")
        if hi is not None and value > hi:
            raise ValueError(f"{label} must be at most {hi}.")
        return value

    slots_text = values["item_slots"].strip()
    try:
        item_slots = parse_slots(slots_text) if slots_text else []
    except ValueError:
        raise ValueError("Item slots must be numbers 0-27, like 11 or 4-9, or blank.")

    try:
        bank_slots = parse_slots(values["bank_slots"], hi=LAST_BANK_SLOT)
    except ValueError:
        raise ValueError(f"Bank slots must be numbers 0-{LAST_BANK_SLOT}, like 0 or 0-5 (8 = first of the second row).")

    try:
        run_hours = parse_hours(values["run_hours"])
    except ValueError:
        raise ValueError("Run duration must be a number like 3, or a range like 1-5.5.")

    breaks = parse_breaks(values)

    teleport_ticks = to_int("teleport_ticks", "Ticks between teleports", 1, 100)
    if values["mode"] != "Alch" and values["ge_check"]:
        raise ValueError("Grand Exchange checks don't work while teleporting: you won't be at the GE.")

    if values["mode"] == CURSE_MODE and values["teleport"] == "House":
        raise ValueError("There's nobody to curse in your house: pick another teleport.")
    stop_hp = to_int("stop_hp", "Stop below this HP", 1, 98) if values["stop_hp"].strip() else None

    total_text = values["total_casts"].strip()
    return {
        "mode": values["mode"],
        "spell": values["spell"],
        "teleport": values["teleport"],
        "teleport_ticks": teleport_ticks,
        "curse": values["curse"],
        "target_color": values["target_color"],
        "stop_hp": stop_hp,
        "item_slots": item_slots,
        "item_warning": values["item_warning"],
        "bank_slots": bank_slots,
        "keep_places": values["keep_places"],
        "staff": values["staff"],
        "ge_color": values["ge_color"] if values["ge_check"] else None,
        "total_casts": parse_count(total_text, "Total casts") if total_text else None,
        "run_hours": run_hours,
        **breaks,
    }


# ------------------------------------------------------------------------ UI
def get_user_inputs():
    result = {}
    preset_bar = PresetBar(PRESETS_FILE)

    window = tk.Tk()
    window.title("Magic Settings")
    window.resizable(False, False)

    form = {
        key: (tk.BooleanVar() if isinstance(value, bool) else tk.StringVar())
        for key, value in DEFAULTS.items()
    }

    def apply_values(values):
        for key, var in form.items():
            var.set(values.get(key, DEFAULTS[key]))

    def snapshot():
        return {key: var.get() for key, var in form.items()}

    def parse_form():
        return parse_values(snapshot())

    # --------------------------------------------------------------- actions
    def submit(_event=None):
        try:
            result.update(parse_form())
        except ValueError as error:
            messagebox.showerror("Invalid input", str(error), parent=window)
            return
        preset_bar.remember_choice()
        window.destroy()

    # ---------------------------------------------------------------- layout
    outer = ttk.Frame(window, padding=16)
    outer.pack(fill="both", expand=True)

    # Two columns: in one the window would be as high as the screen
    top, columns = ttk.Frame(outer), ttk.Frame(outer)
    top.pack(fill="x")
    columns.pack(fill="both")
    left, right = ttk.Frame(columns), ttk.Frame(columns)
    left.pack(side="left", fill="both", expand=True, padx=(0, 12))
    right.pack(side="left", fill="both", expand=True)

    def make_section(title, where=top):
        frame = ttk.LabelFrame(where, text=title, padding=12)
        frame.pack(fill="x", pady=(0, 10))
        frame.columnconfigure(0, weight=1)
        return frame

    def add_row(parent, row, label, var, width=10):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 16), pady=4)
        entry = ttk.Entry(parent, textvariable=var, width=width)
        entry.grid(row=row, column=1, columnspan=2, sticky="e", pady=4)
        return entry

    # Presets
    preset_bar.build(window, make_section, snapshot, apply_values, parse_form)

    # Spells and items
    def add_choice(parent, row, label, var, options, width):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 16), pady=4)
        ttk.Combobox(parent, textvariable=var, values=options, state="readonly", width=width).grid(
            row=row, column=1, columnspan=2, sticky="e", pady=4)

    mode_frame = make_section("What to cast", left)
    add_choice(mode_frame, 0, "Mode:", form["mode"], MODE_OPTIONS, 24)
    add_choice(mode_frame, 1, "Teleport:", form["teleport"], TELEPORT_OPTIONS, 10)
    add_row(mode_frame, 2, "Ticks between teleports (Teleport mode only):", form["teleport_ticks"])

    curse_frame = make_section("Curse (only with curse + alch + teleport)", left)
    add_choice(curse_frame, 0, "Curse:", form["curse"], CURSE_OPTIONS, 12)
    add_choice(curse_frame, 1, "Highlight color of the monsters (guards):", form["target_color"], TARGET_COLORS, 10)
    add_row(curse_frame, 2, "Stop below this HP (blank = never):", form["stop_hp"])

    spell_frame = make_section("Alch", left)
    add_choice(spell_frame, 0, "Spell:", form["spell"], SPELL_OPTIONS, 10)
    add_row(spell_frame, 1, "Item slots (0-27, e.g. 11 or 4-9):", form["item_slots"])
    ttk.Label(
        spell_frame, text="Blank = the slot under the spell: 11 for high alch, 4 for low alch.\n"
                          "There the mouse doesn't have to move. Slots count from 0, left to right."
    ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 4))
    ttk.Checkbutton(spell_frame, text="The game asks to confirm this item (valuable items)",
                    variable=form["item_warning"]).grid(row=3, column=0, columnspan=3, sticky="w", pady=2)

    # Only routine.py goes to the bank
    bank_frame = make_section("From the bank (only as a step of a routine)", right)
    add_row(bank_frame, 0, "Bank slots with items to alch, in this order (e.g. 0-5):", form["bank_slots"])
    ttk.Checkbutton(bank_frame, text="Keep the place of an item that's used up (placeholder)",
                    variable=form["keep_places"]).grid(row=1, column=0, columnspan=3, sticky="w", pady=2)
    ttk.Checkbutton(bank_frame, text="Wield a fire staff (the last Tool slot of the step)",
                    variable=form["staff"]).grid(row=2, column=0, columnspan=3, sticky="w", pady=2)
    ttk.Label(
        bank_frame, foreground="#555",
        text="Placeholder off: the next item moves up into the slot, so everything after\n"
             "these slots in that tab gets alched too. Slot 8 = first of the second row."
    ).grid(row=3, column=0, columnspan=3, sticky="w", pady=(2, 0))

    # Grand Exchange checks during breaks
    ge_frame = make_section("Grand Exchange (during breaks)", right)
    ttk.Checkbutton(ge_frame, text="Check the Grand Exchange during breaks",
                    variable=form["ge_check"]).grid(row=0, column=0, sticky="w", pady=2)
    ttk.Label(ge_frame, text="GE booth/clerk highlight color:").grid(
        row=1, column=0, sticky="w", padx=(0, 16), pady=3
    )
    ttk.Combobox(
        ge_frame, textvariable=form["ge_color"], values=COLOR_OPTIONS, state="readonly", width=8
    ).grid(row=1, column=1, columnspan=2, sticky="e", pady=3)

    # Run settings
    run_frame = make_section("Run settings", right)
    total_entry = add_row(run_frame, 0, "Total casts (number or range; blank = all items):", form["total_casts"])
    add_row(run_frame, 1, "Run duration (hours, or range 1-5.5):", form["run_hours"])
    add_break_rows(run_frame, 2, form)

    ttk.Button(outer, text="Start", command=submit).pack(fill="x", ipady=4)

    # ----------------------------------------------------------- initial state
    apply_values(DEFAULTS)
    preset_bar.select_last_used()

    window.bind("<Return>", submit)

    window.update_idletasks()
    width = max(window.winfo_reqwidth(), MIN_WINDOW_WIDTH)
    height = window.winfo_reqheight()
    x = window.winfo_screenwidth() - width - SCREEN_MARGIN
    y = max((window.winfo_screenheight() - height) // 2, 0)
    window.geometry(f"{width}x{height}+{x}+{y}")

    total_entry.focus_set()
    # Started by the rotation runner: load the named preset and go, no window
    auto_preset = os.environ.get("OSRS_PRESET")
    if auto_preset:
        if auto_preset not in preset_bar.presets:
            print(f'Preset "{auto_preset}" not found in {PRESETS_FILE}')
            window.destroy()
            sys.exit(2)
        apply_values(preset_bar.presets[auto_preset])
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

    # Window closed without pressing Start: stop instead of crashing later.
    if not result:
        sys.exit(0)
    return result


def ask():
    """Show the settings window (or use the rotation's preset) and return the settings."""
    settings = get_user_inputs()
    for key, value in settings.items():
        print(f"{key}: {value}")
    return settings
