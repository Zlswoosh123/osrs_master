"""Settings window for blisterwood_trees.py."""
from settings_form import Text, ask, run_section, whole_range

settings = ask('Bloodwood Settings', 'blisterwood_trees_presets.json', [
    ('Each bucket', [
        Text('chops', 'Chops to wound the tree (it takes 25):', '25-28', whole_range('Chops', 1, 200)),
        Text('tap_every', 'Tap the bleeding tree every (seconds):', '6-10',
             whole_range('Tap the bleeding tree every', 1, 60)),
    ]),
    run_section(),
])
