import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from ui_common import (BREAK_DEFAULTS, LAST_BANK_SLOT, PresetBar, add_bank_tab_row, add_break_rows,
                       parse_bank_tab, parse_breaks, parse_count, parse_hours, parse_slots, parse_zoom)

HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(HERE, "herb_clean_presets.json")

SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 420

# Names must match the *_BGR constants in functions2.py
COLOR_OPTIONS = ["GREEN", "PINK", "BLUE", "RED", "YELLOW", "TEAL", "ORANGE", "PURPLE"]

BY_SPELL, BY_HAND = "Cast Degrime", "Click the herbs"

# Raw form values (strings for text fields, bools for checkboxes).
DEFAULTS = {
    "method": BY_SPELL,             # presets from before this setting cast Degrime
    "safety_color": "(none)",
    "ge_check": False,
    "ge_color": "BLUE",
    "bank_tab": "",                 # blank = the tab that is open at the start
    "bank_slot": "0",
    "keep_slots": "0",
    "total_herbs": "",
    "run_hours": "1-5.5",
    **BREAK_DEFAULTS,
    "camera_zoom": "",
}


def fill_in(preset):
    """The raw form values of a preset, with defaults for settings it doesn't have yet."""
    return {key: preset.get(key, default) for key, default in DEFAULTS.items()}


def parse_values(values):
    """Validate a preset (raw form values) and return the cleaned result dict.
    Raises ValueError with a user-friendly message."""

    def to_int(key, label, lo=None, hi=None):
        try:
            value = int(str(values[key]).strip())
        except ValueError:
            raise ValueError(f"{label} must be a whole number.")
        if lo is not None and value < lo:
            raise ValueError(f"{label} must be at least {lo}.")
        if hi is not None and value > hi:
            raise ValueError(f"{label} must be at most {hi}.")
        return value

    if values["method"] not in (BY_SPELL, BY_HAND):
        raise ValueError(f'How to clean must be "{BY_SPELL}" or "{BY_HAND}".')

    keep_text = values["keep_slots"].strip()
    try:
        keep_slots = parse_slots(keep_text) if keep_text else []
    except ValueError:
        raise ValueError("Locked slots must be numbers 0-27, like 0 or 0-1, or blank for none.")
    if len(keep_slots) > 27:
        raise ValueError("Leave at least one inventory slot free for herbs.")

    try:
        run_hours = parse_hours(values["run_hours"])
    except ValueError:
        raise ValueError("Run duration must be a number like 3, or a range like 1-5.5.")

    breaks = parse_breaks(values)

    used = {"banker": "PINK"}
    if values["ge_check"]:
        used["GE"] = values["ge_color"]
    if values["safety_color"] != "(none)":
        used["safety tile"] = values["safety_color"]
    clash = [c for c in set(used.values()) if list(used.values()).count(c) > 1]
    if clash:
        who = ", ".join(k for k, c in used.items() if c in clash)
        raise ValueError(f"{who} can't share the same highlight color ({', '.join(clash)}).")

    return {
        "by_hand": values["method"] == BY_HAND,
        "safety_color": None if values["safety_color"] == "(none)" else values["safety_color"],
        "ge_color": values["ge_color"] if values["ge_check"] else None,
        "bank_tab": parse_bank_tab(values["bank_tab"]),
        "bank_slot": to_int("bank_slot", "Bank slot", 0, LAST_BANK_SLOT),
        "keep_slots": keep_slots,
        "total_herbs": parse_count(values["total_herbs"], "Total herbs"),
        "run_hours": run_hours,
        "camera_zoom": parse_zoom(values["camera_zoom"]),
        **breaks,
    }


# ------------------------------------------------------------------------ UI
def get_user_inputs():
    result = {}
    preset_bar = PresetBar(PRESETS_FILE)

    window = tk.Tk()
    window.title("Herb Cleaning Settings")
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

    def make_section(title):
        frame = ttk.LabelFrame(outer, text=title, padding=12)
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

    # Each trip
    trip_frame = make_section("Each trip")
    ttk.Label(trip_frame, text="How to clean:").grid(row=0, column=0, sticky="w", padx=(0, 16), pady=4)
    method = ttk.Combobox(trip_frame, textvariable=form["method"], values=[BY_SPELL, BY_HAND],
                          state="readonly", width=15)
    method.grid(row=0, column=1, columnspan=2, sticky="e", pady=4)

    def method_picked(_event):
        """Clicking needs no runes, so no locked slot for them either (unless you typed your own)."""
        old, new = ("", DEFAULTS["keep_slots"]) if form["method"].get() == BY_SPELL else (DEFAULTS["keep_slots"], "")
        if form["keep_slots"].get().strip() == old:
            form["keep_slots"].set(new)

    method.bind("<<ComboboxSelected>>", method_picked)
    ttk.Label(trip_frame, foreground="#555",
              text="Degrime: 70 Magic, Arceuus spellbook, runes. Clicking: none of that.\n"
                   "Both need the Herblore level for the herb.").grid(
        row=1, column=0, columnspan=3, sticky="w", pady=(0, 4))
    add_bank_tab_row(trip_frame, 2, form["bank_tab"])
    add_row(trip_frame, 3, "Bank slot with the grimy herbs (0-47, 8 = second row):", form["bank_slot"])
    add_row(trip_frame, 4, "Locked slots, never deposited (runes, e.g. 0 or 0-1; blank = none):", form["keep_slots"])
    ttk.Label(trip_frame, text="Safety tile color (stop if it's gone):").grid(
        row=5, column=0, sticky="w", padx=(0, 16), pady=4
    )
    ttk.Combobox(
        trip_frame, textvariable=form["safety_color"], values=["(none)"] + COLOR_OPTIONS,
        state="readonly", width=8,
    ).grid(row=5, column=1, columnspan=2, sticky="e", pady=4)

    # Grand Exchange checks during breaks
    ge_frame = make_section("Grand Exchange (during breaks)")
    ttk.Checkbutton(ge_frame, text="Check the Grand Exchange during breaks",
                    variable=form["ge_check"]).grid(row=0, column=0, sticky="w", pady=2)
    ttk.Label(ge_frame, text="GE booth/clerk highlight color:").grid(
        row=1, column=0, sticky="w", padx=(0, 16), pady=3
    )
    ttk.Combobox(
        ge_frame, textvariable=form["ge_color"], values=COLOR_OPTIONS, state="readonly", width=8
    ).grid(row=1, column=1, columnspan=2, sticky="e", pady=3)

    # Run settings
    run_frame = make_section("Run settings")
    total_entry = add_row(run_frame, 0, "Total herbs (number, or range 4000-6000):", form["total_herbs"])
    add_row(run_frame, 1, "Run duration (hours, or range 1-5.5):", form["run_hours"])
    add_break_rows(run_frame, 2, form)
    add_row(run_frame, 4, "Camera zoom (ctrl = Camera plugin reset, or notches out; blank = off):", form["camera_zoom"])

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
