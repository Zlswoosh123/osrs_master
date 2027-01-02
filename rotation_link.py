"""
Lets the dashboard on the main PC steer the rotation on this VM (used by rotate.py; needs
the one-time `python run_report.py setup ...` line that dashboard.py prints).

Every few seconds a background thread tells the dashboard who is playing, whose turn is next
and which scripts and presets this VM has, and gets back what you changed on the page:
another script or preset, hold, "play again today", another saved rotation, or a trade. Changes are written to rotation.json
here, so they stay when the main PC is off. Without the dashboard the rotation runs as before.
"""
import http.client
import json
import threading
import time

import run_report
import shared_presets

EVERY_SECONDS = 10


class Link:
    """apply(account, action, value): carry out one change. Returns None, or why it can't be done.
    status(): what the page shows, as a dict."""

    def __init__(self, status, apply):
        self.status, self.apply = status, apply
        self.config = run_report.load_config()
        self.changed = threading.Event()    # set when something was changed from the page
        self.done = []                      # ids of changes carried out, until the dashboard knows
        self.seen = set()                   # ids carried out since the start, never done twice
        self.notes = {}                     # account ('' = the rotations themselves) -> why the last change wasn't possible
        self.trade = None                   # asked for on the Trades tab and not started yet
        self.busy = set()                  # accounts that are trading on another VM (name_key)
        self.trades_seen = set()            # ids started since the start, never done twice
        self.problem = None
        self._wake = threading.Event()
        self._one = threading.Lock()

    def start(self):
        if not self.config:
            print('This VM is not linked to the dashboard, so the rotation can only be changed here.')
            return
        self.exchange()                     # what you changed while the rotation was off counts now
        threading.Thread(target=self._loop, daemon=True).start()

    def tell(self):
        """Something changed here: let the page know now."""
        self._wake.set()

    def take_trade(self):
        """The trade to do now, or None."""
        with self._one:
            trade, self.trade = self.trade, None
            if trade:
                self.trades_seen.add(trade['id'])
        return trade

    def close(self):
        """The rotation ends."""
        if self.config and not self.problem:
            self.exchange()

    def _loop(self):
        while True:
            self._wake.wait(EVERY_SECONDS)
            self._wake.clear()
            self.exchange()

    def exchange(self):
        """Never raises: the rotation must go on whatever happens here."""
        with self._one:
            try:
                if self._send():            # carried something out: report the result right away
                    self._send()
                if self.problem:
                    print('Dashboard reachable again', flush=True)
                self.problem = None
            except Exception as error:
                if isinstance(error, run_report.Refused) and str(error).startswith('404'):
                    why = 'it is an older version: update it on the main PC and run python dashboard.py'
                elif isinstance(error, (OSError, http.client.HTTPException)):
                    why = f"it can't be reached ({error})"
                else:
                    why = repr(error)
                if not self.problem:
                    print(f'The dashboard cannot steer the rotation right now: {why}', flush=True)
                self.problem = why

    def _send(self):
        done = list(self.done)
        info = dict(self.status(), notes=dict(self.notes))
        _, text = run_report.ask(self.config, '/api/rotation',
                                 {'vm': self.config['vm'], 'rotation': info, 'done': done, 'trades': True}, 1_000_000)
        self.done = [i for i in self.done if i not in done]
        answer = json.loads(text)
        orders, trade = answer['orders'], answer.get('trade')       # an older dashboard has no trades
        self.trade = trade if trade and trade['id'] not in self.trades_seen else None
        self.busy = {run_report.name_key(name) for name in answer.get('busy', [])}
        if self.trade:
            self.changed.set()
        for account in {order['account'] for order in orders if order['id'] not in self.seen}:
            self.notes.pop(account, None)
        for order in orders:
            if order['id'] not in self.seen:
                why = self.apply(order['account'], order['action'], order['value'])
                self.seen.add(order['id'])
                if why:
                    before = self.notes.get(order['account'])
                    self.notes[order['account']] = f'{before}; {why}' if before else why
                self.changed.set()
            self.done.append(order['id'])
        return bool(orders)


def log_name(config):
    """Under which name the dashboard keeps what rotate.py on this VM prints."""
    return f"{config['vm']}/rotation"


def presets_here(scripts, folder_path):
    """{script: {'file': its presets file, 'here': preset names on this VM,
    'linked': names on the main PC of the shared ones}}"""
    out = {}
    for script, file in scripts.items():
        data = shared_presets.read_file(folder_path(file))
        out[script] = {'file': file, 'here': sorted(data['presets'], key=str.lower),
                       'linked': [link['name'] for link in data['shared'].values()]}
    return out
