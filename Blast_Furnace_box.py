"""Settings window for Blast_Furnace.py."""
from settings_form import Check, Choice, Text, ask, count_or_blank, run_section, slots, whole


def check(s):
    if s['gold'] and s['bar'] == 'Steel':
        raise ValueError('Gold runs only mix with mithril, adamant or rune (steel needs no filler runs).')
    if s['bag_slot'] in s['keep_slots'] or (s['gold'] and s['gloves_slot'] in s['keep_slots']):
        raise ValueError('The coal bag and gauntlets are kept anyway: leave them out of "Other locked slots".')
    if s['gold'] and s['bag_slot'] == s['gloves_slot']:
        raise ValueError("The coal bag and the gauntlets can't be in the same slot.")


settings = ask('Blast Furnace Settings', 'blast_furnace_presets.json', [
    ('LOCK the coal bag (and gauntlets) in the bank first!', [
        Text('bag_slot', 'Inventory slot of the coal bag (0-27):', '0', whole('Coal bag slot', 0, 27)),
        Text('gloves_slot', 'Slot of the goldsmith gauntlets (gold only):', '1', whole('Gauntlets slot', 0, 27)),
        Text('keep_slots', 'Other locked slots, never deposited (blank = none):', '', slots('Other locked slots')),
    ]),
    ('What to smelt', [
        Choice('bar', 'Bars:', 'Mithril', ['Steel', 'Mithril', 'Adamant', 'Rune']),
        Check('gold', 'Smelt gold while the coal builds up', False),
        Text('ore_slot', 'Bank slot of the ore (0-3):', '0', whole('Ore bank slot', 0, 3)),
        Text('coal_slot', 'Bank slot of the coal (0-3):', '1', whole('Coal bank slot', 0, 3)),
        Text('gold_slot', 'Bank slot of the gold ore (0-3):', '2', whole('Gold ore bank slot', 0, 3)),
        Text('coal_inside', 'Coal already in the furnace:', '0', whole('Coal already in the furnace', 0, 254)),
    ]),
    run_section(
        Text('total', 'Stop after this many bars (blank = no limit):', '', count_or_blank('Bars')),
        Check('always_log_out', 'Log out on every long break (the coffer drains while logged in)', False),
    ),
], check)
