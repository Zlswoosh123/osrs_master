import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from ui_common import (BANK_TABS, BREAK_DEFAULTS, LAST_BANK_SLOT, PresetBar, add_break_rows,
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
    "target_color": "TEAL",        # not the banker's pink
    "stop_hp": "10",
    "item_slots": "",
    "item_warning": False,
    "from_bank": True,
    "item_tab": "",
    "bank_slots": "0",
    "keep_places": True,
    "rune_slots": "",
    "staff_slot": "",
    "rune_tab": "",
    "staff": False,         # not in the window any more: the staff is the last Tool slot of a routine's step
    "ge_check": False,
    "ge_color": "BLUE",
    "total_casts": "",
    "run_hours": "1-5.5",
    **BREAK_DEFAULTS,
}


def fill_in(preset):
    """The raw form values of a preset, with defaults for settings it doesn't have yet. One from before
    the script used the bank goes on without it."""
    return {**DEFAULTS, "from_bank": False, **{key: preset[key] for key in DEFAULTS if key in preset}}


def in_the_way(bank_slots, keep_places, place):
    """Items to alch come out of these bank slots, and something else has its place in the same tab.
    What's wrong with that, or None."""
    if place in bank_slots:
        return "is one of the items to alch"
    if not keep_places and place > min(bank_slots):
        return "would move up when an item is used up without leaving a placeholder"
    return None


def parse_places(values, bank_slots):
    """Where things are in the bank: {"tab": of the items, "tools": {inventory slot: (tab, bank slot,
    quantity)} for the runes, "staff": (tab, bank slot) or None, "keep_slots": inventory slots of the
    runes}. The tools are {} if the preset doesn't say."""
    from_bank, alching = values["from_bank"], values["mode"] != "Teleport"
    tab = BANK_TABS.index(values["item_tab"]) + 1 if values["item_tab"] in BANK_TABS else None
    rune_tab = BANK_TABS.index(values["rune_tab"]) + 1 if values["rune_tab"] in BANK_TABS else tab
    runes, staff = values["rune_slots"].strip(), values["staff_slot"].strip()
    if not runes:
        if from_bank:
            raise ValueError("Fill in the bank slots of the runes, like 0, 1. Or untick \"Take everything out of the "
                             "bank first\" if it's all in the inventory already.")
        if staff:
            raise ValueError("Fill in the bank slots of the runes too, not only the staff.")
        return {"tab": tab, "tools": {}, "staff": None, "keep_slots": []}
    try:
        rune_slots = parse_slots(runes, hi=LAST_BANK_SLOT)
        staff_slot = parse_slots(staff, hi=LAST_BANK_SLOT) if staff else []
        if len(staff_slot) > 1:
            raise ValueError
    except ValueError:
        raise ValueError(f"The bank slots of the runes must be numbers 0-{LAST_BANK_SLOT}, like 0, 1, and the staff's a single one.")
    if set(staff_slot) & set(rune_slots):
        raise ValueError(f"Bank slot {staff_slot[0]} can't hold both the staff and runes.")
    if from_bank and alching and tab is None:
        raise ValueError("Pick the bank tab of the items to alch.")
    if rune_tab is None:
        raise ValueError("Pick the bank tab of the runes.")
    if alching and rune_tab == tab:
        for place in rune_slots + staff_slot:
            problem = in_the_way(bank_slots, values["keep_places"], place)
            if problem:
                raise ValueError(f"Bank slot {place} holds the {'staff' if place in staff_slot else 'runes'}, but it "
                                 f"{problem}. Put runes and staff before the items to alch, or in another tab.")
    return {"tab": tab, "tools": {i: (rune_tab, place, "All") for i, place in enumerate(rune_slots)},
            "staff": (rune_tab, staff_slot[0]) if staff_slot else None, "keep_slots": list(range(len(rune_slots)))}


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
    if values["mode"] == CURSE_MODE and values["from_bank"] and values["target_color"] == "PINK":
        raise ValueError("The banker is highlighted pink, so a pink guard could be clicked instead. Tag the guards in "
                         "another color and pick it here, or untick \"Take everything out of the bank first\".")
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
        "from_bank": values["from_bank"],
        "staff_is_last_tool": values["staff"],
        **parse_places(values, bank_slots),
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
    add_choice(curse_frame, 1, "Guard highlight color (the banker is pink):", form["target_color"], TARGET_COLORS, 10)
    add_row(curse_frame, 2, "Stop below this HP (blank = never):", form["stop_hp"])

    spell_frame = make_section("Alch", left)
    add_choice(spell_frame, 0, "Spell:", form["spell"], SPELL_OPTIONS, 10)
    add_row(spell_frame, 1, "Item slots, if not from the bank (0-27, e.g. 4-9):", form["item_slots"])
    ttk.Label(
        spell_frame, text="Blank = the slot under the spell: 11 for high alch, 4 for low alch.\n"
                          "There the mouse doesn't have to move. Slots count from 0, left to right."
    ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 4))
    ttk.Checkbutton(spell_frame, text="The game asks to confirm this item (valuable items)",
                    variable=form["item_warning"]).grid(row=3, column=0, columnspan=3, sticky="w", pady=2)

    bank_frame = make_section("From the bank (banker highlighted in pink)", right)
    ttk.Checkbutton(bank_frame, text="Take everything out of the bank first (off = it's in the inventory)",
                    variable=form["from_bank"]).grid(row=0, column=0, columnspan=3, sticky="w", pady=2)
    add_row(bank_frame, 1, "Runes, bank slots (whole stacks, e.g. 0, 1):", form["rune_slots"])
    add_row(bank_frame, 2, "Staff to wield, bank slot (blank = none):", form["staff_slot"])
    add_choice(bank_frame, 3, "Bank tab of runes and staff (blank = same as items):", form["rune_tab"], [""] + BANK_TABS, 9)
    add_row(bank_frame, 4, "Items to alch, bank slots in this order (e.g. 0-5):", form["bank_slots"])
    add_choice(bank_frame, 5, "Bank tab of the items:", form["item_tab"], [""] + BANK_TABS, 9)
    ttk.Checkbutton(bank_frame, text="Keep the place of an item that's used up (placeholder)",
                    variable=form["keep_places"]).grid(row=6, column=0, columnspan=3, sticky="w", pady=2)
    ttk.Label(
        bank_frame, foreground="#555",
        text="Bank slots count from 0, and 8 is the first of the second row.\n"
             "Placeholder off: the next item moves up into the slot, so everything after\n"
             "these slots in that tab gets alched too.\n"
             "With a teleport, the items in these slots are all taken out at the start."
    ).grid(row=7, column=0, columnspan=3, sticky="w", pady=(2, 0))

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
        apply_values(fill_in(preset_bar.presets[auto_preset]))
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
