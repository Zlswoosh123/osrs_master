"""Settings window for AIO_Agility.py."""
from agility_courses import COURSES, key_of
from settings_form import Check, Choice, Text, ask, count_or_blank, run_section, whole_range


def check(s):
    if key_of(s['course']) is None:
        raise ValueError('Pick a course from the list.')


settings = ask('Agility Settings', 'agility_presets.json', [
    ('Course', [
        Choice('course', 'Course:', 'Prifddinas', [course.name for course in COURSES.values()]),
        Check('marks', 'Pick up marks of grace', True),
        Check('portals', 'Use the portals (Prifddinas)', True),
        Text('eat_below', 'Eat the green-tagged food below this HP (e.g. 8-12; blank = never):', '',
             whole_range('Eat below', 1, 98, optional=True)),
    ]),
    run_section(Text('total', 'Stop after this many laps (e.g. 50 or 40-60; blank = no limit):', '',
                     count_or_blank('Laps'))),
], check)
