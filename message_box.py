import json
import os
import random
import sys
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

# Presets live in a small JSON file next to this script (easy to edit by hand).
PRESETS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets.json")

# Window placement: distance from the right edge of the screen, in pixels.
SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 400

TICK = 0.6  # seconds per game tick

ACTION_OPTIONS = [
    ("1 tick - Herbs into vials", "1"),
    ("2 ticks - Gem cutting, arrows, potions", "2"),
    ("3 ticks - Fletching bows", "3"),
    ("Custom (ticks)", "Custom"),
]

# Names must match the *_BGR constants in functions2.py
COLOR_OPTIONS = ["PINK", "GREEN", "BLUE", "RED", "YELLOW", "TEAL", "ORANGE", "PURPLE"]

# Presets saved before the switch to ticks stored seconds; map them across.
OLD_SECONDS_TO_TICKS = {"0.6": "1", "1.2": "2", "1.8": "3"}

# Raw form values (strings for text fields, bools for checkboxes).
DEFAULTS = {
    "inventory_slot_1": "0",
    "inventory_slot_2": "1",
    "action_choice": "3",
    "custom_time": "",
    "object_count": "",
    "batch_size": "27",
    "chisel_bolts": False,
    "break_every": "50",
    "banking": False,
    "combine_2_items": False,
    "bank_color": "PINK",
    "run_hours": "1-5.5",
}


# ---------------------------------------------------------------- presets I/O
def load_presets():
    """Return (presets_dict, last_used_name). Never raises on a bad file."""
    try:
        with open(PRESETS_FILE, "r", encoding="utf-8") as file:
            data = json.load(file)
        presets = data.get("presets", {})
        last_used = data.get("last_used", "")
        if not isinstance(presets, dict):
            return {}, ""
        return presets, last_used
    except (OSError, ValueError, AttributeError):
        return {}, ""


def save_presets(presets, last_used=""):
    try:
        with open(PRESETS_FILE, "w", encoding="utf-8") as file:
            json.dump(
                {"presets": presets, "last_used": last_used},
                file,
                indent=4,
            )
    except OSError as error:
        messagebox.showerror("Could not save presets", str(error))


# ------------------------------------------------------------------- parsing
def parse_slots(text):
    """'0-3' or '1,2,5' or '0-2,5' -> [0, 1, 2, 3] etc. First slot listed is the habit slot."""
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
        if not 0 <= slot <= 27:
            raise ValueError
    return list(dict.fromkeys(slots))  # drop duplicates, keep order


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


# ------------------------------------------------------------------------ UI
def get_user_inputs():
    result = {}
    presets, last_used = load_presets()

    window = tk.Tk()
    window.title("Script Settings")
    window.resizable(False, False)

    # One Tk variable per field so presets can read/write them all at once.
    form = {
        "inventory_slot_1": tk.StringVar(),
        "inventory_slot_2": tk.StringVar(),
        "action_choice": tk.StringVar(),
        "custom_time": tk.StringVar(),
        "object_count": tk.StringVar(),
        "batch_size": tk.StringVar(),
        "chisel_bolts": tk.BooleanVar(),
        "break_every": tk.StringVar(),
        "banking": tk.BooleanVar(),
        "combine_2_items": tk.BooleanVar(),
        "bank_color": tk.StringVar(),
        "run_hours": tk.StringVar(),
    }
    preset_var = tk.StringVar()

    def apply_values(values):
        values = dict(values)
        # Presets from before the switch to ticks: convert seconds -> ticks
        if values.get("action_choice") in OLD_SECONDS_TO_TICKS:
            values["action_choice"] = OLD_SECONDS_TO_TICKS[values["action_choice"]]
        elif values.get("action_choice") == "Custom" and values.get("custom_unit") != "ticks":
            try:
                values["custom_time"] = str(round(float(values["custom_time"]) / TICK))
            except (KeyError, ValueError):
                pass
        for key, var in form.items():
            var.set(values.get(key, DEFAULTS[key]))
        update_custom_entry()

    def snapshot():
        values = {key: var.get() for key, var in form.items()}
        values["custom_unit"] = "ticks"  # marks presets saved after the switch to ticks
        return values

    # ------------------------------------------------------------ validation
    def parse_form():
        """Validate the form and return the cleaned result dict.
        Raises ValueError with a user-friendly message."""

        def to_int(key, label):
            try:
                return int(form[key].get().strip())
            except ValueError:
                raise ValueError(f"{label} must be a whole number.")

        try:
            slots_1 = parse_slots(form["inventory_slot_1"].get())
        except ValueError:
            raise ValueError("Slot 1 must be numbers 0-27, like 0 or 0-13.")
        try:
            slots_2 = parse_slots(form["inventory_slot_2"].get())
        except ValueError:
            raise ValueError("Slot 2 must be numbers 0-27, like 1 or 14-27.")
        overlap = set(slots_1) & set(slots_2)
        if overlap:
            raise ValueError(
                f"Slot 1 and slot 2 can't share slots (both include {sorted(overlap)})."
            )
        try:
            run_hours = parse_hours(form["run_hours"].get())
        except ValueError:
            raise ValueError("Run duration must be a number like 3, or a range like 1-5.5.")

        object_count = to_int("object_count", "Object count")
        batch_size = to_int("batch_size", "Batch size")
        break_every = to_int("break_every", "Break every")

        if object_count <= 0:
            raise ValueError("Object count must be greater than 0.")
        if not 1 <= batch_size <= 27:
            raise ValueError("Batch size must be between 1 and 27.")
        if break_every <= 0:
            raise ValueError("Break every must be greater than 0.")

        choice = form["action_choice"].get()
        try:
            if choice == "Custom":
                action_ticks = int(form["custom_time"].get().strip())
            else:
                action_ticks = int(choice)
        except ValueError:
            raise ValueError("Action time must be a whole number of ticks.")
        if action_ticks <= 0:
            raise ValueError("Action time must be greater than 0.")

        return {
            "inventory_slots_1": slots_1,
            "inventory_slots_2": slots_2,
            "action_ticks": action_ticks,
            "action_time": round(action_ticks * TICK, 2),
            "object_count": object_count,
            "batch_size": batch_size,
            "chisel_bolts": form["chisel_bolts"].get(),
            "break_every": break_every,
            "banking": form["banking"].get(),
            "combine_2_items": form["combine_2_items"].get(),
            "bank_color": form["bank_color"].get(),
            "run_hours": run_hours,
        }

    # --------------------------------------------------------------- actions
    def update_custom_entry():
        if form["action_choice"].get() == "Custom":
            custom_entry.config(state="normal")
        else:
            form["custom_time"].set("")
            custom_entry.config(state="disabled")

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
            "Save preset",
            "Preset name:",
            initialvalue=preset_var.get(),
            parent=window,
        )
        if name is None:
            return
        name = name.strip()
        if not name:
            return

        if name in presets and not messagebox.askyesno(
            "Overwrite preset",
            f'A preset named "{name}" already exists. Overwrite it?',
            parent=window,
        ):
            return

        presets[name] = snapshot()
        save_presets(presets, name)
        refresh_preset_list()
        preset_var.set(name)

    def delete_preset():
        name = preset_var.get()
        if name not in presets:
            return
        if not messagebox.askyesno(
            "Delete preset",
            f'Delete the preset "{name}"?',
            parent=window,
        ):
            return
        del presets[name]
        save_presets(presets, "")
        refresh_preset_list()
        preset_var.set("")

    def submit(_event=None):
        try:
            result.update(parse_form())
        except ValueError as error:
            messagebox.showerror("Invalid input", str(error), parent=window)
            return

        name = preset_var.get()
        save_presets(presets, name if name in presets else "")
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
        ttk.Label(parent, text=label).grid(
            row=row, column=0, sticky="w", padx=(0, 16), pady=4
        )
        entry = ttk.Entry(parent, textvariable=var, width=width)
        entry.grid(row=row, column=1, sticky="e", pady=4)
        return entry

    # Presets
    preset_frame = make_section("Presets")
    preset_box = ttk.Combobox(
        preset_frame, textvariable=preset_var, state="readonly"
    )
    preset_box.grid(row=0, column=0, sticky="ew", padx=(0, 8))
    preset_box.bind("<<ComboboxSelected>>", on_preset_selected)
    ttk.Button(preset_frame, text="Save...", command=save_preset, width=8).grid(
        row=0, column=1, padx=(0, 6)
    )
    ttk.Button(preset_frame, text="Delete", command=delete_preset, width=8).grid(
        row=0, column=2
    )
    refresh_preset_list()

    # Inventory
    inventory_frame = make_section("Inventory (single slot like 0, or safe slots like 0-13)")
    add_row(inventory_frame, 0, "Slot 1 (tool or first item):", form["inventory_slot_1"])
    add_row(inventory_frame, 1, "Slot 2 (item it's used on):", form["inventory_slot_2"])

    # Action time
    action_frame = make_section("Action time (1 tick = 0.6 s)")
    for row, (text, value) in enumerate(ACTION_OPTIONS):
        ttk.Radiobutton(
            action_frame,
            text=text,
            variable=form["action_choice"],
            value=value,
            command=update_custom_entry,
        ).grid(row=row, column=0, sticky="w", pady=2)
    custom_entry = ttk.Entry(
        action_frame, textvariable=form["custom_time"], width=10, state="disabled"
    )
    custom_entry.grid(row=len(ACTION_OPTIONS) - 1, column=1, sticky="e", pady=2)

    # Run settings
    run_frame = make_section("Run settings")
    object_entry = add_row(run_frame, 0, "How many objects:", form["object_count"])
    add_row(run_frame, 1, "Batch size (1-27):", form["batch_size"])
    add_row(run_frame, 2, "Break chance (1 in N per roll):", form["break_every"])
    add_row(run_frame, 3, "Run duration (hours, or range 1-5.5):", form["run_hours"])

    # Options
    options_frame = make_section("Options")
    for row, (key, text) in enumerate(
        [
            ("chisel_bolts", "Chisel bolts?"),
        ]
    ):
        ttk.Checkbutton(options_frame, text=text, variable=form[key]).grid(
            row=row, column=0, sticky="w", pady=2
        )

    # Bank
    bank_frame = make_section("Bank")
    ttk.Label(bank_frame, text="Banker highlight color:").grid(
        row=0, column=0, sticky="w", padx=(0, 16), pady=4
    )
    ttk.Combobox(
        bank_frame, textvariable=form["bank_color"], values=COLOR_OPTIONS,
        state="readonly", width=8,
    ).grid(row=0, column=1, sticky="e", pady=4)
    ttk.Checkbutton(bank_frame, text="Banking?", variable=form["banking"]).grid(
        row=1, column=0, sticky="w", pady=2
    )
    ttk.Checkbutton(
        bank_frame, text="Combine 2 items? (withdraw 2 bank slots)", variable=form["combine_2_items"]
    ).grid(row=2, column=0, columnspan=2, sticky="w", pady=2)

    # Start
    ttk.Button(outer, text="Start", command=submit).pack(fill="x", ipady=4)

    # ----------------------------------------------------------- initial state
    apply_values(DEFAULTS)
    if last_used in presets:
        preset_var.set(last_used)
        apply_values(presets[last_used])

    window.bind("<Return>", submit)

    # Size the window to its content, then park it on the right of the screen.
    window.update_idletasks()
    width = max(window.winfo_reqwidth(), MIN_WINDOW_WIDTH)
    height = window.winfo_reqheight()
    x = window.winfo_screenwidth() - width - SCREEN_MARGIN
    y = max((window.winfo_screenheight() - height) // 2, 0)
    window.geometry(f"{width}x{height}+{x}+{y}")

    object_entry.focus_set()
    window.mainloop()

    # Window closed without pressing Start: stop instead of crashing later.
    if not result:
        sys.exit(0)

    return result


settings = get_user_inputs()

inventory_slots_1 = settings["inventory_slots_1"]
inventory_slots_2 = settings["inventory_slots_2"]
action_ticks = settings["action_ticks"]
action_time = settings["action_time"]
object_count = settings["object_count"]
batch_size = settings["batch_size"]
chisel_bolts = settings["chisel_bolts"]
break_every = settings["break_every"]
banking = settings["banking"]
combine_2_items = settings["combine_2_items"]
bank_color = settings["bank_color"]
run_hours = settings["run_hours"]

for key, value in settings.items():
    print(f"{key}: {value}")
