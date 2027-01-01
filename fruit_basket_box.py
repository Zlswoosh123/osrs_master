"""Settings window for fruit_basket.py. routine_box.py reads its presets with fill_in() and parse_values()."""
import os

import settings_form
from settings_form import Choice, Text, count_or_blank, run_section, slots, whole
from ui_common import BANK_TABS, LAST_BANK_SLOT, parse_minutes_range

PRESETS_FILE = os.path.join(settings_form.HERE, 'fruit_basket_presets.json')
COLORS = ['(none)', 'GREEN', 'BLUE', 'RED', 'YELLOW', 'TEAL', 'ORANGE', 'PURPLE']      # the banker is PINK


def check(s):
    if s['fruit_slot'] == s['basket_slot']:
        raise ValueError("The fruit and the baskets can't be in the same bank slot.")
    if len(s['keep_slots']) > 4:
        raise ValueError('At most 4 locked slots: 20 fruit and 4 baskets need the other 24.')
    if (s['afk_every'] is None) != (s['afk_length'] is None):
        raise ValueError('Fill in both AFK boxes, or leave both blank to turn them off.')
    s['bank_tab'] = BANK_TABS.index(s['bank_tab']) + 1 if s['bank_tab'] in BANK_TABS else None
    for key in ('safety_color', 'ge_color'):
        if s[key] == '(none)':
            s[key] = None
    if s['ge_color'] and s['ge_color'] == s['safety_color']:
        raise ValueError("The Grand Exchange and the safety tile can't share a color.")


SECTIONS = [
    ('Each trip', [
        Choice('bank_tab', 'Bank tab with the fruit and the baskets:', '', BANK_TABS),
        Text('fruit_slot', 'Bank slot with the fruit (0-47):', '0', whole('Bank slot with the fruit', 0, LAST_BANK_SLOT)),
        Text('basket_slot', 'Bank slot with the empty baskets (0-47):', '1', whole('Bank slot with the baskets', 0, LAST_BANK_SLOT)),
        Text('keep_slots', 'Locked slots, never deposited (blank = none):', '', slots('Locked slots')),
        Choice('safety_color', "Safety tile color (stop if it's gone):", '(none)', COLORS),
        Choice('ge_color', 'Check the Grand Exchange during breaks, highlighted:', '(none)', COLORS),
    ]),
    ('AFK moments (on top of the breaks below)', [
        Text('afk_every', 'Every (minutes, blank = off):', '1-5',
             lambda text: parse_minutes_range(text, 'AFK every', 60, example='1-5')),
        Text('afk_length', 'For (seconds):', '8-75',
             lambda text: parse_minutes_range(text, 'AFK length', 240, 'seconds', '8-75')),
    ]),
    run_section(Text('total', 'Baskets to fill (number, or range 800-1200; blank = no limit):', '',
                     count_or_blank('Baskets to fill'))),
]
OWN_DEFAULTS = {                # more time off than the other scripts: this one is all clicking
    'run_hours': '1-3',
    'short_break_every': '3-9', 'short_break_length': '25-180',
    'long_break_every': '30-70', 'long_break_length': '6-13',
}
DEFAULTS = settings_form.default_values(SECTIONS, OWN_DEFAULTS)


def fill_in(preset):
    """The raw form values of a preset, with defaults for settings it doesn't have yet."""
    return {key: preset.get(key, default) for key, default in DEFAULTS.items()}


def parse_values(values):
    """Raw form values -> settings. Raises ValueError with a user-friendly message."""
    return settings_form.read_values(SECTIONS, values, check)


def check_asked(s):
    check(s)
    if s['bank_tab'] is None and not os.environ.get('OSRS_PRESET'):     # presets can be from before this
        raise ValueError('Pick the bank tab with the fruit and the baskets.')


def ask():
    """Show the settings window (or use the rotation's preset) and return the settings."""
    return settings_form.ask('Fruit Basket Settings', os.path.basename(PRESETS_FILE), SECTIONS,
                             check_asked, OWN_DEFAULTS)
