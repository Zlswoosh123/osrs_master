import json
import os
import random
import sys
import tkinter as tk
from tkinter import filedialog, messagebox, simpledialog, ttk

# Presets live in their own JSON file so they don't mix with AIO_Crafting's presets.
HERE = os.path.dirname(os.path.abspath(__file__))
PRESETS_FILE = os.path.join(HERE, "processing_presets.json")
IMAGES_DIR = os.path.join(HERE, "images")
MAX_BREAK_MIN = 14  # in-game logout timer is 15 min; long breaks stay under it

SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 420

# Names must match the *_BGR constants in functions2.py
COLOR_OPTIONS = ["GREEN", "PINK", "BLUE", "RED", "YELLOW", "TEAL", "ORANGE", "PURPLE"]

# Raw form values (strings for text fields, bools for checkboxes).
DEFAULTS = {
    "processor_color": "GREEN",
    "walk_ticks": "6",
    "actions_per_trip": "27",
    "ticks_per_action": "5",
    "use_inv_slot": False,
    "inv_slots": "0",
    "bank_slot": "0",
    "use_done_check": False,
    "done_image": "",
    "total_actions": "",
    "run_hours": "1-5.5",
    "break_every": "100",
    "long_break_every": "25-70",
    "long_break_length": "5-13",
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
            json.dump({"presets": presets, "last_used": last_used}, file, indent=4)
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


def parse_minutes_range(text, label, max_value=None):
    """'25-70' -> (25.0, 70.0), '8' -> (8.0, 8.0), blank -> None (turned off)."""
    text = text.replace(" ", "")
    if not text:
        return None
    try:
        if "-" in text:
            a, b = (float(v) for v in text.split("-", 1))
            lo, hi = min(a, b), max(a, b)
        else:
            lo = hi = float(text)
    except ValueError:
        raise ValueError(f"{label} must be minutes like 8 or a range like 5-13, or blank for off.")
    if lo <= 0:
        raise ValueError(f"{label} must be greater than 0.")
    if max_value is not None and hi > max_value:
        raise ValueError(f"{label} can't go above {max_value} min (stays under the in-game logout timer).")
    return lo, hi


# ------------------------------------------------------------------------ UI
def get_user_inputs():
    result = {}
    presets, last_used = load_presets()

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

        use_done_check = form["use_done_check"].get()
        done_image = form["done_image"].get().strip()
        if use_done_check:
            if not done_image:
                raise ValueError("Pick an image for the done check, or untick it.")
            if not os.path.isfile(os.path.join(IMAGES_DIR, done_image)):
                raise ValueError(f'"{done_image}" was not found in the images folder.')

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

        return {
            "processor_color": form["processor_color"].get(),
            "walk_ticks": to_int("walk_ticks", "Walk to processor", 1),
            "actions_per_trip": to_int("actions_per_trip", "Actions per trip", 1, 28),
            "ticks_per_action": to_int("ticks_per_action", "Ticks per action", 1),
            "use_inv_slot": use_inv_slot,
            "inv_slots": inv_slots,
            "bank_slot": to_int("bank_slot", "Bank slot", 0, 3),
            "use_done_check": use_done_check,
            "done_image": done_image if use_done_check else "",
            "total_actions": to_int("total_actions", "Total actions", 1),
            "run_hours": run_hours,
            "break_every": to_int("break_every", "Break every", 1),
            "long_break_every": break_every_min,
            "long_break_length": break_length_min,
        }

    # --------------------------------------------------------------- actions
    def update_enabled_fields():
        inv_entry.config(state="normal" if form["use_inv_slot"].get() else "disabled")
        state = "normal" if form["use_done_check"].get() else "disabled"
        image_entry.config(state=state)
        browse_button.config(state=state)

    def browse_image():
        path = filedialog.askopenfilename(
            parent=window,
            title="Pick the done-check image",
            initialdir=IMAGES_DIR,
            filetypes=[("Images", "*.png *.PNG *.jpg"), ("All files", "*.*")],
        )
        if not path:
            return
        if os.path.normcase(os.path.dirname(os.path.abspath(path))) != os.path.normcase(IMAGES_DIR):
            messagebox.showerror("Wrong folder", "Pick an image from the images folder.", parent=window)
            return
        form["done_image"].set(os.path.basename(path))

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
        save_presets(presets, name)
        refresh_preset_list()
        preset_var.set(name)

    def delete_preset():
        name = preset_var.get()
        if name not in presets:
            return
        if not messagebox.askyesno("Delete preset", f'Delete the preset "{name}"?', parent=window):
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
        done_frame, text="Stop waiting early when this image is gone from inventory",
        variable=form["use_done_check"], command=update_enabled_fields,
    ).grid(row=0, column=0, columnspan=3, sticky="w", pady=(0, 4))
    image_entry = ttk.Entry(done_frame, textvariable=form["done_image"], width=24)
    image_entry.grid(row=1, column=0, columnspan=2, sticky="ew", padx=(0, 8))
    browse_button = ttk.Button(done_frame, text="Browse...", command=browse_image, width=9)
    browse_button.grid(row=1, column=2)

    # Run settings
    run_frame = make_section("Run settings")
    total_entry = add_row(run_frame, 0, "Total actions to do:", form["total_actions"])
    add_row(run_frame, 1, "Run duration (hours, or range 1-5.5):", form["run_hours"])
    add_row(run_frame, 2, "Break chance (1 in N per roll):", form["break_every"])
    add_row(run_frame, 3, "Long break every (min, e.g. 25-70):", form["long_break_every"])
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
    window.mainloop()

    # Window closed without pressing Start: stop instead of crashing later.
    if not result:
        sys.exit(0)
    return result


settings = get_user_inputs()

for key, value in settings.items():
    print(f"{key}: {value}")