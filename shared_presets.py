"""
Presets that every VM uses. In any settings window, pick a preset and tick "Share with all
VMs": the dashboard on the main PC (dashboard.py) then keeps the shared copy, and every
script on every VM picks it up when it opens. Saving a shared preset changes it everywhere.
Needs the one-time `python run_report.py setup ...` line that dashboard.py prints.

Each VM keeps its own copy in its presets file, so scripts also open and run with the main PC
off. A shared preset saved while it's off goes out the next time a script opens.
Presets that aren't shared are never touched. A shared preset whose name is already taken by
a different preset on this VM is added as "NAME (all VMs)" next to it.

A presets file: {"presets": {name: settings}, "last_used": name,
                 "shared": {name: {"name": its name on the main PC, "synced": settings there}}}
A shared preset whose settings differ from "synced" has a change that was not sent yet.
"""
import http.client
import json
import os
import queue
import shutil
import threading
import time

import run_report

NOT_SET_UP = 'this VM is not linked to the main PC yet: run the setup line that dashboard.py shows there'
MAX_ANSWER = 5_000_000


class Unavailable(Exception):
    """The main PC can't take or give shared presets right now; the text says why."""


# ------------------------------------------------------------------ the presets file
def read_file(path):
    """The presets file with every part present. A missing or bad file is empty (see keep_damaged)."""
    data = load(path) or {}
    for key, kind in (('presets', dict), ('last_used', str), ('shared', dict)):
        if not isinstance(data.get(key), kind):
            data[key] = kind()
    data['shared'] = {name: link for name, link in data['shared'].items() if name in data['presets']}
    return data


def load(path):
    """What the file holds: {} if there is none, None if it can't be read (e.g. a typo in it)."""
    try:
        with open(path, encoding='utf-8') as f:
            data = json.load(f)
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def keep_damaged(path):
    """A file that can't be read isn't lost when presets are saved again: it is put aside first.
    Returns where, or None if the file is fine."""
    if load(path) is not None:
        return None
    aside = f"{path}.damaged-{time.strftime('%Y-%m-%d_%H%M%S')}"
    shutil.copy2(path, aside)
    return aside


def write_file(path, data):
    """Raises OSError. Never leaves a half-written file behind. The version before is kept as
    PATH.bak, and one that couldn't be read is put aside."""
    aside = keep_damaged(path)
    if aside:
        print(f'{os.path.basename(path)} could not be read (a typo in it?). It is kept as {os.path.basename(aside)}.')
    elif os.path.exists(path) and load(path).get('presets') != data.get('presets'):
        shutil.copy2(path, path + '.bak')
    temporary = f'{path}.{os.getpid()}.tmp'
    with open(temporary, 'w', encoding='utf-8') as f:
        json.dump(data, f, indent=4)
    os.replace(temporary, path)


# ------------------------------------------------------------------ talking to the main PC
def _ask(address, config, path, data):
    try:
        return json.loads(run_report.send(config, address, path, data, MAX_ANSWER))
    except run_report.Refused as error:
        if str(error).startswith('404'):
            raise Unavailable('the dashboard on the main PC is an older version: '
                              'update it there and run python dashboard.py')
        raise Unavailable(f'the dashboard said no: {error}')
    except (OSError, http.client.HTTPException, ValueError) as error:
        raise Unavailable(f"the main PC can't be reached ({error})")


class MainPC:
    """The shared presets of one script. Raises Unavailable when they can't be had."""

    def __init__(self, path):
        self.config = run_report.load_config()
        if not self.config:
            raise Unavailable(NOT_SET_UP)
        self.script = os.path.basename(path)
        answers = queue.Queue()

        def ask(address):
            try:
                found = _ask(address, self.config, '/api/presets/list', {'script': self.script})
                answers.put((address, found['presets'], None))
            except Unavailable as error:
                answers.put((address, None, error))
        # all addresses at once: a script shouldn't wait for each dead one in turn
        for address in self.config['addresses']:
            threading.Thread(target=ask, args=(address,), daemon=True).start()
        reason = None
        for _ in self.config['addresses']:
            try:
                self.address, self.presets, error = answers.get(timeout=run_report.TIMEOUT + 1)
            except queue.Empty:
                break
            if error is None:
                return                      # self.presets: {name: settings, or None if deleted}
            if reason is None or 'reached' in str(reason):
                reason = error              # an answer that explains more wins
        raise reason or Unavailable("the main PC can't be reached")

    def save(self, name, settings, base=None, force=False):
        """settings None deletes. False if the preset there is no longer `base` (what this VM
        last saw); force replaces it anyway."""
        done = _ask(self.address, self.config, '/api/presets/save',
                    {'script': self.script, 'name': name, 'settings': settings, 'base': base,
                     'force': force, 'vm': self.config['vm']})
        if done['saved']:
            self.presets[name] = settings
        return done['saved']


# ------------------------------------------------------------------ syncing
def _free_name(wanted, taken):
    name, n = wanted, 2
    while name in taken:
        name, n = f'{wanted} {n}', n + 1
    return name


def _merge(data, pc):
    """Bring data (a presets file) and the main PC up to date with each other."""
    presets, shared = data['presets'], data['shared']
    for local, link in list(shared.items()):
        name, mine = link['name'], presets[local]
        there = pc.presets.get(name)
        deleted = name in pc.presets and there is None
        if mine != link['synced'] or name not in pc.presets:        # changed here, or the PC lost it
            if deleted:
                del shared[local]           # an unsent change outlives the delete, on this VM only
                continue
            if there != mine and not pc.save(name, mine, base=link['synced']):
                if there is None:           # it came back since we asked: sort it out next time
                    continue
                # changed on another VM too: that one is the shared one, this one is kept as a copy
                copy = _free_name(f"{local} ({pc.config['vm']})", presets)
                presets[copy] = mine
                print(f'Preset "{local}" was also changed on another VM. Your change is kept as "{copy}".')
            there = pc.presets[name]
        if deleted:
            del presets[local], shared[local]
            continue
        presets[local] = there
        shared[local] = {'name': name, 'synced': there}
    linked = {link['name'] for link in shared.values()}
    for name, there in pc.presets.items():
        if there is None or name in linked:
            continue
        local = name
        if name in presets and presets[name] != there:
            local = _free_name(f'{name} (all VMs)', presets)
        presets[local] = there
        shared[local] = {'name': name, 'synced': there}
    if data['last_used'] not in presets:
        data['last_used'] = ''


def sync(path):
    """Get the shared presets of this script, and send changes that couldn't be sent before.
    Returns None, or why it wasn't possible (the presets file then stays as it is)."""
    try:
        pc = MainPC(path)
        if os.path.exists(path):
            with open(path, encoding='utf-8') as f:
                json.load(f)                # a damaged file is left for you to repair
        data = read_file(path)
        _merge(data, pc)
        if data != read_file(path):
            write_file(path, data)
    except Unavailable as error:
        return str(error)
    except (OSError, ValueError, KeyError, TypeError, AttributeError) as error:
        return f'shared presets failed: {error!r}'      # must never keep a script from starting
    return None


def save(path, name, settings):
    """Save a preset, for every VM if it's a shared one. Returns None, or why the other VMs
    don't have it yet. Raises OSError if it couldn't be saved here."""
    settings = json.loads(json.dumps(settings))         # as it will be read back
    data = read_file(path)
    data['presets'][name], data['last_used'] = settings, name
    write_file(path, data)
    link = data['shared'].get(name)
    if not link:
        return None
    try:
        MainPC(path).save(link['name'], settings, force=True)
    except Unavailable as error:
        return str(error)
    link['synced'] = settings
    write_file(path, data)
    return None


def share(path, name, force=False):
    """Give a preset to every VM. False if another preset is shared under this name already
    (force replaces it). Raises Unavailable or OSError."""
    pc = MainPC(path)
    data = read_file(path)
    settings = data['presets'][name]
    if pc.presets.get(name) != settings and not pc.save(name, settings, force=force):
        return False
    for local, link in list(data['shared'].items()):    # the "(all VMs)" one it replaces
        if link['name'] == name:
            del data['shared'][local], data['presets'][local]
    data['presets'][name] = settings
    data['shared'][name] = {'name': name, 'synced': settings}
    write_file(path, data)
    return True


def unshare(path, name, keep):
    """Take a preset away from the other VMs; keep: as a normal preset on this one.
    Raises Unavailable or OSError."""
    data = read_file(path)
    link = data['shared'].get(name)
    if link:
        MainPC(path).save(link['name'], None, force=True)
        del data['shared'][name]
    if not keep:
        data['presets'].pop(name, None)
        data['last_used'] = ''
    write_file(path, data)
