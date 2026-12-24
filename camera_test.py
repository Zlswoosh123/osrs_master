"""
Try a camera zoom before putting it in a preset:

    python camera_test.py 18
    python camera_test.py ctrl     (RuneLite Camera plugin: Control Function = reset zoom)

Brings RuneLite to the front, faces north, tilts to top-down, zooms fully in, then
scrolls out 18 notches. Look at the result; try other numbers until the view matches
how you play that spot, then put the number in the preset's "Camera zoom" box.
"""
import sys

import functions2 as f2

if len(sys.argv) < 2 or not (sys.argv[1].isdigit() or sys.argv[1].lower() == 'ctrl'):
    print(__doc__)
    sys.exit(0)
f2.ensure_client_foreground()
f2.reset_camera('ctrl' if sys.argv[1].lower() == 'ctrl' else int(sys.argv[1]))
print('Done - is this the view you want?')
