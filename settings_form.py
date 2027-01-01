"""Builds a settings window from a list of fields, so a new script only has to say what it
asks for. Same look, presets (shared ones too) and rotation support as the other *_box.py files.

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
from tkinter import messagebox, ttk

from ui_common import (BREAK_DEFAULTS, PresetBar, add_break_rows, parse_breaks, parse_count, parse_hours,
                       parse_minutes_range, parse_slots, parse_zoom)

HERE = os.path.dirname(os.path.abspath(__file__))
SCREEN_MARGIN = 40
MIN_WINDOW_WIDTH = 420

Text = namedtuple('Text', 'key label default parse')
Check = namedtuple('Check', 'key label default')
Choice = namedtuple('Choice', 'key label default options')
BREAKS = 'breaks'       # in place of a field: the short and long break settings (see ui_common)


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
        BREAKS,
        Text('camera_zoom', 'Camera zoom (ctrl = Camera plugin reset, or notches out; blank = off):', '', parse_zoom),
    ])


# ------------------------------------------------------------------------ the values
def read_values(sections, raw, check=None):
    """Raw form values -> settings dict. ValueError with a message if something is off."""
    result = {}
    for _, fields in sections:
        for field in fields:
            if field is BREAKS:
                result.update(parse_breaks(raw))
                continue
            value = raw[field.key]
            result[field.key] = field.parse(value) if isinstance(field, Text) else value
    if check is not None:
        check(result)
    return result


def default_values(sections, own=None):
    """The raw form values of a window that was just opened. own: see ask()."""
    defaults = {}
    for field in [field for _, group in sections for field in group]:
        defaults.update(BREAK_DEFAULTS if field is BREAKS else {field.key: field.default})
    return {**defaults, **(own or {})}


def ask(title, presets_name, sections, check=None, defaults=None):
    """Show the window and return the settings. Started by the rotation runner (OSRS_PRESET):
    load that preset and return right away. Closing the window ends the script.
    check(settings): raise ValueError for combinations that can't work.
    defaults: {key: text} where this script starts out different from what the fields say."""
    presets_file = os.path.join(HERE, presets_name)
    defaults = default_values(sections, defaults)
    preset_bar = PresetBar(presets_file)

    auto_preset = os.environ.get('OSRS_PRESET')
    if auto_preset:
        if auto_preset not in preset_bar.presets:
            print(f'Preset "{auto_preset}" not found in {presets_file}')
            sys.exit(2)
        try:
            result = read_values(sections, {**defaults, **preset_bar.presets[auto_preset]}, check)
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

    def apply_values(values):
        for key, var in form.items():
            var.set(values.get(key, defaults[key]))

    def snapshot():
        return {key: var.get() for key, var in form.items()}

    def parse_form():
        return read_values(sections, snapshot(), check)

    def submit(_event=None):
        try:
            result.update(parse_form())
        except ValueError as error:
            messagebox.showerror('Invalid input', str(error), parent=window)
            return
        preset_bar.remember_choice()
        window.destroy()

    # ---------------------------------------------------------------- layout
    outer = ttk.Frame(window, padding=16)
    outer.pack(fill='both', expand=True)

    def make_section(text):
        frame = ttk.LabelFrame(outer, text=text, padding=12)
        frame.pack(fill='x', pady=(0, 10))
        frame.columnconfigure(0, weight=1)
        return frame

    preset_bar.build(window, make_section, snapshot, apply_values, parse_form)

    for text, group in sections:
        frame = make_section(text)
        for row, field in enumerate(group):
            row *= 2                            # the break settings take two rows
            if field is BREAKS:
                add_break_rows(frame, row, form)
                continue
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
    preset_bar.select_last_used()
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
