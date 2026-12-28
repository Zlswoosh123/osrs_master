"""Settings window for AIO_Gathering (woodcutting, mining, fishing, amethyst...)."""
import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

from ui_common import PresetBar, parse_count, parse_hours, parse_zoom, parse_minutes_range, parse_slots

HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(HERE, "gathering_presets.json")
MAX_BREAK_MIN = 14  # in-game logout timer is 15 min; long breaks stay under it

SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 440

# Names must match the *_BGR constants in functions2.py
COLOR_OPTIONS = ["GREEN", "PINK", "BLUE", "RED", "YELLOW", "TEAL", "ORANGE", "PURPLE"]
FULL_ACTIONS = ["Drop", "Bank nearby", "Teleport bank", "Process in inventory", "Pause for manual banking"]

# Raw form values (strings for text fields, bools for checkboxes).
DEFAULTS = {
    # Resource
    "resource_color": "BLUE",
    "use_skill_box": True,
    "stall_secs": "60",
    "respawn_wait": "20",
    "max_hops": "15",
    "hop_list": "",
    # Inventory
    "keep_slots": "0",
    "container_slot": "",
    "use_spec": False,
    "drop_gems": False,
    # Full inventory
    "full_action": "Drop",
    "banker_color": "PINK",
    "tele_out_slot": "27",
    "tele_back_slot": "26",
    "tele_wait": "5",
    "path_color": "(none)",
    "process_a": "0",
    "process_b": "1",
    "process_space": True,
    "process_ticks": "2",
    # Run
    "total_items": "",
    "run_hours": "1-5.5",
    "break_every": "10",
    "long_break_every": "10-35",
    "long_break_length": "5-13",
    "camera_zoom": "",
}


def fill_in(preset):
    """The raw form values of a preset, with defaults for settings it doesn't have yet."""
    return {key: preset.get(key, default) for key, default in DEFAULTS.items()}


def parse_values(values):
    """Validate a preset (raw form values) and return the settings. Raises ValueError with a
    user-friendly message."""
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

    def one_slot(key, label):
        return to_int(key, label, 0, 27)

    keep_text = values["keep_slots"].strip()
    try:
        keep = parse_slots(keep_text) if keep_text else []
    except ValueError:
        raise ValueError("Keep slots must be numbers 0-27, like 0 or 0-2,27 (or blank).")

    container_text = values["container_slot"].strip()
    container = one_slot("container_slot", "Container slot") if container_text else None

    hop_text = values["hop_list"].strip()
    hop_list = []
    if hop_text:
        try:
            hop_list = [int(w) for w in hop_text.replace(" ", "").split(",") if w]
        except ValueError:
            raise ValueError("Hop worlds must be world numbers separated by commas, like 301,308,316.")
        if any(w < 300 or w > 700 for w in hop_list) or len(hop_list) < 2:
            raise ValueError("Hop worlds: give at least two world numbers (300-700).")

    action = values["full_action"]
    extra = {}
    colors = {"resource": values["resource_color"]}
    if action in ("Bank nearby", "Teleport bank"):
        colors["banker"] = values["banker_color"]
    if action == "Teleport bank":
        extra["tele_out_slot"] = one_slot("tele_out_slot", "Teleport-to-bank slot")
        extra["tele_back_slot"] = one_slot("tele_back_slot", "Teleport-back slot")
        if extra["tele_out_slot"] == extra["tele_back_slot"]:
            raise ValueError("The two teleport slots must be different.")
        try:
            extra["tele_wait"] = float(values["tele_wait"])
        except ValueError:
            raise ValueError("Teleport wait must be a number of seconds, like 5.")
        path = values["path_color"]
        extra["path_color"] = None if path == "(none)" else path
        if extra["path_color"]:
            colors["path"] = extra["path_color"]
    if action == "Process in inventory":
        extra["process_a"] = one_slot("process_a", "Process: tool slot (A)")
        extra["process_b"] = one_slot("process_b", "Process: item slot (B)")
        if extra["process_a"] == extra["process_b"]:
            raise ValueError("Process slots A and B must be different.")
        extra["process_space"] = values["process_space"]
        extra["process_ticks"] = to_int("process_ticks", "Ticks per item processed", 1, 20)

    if values["use_skill_box"]:
        box_clash = [k for k, c in colors.items() if c in ("GREEN", "RED")]
        if box_clash:
            raise ValueError(f"{', '.join(box_clash)}: GREEN and RED are the skill box's title colors, "
                             "so they'd be mistaken for each other. Pick another color, or turn off "
                             "the skill box option.")
    names = list(colors.values())
    clash = sorted({c for c in names if names.count(c) > 1})
    if clash:
        who = ", ".join(k for k, c in colors.items() if c in clash)
        raise ValueError(f"{who} can't share the same highlight color ({', '.join(clash)}).")

    total_text = values["total_items"].strip()
    total = parse_count(total_text, "Items to gather") if total_text else None
    try:
        run_hours = parse_hours(values["run_hours"])
    except ValueError:
        raise ValueError("Run duration must be a number like 3, or a range like 1-5.5.")
    break_every_min = parse_minutes_range(values["long_break_every"], "Long break every")
    break_length_min = parse_minutes_range(values["long_break_length"], "Long break length",
                                           MAX_BREAK_MIN)
    if (break_every_min is None) != (break_length_min is None):
        raise ValueError("Fill in both long break boxes, or leave both blank to turn them off.")

    return dict(
        resource_color=values["resource_color"],
        use_skill_box=values["use_skill_box"],
        stall_secs=to_int("stall_secs", "Stall timeout", 10, 900),
        respawn_wait=to_int("respawn_wait", "Wait for respawn", 0, 600),
        max_hops=to_int("max_hops", "Max hops in a row", 1, 200),
        hop_list=hop_list,
        keep_slots=keep,
        container_slot=container,
        use_spec=values["use_spec"],
        drop_gems=values["drop_gems"],
        full_action=action,
        banker_color=values["banker_color"],
        total_items=total,
        run_hours=run_hours,
        camera_zoom=parse_zoom(values["camera_zoom"]),
        break_every=to_int("break_every", "Break chance", 1),
        long_break_every=break_every_min,
        long_break_length=break_length_min,
        **extra,
    )


def kept_slots(settings):
    """Every inventory slot that is never dropped or deposited: the keep slots plus the
    container, teleport items and processing tool the settings point at."""
    others = [settings.get(key) for key in ("container_slot", "tele_out_slot", "tele_back_slot", "process_a")]
    return sorted(set(settings["keep_slots"]) | {slot for slot in others if slot is not None})


# ------------------------------------------------------------------------ UI
def get_user_inputs():
    result = {}
    preset_bar = PresetBar(PRESETS_FILE)

    window = tk.Tk()
    window.title("Gathering Settings")
    window.resizable(False, False)

    form = {key: (tk.BooleanVar() if isinstance(value, bool) else tk.StringVar())
            for key, value in DEFAULTS.items()}

    def apply_values(values):
        for key, value in fill_in(values).items():
            form[key].set(value)
        show_action_frame()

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

    def add_combo(parent, row, label, var, values, width=10):
        ttk.Label(parent, text=label).grid(row=row, column=0, sticky="w", padx=(0, 16), pady=3)
        box = ttk.Combobox(parent, textvariable=var, values=values, state="readonly", width=width)
        box.grid(row=row, column=1, sticky="e", pady=3)
        return box

    def add_check(parent, row, label, var):
        ttk.Checkbutton(parent, text=label, variable=var).grid(row=row, column=0, columnspan=2,
                                                              sticky="w", pady=3)

    preset_bar.build(window, make_section, snapshot, apply_values, parse_form)

    res = make_section("Resource (tree / rock / fishing spot)")
    add_combo(res, 0, "Resource highlight color:", form["resource_color"], COLOR_OPTIONS)
    add_check(res, 1, "Use the RuneLite skill box (green = gathering, red = stopped)", form["use_skill_box"])
    add_row(res, 2, "Click again if no new item for (s):", form["stall_secs"])
    add_row(res, 3, "None highlighted: wait for respawn (s), then hop:", form["respawn_wait"])
    add_row(res, 4, "Stop after this many hops in a row with nothing:", form["max_hops"])
    add_row(res, 5, "Hop worlds (blank = members list, or 301,308,...):", form["hop_list"], width=14)

    inv = make_section("Inventory")
    add_row(inv, 0, "Keep slots, never dropped/deposited (e.g. 0 or 0-2):", form["keep_slots"])
    add_row(inv, 1, "Container slot (log basket, gem bag, fish barrel; blank = none):",
            form["container_slot"])
    add_check(inv, 2, "Use special attack (spec orb) every 5-6.5 min", form["use_spec"])
    add_check(inv, 3, "Drop uncut gems while gathering (gem_icon*.png)", form["drop_gems"])

    full = make_section("When the inventory is full")
    action_box = add_combo(full, 0, "Do this:", form["full_action"], FULL_ACTIONS, width=18)
    action_frames = {}

    f = make_section("Bank nearby", full, pack=False)
    add_combo(f, 0, "Banker / booth highlight color:", form["banker_color"], COLOR_OPTIONS)
    ttk.Label(f, text="Deposits all (locked/keep slots stay), empties the container,\n"
                      "closes the bank, then clicks the resource again.").grid(row=1, column=0, columnspan=2, sticky="w")
    action_frames["Bank nearby"] = f

    f = make_section("Teleport bank", full, pack=False)
    add_combo(f, 0, "Banker / booth highlight color:", form["banker_color"], COLOR_OPTIONS)
    add_row(f, 1, "Teleport-to-bank item slot:", form["tele_out_slot"])
    add_row(f, 2, "Teleport-back item slot:", form["tele_back_slot"])
    add_row(f, 3, "Wait after a teleport (s):", form["tele_wait"])
    add_combo(f, 4, "Path color to click until the resource shows:", form["path_color"],
              ["(none)"] + COLOR_OPTIONS)
    action_frames["Teleport bank"] = f

    f = make_section("Process in inventory", full, pack=False)
    add_row(f, 0, "Tool slot (A), e.g. chisel / hammer:", form["process_a"])
    add_row(f, 1, "Item slot (B), first resource:", form["process_b"])
    add_check(f, 2, "Press space after (make menu)", form["process_space"])
    add_row(f, 3, "Ticks per item processed:", form["process_ticks"])
    action_frames["Process in inventory"] = f

    f = make_section("Pause for manual banking", full, pack=False)
    ttk.Label(f, text="A popup appears (with a beep) when the inventory is full. Bank by hand,\n"
                      "come back to the spot, then press Resume - or Stop to end the run.\n"
                      "Time spent banking doesn't count toward the run duration.").grid(
        row=0, column=0, columnspan=2, sticky="w")
    action_frames["Pause for manual banking"] = f

    ttk.Label(full, text="Drop: shift-drops everything except keep slots.").grid(
        row=2, column=0, columnspan=2, sticky="w")
    drop_note = full.grid_slaves(row=2, column=0)[0]

    def show_action_frame(_event=None):
        for name, frame in action_frames.items():
            frame.grid_forget()
        drop_note.grid_forget()
        chosen = form["full_action"].get()
        if chosen in action_frames:
            action_frames[chosen].grid(row=1, column=0, columnspan=2, sticky="ew", pady=(6, 0))
        else:
            drop_note.grid(row=2, column=0, columnspan=2, sticky="w")
        window.update_idletasks()

    action_box.bind("<<ComboboxSelected>>", show_action_frame)

    run = make_section("Run settings")
    total_entry = add_row(run, 0, "Items to gather (number, range 1600-2400, or blank):", form["total_items"])
    add_row(run, 1, "Run duration (hours, or range 1-5.5):", form["run_hours"])
    add_row(run, 2, "Break chance (1 in N per inventory):", form["break_every"])
    add_row(run, 3, "Long break every (min, e.g. 10-35):", form["long_break_every"])
    add_row(run, 4, "Long break length (min, e.g. 5-13):", form["long_break_length"])
    add_row(run, 5, "Camera zoom (ctrl = Camera plugin reset, or notches out; blank = off):", form["camera_zoom"])

    ttk.Button(outer, text="Start", command=submit).pack(fill="x", ipady=4)

    apply_values(DEFAULTS)
    preset_bar.select_last_used()

    window.bind("<Return>", submit)
    window.update_idletasks()
    width = max(window.winfo_reqwidth(), MIN_WINDOW_WIDTH)
    height = window.winfo_reqheight()
    x = window.winfo_screenwidth() - width - SCREEN_MARGIN
    y = max((window.winfo_screenheight() - height) // 2, 0)
    window.geometry(f"+{x}+{y}")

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

    if not result:
        sys.exit(0)
    return result


def ask():
    """Show the settings window (or use the rotation's preset) and return the settings."""
    settings = get_user_inputs()
    for key, value in settings.items():
        print(f"{key}: {value}")
    return settings
