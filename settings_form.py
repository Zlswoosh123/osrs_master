"""Builds a settings window from a list of fields, so a new script only has to say what it
asks for. Same look, presets and rotation support as herb_clean_box.py and the others.

    settings = settings_form.ask('Gem Crab Settings', 'gem_crab_presets.json', [
        ('Special attack', [Check('use_spec', 'Use the special attack', True), ...]),
        run_section(),
    ])

Text fields carry a parse function: it gets the typed text and returns the value, or raises
ValueError with a message for the user.
"""
import os
import sys
import tkinter as tk
from collections import namedtuple
from tkinter import messagebox, simpledialog, ttk

from ui_common import (load_presets, parse_count, parse_hours, parse_minutes_range, parse_slots, parse_zoom,
                       save_presets)

HERE = os.path.dirname(os.path.abspath(__file__))
MAX_BREAK_MIN = 14      # in-game logout timer is 15 min; long breaks stay under it
SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 420

Text = namedtuple('Text', 'key label default parse')
Check = namedtuple('Check', 'key label default')
Choice = namedtuple('Choice', 'key label default options')


# ------------------------------------------------------------------ parsers for Text fields
def whole(label, lo, hi):
    """A whole number from lo to hi."""
    def parse(text):
        try:
            value = int(text.strip())
        except ValueError:
            raise ValueError(f'{label} must be a whole number.')
        if not lo <= value <= hi:
            raise ValueError(f'{label} must be from {lo} to {hi}.')
        return value
    return parse


def whole_range(label, lo, hi, optional=False):
    """'80-98' -> (80, 98), '25' -> (25, 25). Blank -> None if optional."""
    def parse(text):
        text = text.replace(' ', '')
        if not text and optional:
            return None
        try:
            ends = [int(v) for v in text.split('-')]
        except ValueError:
            ends = []
        if len(ends) not in (1, 2):
            raise ValueError(f'{label} must be a number like {lo}, or a range like {lo}-{hi}.')
        a, b = min(ends), max(ends)
        if a < lo or b > hi:
            raise ValueError(f'{label} must stay between {lo} and {hi}.')
        return a, b
    return parse


def count_or_blank(label):
    """'500' or '400-600' (picked at Start); blank -> None, no limit."""
    return lambda text: parse_count(text, label) if text.strip() else None


def slots(label, optional=True):
    """'0' or '0-2,5' -> list of inventory slots. Blank -> [] if optional."""
    def parse(text):
        if not text.strip() and optional:
            return []
        try:
            return parse_slots(text)
        except ValueError:
            raise ValueError(f'{label} must be numbers 0-27, like 0 or 0-2,5.')
    return parse


def minutes(label, highest=None):
    return lambda text: parse_minutes_range(text, label, highest)


def _hours(text):
    try:
        return parse_hours(text)
    except ValueError:
        raise ValueError('Run duration must be a number like 3, or a range like 1-5.5.')


def run_section(*extra):
    """The settings every script has. extra: more fields, shown first."""
    return ('Run settings', list(extra) + [
        Text('run_hours', 'Run duration (hours, or range 1-5.5):', '1-5.5', _hours),
        Text('break_every', 'Break chance (1 in N per roll):', '100', whole('Break chance', 1, 100000)),
        Text('long_break_every', 'Long break every (min, e.g. 10-35):', '10-35', minutes('Long break every')),
        Text('long_break_length', 'Long break length (min, e.g. 5-13):', '5-13',
             minutes('Long break length', MAX_BREAK_MIN)),
        Text('camera_zoom', 'Camera zoom (ctrl = Camera plugin reset, or notches out; blank = off):', '', parse_zoom),
    ])


# ------------------------------------------------------------------------ the values
def read_values(sections, raw, check=None):
    """Raw form values -> settings dict. ValueError with a message if something is off."""
    result = {}
    for _, fields in sections:
        for field in fields:
            value = raw[field.key]
            result[field.key] = field.parse(value) if isinstance(field, Text) else value
    if 'long_break_every' in result and (result['long_break_every'] is None) != (result['long_break_length'] is None):
        raise ValueError('Fill in both long break boxes, or leave both blank to turn them off.')
    if check is not None:
        check(result)
    return result


def ask(title, presets_name, sections, check=None):
    """Show the window and return the settings. Started by the rotation runner (OSRS_PRESET):
    load that preset and return right away. Closing the window ends the script.
    check(settings): raise ValueError for combinations that can't work."""
    presets_file = os.path.join(HERE, presets_name)
    fields = [field for _, group in sections for field in group]
    defaults = {field.key: field.default for field in fields}
    presets, last_used = load_presets(presets_file)

    auto_preset = os.environ.get('OSRS_PRESET')
    if auto_preset:
        if auto_preset not in presets:
            print(f'Preset "{auto_preset}" not found in {presets_file}')
            sys.exit(2)
        try:
            result = read_values(sections, {**defaults, **presets[auto_preset]}, check)
        except ValueError as error:
            print(f'Preset "{auto_preset}" is not valid: {error}')
            sys.exit(2)
        print(f'Using preset "{auto_preset}"')
        return _show(result)

    result = {}
    window = tk.Tk()
    window.title(title)
    window.resizable(False, False)
    form = {key: (tk.BooleanVar() if isinstance(value, bool) else tk.StringVar())
            for key, value in defaults.items()}
    preset_var = tk.StringVar()

    def apply_values(values):
        for key, var in form.items():
            var.set(values.get(key, defaults[key]))

    def snapshot():
        return {key: var.get() for key, var in form.items()}

    def checked():
        """The settings, or None after telling the user what's wrong."""
        try:
            return read_values(sections, snapshot(), check)
        except ValueError as error:
            messagebox.showerror('Invalid input', str(error), parent=window)
            return None

    # --------------------------------------------------------------- actions
    def refresh_preset_list():
        preset_box['values'] = sorted(presets, key=str.lower)

    def on_preset_selected(_event=None):
        if preset_var.get() in presets:
            apply_values(presets[preset_var.get()])

    def save_preset():
        if checked() is None:                   # don't save a preset that couldn't be run
            return
        name = simpledialog.askstring('Save preset', 'Preset name:', initialvalue=preset_var.get(), parent=window)
        if name is None or not name.strip():
            return
        name = name.strip()
        if name in presets and not messagebox.askyesno(
                'Overwrite preset', f'A preset named "{name}" already exists. Overwrite it?', parent=window):
            return
        presets[name] = snapshot()
        save_presets(presets_file, presets, name)
        refresh_preset_list()
        preset_var.set(name)

    def delete_preset():
        name = preset_var.get()
        if name not in presets or not messagebox.askyesno(
                'Delete preset', f'Delete the preset "{name}"?', parent=window):
            return
        del presets[name]
        save_presets(presets_file, presets, '')
        refresh_preset_list()
        preset_var.set('')

    def submit(_event=None):
        values = checked()
        if values is None:
            return
        result.update(values)
        name = preset_var.get()
        save_presets(presets_file, presets, name if name in presets else '')
        window.destroy()

    # ---------------------------------------------------------------- layout
    outer = ttk.Frame(window, padding=16)
    outer.pack(fill='both', expand=True)

    def make_section(text):
        frame = ttk.LabelFrame(outer, text=text, padding=12)
        frame.pack(fill='x', pady=(0, 10))
        frame.columnconfigure(0, weight=1)
        return frame

    preset_frame = make_section('Presets')
    preset_box = ttk.Combobox(preset_frame, textvariable=preset_var, state='readonly')
    preset_box.grid(row=0, column=0, sticky='ew', padx=(0, 8))
    preset_box.bind('<<ComboboxSelected>>', on_preset_selected)
    ttk.Button(preset_frame, text='Save...', command=save_preset, width=8).grid(row=0, column=1, padx=(0, 6))
    ttk.Button(preset_frame, text='Delete', command=delete_preset, width=8).grid(row=0, column=2)
    refresh_preset_list()

    for text, group in sections:
        frame = make_section(text)
        for row, field in enumerate(group):
            var = form[field.key]
            if isinstance(field, Check):
                ttk.Checkbutton(frame, text=field.label, variable=var).grid(
                    row=row, column=0, columnspan=2, sticky='w', pady=3)
                continue
            ttk.Label(frame, text=field.label).grid(row=row, column=0, sticky='w', padx=(0, 16), pady=4)
            if isinstance(field, Choice):
                widget = ttk.Combobox(frame, textvariable=var, values=field.options, state='readonly',
                                      width=max(8, max(len(o) for o in field.options)))
            else:
                widget = ttk.Entry(frame, textvariable=var, width=10)
            widget.grid(row=row, column=1, sticky='e', pady=4)

    ttk.Button(outer, text='Start', command=submit).pack(fill='x', ipady=4)

    apply_values(defaults)
    if last_used in presets:
        preset_var.set(last_used)
        apply_values(presets[last_used])
    window.bind('<Return>', submit)

    window.update_idletasks()
    width = max(window.winfo_reqwidth(), MIN_WINDOW_WIDTH)
    height = window.winfo_reqheight()
    x = window.winfo_screenwidth() - width - SCREEN_MARGIN
    y = max((window.winfo_screenheight() - height) // 2, 0)
    window.geometry(f'{width}x{height}+{x}+{y}')
    window.mainloop()

    if not result:                              # closed without pressing Start
        sys.exit(0)
    return _show(result)


def _show(result):
    for key, value in result.items():
        print(f'{key}: {value}')
    return result
