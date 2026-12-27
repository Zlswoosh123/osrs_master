"""Settings window for Giants_Foundry.py."""
from settings_form import Check, Choice, Text, ask, count_or_blank, run_section, whole

METALS = ['Bronze', 'Iron', 'Steel', 'Mithril', 'Adamant', 'Rune']


def check(s):
    if s['metal1'] == s['metal2']:
        raise ValueError('Pick two different metals, or (none) for the second one.')
    if s['metal2'] != '(none)' and s['bank_slot1'] == s['bank_slot2']:
        raise ValueError('The two metals need different bank slots.')


settings = ask("Giants' Foundry Settings", 'giants_foundry_presets.json', [
    ('Metals (28 bars a sword, half of each)', [
        Choice('metal1', 'First metal:', 'Mithril', METALS),
        Text('bank_slot1', 'Bank slot of the first metal (0-3):', '0', whole('First bank slot', 0, 3)),
        Choice('metal2', 'Second metal:', 'Adamant', METALS + ['(none)']),
        Text('bank_slot2', 'Bank slot of the second metal (0-3):', '1', whole('Second bank slot', 0, 3)),
    ]),
    ('Refining', [
        Check('sweet_spots', 'Click the machine again when it turns purple (sweet spot)', False),
    ]),
    run_section(Text('total', 'Stop after this many swords (blank = no limit):', '', count_or_blank('Swords'))),
], check)
