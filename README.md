# OSRS scripts

Python scripts that play Old School RuneScape on Windows by looking at the screen: they take
screenshots, find colors and pictures in them (OpenCV) and move the mouse (pyautogui). RuneLite does
the highlighting. Nothing reads the game's memory.

The working branch is `claude`. `main` is caught up now and then.

## Setup

**Windows**
- Display settings: 1920 x 1080, size of text and apps 100%.
- Python 3.12, and in this folder: `pip install -r requirements.txt`
- `pybot-config.yaml`: `client_title` is the title of the RuneLite window. The other paths are only for
  older scripts.

**RuneLite**
- "Show display name in title" can be on or off for the newer scripts; the older ones need it off.
- Keep the side toolbar visible. The scripts place the window at the top left, 865 x 830.
- Object Markers, Ground Markers, NPC Indicators and Inventory Tags highlight what a script should
  click. Which color means what is in the settings window or at the top of the script. Banker: pink.

**Game settings**
- Resizable, modern layout. Side panels and chatbox not transparent. Data orbs on, roofs hidden.
- Inventory on Esc, and F1, F2 and F6 on their default tabs. Shift-click to drop on.

## The scripts

Start one with `python NAME.py`. It opens a settings window, where settings can be saved as presets.

| Script | What it does |
|---|---|
| `AIO_Crafting.py` | Use items on each other: gems, bows, potions, pies... in up to several steps per trip. Tips on bolts or arrows: takes whole stacks out once and makes them without banking in between |
| `AIO_Processing.py` | Use a range, furnace, anvil... near a bank |
| `AIO_Gathering.py` | Woodcutting, mining, fishing. Full inventory: drop, bank or process |
| `AIO_Combat.py` | Fight tagged monsters, eat, follow their health in RuneLite's box |
| `AIO_Agility.py` | Agility laps: 16 courses, among them every rooftop, Prifddinas, Ape Atoll and Gnome Stronghold |
| `gem_crab.py` | Fight the Gemstone Crab through the caves, with a special attack weapon swap |
| `herb_clean.py` | Clean herbs with the Degrime spell, or by clicking them |
| `fruit_basket.py` | Fill baskets with oranges, apples or other fruit to sell. Also a step of `routine.py` |
| `AIO_Magic.py` | High or low alch, teleports, or both, also with a curse on a tagged monster before each alch. It takes the runes, a staff and the items out of the bank itself. Also a step of `routine.py` |
| `salvaging.py` | Sailing salvage: collect, sort, drop |
| `gotr.py` | Guardians of the Rift |
| `routine.py` | Several presets of the above in turn, in one run. First it collects what the Grand Exchange has ready into the bank (`ge_collect.py`) |
| `trade_all.py` | Offer the whole inventory in a trade. You accept |
| `supply_trade.py` | Trades your main: gives the items you typed on the dashboard's Trades tab, or takes what you give it. Started from there, not by hand |

What each one needs before Start is at the top of its file.

While one runs:
- **Ctrl+Shift+P** pauses at the next safe moment, so you can take over. Again to go on.
- **Ctrl+C** in the terminal stops it.
- A popup that asks you to do something gives up after 15 minutes without an answer.
- What it did is in `logs/`. Logs and screenshots there are deleted after two weeks.

## Several accounts, several VMs

- `python rotate.py setup` once per account, then `python rotate.py`: 2 or 3 accounts on one VM take turns, one online
  at a time, each at most 7 hours from one blackout to the next (`"daily_hours"` in `rotation.json` changes it for that VM).
- Save several rotations, for example `Gem crab` and `Bank`, each with its own accounts, scripts and presets, and
  switch between them: on the dashboard (one VM, or all VMs that have a rotation with that name), or on the VM with
  `python rotate.py new`, `list` and `use NAME`. No need to run setup again.
- Nobody is online from 2:30 AM to 10:30 AM Pacific: scripts stop before it and don't start during it. To leave
  an account out on a VM: `python blackout.py exempt NAME`. For one run: `set OSRS_IGNORE_BLACKOUT=1`.
- `python dashboard.py setup`, then `python dashboard.py`, on the main PC: a page with all accounts,
  hours, progress, supplies, skill levels and why a run stopped. It prints a line to paste on each VM.
- "Show log" on a VM's card on that page shows what its script prints, live. "Rotation log" does the same for `rotate.py`.
  On the VM itself the scripts a rotation runs print in the window `rotate.py` runs in.
- The Trades tab on that page: pick an account and a VM where its RuneLite window is open, type items, and it takes them out of its bank and trades your main, or
  it takes what you give it. It accepts both screens, only if they name your main; you check and accept on your side. With a
  rotation the trade comes between two runs. Without one, the VM does it when nothing else runs there: after pulling
  an update, run `python run_report.py autostart` once on it.
- After pulling an update of `dashboard.py` or `dashboard.html`, run `python dashboard.py` again.
- "Share with all VMs" in a settings window keeps that preset the same everywhere.
- `python bank_pin.py set ACCOUNT` stores a bank PIN in Windows Credential Manager.

**This repository is public.** Account names, PINs, presets, logs and the dashboard's data stay out of it:
`.gitignore` covers the files the scripts make. Check screenshots before adding them.

If a presets file gets a typo from editing it by hand, the settings window says so and leaves the file
alone. Saving a preset then keeps the old file as `....damaged-DATE`, and every save keeps the version
before it as `....bak`.

## Tools

| Command | For |
|---|---|
| `python calibrate_gaps.py` | Measure where the inventory and bank slots are |
| `python camera_test.py 18`, `python wheel_test.py` | Camera zoom, and which mouse wheel method works on this VM |
| `python name_reader.py`, `bank_counts.py`, `skill_levels.py`, `combat_vision.py`, `path_tiles.py` | Show what the scripts read on the screen |
| `python agility_courses.py` | Agility: list the courses. `tiles COURSE` copies its numbered tiles for RuneLite, `look COURSE` shows what the script sees |
| `python record_me.py`, `python analyze_recording.py` | Record how you move the mouse and compare |
| `python run_report.py test` | Can this VM reach the dashboard? |

## Files

- `functions2.py`: mouse, waiting, bank, inventory, login, breaks, session log. Every current script uses it.
- `*_box.py`: settings windows. `ui_common.py`, `settings_form.py` and `shared_presets.py` are what they share.
- `activity.py`, `*_activity.py`: one trip of crafting, processing, gathering, herb cleaning, alching or fruit baskets. `alching.py`: casting alchs and teleports. `cursing.py`: casting curses on tagged monsters. `teleport_activity.py`: the magic modes with a teleport as a step of `routine.py`.
- `bot_run.py`: the main loop for newer scripts.
- `images/`: pictures the scripts look for. Before removing one, search the code for its name without
  the extension too: some names are put together while running.
- `simulators/`: run the scripts against a drawn game, without the game. See `simulators/README.md`.

## Older scripts

`agility.py`, `ardy_knight.py`, `blisterwood_trees.py`, `Blast_Furnace.py`, `chaos_altar.py`,
`Giants_Foundry.py`, `Giants_Foundry_Simple.py`, `magic_lightorb.py`, `MM_Main_Game.py`, `MM_Herb_deposit.py`,
`nmz.py`, `shopscape.py`, `superglass_make.py` and `wine_grabber*.py` have their settings in the code. Most use
the old `functions.py`. New versions of five of them wait on the branch `claude-modern-scripts` to be tried
in the game.

Some of them read text with [Tesseract](https://github.com/UB-Mannheim/tesseract/wiki): install it and set
`tesseract_path` in `pybot-config.yaml`. `wine_grabber*.py` also needs `pip install ahk`, and
`osrs_item_prices.py` needs `pandas` and `win10toast`.

`osrs_walker.py`, `server.py`, `read_path.py`, `osrs_return_data_status.py`, `location.json` and `jar files/`
belong to an old way of walking.

## Problems

- **"Unable to find window"**: the title in `pybot-config.yaml` doesn't match. The names of the open windows
  are listed below the message.
- **win32gui can't be imported**: `python venv/Scripts/pywin32_postinstall.py -install`
- **Clicks land beside things**: check the 100% scaling, then `python calibrate_gaps.py`.

This started from [slyautomation's osrs_basic_botting_functions](https://github.com/slyautomation/osrs_basic_botting_functions).
