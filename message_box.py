import json
import os
import sys
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

# Presets live in a small JSON file next to this script (easy to edit by hand).
PRESETS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "presets.json")

# Window placement: distance from the right edge of the screen, in pixels.
SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 400

ACTION_OPTIONS = [
    ("0.6 s - Herbs into vials", "0.6"),
    ("1.2 s - Gem cutting, arrows, potions", "1.2"),
    ("1.8 s - Fletching bows", "1.8"),
    ("Custom", "Custom"),
]

# Raw form values (strings for text fields, bools for checkboxes).
DEFAULTS = {
    "inventory_slot_1": "0",
    "inventory_slot_2": "1",
    "action_choice": "1.8",
    "custom_time": "",
    "object_count": "",
    "batch_size": "27",
    "chisel_bolts": False,
    "break_every": "50",
    "banking": False,
    "combine_2_items": False,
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
    }
    preset_var = tk.StringVar()

    def apply_values(values):
        for key, var in form.items():
            var.set(values.get(key, DEFAULTS[key]))
        update_custom_entry()

    def snapshot():
        return {key: var.get() for key, var in form.items()}

    # ------------------------------------------------------------ validation
    def parse_form():
        """Validate the form and return the cleaned result dict.
        Raises ValueError with a user-friendly message."""

        def to_int(key, label):
            try:
                return int(form[key].get().strip())
            except ValueError:
                raise ValueError(f"{label} must be a whole number.")

        slot_1 = to_int("inventory_slot_1", "Inventory slot 1")
        slot_2 = to_int("inventory_slot_2", "Inventory slot 2")
        object_count = to_int("object_count", "Object count")
        batch_size = to_int("batch_size", "Batch size")
        break_every = to_int("break_every", "Break every")

        if not 0 <= slot_1 <= 27:
            raise ValueError("Inventory slot 1 must be between 0 and 27.")
        if not 0 <= slot_2 <= 27:
            raise ValueError("Inventory slot 2 must be between 0 and 27.")
        if object_count <= 0:
            raise ValueError("Object count must be greater than 0.")
        if not 1 <= batch_size <= 27:
            raise ValueError("Batch size must be between 1 and 27.")
        if break_every <= 0:
            raise ValueError("Break every must be greater than 0.")

        choice = form["action_choice"].get()
        try:
            if choice == "Custom":
                action_time = float(form["custom_time"].get().strip())
            else:
                action_time = float(choice)
        except ValueError:
            raise ValueError("Action time must be a number.")
        if action_time <= 0:
            raise ValueError("Action time must be greater than 0.")

        return {
            "inventory_slot_1": slot_1,
            "inventory_slot_2": slot_2,
            "action_time": action_time,
            "object_count": object_count,
            "batch_size": batch_size,
            "chisel_bolts": form["chisel_bolts"].get(),
            "break_every": break_every,
            "banking": form["banking"].get(),
            "combine_2_items": form["combine_2_items"].get(),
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
    inventory_frame = make_section("Inventory")
    add_row(inventory_frame, 0, "Inventory slot 1 (0-27):", form["inventory_slot_1"])
    add_row(inventory_frame, 1, "Inventory slot 2 (0-27):", form["inventory_slot_2"])

    # Action time
    action_frame = make_section("Action time")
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
    add_row(run_frame, 2, "Break every:", form["break_every"])

    # Options
    options_frame = make_section("Options")
    for row, (key, text) in enumerate(
        [
            ("chisel_bolts", "Chisel bolts?"),
            ("banking", "Banking?"),
            ("combine_2_items", "Combine 2 items?"),
        ]
    ):
        ttk.Checkbutton(options_frame, text=text, variable=form[key]).grid(
            row=row, column=0, sticky="w", pady=2
        )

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

inventory_slot_1 = settings["inventory_slot_1"]
inventory_slot_2 = settings["inventory_slot_2"]
action_time = settings["action_time"]
object_count = settings["object_count"]
batch_size = settings["batch_size"]
chisel_bolts = settings["chisel_bolts"]
break_every = settings["break_every"]
banking = settings["banking"]
combine_2_items = settings["combine_2_items"]

print("Inventory slot 1:", inventory_slot_1)
print("Inventory slot 2:", inventory_slot_2)
print("Action time:", action_time)
print("Object count:", object_count)
print("Batch size:", batch_size)
print("Chisel bolts:", chisel_bolts)
print("Break every:", break_every)
print("Banking:", banking)
print("Combine 2 items:", combine_2_items)