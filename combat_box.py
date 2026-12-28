"""Settings window for AIO_Combat.py."""
from settings_form import Choice, Text, ask, count_or_blank, run_section, whole_range

# Names must match the *_BGR constants in functions2.py. No green: the health bars over
# everyone's heads are that same green.
COLORS = ['PINK', 'BLUE', 'RED', 'YELLOW', 'TEAL', 'ORANGE', 'VIOLET']


def check(s):
    used = [s[key] for key in ('monster_color', 'middle_color', 'tile_color') if s[key] != '(none)']
    if len(set(used)) < len(used):
        raise ValueError("The monsters and the tiles can't share the same highlight color.")


settings = ask('Combat Settings', 'combat_presets.json', [
    ('Fighting', [
        Choice('monster_color', 'Monster highlight color:', 'PINK', COLORS),
        Choice('middle_color', 'Tile in the middle, to return to if no monster is in sight:', '(none)',
               ['(none)'] + COLORS),
        Text('kills', 'Stop after this many kills (number, range or blank):', '', count_or_blank('Kills')),
    ]),
    ('Staying alive', [
        Text('eat_below', 'Eat the green-tagged food below this HP (e.g. 7-9, blank = never):', '',
             whole_range('Eat below', 1, 98, optional=True)),
        Choice('tile_color', 'Safe tile color (walks there before logging out):', '(none)', ['(none)'] + COLORS),
    ]),
    run_section(),
], check)
