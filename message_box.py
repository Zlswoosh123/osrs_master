import os
import sys
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

from ui_common import (load_presets, parse_count, parse_hours, parse_zoom, parse_minutes_range, parse_slots,
                       save_presets)

PRESETS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets.json")
SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 460
START_ROWS = 4            # step rows shown by default; "+ Add step" adds more
TICK = 0.6                # seconds per game tick
CHISEL_TIP_TICKS = 5      # used when converting old "Chisel bolts" presets
MAX_BREAK_MIN = 14        # in-game logout timer is 15 min; long breaks stay under it

# Names must match the *_BGR constants in functions2.py
COLOR_OPTIONS = ["PINK", "GREEN", "BLUE", "RED", "YELLOW", "TEAL", "ORANGE", "PURPLE"]

STEP_FIELDS = ("a", "b", "actions", "ticks")

# Which inventory slot to watch to know a step's batch is finished (it changes last)
FINISH_WATCH_OPTIONS = {
    "Last inventory slot (28)": "last",          # most crafts: inventory full of the item
    "Highest Slot B slot": "slot_b",             # pies / multi-step: each step's own last slot
    "Off (timer only)": "off",
}

DEFAULTS = {
    "steps": [{"a": "0", "b": "1-27", "actions": "27", "ticks": "3"}],
    "bank_slots": "0",
    "keep_slots": "",         # locked slots, e.g. a knife; blank = deposit everything
    "bank_color": "PINK",
    "banking": True,
    "finish_watch": "Last inventory slot (28)",
    "object_count": "",
    "break_every": "50",
    "run_hours": "1-5.5",
    "safety_color": "(none)",
    "ge_check": False,
    "ge_color": "BLUE",
    "long_break_every": "10-35",
    "long_break_length": "5-13",
    "camera_zoom": "",
}


def upgrade_old_preset(values):
    """Convert a preset saved by the older 2-slot window into the steps layout."""
    if "steps" in values:
        return values
    old_to_ticks = {"0.6": "1", "1.2": "2", "1.8": "3"}
    choice = str(values.get("action_choice", "3"))
    if choice in old_to_ticks:
        ticks = old_to_ticks[choice]
    elif choice == "Custom":
        custom = str(values.get("custom_time", "")).strip()
        if values.get("custom_unit") == "ticks":
            ticks = custom
        else:
            try:
                ticks = str(round(float(custom) / TICK))
            except ValueError:
                ticks = ""
    else:
        ticks = choice

    a = str(values.get("inventory_slot_1", "0"))
    b = str(values.get("inventory_slot_2", "1"))
    actions = str(values.get("batch_size", "27"))
    steps = [{"a": a, "b": b, "actions": actions, "ticks": ticks}]
    if values.get("chisel_bolts"):
        steps.append({"a": a, "b": b, "actions": actions, "ticks": str(CHISEL_TIP_TICKS)})

    return {
        "steps": steps,
        "bank_slots": "0,1" if values.get("combine_2_items") else "0",
        "bank_color": values.get("bank_color", "PINK"),
        "banking": values.get("banking", True),
        "object_count": str(values.get("object_count", "")),
        "break_every": str(values.get("break_every", "50")),
        "run_hours": str(values.get("run_hours", "1-5.5")),
    }


# ------------------------------------------------------------------------ UI
def get_user_inputs():
    result = {}
    presets, last_used = load_presets(PRESETS_FILE)

    window = tk.Tk()
    window.title("AIO Crafting Settings")
    window.resizable(False, False)

    form = {
        "bank_slots": tk.StringVar(),
        "keep_slots": tk.StringVar(),
        "bank_color": tk.StringVar(),
        "banking": tk.BooleanVar(),
        "finish_watch": tk.StringVar(),
        "object_count": tk.StringVar(),
        "break_every": tk.StringVar(),
        "run_hours": tk.StringVar(),
        "safety_color": tk.StringVar(),
        "ge_check": tk.BooleanVar(),
        "ge_color": tk.StringVar(),
        "long_break_every": tk.StringVar(),
        "long_break_length": tk.StringVar(),
        "camera_zoom": tk.StringVar(),
    }
    step_rows = []  # each row: {"a": StringVar, "b": ..., "actions": ..., "ticks": ...}
    preset_var = tk.StringVar()

    # ------------------------------------------------------------ step rows
    def add_step_row():
        row_index = len(step_rows)
        grid_row = row_index + 1  # row 0 is the header
        ttk.Label(steps_table, text=f"Step {row_index + 1}").grid(
            row=grid_row, column=0, sticky="w", pady=2, padx=(0, 8)
        )
        row = {}
        for col, (key, width) in enumerate(
            [("a", 8), ("b", 8), ("actions", 7), ("ticks", 6)], start=1
        ):
            var = tk.StringVar()
            ttk.Entry(steps_table, textvariable=var, width=width).grid(
                row=grid_row, column=col, padx=3, pady=2
            )
            row[key] = var
        step_rows.append(row)
        return row

    def set_steps(steps):
        while len(step_rows) < max(START_ROWS, len(steps)):
            add_step_row()
        for i, row in enumerate(step_rows):
            values = steps[i] if i < len(steps) else {}
            for key in STEP_FIELDS:
                row[key].set(str(values.get(key, "")))

    def get_steps_raw():
        """Non-blank rows as dicts of strings (what a preset stores)."""
        steps = []
        for row in step_rows:
            values = {key: row[key].get().strip() for key in STEP_FIELDS}
            if any(values.values()):
                steps.append(values)
        return steps

    # --------------------------------------------------------- form <-> dict
    def apply_values(values):
        values = upgrade_old_preset(dict(values))
        if "finish_watch" not in values and "finish_early" in values:
            values["finish_watch"] = ("Last inventory slot (28)" if values["finish_early"]
                                      else "Off (timer only)")
        if values.get("finish_watch") not in FINISH_WATCH_OPTIONS:
            values["finish_watch"] = DEFAULTS["finish_watch"]
        set_steps(values.get("steps", DEFAULTS["steps"]))
        for key, var in form.items():
            var.set(values.get(key, DEFAULTS[key]))

    def snapshot():
        values = {key: var.get() for key, var in form.items()}
        values["steps"] = get_steps_raw()
        return values

    # ------------------------------------------------------------ validation
    def parse_form():
        def to_int(text, label, lo=None, hi=None):
            try:
                value = int(str(text).strip())
            except ValueError:
                raise ValueError(f"{label} must be a whole number.")
            if lo is not None and value < lo:
                raise ValueError(f"{label} must be at least {lo}.")
            if hi is not None and value > hi:
                raise ValueError(f"{label} must be at most {hi}.")
            return value

        # Steps: blank rows are skipped; a partly filled row is an error
        steps = []
        for i, row in enumerate(step_rows, start=1):
            raw = {key: row[key].get().strip() for key in STEP_FIELDS}
            if not any(raw.values()):
                continue
            if not all(raw.values()):
                raise ValueError(f"Step {i} is only partly filled in. Fill all four boxes or clear them.")
            try:
                slots_a = parse_slots(raw["a"])
                slots_b = parse_slots(raw["b"])
            except ValueError:
                raise ValueError(f"Step {i}: slots must be numbers 0-27, like 0, 0-6 or 1,3,5.")
            overlap = set(slots_a) & set(slots_b)
            if overlap:
                raise ValueError(f"Step {i}: Slot A and Slot B can't share slots ({sorted(overlap)}).")
            steps.append({
                "a": slots_a,
                "b": slots_b,
                "actions": to_int(raw["actions"], f"Step {i} actions", 1, 28),
                "ticks": to_int(raw["ticks"], f"Step {i} ticks", 1),
            })
        if not steps:
            raise ValueError("Fill in at least one combine step.")

        banking = form["banking"].get()
        bank_slots = []
        if banking:
            try:
                bank_slots = parse_slots(form["bank_slots"].get(), hi=None)
            except ValueError:
                raise ValueError("Bank slots must be numbers like 0, 0-3 or 1,3,4.")

        keep_text = form["keep_slots"].get().strip()
        try:
            keep_slots = parse_slots(keep_text) if keep_text else []
        except ValueError:
            raise ValueError("Locked slots must be numbers 0-27, like 0 or 0-1, or blank for none.")
        if len(keep_slots) > 27:
            raise ValueError("Leave at least one inventory slot free for materials.")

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

        used = {"banker": form["bank_color"].get()}
        if form["ge_check"].get():
            used["GE"] = form["ge_color"].get()
        if form["safety_color"].get() != "(none)":
            used["safety tile"] = form["safety_color"].get()
        clash = [c for c in set(used.values()) if list(used.values()).count(c) > 1]
        if clash:
            who = ", ".join(k for k, c in used.items() if c in clash)
            raise ValueError(f"{who} can't share the same highlight color ({', '.join(clash)}).")

        return {
            "steps": steps,
            "bank_slots": bank_slots,
            "keep_slots": keep_slots,
            "bank_color": form["bank_color"].get(),
            "banking": banking,
            "finish_watch": FINISH_WATCH_OPTIONS[form["finish_watch"].get()],
            "object_count": parse_count(form["object_count"].get(), "How many objects"),
            "break_every": to_int(form["break_every"].get(), "Break chance", 1),
            "run_hours": run_hours,
            "safety_color": None if form["safety_color"].get() == "(none)" else form["safety_color"].get(),
            "ge_color": form["ge_color"].get() if form["ge_check"].get() else None,
            "long_break_every": break_every_min,
            "long_break_length": break_length_min,
            "camera_zoom": parse_zoom(form["camera_zoom"].get()),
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
            parse_form()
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
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 16), pady=3)
        entry = ttk.Entry(parent, textvariable=var, width=width)
        entry.grid(row=row, column=1, sticky="e", pady=3)
        return entry

    # Presets
    preset_frame = make_section("Presets")
    preset_box = ttk.Combobox(preset_frame, textvariable=preset_var, state="readonly")
    preset_box.grid(row=0, column=0, sticky="ew", padx=(0, 8))
    preset_box.bind("<<ComboboxSelected>>", on_preset_selected)
    ttk.Button(preset_frame, text="Save...", command=save_preset, width=8).grid(row=0, column=1, padx=(0, 6))
    ttk.Button(preset_frame, text="Delete", command=delete_preset, width=8).grid(row=0, column=2)
    refresh_preset_list()

    # Combine steps
    steps_frame = make_section("Combine steps (use Slot A on Slot B, then press space)")
    steps_table = ttk.Frame(steps_frame)
    steps_table.grid(row=0, column=0, sticky="w")
    for col, header in enumerate(["", "Slot A", "Slot B", "Actions", "Ticks"]):
        ttk.Label(steps_table, text=header, font=("TkDefaultFont", 9, "bold")).grid(
            row=0, column=col, padx=3, pady=(0, 2)
        )
    ttk.Button(steps_frame, text="+ Add step", command=add_step_row).grid(
        row=1, column=0, sticky="w", pady=(6, 0)
    )
    ttk.Label(
        steps_frame,
        text="Leave a row blank to skip it. Ticks: 1 = herbs, 2 = gems/arrows/potions/pies,\n"
             "3 = bows, 5 = bolt tips. Slots: one slot like 0, or safe slots like 0-6.",
        foreground="#555",
    ).grid(row=2, column=0, sticky="w", pady=(6, 0))
    watch_row = ttk.Frame(steps_frame)
    watch_row.grid(row=3, column=0, sticky="w", pady=(6, 0))
    ttk.Label(watch_row, text="Finish a step early when this slot changes:").pack(side="left", padx=(0, 8))
    ttk.Combobox(
        watch_row, textvariable=form["finish_watch"], values=list(FINISH_WATCH_OPTIONS),
        state="readonly", width=24,
    ).pack(side="left")

    # Bank
    bank_frame = make_section("Bank (start each run with the bank open)")
    ttk.Label(bank_frame, text="Banker highlight color:").grid(row=0, column=0, sticky="w", padx=(0, 16), pady=3)
    ttk.Combobox(
        bank_frame, textvariable=form["bank_color"], values=COLOR_OPTIONS, state="readonly", width=8
    ).grid(row=0, column=1, sticky="e", pady=3)
    add_row(bank_frame, 1, "Bank slots to withdraw (e.g. 0-3 or 0,2):", form["bank_slots"])
    add_row(bank_frame, 2, "Locked slots, never deposited (knife, chisel, e.g. 0):", form["keep_slots"])
    ttk.Label(bank_frame, text="Safety tile color (stop if it's gone):").grid(
        row=4, column=0, sticky="w", padx=(0, 16), pady=3
    )
    ttk.Combobox(
        bank_frame, textvariable=form["safety_color"], values=["(none)"] + COLOR_OPTIONS,
        state="readonly", width=8,
    ).grid(row=4, column=1, sticky="e", pady=3)
    ttk.Checkbutton(bank_frame, text="Banking?", variable=form["banking"]).grid(
        row=3, column=0, sticky="w", pady=2
    )

    # Grand Exchange checks during breaks
    ge_frame = make_section("Grand Exchange (during breaks)")
    ttk.Checkbutton(ge_frame, text="Check the Grand Exchange during breaks",
                    variable=form["ge_check"]).grid(row=0, column=0, sticky="w", pady=2)
    ttk.Label(ge_frame, text="GE booth/clerk highlight color:").grid(
        row=1, column=0, sticky="w", padx=(0, 16), pady=3
    )
    ttk.Combobox(
        ge_frame, textvariable=form["ge_color"], values=COLOR_OPTIONS, state="readonly", width=8
    ).grid(row=1, column=1, sticky="e", pady=3)

    # Run settings
    run_frame = make_section("Run settings")
    count_entry = add_row(run_frame, 0, "How many objects (number, or range 1600-2400):", form["object_count"])
    add_row(run_frame, 1, "Break chance (1 in N per roll):", form["break_every"])
    add_row(run_frame, 2, "Run duration (hours, or range 1-5.5):", form["run_hours"])
    add_row(run_frame, 3, "Long break every (min, e.g. 10-35):", form["long_break_every"])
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
    x = window.winfo_screenwidth() - width - SCREEN_MARGIN
    y = max((window.winfo_screenheight() - window.winfo_reqheight()) // 2, 0)
    window.geometry(f"+{x}+{y}")   # position only, so "+ Add step" can grow the window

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

    count_entry.focus_set()
    window.mainloop()

    if not result:
        sys.exit(0)
    return result


settings = get_user_inputs()

steps = settings["steps"]
bank_slots = settings["bank_slots"]
keep_slots = settings["keep_slots"]      # locked slots that deposit-all skips
bank_color = settings["bank_color"]
banking = settings["banking"]
finish_watch = settings["finish_watch"]     # 'last', 'slot_b' or 'off'
object_count = settings["object_count"]
break_every = settings["break_every"]
run_hours = settings["run_hours"]
safety_color = settings["safety_color"]
ge_color = settings["ge_color"]          # None = no GE checks
long_break_every = settings["long_break_every"]
long_break_length = settings["long_break_length"]
camera_zoom = settings["camera_zoom"]    # None = leave the camera alone

for key, value in settings.items():
    print(f"{key}: {value}")