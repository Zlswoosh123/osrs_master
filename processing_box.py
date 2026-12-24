import os
import sys
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from ui_common import (load_presets, parse_count, parse_hours, parse_zoom, parse_minutes_range, parse_slots,
                       save_presets)

# Presets live in their own JSON file so they don't mix with AIO_Crafting's presets.
HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(HERE, "processing_presets.json")
MAX_BREAK_MIN = 14  # in-game logout timer is 15 min; long breaks stay under it

SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 420

# Names must match the *_BGR constants in functions2.py
COLOR_OPTIONS = ["GREEN", "PINK", "BLUE", "RED", "YELLOW", "TEAL", "ORANGE", "PURPLE"]

# Raw form values (strings for text fields, bools for checkboxes).
DEFAULTS = {
    "processor_color": "GREEN",
    "safety_color": "(none)",
    "ge_check": False,
    "ge_color": "BLUE",
    "walk_ticks": "6",
    "actions_per_trip": "27",
    "ticks_per_action": "5",
    "use_inv_slot": False,
    "inv_slots": "0",
    "bank_slot": "0",
    "finish_early": True,
    "total_actions": "",
    "run_hours": "1-5.5",
    "break_every": "100",
    "long_break_every": "25-70",
    "long_break_length": "5-13",
    "camera_zoom": "",
}


# ------------------------------------------------------------------------ UI
def get_user_inputs():
    result = {}
    presets, last_used = load_presets(PRESETS_FILE)

    window = tk.Tk()
    window.title("Processing Settings")
    window.resizable(False, False)

    form = {
        key: (tk.BooleanVar() if isinstance(value, bool) else tk.StringVar())
        for key, value in DEFAULTS.items()
    }
    preset_var = tk.StringVar()

    def apply_values(values):
        for key, var in form.items():
            var.set(values.get(key, DEFAULTS[key]))
        update_enabled_fields()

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


        use_inv_slot = form["use_inv_slot"].get()
        inv_slots = [0]
        if use_inv_slot:
            try:
                inv_slots = parse_slots(form["inv_slots"].get())
            except ValueError:
                raise ValueError("Safe slots must be numbers 0-27, like 0-3 or 1,2,5.")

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

        used = {"processor": form["processor_color"].get(), "banker": "PINK"}
        if form["ge_check"].get():
            used["GE"] = form["ge_color"].get()
        if form["safety_color"].get() != "(none)":
            used["safety tile"] = form["safety_color"].get()
        clash = [c for c in set(used.values()) if list(used.values()).count(c) > 1]
        if clash:
            who = ", ".join(k for k, c in used.items() if c in clash)
            raise ValueError(f"{who} can't share the same highlight color ({', '.join(clash)}).")

        return {
            "processor_color": form["processor_color"].get(),
            "safety_color": None if form["safety_color"].get() == "(none)" else form["safety_color"].get(),
            "ge_color": form["ge_color"].get() if form["ge_check"].get() else None,
            "walk_ticks": to_int("walk_ticks", "Walk to processor", 1),
            "actions_per_trip": to_int("actions_per_trip", "Actions per trip", 1, 28),
            "ticks_per_action": to_int("ticks_per_action", "Ticks per action", 1),
            "use_inv_slot": use_inv_slot,
            "inv_slots": inv_slots,
            "bank_slot": to_int("bank_slot", "Bank slot", 0, 3),
            "finish_early": form["finish_early"].get(),
            "total_actions": parse_count(form["total_actions"].get(), "Total actions"),
            "run_hours": run_hours,
            "camera_zoom": parse_zoom(form["camera_zoom"].get()),
            "break_every": to_int("break_every", "Break every", 1),
            "long_break_every": break_every_min,
            "long_break_length": break_length_min,
        }

    # --------------------------------------------------------------- actions
    def update_enabled_fields():
        inv_entry.config(state="normal" if form["use_inv_slot"].get() else "disabled")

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

    # Processor
    proc_frame = make_section("Processor (anvil, range, furnace...)")
    ttk.Label(proc_frame, text="Highlight color:").grid(row=0, column=0, sticky="w", padx=(0, 16), pady=4)
    ttk.Combobox(
        proc_frame, textvariable=form["processor_color"], values=COLOR_OPTIONS, state="readonly", width=8
    ).grid(row=0, column=1, columnspan=2, sticky="e", pady=4)
    add_row(proc_frame, 1, "Walk to processor (ticks):", form["walk_ticks"])
    ttk.Label(proc_frame, text="Safety tile color (stop if it's gone):").grid(
        row=2, column=0, sticky="w", padx=(0, 16), pady=4
    )
    ttk.Combobox(
        proc_frame, textvariable=form["safety_color"], values=["(none)"] + COLOR_OPTIONS,
        state="readonly", width=8,
    ).grid(row=2, column=1, columnspan=2, sticky="e", pady=4)

    # Each trip
    trip_frame = make_section("Each trip")
    add_row(trip_frame, 0, "Actions per trip:", form["actions_per_trip"])
    add_row(trip_frame, 1, "Ticks per action:", form["ticks_per_action"])
    add_row(trip_frame, 2, "Bank slot to withdraw (0-3):", form["bank_slot"])
    ttk.Checkbutton(
        trip_frame, text="Click an inventory item first. Safe slots:",
        variable=form["use_inv_slot"], command=update_enabled_fields,
    ).grid(row=3, column=0, sticky="w", pady=(6, 2))
    inv_entry = ttk.Entry(trip_frame, textvariable=form["inv_slots"], width=10)
    inv_entry.grid(row=3, column=1, columnspan=2, sticky="e", pady=(6, 2))

    # Done check
    done_frame = make_section("Done check")
    ttk.Checkbutton(
        done_frame, text="Finish early when the last inventory slot (28) changes",
        variable=form["finish_early"],
    ).grid(row=0, column=0, columnspan=3, sticky="w")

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
    total_entry = add_row(run_frame, 0, "Total actions (number, or range 1600-2400):", form["total_actions"])
    add_row(run_frame, 1, "Run duration (hours, or range 1-5.5):", form["run_hours"])
    add_row(run_frame, 2, "Break chance (1 in N per roll):", form["break_every"])
    add_row(run_frame, 3, "Long break every (min, e.g. 25-70):", form["long_break_every"])
    add_row(run_frame, 4, "Long break length (min, e.g. 5-13):", form["long_break_length"])
    add_row(run_frame, 5, "Camera zoom (ctrl = Camera plugin reset, or notches out; blank = off):", form["camera_zoom"])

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