import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from ui_common import (BREAK_DEFAULTS, LAST_BANK_SLOT, PresetBar, add_bank_tab_row, add_break_rows,
                       parse_bank_tab, parse_breaks, parse_count, parse_hours, parse_slots, parse_zoom)

PRESETS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets.json")
SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 460
START_ROWS = 4            # step rows shown by default; "+ Add step" adds more
TICK = 0.6                # seconds per game tick
CHISEL_TIP_TICKS = 5      # used when converting old "Chisel bolts" presets

# Names must match the *_BGR constants in functions2.py
COLOR_OPTIONS = ["PINK", "GREEN", "BLUE", "RED", "YELLOW", "TEAL", "ORANGE", "PURPLE"]

STEP_FIELDS = ("a", "b", "actions", "ticks", "option")      # option may be blank

# Which inventory slot to watch to know a step's batch is finished (it changes last)
FINISH_WATCH_OPTIONS = {
    "Last inventory slot (28)": "last",          # most crafts: inventory full of the item
    "Highest Slot B slot": "slot_b",             # pies / multi-step: each step's own last slot
    "Off (timer only)": "off",
}

DEFAULTS = {
    "steps": [{"a": "0", "b": "1-27", "actions": "27", "ticks": "3"}],
    "bank_tab": "",           # blank = the tab that is open at the start
    "bank_slots": "0",
    "keep_slots": "",         # locked slots, e.g. a knife; blank = deposit everything
    "bank_color": "PINK",
    "banking": True,
    "bank_once": False,       # stacks: take everything out once, no bank between batches
    "finish_watch": "Last inventory slot (28)",
    "object_count": "",
    "run_hours": "1-5.5",
    "safety_color": "(none)",
    "ge_check": False,
    "ge_color": "BLUE",
    **BREAK_DEFAULTS,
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
        "run_hours": str(values.get("run_hours", "1-5.5")),
    }


def fill_in(preset):
    """The raw form values of a preset, with defaults for settings it doesn't have yet."""
    values = upgrade_old_preset(dict(preset))
    if "finish_watch" not in values and "finish_early" in values:
        values["finish_watch"] = ("Last inventory slot (28)" if values["finish_early"]
                                  else "Off (timer only)")
    if values.get("finish_watch") not in FINISH_WATCH_OPTIONS:
        values["finish_watch"] = DEFAULTS["finish_watch"]
    return {key: values.get(key, default) for key, default in DEFAULTS.items()}


def parse_values(values):
    """Validate a preset (raw form values, see fill_in) and return the settings.
    Raises ValueError with a user-friendly message."""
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
    for i, row in enumerate(values["steps"], start=1):
        raw = {key: str(row.get(key, "")).strip() for key in STEP_FIELDS}
        if not any(raw.values()):
            continue
        if not all(raw[key] for key in STEP_FIELDS if key != "option"):
            raise ValueError(f"Step {i} is only partly filled in. Fill the first four boxes or clear them.")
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
            "option": to_int(raw["option"], f"Step {i} option", 1, 9) if raw["option"] else None,
        })
    if not steps:
        raise ValueError("Fill in at least one combine step.")

    bank_once = values["bank_once"]
    banking = values["banking"] or bank_once        # the stacks come out of the bank too
    bank_slots = []
    if banking:
        try:
            bank_slots = parse_slots(values["bank_slots"], hi=LAST_BANK_SLOT)
        except ValueError:
            raise ValueError(f"Bank slots must be numbers 0-{LAST_BANK_SLOT}, like 0, 0-3 or 1,3,8 (8 = first of the second row).")

    keep_text = values["keep_slots"].strip()
    try:
        keep_slots = parse_slots(keep_text) if keep_text else []
    except ValueError:
        raise ValueError("Locked slots must be numbers 0-27, like 0 or 0-1, or blank for none.")
    if len(keep_slots) > 27:
        raise ValueError("Leave at least one inventory slot free for materials.")

    if bank_once:
        if len(steps) != 1 or len(steps[0]["a"]) != 1 or len(steps[0]["b"]) != 1 or len(bank_slots) != 2:
            raise ValueError('"Take whole stacks out once" needs exactly one combine step, with one slot each for '
                             'Slot A and Slot B, and two bank slots to withdraw, like 0,1 (the tips and the bolts).')
        # The stacks go there, so no tool does. What's really locked is read off the game.
        keep_slots = [x for x in keep_slots if x not in steps[0]["a"] + steps[0]["b"]]

    try:
        run_hours = parse_hours(values["run_hours"])
    except ValueError:
        raise ValueError("Run duration must be a number like 3, or a range like 1-5.5.")

    breaks = parse_breaks(values)

    used = {"banker": values["bank_color"]}
    if values["ge_check"]:
        used["GE"] = values["ge_color"]
    if values["safety_color"] != "(none)":
        used["safety tile"] = values["safety_color"]
    clash = [c for c in set(used.values()) if list(used.values()).count(c) > 1]
    if clash:
        who = ", ".join(k for k, c in used.items() if c in clash)
        raise ValueError(f"{who} can't share the same highlight color ({', '.join(clash)}).")

    return {
        "steps": steps,
        "bank_tab": parse_bank_tab(values["bank_tab"]),
        "bank_slots": bank_slots,
        "keep_slots": keep_slots,
        "bank_color": values["bank_color"],
        "banking": banking,
        "bank_once": bank_once,
        "finish_watch": FINISH_WATCH_OPTIONS[values["finish_watch"]],
        "object_count": parse_count(values["object_count"], "How many objects"),
        "run_hours": run_hours,
        "safety_color": None if values["safety_color"] == "(none)" else values["safety_color"],
        "ge_color": values["ge_color"] if values["ge_check"] else None,
        **breaks,
        "camera_zoom": parse_zoom(values["camera_zoom"]),
    }


# ------------------------------------------------------------------------ UI
def get_user_inputs():
    result = {}
    preset_bar = PresetBar(PRESETS_FILE)

    window = tk.Tk()
    window.title("AIO Crafting Settings")
    window.resizable(False, False)

    form = {
        "bank_tab": tk.StringVar(),
        "bank_slots": tk.StringVar(),
        "keep_slots": tk.StringVar(),
        "bank_color": tk.StringVar(),
        "banking": tk.BooleanVar(),
        "bank_once": tk.BooleanVar(),
        "finish_watch": tk.StringVar(),
        "object_count": tk.StringVar(),
        "run_hours": tk.StringVar(),
        "safety_color": tk.StringVar(),
        "ge_check": tk.BooleanVar(),
        "ge_color": tk.StringVar(),
        **{key: tk.StringVar() for key in BREAK_DEFAULTS},
        "camera_zoom": tk.StringVar(),
    }
    step_rows = []  # each row: {"a": StringVar, "b": ..., "actions": ..., "ticks": ...}

    # ------------------------------------------------------------ step rows
    def add_step_row():
        row_index = len(step_rows)
        grid_row = row_index + 1  # row 0 is the header
        ttk.Label(steps_table, text=f"Step {row_index + 1}").grid(
            row=grid_row, column=0, sticky="w", pady=2, padx=(0, 8)
        )
        row = {}
        for col, (key, width) in enumerate(
            [("a", 8), ("b", 8), ("actions", 7), ("ticks", 6), ("option", 6)], start=1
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
        values = fill_in(values)
        set_steps(values.pop("steps"))
        for key, value in values.items():
            form[key].set(value)

    def snapshot():
        values = {key: var.get() for key, var in form.items()}
        values["steps"] = get_steps_raw()
        return values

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
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 16), pady=3)
        entry = ttk.Entry(parent, textvariable=var, width=width)
        entry.grid(row=row, column=1, sticky="e", pady=3)
        return entry

    # Presets
    preset_bar.build(window, make_section, snapshot, apply_values, parse_form)

    # Combine steps
    steps_frame = make_section("Combine steps (use Slot A on Slot B, then make it)")
    steps_table = ttk.Frame(steps_frame)
    steps_table.grid(row=0, column=0, sticky="w")
    for col, header in enumerate(["", "Slot A", "Slot B", "Actions", "Ticks", "Option"]):
        ttk.Label(steps_table, text=header, font=("TkDefaultFont", 9, "bold")).grid(
            row=0, column=col, padx=3, pady=(0, 2)
        )
    ttk.Button(steps_frame, text="+ Add step", command=add_step_row).grid(
        row=1, column=0, sticky="w", pady=(6, 0)
    )
    ttk.Label(
        steps_frame,
        text="Leave a row blank to skip it. Ticks: 1 = herbs, 2 = gems/arrows/potions/pies,\n"
             "3 = bows, 5 = bolt tips. Slots: one slot like 0, or safe slots like 0-6.\n"
             "Option: only when the game asks which item to make. The number key of the one you want;\n"
             "it is pressed the first time and after every login, then space. Blank = always space.",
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
    add_bank_tab_row(bank_frame, 1, form["bank_tab"])
    add_row(bank_frame, 2, "Bank slots to withdraw (e.g. 0-3 or 0,2):", form["bank_slots"])
    add_row(bank_frame, 3, "Locked slots, never deposited (knife, chisel, e.g. 0):", form["keep_slots"])
    ttk.Label(bank_frame, text="Safety tile color (stop if it's gone):").grid(
        row=5, column=0, sticky="w", padx=(0, 16), pady=3
    )
    ttk.Combobox(
        bank_frame, textvariable=form["safety_color"], values=["(none)"] + COLOR_OPTIONS,
        state="readonly", width=8,
    ).grid(row=5, column=1, sticky="e", pady=3)
    checks = ttk.Frame(bank_frame)
    checks.grid(row=4, column=0, columnspan=2, sticky="w", pady=2)
    ttk.Checkbutton(checks, text="Bank after every batch", variable=form["banking"]).pack(side="left", padx=(0, 16))
    ttk.Checkbutton(checks, text="Take whole stacks out once (bolts, arrows; 1 object = 1 set)",
                    variable=form["bank_once"]).pack(side="left")

    # Grand Exchange checks during breaks
    ge_frame = make_section("Grand Exchange (during breaks)")
    ttk.Checkbutton(ge_frame, text="Check the Grand Exchange during breaks, booth/clerk highlighted:",
                    variable=form["ge_check"]).grid(row=0, column=0, sticky="w", pady=2)    # one row: the window is tall
    ttk.Combobox(
        ge_frame, textvariable=form["ge_color"], values=COLOR_OPTIONS, state="readonly", width=8
    ).grid(row=0, column=1, sticky="e", pady=3)

    # Run settings
    run_frame = make_section("Run settings")
    count_entry = add_row(run_frame, 0, "How many objects (number, or range 1600-2400):", form["object_count"])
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
    x = window.winfo_screenwidth() - width - SCREEN_MARGIN
    y = max((window.winfo_screenheight() - window.winfo_reqheight()) // 2, 0)
    window.geometry(f"+{x}+{y}")   # position only, so "+ Add step" can grow the window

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

    count_entry.focus_set()
    window.mainloop()

    if not result:
        sys.exit(0)
    return result


def ask():
    """Show the settings window (or use the rotation's preset) and return the settings."""
    settings = get_user_inputs()
    for key, value in settings.items():
        print(f"{key}: {value}")
    return settings
