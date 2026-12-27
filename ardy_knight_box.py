"""Settings window for ardy_knight.py."""
from settings_form import Choice, Text, ask, count_or_blank, run_section, whole, whole_range


def check(s):
    if s['green_item'] == 'Food' and not s['eat_below']:
        raise ValueError('Fill in "Eat below this HP", or set the green-tagged item to Nothing.')


settings = ask('Ardougne Knight Settings', 'ardy_knight_presets.json', [
    ('Pickpocketing', [
        Text('clicks', 'Pickpockets before opening the pouches:', '80-98',
             whole_range('Pickpockets before opening the pouches', 1, 200)),
        Text('pouch_slot', 'Inventory slot of the coin pouches (0-27):', '0', whole('Pouch slot', 0, 27)),
    ]),
    ('Staying alive', [
        Choice('green_item', 'The green-tagged inventory item is:', 'Food', ['Food', 'Dodgy necklace', 'Nothing']),
        Text('eat_below', 'Eat below this HP (a new number each time):', '30-45',
             whole_range('Eat below', 4, 98, optional=True)),
        Text('stop_below', 'Stop if HP is below this and there is nothing to eat:', '10',
             whole('Stop below', 4, 98)),
    ]),
    run_section(Text('total', 'Stop after this many pickpockets (blank = no limit):', '',
                     count_or_blank('Pickpockets'))),
], check)
