"""Settings window for gem_crab.py."""
import os

from settings_form import Check, Choice, Text, ask, run_section, whole, whole_range


def eat_below(text):
    """'20-30' -> (20, 30), 'never' -> None. Not eating has to be a choice, not a box you overlooked."""
    if text.strip().lower() == 'never':
        return None
    if not text.strip():
        if os.environ.get('OSRS_PRESET'):       # a preset from before this was asked for
            return None
        raise ValueError('Fill in the HP to eat below, or type never if you don\'t want it to eat.')
    return whole_range('Eat below', 1, 98)(text)


def check(s):
    if s['use_spec'] and s['spec_every'][0] < 30:
        raise ValueError('Special attack every must be at least 30 seconds.')


settings = ask('Gem Crab Settings', 'gem_crab_presets.json', [
    ('Fighting', [
        Text('reclick_every', 'Click the crab again every (seconds):', '200-290',
             whole_range('Click the crab again every', 20, 1200)),
        Text('eat_below', 'Eat the green-tagged food below this HP (e.g. 20-30, or never):', '', eat_below),
    ]),
    ('Special attack', [
        Check('use_spec', 'Swap weapons for a special attack', True),
        Text('spec_slot', 'Inventory slot of the special attack weapon (0-27):', '20',
             whole('Special attack slot', 0, 27)),
        Choice('spec_kind', 'What the special attack does:', 'Boosts you right away',
               ['Boosts you right away', 'Hits the crab']),
        Text('spec_count', 'If it hits the crab: at most this many per swap:', '4', whole('Specials per swap', 1, 10)),
        Text('spec_every', 'Special attack every (seconds):', '310-400',
             whole_range('Special attack every', 1, 3600)),
    ]),
    run_section(),
], check)
