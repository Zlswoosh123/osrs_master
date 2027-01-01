"""The agility courses AIO_Agility knows, and their numbered tiles.

    python agility_courses.py                     # list the courses
    python agility_courses.py tiles seers         # put a course's tiles on the clipboard, for RuneLite's import
    python agility_courses.py look seers          # watch the game and print what the script sees (never clicks)
    python agility_courses.py look seers shot.png # ...or read a full-screen screenshot

Two kinds of course:
  - plugin: the Plugin Hub plugin "Rooftop Agility Improved" shows the next obstacle, and only that one
  - numbers: RuneLite's own Agility plugin highlights every obstacle in one color, and the teal number on
    the ground says which one it is
The tiles (routes/agility/*.json) come from the positions in the game's map files. Orange numbers lead to the
first obstacle, lowest number last; on a long roof 301, 302... lead to obstacle 3.
"""
import json
import os
import sys
from collections import namedtuple

HERE = os.path.dirname(os.path.abspath(__file__))

# obstacles: in a full lap (the fewest, where there are two ways). no_xp: obstacles that give no XP.
# lap_on_ground: parts of the lap itself are on the ground, so being there says nothing about a fall
Course = namedtuple('Course', 'name level kind obstacles no_xp lap_on_ground')
PLUGIN, NUMBERS = 'plugin', 'numbers'
COURSES = {
    'gnome': Course('Gnome Stronghold', 1, NUMBERS, 7, (), True),
    'shayzien_basic': Course('Shayzien basic', 1, NUMBERS, 7, (), False),
    'draynor': Course('Draynor Village', 1, PLUGIN, 7, (), False),
    'al_kharid': Course('Al Kharid', 20, PLUGIN, 8, (), False),
    'varrock': Course('Varrock', 30, PLUGIN, 9, (), False),
    'barbarian': Course('Barbarian Outpost', 35, NUMBERS, 8, (5,), True),
    'canifis': Course('Canifis', 40, PLUGIN, 8, (), False),
    'shayzien_advanced': Course('Shayzien advanced', 45, NUMBERS, 8, (), False),
    'ape_atoll': Course('Ape Atoll', 48, PLUGIN, 6, (), True),
    'falador': Course('Falador', 50, PLUGIN, 13, (), False),
    'colossal_wyrm': Course('Colossal Wyrm', 50, PLUGIN, 6, (), False),
    'seers': Course("Seers' Village", 60, PLUGIN, 6, (), False),
    'pollnivneach': Course('Pollnivneach', 70, PLUGIN, 9, (), False),
    'prifddinas': Course('Prifddinas', 75, NUMBERS, 12, (6,), True),
    'rellekka': Course('Rellekka', 80, PLUGIN, 7, (), False),
    'ardougne': Course('Ardougne', 90, PLUGIN, 7, (), False),
}
PORTAL = 50             # Prifddinas: a portal numbered 50 + n can take the place of obstacle n


def key_of(name):
    """'seers' or "Seers' Village" -> 'seers'; None if there is no such course."""
    wanted = name.strip().lower()
    return next((key for key, course in COURSES.items() if wanted in (key, course.name.lower())), None)


def tiles_file(key):
    return os.path.join(HERE, 'routes', 'agility', f'{key}.json')


def planes(key):
    """{number: floors it is on} for everything in a course's tiles file. 0 is the ground."""
    with open(tiles_file(key), encoding='utf-8') as f:
        tiles = json.load(f)
    found = {}
    for tile in tiles:
        teal = tile['color'].upper().endswith('78FFFF')
        found.setdefault((teal, int(tile['label'])), set()).add(tile['z'])
    return {number: floors for (teal, number), floors in found.items() if teal}


def main():
    args = sys.argv[1:]
    key = key_of(args[1]) if len(args) > 1 else None
    if args[:1] == ['tiles'] and key:
        import path_tiles
        path_tiles.copy_route(tiles_file(key))
    elif args[:1] == ['look'] and key:
        import agility_vision
        agility_vision.watch(COURSES[key], *args[2:3])
    else:
        print('python agility_courses.py tiles COURSE   or   python agility_courses.py look COURSE\n')
        for key, course in COURSES.items():
            how = 'Rooftop Agility Improved' if course.kind == PLUGIN else 'numbers'
            print(f'  {key:18} level {course.level:2}  {course.name} ({how})')


if __name__ == '__main__':
    main()
