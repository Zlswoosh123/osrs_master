import os
import sys
import tkinter as tk
from tkinter import messagebox, ttk

import alch_box
import fruit_basket_box
import gathering_box
import herb_clean_box
import message_box
import processing_box
import shared_presets
from ui_common import (BANK_TABS as TABS, BREAK_DEFAULTS, LAST_BANK_SLOT, PresetBar, add_break_rows, cannot_start, parse_breaks,
                       parse_hours, parse_minutes_range, parse_slots)

PRESETS_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "routine_presets.json")
SCREEN_MARGIN = 40
START_ROWS = 4            # step rows shown by default; "+ Add step" adds more
# whose presets a step can use
KINDS = {"Crafting": message_box, "Processing": processing_box,
         "Herb cleaning": herb_clean_box, "Magic": alch_box, "Fruit baskets": fruit_basket_box,
         "Gathering": gathering_box}
OLD_NAMES = {"Alch: ": "Magic: "}       # what presets were called in routines saved earlier

# preset: "Crafting: NAME", "Herb cleaning: NAME"... tool_slots, tool_tab: where in the bank the tools
# are that the preset keeps in its locked slots (no tab = the step's tab). "0, 1 all" takes one
# item from slot 0 and the whole stack from slot 1 (bait, feathers)
STEP_FIELDS = ("preset", "tab", "minutes", "tool_slots", "tool_tab")
OLD_AMOUNT = "count"      # steps saved earlier could also end at an amount made. Not used any more
DEFAULTS = {
    "steps": [],
    "run_hours": "1-5.5",
    **BREAK_DEFAULTS,
}


# ------------------------------------------------------------------ the presets a step can use
def read_step_presets():
    """{"Crafting: NAME": (kind, raw form values)} from the presets files on this VM."""
    found = {}
    for kind, box in KINDS.items():
        for name, values in shared_presets.read_file(box.PRESETS_FILE)["presets"].items():
            found[f"{kind}: {name}"] = (kind, values)
    return found


def preset_name(saved):
    """What the list calls the preset of a step that was saved earlier."""
    for old, new in OLD_NAMES.items():
        if saved.startswith(old):
            return new + saved[len(old):]
    return saved


# ------------------------------------------------------------------ validation
def parse_step(number, raw, step_presets):
    where = f"Step {number}"
    raw["preset"] = preset_name(raw["preset"])
    if not raw["preset"]:
        raise ValueError(f"{where}: pick a preset, or clear the row.")
    if raw["preset"] not in step_presets:
        raise ValueError(f'{where}: there is no preset "{raw["preset"]}" on this VM. If it was made on '
                         f'another VM, tick "Share with all VMs" for it there.')
    kind, values = step_presets[raw["preset"]]
    if kind == "Gathering":
        raw["tab"] = raw["tab"] or raw["tool_tab"]      # only its tools come from the bank
        needs_tab = bool(raw["tool_slots"])
    else:
        needs_tab = True
        raw["tab"] = (raw["tab"] or values.get("bank_tab") or values.get("item_tab") or values.get("rune_tab")
                      or "")
    if raw["tab"] not in TABS and (needs_tab or raw["tab"]):
        raise ValueError(f"{where}: pick the bank tab its {'tools' if kind == 'Gathering' else 'materials'} are in.")
    box = KINDS[kind]
    try:
        settings = box.parse_values(box.fill_in(values))
    except ValueError as error:
        raise ValueError(f'{where} ({raw["preset"]}): {error}')
    if kind == "Crafting":
        if not settings["banking"]:
            raise ValueError(f'{where} ({raw["preset"]}): it never uses the bank. In AIO_Crafting, '
                             'tick "Bank after every batch" or "Take whole stacks out once" in this preset.')
    if kind == "Magic":
        from_preset = check_magic(where, raw, settings)
    if kind == "Gathering":
        settings["keep_slots"] = gathering_box.kept_slots(settings)
    if leaves_bank(kind, settings):
        tools = {}                                      # it takes its runes out itself and locks nothing
    else:
        tools = settings["tools"] if kind == "Magic" and from_preset else parse_tools(where, raw, settings)
    if kind == "Magic" and not from_preset:              # the runes are kept locked, the staff gets worn
        staff = tools.pop(settings["keep_slots"].pop()) if settings["staff_is_last_tool"] else None
        settings["staff"] = staff[:2] if staff else None
        tools = {slot: (tab, place, "All") for slot, (tab, place, _) in tools.items()}
    minutes = parse_minutes_range(raw["minutes"], f"{where} minutes")
    if raw[OLD_AMOUNT] and not minutes:                 # it would suddenly go on until it runs out
        raise ValueError(f'{where} ({raw["preset"]}) was saved with an amount ({raw[OLD_AMOUNT]}) and no minutes. '
                         "Routines don't use amounts any more, so fill in its minutes.")
    return {"preset": raw["preset"], "kind": kind, "settings": settings,
            "tab": TABS.index(raw["tab"]) + 1 if raw["tab"] else None, "minutes": minutes,
            "tools": tools}


def leaves_bank(kind, settings):
    """A magic step with a teleport: it takes everything along and has to come back."""
    return kind == "Magic" and settings["mode"] != "Alch"


def check_magic(where, raw, settings):
    """A magic preset as a step: its runes (and staff) always come out of the bank. Returns whether the
    preset says where they are; else the step's Tool slot does."""
    if leaves_bank("Magic", settings):
        if not settings["from_bank"]:
            raise ValueError(f'{where} ({raw["preset"]}): in AIO_Magic, tick "Take everything out of the bank first", '
                             'fill in where the runes are and save the preset.')
        settings["keep_slots"] = []
        return True
    if settings["tools"]:
        return True
    try:
        count = len(parse_tool_slots(raw["tool_slots"]))
    except ValueError:
        count = 2 if raw["tool_slots"] else 0           # not readable: parse_tools says so
    if count < 1 + settings["staff_is_last_tool"]:
        raise ValueError(f'{where} ({raw["preset"]}): fill in the bank slots of its runes (and staff) in '
                         'AIO_Magic and save the preset.')
    settings["keep_slots"] = list(range(count))
    return False


def parse_tool_slots(text):
    """'0, 1 all' -> [(0, '1'), (1, 'All')]: bank slot and how many to take."""
    places = []
    for part in text.lower().split(","):
        number = part.replace("all", "").strip()
        quantity = "All" if "all" in part else "1"
        if number:
            places += [(slot, quantity) for slot in parse_slots(number, hi=LAST_BANK_SLOT)]
    if not places:
        raise ValueError
    return places


def parse_tools(where, raw, settings):
    """{inventory slot: (bank tab, bank slot, quantity)} for the step's locked slots, {} if not filled in."""
    if not raw["tool_slots"]:
        return {}
    locked = sorted(settings.get("keep_slots", ()))
    if not locked:
        raise ValueError(f'{where}: "{raw["preset"]}" has no locked slots, so it needs no tool slot.')
    try:
        places = parse_tool_slots(raw["tool_slots"])
    except ValueError:
        raise ValueError(f"{where}: tool slots are bank slots 0-{LAST_BANK_SLOT} of the tool's tab. Add 'all' to "
                         f"take the whole stack, like: 0, 1 all")
    if len(places) != len(locked):
        raise ValueError(f"{where}: the preset has {len(locked)} locked slot(s), so give {len(locked)} "
                         f"tool slot(s), in the same order.")
    if locked != list(range(len(locked))):
        raise ValueError(f"{where}: to swap tools, the preset's locked slots must be the first ones "
                         f"(0, 1, ...), because that's where a tool from the bank lands.")
    tab = raw["tool_tab"] or raw["tab"]
    if tab not in TABS:
        raise ValueError(f"{where}: pick the tool's bank tab from the list.")
    if tab == raw["tab"] and {place for place, _ in places} & bank_slots_used(settings):
        raise ValueError(f"{where}: the tool slot is also one of the preset's bank slots for materials. "
                         f"Tool and materials need places of their own.")
    return {slot: (TABS.index(tab) + 1, *place) for slot, place in zip(locked, places)}


def bank_slots_used(settings):
    """The bank slots the materials come from."""
    if "basket_slot" in settings:
        return {settings["fruit_slot"], settings["basket_slot"]}
    if "bank_slots" in settings:                        # crafting, alching
        return set(settings["bank_slots"])
    return {settings["bank_slot"]} if "bank_slot" in settings else set()


def slots_used(step):
    s = step["settings"]
    if step["kind"] in ("Gathering", "Herb cleaning", "Magic", "Fruit baskets"):
        return set()                    # fills whatever is free
    if s.get("bank_once"):
        return set()                    # so do two whole stacks
    if step["kind"] == "Crafting":
        return {slot for combine in s["steps"] for slot in combine["a"] + combine["b"]}
    return set(s["inv_slots"]) if s["use_inv_slot"] else set()


def check_spots(steps, bank_color):
    """Gathering steps leave the bank, and the script knows where it is by the highlights: raise
    ValueError if a resource looks like something at the bank. Sets the bank they come back to."""
    at_bank = {bank_color: "the bank"}
    for i, step in enumerate(steps, start=1):
        for key in ("processor_color", "safety_color", "ge_color"):
            if step["settings"].get(key):
                at_bank.setdefault(step["settings"][key], f"step {i}'s {key.split('_')[0]} highlight")
    for i, step in enumerate(steps, start=1):
        if step["kind"] == "Gathering":
            color = step["settings"]["resource_color"]
            if color in at_bank:
                raise ValueError(f"Step {i}'s resource is highlighted in {color}, like {at_bank[color]}. The script "
                                 "would think it's already there while it's still at the bank. Pick another color.")
            step["settings"]["bank_color"] = bank_color


def check_alch_slots(steps):
    """Nothing another step needs may be where an alch step takes its items: raise ValueError then."""
    for i, step in enumerate(steps, start=1):
        if step["kind"] != "Magic" or step["settings"]["mode"] == "Teleport":
            continue
        mine = step["settings"]["bank_slots"]
        moves_up = not step["settings"]["keep_places"]
        for j, other in enumerate(steps, start=1):
            tools = other["settings"]["tools"] if leaves_bank(other["kind"], other["settings"]) else other["tools"]
            places = {(tab, place) for tab, place, _ in tools.values()}
            if other["kind"] == "Magic" and other["settings"]["staff"]:
                places.add(other["settings"]["staff"])
            if other["kind"] != "Magic":
                places |= {(other["tab"], place) for place in bank_slots_used(other["settings"])}
            for tab, place in sorted(places, key=str):
                if tab != step["tab"]:
                    continue
                if place in mine:
                    raise ValueError(f"Step {i} alchs what is in bank slot {place} of {TABS[tab - 1]}, but step {j} "
                                     "needs that item. Give the items to alch places of their own.")
                if alch_box.in_the_way(mine, not moves_up, place):
                    raise ValueError(f"Step {i} leaves no placeholders in {TABS[tab - 1]}, so what step {j} needs "
                                     f"from slot {place} there would move. Put it before the items to alch, or in "
                                     "another tab, or keep the places in the alch preset.")


def check_together(steps):
    """The steps share one inventory and one bank spot: raise ValueError if they can't.
    Returns whether the script swaps the locked tools between steps."""
    colors = {i: s["settings"].get("bank_color", "PINK") for i, s in enumerate(steps, start=1)
              if s["kind"] != "Gathering"}
    if len(set(colors.values())) > 1:
        listed = ", ".join(f"step {i} {color}" for i, color in colors.items())
        raise ValueError(f"All steps use the same bank, so its highlight color must be the same ({listed}). "
                         "Processing, herb cleaning, magic and fruit baskets always use PINK.")
    check_spots(steps, next(iter(colors.values()), "PINK"))
    check_alch_slots(steps)
    swap = any(step["tools"] or leaves_bank(step["kind"], step["settings"]) for step in steps)
    for j, other in enumerate(steps, start=1):
        locked = set(other["settings"].get("keep_slots", ()))
        if not locked or other["tools"]:
            continue
        how = (f"Put step {j}'s tool in a bank tab and fill in its Tool slot "
               f"(0-{LAST_BANK_SLOT}, or like 0 all for a whole stack of runes). The script then banks the tool and takes it out again when needed.")
        if swap:
            raise ValueError(f"Step {j} has a locked tool too, so it also needs a Tool slot. {how}")
        for i, step in enumerate(steps, start=1):
            clash = (locked - set(step["settings"].get("keep_slots", ()))) & slots_used(step)
            if clash:
                raise ValueError(f"Step {i} puts materials in inventory slot(s) {sorted(clash)}, where step {j} "
                                 f"keeps its tool.\n\n{how}")
    return swap


def parse_values(values, step_presets):
    """Validate a routine (raw form values) and return the settings. Raises ValueError with a
    user-friendly message."""
    steps = []
    for i, row in enumerate(values["steps"], start=1):
        raw = {key: str(row.get(key, "")).strip() for key in STEP_FIELDS}
        if any(raw.values()):
            raw[OLD_AMOUNT] = str(row.get(OLD_AMOUNT, "")).strip()
            steps.append(parse_step(i, raw, step_presets))
    if not steps:
        raise ValueError("Fill in at least one step.")
    swap_tools = check_together(steps)
    try:
        run_hours = parse_hours(values["run_hours"])
    except ValueError:
        raise ValueError("Run duration must be a number like 3, or a range like 1-5.5.")
    breaks = parse_breaks(values)
    return {"steps": steps, "swap_tools": swap_tools, "run_hours": run_hours,
            **breaks}


# ------------------------------------------------------------------------ UI
def get_user_inputs():
    result = {}
    preset_bar = PresetBar(PRESETS_FILE)
    if not preset_bar.offline:
        for box in KINDS.values():          # shared presets the steps use
            shared_presets.sync(box.PRESETS_FILE)
    step_presets = read_step_presets()

    # Started by the rotation runner: use the named routine and go, no window
    auto_preset = os.environ.get("OSRS_PRESET")
    if auto_preset:
        if auto_preset not in preset_bar.presets:
            cannot_start(f'there is no routine "{auto_preset}" on this VM')
        try:
            result = parse_values({**DEFAULTS, **preset_bar.presets[auto_preset]}, step_presets)
        except ValueError as error:
            cannot_start(f'routine "{auto_preset}": {error}')
        print(f'Using preset "{auto_preset}"')
        return result

    window = tk.Tk()
    window.title("Routine Settings")
    window.resizable(False, False)
    form = {key: tk.StringVar() for key in DEFAULTS if key != "steps"}
    step_rows = []  # each row: {"preset": StringVar, "tab": ..., "minutes": ...}, and the amount it was saved with

    def add_step_row():
        grid_row = len(step_rows) + 1       # row 0 is the header
        row = {key: tk.StringVar() for key in (*STEP_FIELDS, OLD_AMOUNT)}
        ttk.Label(table, text=f"Step {grid_row}").grid(row=grid_row, column=0, sticky="w", padx=(0, 8), pady=2)
        ttk.Combobox(table, textvariable=row["preset"], state="readonly", width=34,
                     values=[""] + sorted(step_presets, key=str.lower)).grid(row=grid_row, column=1, padx=3)
        ttk.Combobox(table, textvariable=row["tab"], state="readonly", width=8,
                     values=[""] + TABS).grid(row=grid_row, column=2, padx=3)
        ttk.Entry(table, textvariable=row["minutes"], width=9).grid(row=grid_row, column=3, padx=3)
        ttk.Entry(table, textvariable=row["tool_slots"], width=9).grid(row=grid_row, column=4, padx=3)
        ttk.Combobox(table, textvariable=row["tool_tab"], state="readonly", width=8,
                     values=[""] + TABS).grid(row=grid_row, column=5, padx=3)
        step_rows.append(row)

    def apply_values(values):
        steps = values.get("steps", [])
        while len(step_rows) < max(START_ROWS, len(steps)):
            add_step_row()
        for i, row in enumerate(step_rows):
            for key in row:
                row[key].set(steps[i].get(key, "") if i < len(steps) else "")
            row["preset"].set(preset_name(row["preset"].get()))
        for key, var in form.items():
            var.set(values.get(key, DEFAULTS[key]))

    def snapshot():
        rows = [{key: row[key].get().strip() for key in STEP_FIELDS} for row in step_rows]
        return {**{key: var.get() for key, var in form.items()},
                "steps": [row for row in rows if any(row.values())]}

    def parse_form():
        for i, row in enumerate(step_rows, start=1):
            amount = row[OLD_AMOUNT].get().strip()
            if amount and row["preset"].get() and not row["minutes"].get().strip():
                if not messagebox.askyesno(
                        "No minutes", f"Step {i} was saved with an amount ({amount}) and no minutes. Routines don't "
                        "use amounts any more, so it would go on until its materials run out.\n\nIs that what you "
                        "want?", parent=window):
                    raise ValueError(f"Fill in the minutes of step {i}.")
                row[OLD_AMOUNT].set("")
        return parse_values(snapshot(), step_presets)

    def submit(_event=None):
        try:
            result.update(parse_form())
        except ValueError as error:
            messagebox.showerror("Invalid input", str(error), parent=window)
            return
        preset_bar.remember_choice()
        window.destroy()

    # ---------------------------------------------------------------- layout
    outer = ttk.Frame(window, padding=16)
    outer.pack(fill="both", expand=True)

    def make_section(title):
        frame = ttk.LabelFrame(outer, text=title, padding=12)
        frame.pack(fill="x", pady=(0, 10))
        frame.columnconfigure(0, weight=1)
        return frame

    preset_bar.build(window, make_section, snapshot, apply_values, parse_form)

    steps_frame = make_section("Steps (in this order, then from the top again until the run time is up)")
    table = ttk.Frame(steps_frame)
    table.grid(row=0, column=0, sticky="w")
    for col, header in enumerate(["", "Preset", "Bank tab", "Minutes", "Tool slot", "Tool tab"]):
        ttk.Label(table, text=header, font=("TkDefaultFont", 9, "bold")).grid(row=0, column=col, padx=3, pady=(0, 2))
    ttk.Button(steps_frame, text="+ Add step", command=add_step_row).grid(row=1, column=0, sticky="w", pady=(6, 0))
    ttk.Label(
        steps_frame, foreground="#555",
        text="A step ends after its minutes (a range like 40-70 is picked anew each time). Blank = until\n"
             "its materials run out. A step that runs out is tried once more on its next turn, then left\n"
             "out for the rest of the run.\n"
             "Bank tab: the name in the bank's title bar when that tab is open (blank = the preset's own).\n"
             "The preset's bank slots count from that tab's first item. Turn on bank placeholders so\n"
             "the items stay in place.\n"
             "Tool slot: only for presets with locked slots (a knife, say), when another step needs that\n"
             "inventory slot. Give the tool's place in the bank, 0-47 like bank slots, and its tab (blank =\n"
             "the step's tab). The script then unlocks and banks the tool, or takes it out and locks it.\n"
             "Add 'all' for the whole stack: 0, 1 all = a rod from slot 0 and all feathers from slot 1.\n"
             "Herb cleaning with Degrime needs the Arceuus spellbook: on another one the step is skipped.\n"
             "Its runes in locked slots count as tools (0 all, 1 all = both rune stacks). A preset set to\n"
             "Click the herbs works on any spellbook and needs no runes.\n"
             "Magic (AIO_Magic): its preset says where the runes and the staff are, so leave Tool slot blank.\n"
             "Standard spellbook only: on Arceuus the step is skipped. With a teleport it gets back to the bank\n"
             "by itself only if the banker is in sight where it lands. Else a popup asks you to walk, and\n"
             "without an answer it goes on with that step until it runs out. So put such a step last.\n"
             "Gathering: only its tools need a bank tab. A popup asks you to walk to the spot and back.\n"
             "The preset's own amount, run duration and breaks are not used here.\n"
             "Sharing a routine with all VMs? Share the presets it uses too.",
    ).grid(row=2, column=0, sticky="w", pady=(6, 0))

    run_frame = make_section("Run settings")
    ttk.Label(run_frame, text="Run duration (hours, or range 1-5.5):").grid(row=0, column=0, sticky="w", padx=(0, 16), pady=3)
    ttk.Entry(run_frame, textvariable=form["run_hours"], width=10).grid(row=0, column=1, sticky="e", pady=3)
    add_break_rows(run_frame, 1, form)

    ttk.Button(outer, text="Start", command=submit).pack(fill="x", ipady=4)

    apply_values(DEFAULTS)
    preset_bar.select_last_used()
    window.bind("<Return>", submit)
    window.update_idletasks()
    x = window.winfo_screenwidth() - window.winfo_reqwidth() - SCREEN_MARGIN
    y = max((window.winfo_screenheight() - window.winfo_reqheight()) // 2, 0)
    window.geometry(f"+{x}+{y}")   # position only, so "+ Add step" can grow the window
    window.mainloop()

    if not result:
        sys.exit(0)
    return result


def ask():
    """Show the settings window (or use the rotation's preset) and return the settings."""
    settings = get_user_inputs()
    for i, step in enumerate(settings["steps"], start=1):
        print(f"Step {i}: {step['preset']}, {TABS[step['tab'] - 1] if step['tab'] else 'no tab'}, "
              f"minutes {step['minutes'] or '-'}")
    return settings
