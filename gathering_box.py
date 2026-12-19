"""Settings window for AIO_gathering.

Call get_settings() to show the window. It returns a dict with the general
settings plus the settings for the chosen activity, or exits if the window is
closed without pressing Start.
"""
import json
import os
import sys
import tkinter as tk
from tkinter import messagebox, simpledialog, ttk

# Presets live in a small JSON file next to this script (easy to edit by hand).
PRESETS_FILE = os.path.join(
    os.path.dirname(os.path.abspath(__file__)), "gathering_presets.json"
)

# Window placement: distance from the right / top edge of the screen, in pixels.
WINDOW_WIDTH = 420
SCREEN_MARGIN = 40
SCREEN_TOP = 80

# To add an activity: add its name here, give it a section in the layout below,
# add its fields to DEFAULTS, and handle it in parse_form().
ACTIVITY_NAMES = ("Woodcutting", "Fishing")
FISHING_ACTIONS = ("drop", "bank", "eel")

# Raw form values (strings for text fields, bools for checkboxes).
# These match the defaults that used to live in runtime_vars.py.
DEFAULTS = {
    "activity": "Woodcutting",
    "run_duration_hours": "3",
    "exclude": "0-9",
    # Woodcutting
    "log_basket": True,
    "chop_delay": "100",
    "wc_spec": True,
    # Fishing
    "fish_barrel": False,
    "fishing_action": "drop",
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


# ---------------------------------------------------------------- validation
def parse_slots(text):
    """'0-9, 27' -> [0, 1, ..., 9, 27]. Raises ValueError on bad input."""
    slots = set()
    for token in text.replace(" ", "").split(","):
        if not token:
            continue
        try:
            if "-" in token:
                start, end = (int(part) for part in token.split("-", 1))
                if start > end:
                    raise ValueError
                values = range(start, end + 1)
            else:
                values = [int(token)]
        except ValueError:
            raise ValueError(
                f'"{token}" is not a valid slot or range (use something like 0-9, 27).'
            )
        for slot in values:
            if not 0 <= slot <= 27:
                raise ValueError("Protected slots must be between 0 and 27.")
            slots.add(slot)
    return sorted(slots)


# ------------------------------------------------------------------------ UI
def get_settings():
    result = {}
    presets, last_used = load_presets()

    window = tk.Tk()
    window.title("Gathering Settings")
    window.resizable(False, False)

    # One Tk variable per field so presets can read/write them all at once.
    form = {
        "activity": tk.StringVar(),
        "run_duration_hours": tk.StringVar(),
        "exclude": tk.StringVar(),
        "log_basket": tk.BooleanVar(),
        "chop_delay": tk.StringVar(),
        "wc_spec": tk.BooleanVar(),
        "fish_barrel": tk.BooleanVar(),
        "fishing_action": tk.StringVar(),
    }
    preset_var = tk.StringVar()

    def snapshot():
        return {key: var.get() for key, var in form.items()}

    def apply_values(values):
        for key, var in form.items():
            var.set(values.get(key, DEFAULTS[key]))
        show_activity()

    def parse_form():
        """Validate the form and return the cleaned settings dict for the
        chosen activity. Raises ValueError with a friendly message."""
        activity = form["activity"].get()
        if activity not in ACTIVITY_NAMES:
            raise ValueError("Choose an activity.")

        try:
            hours = float(form["run_duration_hours"].get().strip())
        except ValueError:
            raise ValueError("Run duration must be a number of hours.")
        if hours <= 0:
            raise ValueError("Run duration must be greater than 0.")

        settings = {
            "activity": activity,
            "run_duration_hours": hours,
            "exclude": parse_slots(form["exclude"].get()),
        }

        if activity == "Woodcutting":
            try:
                chop_delay = int(form["chop_delay"].get().strip())
            except ValueError:
                raise ValueError("Chop delay must be a whole number of seconds.")
            if chop_delay <= 0:
                raise ValueError("Chop delay must be greater than 0.")
            settings["log_basket"] = form["log_basket"].get()
            settings["chop_delay"] = chop_delay
            settings["wc_spec"] = form["wc_spec"].get()

        elif activity == "Fishing":
            action = form["fishing_action"].get()
            if action not in FISHING_ACTIONS:
                raise ValueError("Choose a fishing action.")
            settings["fish_barrel"] = form["fish_barrel"].get()
            settings["fishing_action"] = action

        return settings

    # --------------------------------------------------------------- actions
    def show_activity(_event=None):
        wc_frame.pack_forget()
        fish_frame.pack_forget()
        if form["activity"].get() == "Fishing":
            fish_frame.pack(fill="x")
        else:
            wc_frame.pack(fill="x")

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
            "Delete preset", f'Delete the preset "{name}"?', parent=window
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

    def make_section(title, parent=None):
        frame = ttk.LabelFrame(parent or outer, text=title, padding=12)
        frame.columnconfigure(0, weight=1)
        return frame

    def add_row(parent, row, label, var, width=10):
        ttk.Label(parent, text=label).grid(
            row=row, column=0, sticky="w", padx=(0, 16), pady=4
        )
        entry = ttk.Entry(parent, textvariable=var, width=width)
        entry.grid(row=row, column=1, sticky="e", pady=4)
        return entry

    def add_check(parent, row, text, var):
        ttk.Checkbutton(parent, text=text, variable=var).grid(
            row=row, column=0, columnspan=2, sticky="w", pady=3
        )

    # Presets
    preset_frame = make_section("Presets")
    preset_frame.pack(fill="x", pady=(0, 10))
    preset_box = ttk.Combobox(preset_frame, textvariable=preset_var, state="readonly")
    preset_box.grid(row=0, column=0, sticky="ew", padx=(0, 8))
    preset_box.bind("<<ComboboxSelected>>", on_preset_selected)
    ttk.Button(preset_frame, text="Save...", command=save_preset, width=8).grid(
        row=0, column=1, padx=(0, 6)
    )
    ttk.Button(preset_frame, text="Delete", command=delete_preset, width=8).grid(
        row=0, column=2
    )
    refresh_preset_list()

    # Activity + general settings
    general_frame = make_section("General")
    general_frame.pack(fill="x", pady=(0, 10))
    ttk.Label(general_frame, text="Activity:").grid(
        row=0, column=0, sticky="w", padx=(0, 16), pady=4
    )
    activity_box = ttk.Combobox(
        general_frame,
        textvariable=form["activity"],
        values=ACTIVITY_NAMES,
        state="readonly",
        width=14,
    )
    activity_box.grid(row=0, column=1, sticky="e", pady=4)
    activity_box.bind("<<ComboboxSelected>>", show_activity)
    duration_entry = add_row(
        general_frame, 1, "Run duration (hours):", form["run_duration_hours"]
    )
    add_row(
        general_frame, 2, "Protected slots (e.g. 0-9, 27):", form["exclude"], width=12
    )

    # Activity-specific sections share one holder; only one is shown at a time.
    holder = ttk.Frame(outer)
    holder.pack(fill="x", pady=(0, 10))

    wc_frame = make_section("Woodcutting", holder)
    add_check(wc_frame, 0, "Log basket / plank sack (inventory slot 1)", form["log_basket"])
    add_check(wc_frame, 1, "Use special attack", form["wc_spec"])
    add_row(wc_frame, 2, "Chop delay (seconds):", form["chop_delay"])

    fish_frame = make_section("Fishing", holder)
    ttk.Label(fish_frame, text="When inventory is full:").grid(
        row=0, column=0, sticky="w", padx=(0, 16), pady=4
    )
    ttk.Combobox(
        fish_frame,
        textvariable=form["fishing_action"],
        values=FISHING_ACTIONS,
        state="readonly",
        width=8,
    ).grid(row=0, column=1, sticky="e", pady=4)
    add_check(fish_frame, 1, "Fish barrel (inventory slot 1)", form["fish_barrel"])

    # Start
    ttk.Button(outer, text="Start", command=submit).pack(fill="x", ipady=4)

    # ----------------------------------------------------------- initial state
    apply_values(DEFAULTS)
    if last_used in presets:
        preset_var.set(last_used)
        apply_values(presets[last_used])

    window.bind("<Return>", submit)

    # Width stays fixed; height follows whichever activity section is showing.
    window.update_idletasks()
    width = max(window.winfo_reqwidth(), WINDOW_WIDTH)
    window.minsize(width, 0)
    x = window.winfo_screenwidth() - width - SCREEN_MARGIN
    window.geometry(f"+{x}+{SCREEN_TOP}")

    duration_entry.focus_set()
    window.mainloop()

    # Window closed without pressing Start: stop instead of crashing later.
    if not result:
        sys.exit(0)

    return result


if __name__ == "__main__":
    print(get_settings())