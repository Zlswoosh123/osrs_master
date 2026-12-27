import os
import sys
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from ui_common import (load_presets, parse_count, parse_hours, parse_minutes_range, parse_slots,
                       save_presets)

HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(HERE, "alch_presets.json")
MAX_BREAK_MIN = 14  # in-game logout timer is 15 min; long breaks stay under it

SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 420

# Names must match the *_BGR constants in functions2.py
MODE_OPTIONS = ["Alch", "Teleport", "Alch + teleport (max XP)"]
TELEPORT_OPTIONS = ["Varrock", "Lumbridge", "Falador", "Camelot", "Ardougne"]   # images/tele_<name>.png
SPELL_OPTIONS = ["High alch", "Low alch"]          # names must match SPELLS in alch.py
COLOR_OPTIONS = ["GREEN", "PINK", "BLUE", "RED", "YELLOW", "TEAL", "ORANGE", "PURPLE"]

# Raw form values (strings for text fields, bools for checkboxes).
DEFAULTS = {
    "mode": "Alch",
    "spell": "High alch",
    "teleport": "Varrock",
    "teleport_every": "3",
    "item_slots": "",
    "item_warning": False,
    "ge_check": False,
    "ge_color": "BLUE",
    "total_casts": "",
    "run_hours": "1-5.5",
    "break_every": "800",
    "long_break_every": "10-35",
    "long_break_length": "5-13",
}


# ------------------------------------------------------------------------ UI
def get_user_inputs():
    result = {}
    presets, last_used = load_presets(PRESETS_FILE)

    window = tk.Tk()
    window.title("Alch Settings")
    window.resizable(False, False)

    form = {
        key: (tk.BooleanVar() if isinstance(value, bool) else tk.StringVar())
        for key, value in DEFAULTS.items()
    }
    preset_var = tk.StringVar()

    def apply_values(values):
        for key, var in form.items():
            var.set(values.get(key, DEFAULTS[key]))

    def snapshot():
        return {key: var.get() for key, var in form.items()}

    # ------------------------------------------------------------ validation
    def parse_form():
        """Validate the form and return the cleaned result dict.
        Raises ValueError with a user-friendly message."""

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

        slots_text = form["item_slots"].get().strip()
        try:
            item_slots = parse_slots(slots_text) if slots_text else []
        except ValueError:
            raise ValueError("Item slots must be numbers 0-27, like 11 or 4-9, or blank.")

        try:
            run_hours = parse_hours(form["run_hours"].get())
        except ValueError:
            raise ValueError("Run duration must be a number like 3, or a range like 1-5.5.")

        break_every_min = parse_minutes_range(form["long_break_every"].get(), "Long break every")
        break_length_min = parse_minutes_range(
            form["long_break_length"].get(), "Long break length", MAX_BREAK_MIN
        )
        if (break_every_min is None) != (break_length_min is None):
            raise ValueError("Fill in both long break boxes, or leave both blank to turn them off.")

        try:
            teleport_every = float(form["teleport_every"].get())
        except ValueError:
            raise ValueError("Seconds between teleports must be a number like 3.")
        if not 1 <= teleport_every <= 60:
            raise ValueError("Seconds between teleports must be between 1 and 60.")
        if form["mode"].get() != "Alch" and form["ge_check"].get():
            raise ValueError("Grand Exchange checks don't work while teleporting: you won't be at the GE.")

        total_text = form["total_casts"].get().strip()
        return {
            "mode": form["mode"].get(),
            "spell": form["spell"].get(),
            "teleport": form["teleport"].get(),
            "teleport_every": teleport_every,
            "item_slots": item_slots,
            "item_warning": form["item_warning"].get(),
            "ge_color": form["ge_color"].get() if form["ge_check"].get() else None,
            "total_casts": parse_count(total_text, "Total casts") if total_text else None,
            "run_hours": run_hours,
            "break_every": to_int("break_every", "Break every", 1),
            "long_break_every": break_every_min,
            "long_break_length": break_length_min,
        }

    # --------------------------------------------------------------- actions
    def refresh_preset_list():
        preset_box["values"] = sorted(presets, key=str.lower)

    def on_preset_selected(_event=None):
        name = preset_var.get()
        if name in presets:
            apply_values(presets[name])

    def save_preset():
        try:
            parse_form()  # don't save a preset that couldn't be run
        except ValueError as error:
            messagebox.showerror("Invalid input", str(error), parent=window)
            return
        name = simpledialog.askstring(
            "Save preset", "Preset name:", initialvalue=preset_var.get(), parent=window
        )
        if name is None or not name.strip():
            return
        name = name.strip()
        if name in presets and not messagebox.askyesno(
            "Overwrite preset", f'A preset named "{name}" already exists. Overwrite it?', parent=window
        ):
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
    preset_frame = make_section("Presets")
    preset_box = ttk.Combobox(preset_frame, textvariable=preset_var, state="readonly")
    preset_box.grid(row=0, column=0, sticky="ew", padx=(0, 8))
    preset_box.bind("<<ComboboxSelected>>", on_preset_selected)
    ttk.Button(preset_frame, text="Save...", command=save_preset, width=8).grid(row=0, column=1, padx=(0, 6))
    ttk.Button(preset_frame, text="Delete", command=delete_preset, width=8).grid(row=0, column=2)
    refresh_preset_list()

    # Spells and items
    def add_choice(parent, row, label, var, options, width):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 16), pady=4)
        ttk.Combobox(parent, textvariable=var, values=options, state="readonly", width=width).grid(
            row=row, column=1, columnspan=2, sticky="e", pady=4)

    mode_frame = make_section("What to cast")
    add_choice(mode_frame, 0, "Mode:", form["mode"], MODE_OPTIONS, 24)
    add_choice(mode_frame, 1, "Teleport:", form["teleport"], TELEPORT_OPTIONS, 10)
    add_row(mode_frame, 2, "Seconds between teleports (Teleport mode only):", form["teleport_every"])

    spell_frame = make_section("Alch")
    add_choice(spell_frame, 0, "Spell:", form["spell"], SPELL_OPTIONS, 10)
    add_row(spell_frame, 1, "Item slots (0-27, e.g. 11 or 4-9):", form["item_slots"])
    ttk.Label(
        spell_frame, text="Blank = the slot under the spell: 11 for high alch, 4 for low alch.\n"
                          "There the mouse doesn't have to move. Slots count from 0, left to right."
    ).grid(row=2, column=0, columnspan=3, sticky="w", pady=(0, 4))
    ttk.Checkbutton(spell_frame, text="The game asks to confirm this item (valuable items)",
                    variable=form["item_warning"]).grid(row=3, column=0, columnspan=3, sticky="w", pady=2)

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
    total_entry = add_row(run_frame, 0, "Total casts (number or range; blank = all items):", form["total_casts"])
    add_row(run_frame, 1, "Run duration (hours, or range 1-5.5):", form["run_hours"])
    add_row(run_frame, 2, "Break chance (1 in N per cast):", form["break_every"])
    add_row(run_frame, 3, "Long break every (min, e.g. 10-35):", form["long_break_every"])
    add_row(run_frame, 4, "Long break length (min, e.g. 5-13):", form["long_break_length"])

    ttk.Button(outer, text="Start", command=submit).pack(fill="x", ipady=4)

    # ----------------------------------------------------------- initial state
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
    window.geometry(f"{width}x{height}+{x}+{y}")

    total_entry.focus_set()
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

    # Window closed without pressing Start: stop instead of crashing later.
    if not result:
        sys.exit(0)
    return result


settings = get_user_inputs()

for key, value in settings.items():
    print(f"{key}: {value}")
