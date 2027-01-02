# Simulators

They run the real scripts against a drawn game window with a fake clock and mouse: bank, inventory,
clicks that don't take, level-ups, random disconnects. An hour of play takes about half a minute. They
show whether a script does the right thing when something goes wrong, not whether it recognizes the real
game: that still has to be tried in the game.

They need Linux (WSL is fine; the Windows parts are replaced by stand-ins), Python 3 with `numpy`,
`opencv-python`, `Pillow`, `pyyaml` and `tkinter`, and `xvfb-run` for the settings windows.

    cd simulators
    xvfb-run -a python3 sim_routine.py craft logout 1 1     # scenario, seed, hours

| File | Tests | Arguments |
|---|---|---|
| `sim_routine.py` | `AIO_Crafting`, `AIO_Processing`, `AIO_Magic` from the bank, `routine` (with herb cleaning and alching) | `craft`, `process`, `magic` or `routine`, scenario, seed, hours |
| `sim_gather.py` | `AIO_Gathering`, fishing in `routine` | `gather` or `routine`, scenario, seed, hours |
| `sim_combat.py` | `AIO_Combat` (slow: use 0.25 hours) | scenario, seed, hours |
| `sim_agility.py` | `AIO_Agility` on a map of the real courses | course (as in `agility_courses.py`), `normal`, `falls`, `marks`, `far`, `logout` or `notiles`, seed, hours (use 0.05), pixels per tile. `SIM_TRACE=1` prints every click |
| `sim_agility_views.py` | from where on a course the next obstacle or its path can't be seen | course, pixels per tile |
| `sim_gem_crab.py` | `gem_crab` | `normal`, `hit`, `food`, `hurt`, `tinyfood`, `blind`, `logout`, `trees` or `stuck` (the way out is blocked), seed, hours. `SIM_END_RUN=900` ends it mid-fight |
| `sim_alch.py` | `AIO_Magic` without the bank | scenario, `"High alch"` or `"Low alch"`, seed, items |
| `sim_degrime.py` | `herb_clean`, both ways of cleaning | scenario, seed, hours |
| `sim_fruit_basket.py` | `fruit_basket` | scenario, seed, hours |
| `sim_trade.py` | `trade_all` | scenario, seed |
| `sim_supply_trade.py` | `supply_trade`: bank search, trade request, both trade screens | scenario, seed |
| `sim_trades.py` | the Trades tab with a real dashboard server, `rotate.py` on one VM and a VM without rotation (port 8768) | |
| `sim_rotation.py` | `rotate.py` steered by a real dashboard server | |
| `sim_saved_rotations.py` | making, editing and switching saved rotations, on the VM and from the dashboard (port 8766) | |
| `sim_log.py` | what a script prints reaches the dashboard, also after a restart of it or a crash of the script (port 8767) | |
| `sim_rotation_hours.py` | `rotate.py` keeps the hours of today when stopped, killed or running past midnight | |
| `sim_shared_presets.py` | shared presets and the real settings windows | |
| `sim_dashboard.py` | reporting runs to the dashboard | |
| `sim_skills.py` | looking at the skills tab for the dashboard, also when it won't open or can't be read | |
| `sim_work_time.py` | what counts as working and as idle, also when old logs are sent again | |
| `sim_names.py`, `sim_path_tiles.py` | reading names and path numbers | |
| `sim_ardy_knight.py`, `sim_blisterwood_trees.py`, `sim_Blast_Furnace.py`, `sim_Giants_Foundry.py`, `sim_MM_Main_Game.py` | the new versions on the branch `claude-modern-scripts`, not the older ones here: set `SIM_REPO` to a copy of that branch | scenario, seed, hours |

The scenarios are listed at the top of each file, or are the `scen` names in it. `normal` always works, except for `sim_alch.py` and
`sim_trade.py` (`full`) and `sim_gather.py` with a bank (`bank`).

The last lines say how the run ended, what really happened, what went wrong (`WRONG`), and for some how
much the script itself counted. The script's own output is in `out.txt` in the run's folder, under
`/tmp/osrs_sim/runs/`; `-v` prints it instead.

`SIM_END_RUN=600` in front of a command presses End run on the dashboard after 600 game seconds.

Scripts also look at the skills tab now and then: `skills read` counts those, and a wrong level or an
inventory that isn't back afterwards is `WRONG`.

By default a throwaway copy of the repo is tested. `SIM_REPO=/some/copy` tests another one, but some
simulators write presets files into it.

`sim_rotation.py`, `sim_shared_presets.py` and `sim_dashboard.py` start a dashboard server on port 8765: run
them one at a time, and not next to a real dashboard.

`game.py` is the drawn window. A new simulator subclasses `Game` and says what is highlighted and what a
click does; `sim_gem_crab.py` is a small example. The pictures in `assets/` are cut out of screenshots
without any account names. Keep it that way: this repository is public.
