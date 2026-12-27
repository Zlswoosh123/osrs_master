"""Settings window for MM_Main_Game.py."""
from settings_form import Text, ask, count_or_blank, minutes, run_section

settings = ask('Mastering Mixology Settings', 'mm_main_game_presets.json', [
    ('Mixing', [
        Text('paste_every', 'Refill the hopper every (min, blank = never):', '30', minutes('Refill the hopper every')),
    ]),
    run_section(Text('total', 'Stop after this many potions (blank = no limit):', '', count_or_blank('Potions'))),
])
