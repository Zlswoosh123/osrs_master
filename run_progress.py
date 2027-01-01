"""
How far a run is, how long it still takes and how long the supplies in the bank last. The
scripts fill this in through functions2.PROGRESS and run_report.py sends it to the dashboard.
Nothing here changes what a script does.

Times are what the clock on the wall will say, long breaks included: the time per trip counts
playing time only, and break_share adds the breaks the run is set to take.
"""
import time


class Progress:
    MAX_UNREAD = 5              # trips a stack may go unread before its last number is dropped

    def __init__(self):
        self.break_share = 0.0  # long-break time per playing time (set by functions2.BreakScheduler)
        self.left_out = []      # routine steps that can't go on
        self.paces = {}         # {routine step: (per_item, per_trip)} from its earlier turns
        self.active = False     # the script says how far it is
        self.run_started = None
        self.long_break = None  # {'off': True}, or {'on': on a break now?, 'since', 'until'}
        self.tell = lambda: None        # send it now, not at the next minute (set by functions2)

    def begin(self, goal=None, ends_at=None, unit='made', step='', run_ends_at=None):
        """A run starts, or the next step of a routine. goal: how many to make, ends_at: when the
        run time is up; None = no such limit. run_ends_at: when the whole routine is."""
        self.goal, self.ends_at, self.unit, self.step = goal, ends_at, unit, step
        self.run_ends_at = run_ends_at
        self.made = self.trips = 0
        self.started = self.at = time.time()
        self.run_started = self.run_started or self.started
        self.away = 0.0
        # seconds of playing time; steps can be too short to find out anew every turn
        self.per_item, self.per_trip = self.paces.get(step, (None, None))
        self.supplies = {}                          # {bank slot: [left, rounded, needed, unread]}
        self.slots = 0                              # how many bank slots a trip needs
        self.ran_out = False
        self.active = True
        self.tell()

    def breaks(self, on=False, until=None):
        """The next long break is due at `until`, or on: this one lasts until then. No time: the
        run takes no long breaks."""
        self.long_break = {'on': on, 'since': time.time(), 'until': until} if until else {'off': True}
        self.tell()

    def was_away(self, seconds):
        """A long break or a pause: not playing time."""
        if self.active:
            self.away += seconds

    def update(self, made, ends_at=None, run_ends_at=None):
        """After every trip, before any break."""
        if made > self.made:
            self.trips += 1
        self.made, self.ends_at, self.run_ends_at, self.at = made, ends_at, run_ends_at, time.time()
        playing = max(0.0, self.at - self.started - self.away)
        if self.made:
            first = self.per_item is None
            self.per_item, self.per_trip = playing / self.made, playing / self.trips
            self.paces[self.step] = self.per_item, self.per_trip
            if first:                       # from here on the time left is known
                self.tell()

    def bank_counts(self, counts, needed, taken=True):
        """What the bank stacks said just before this trip's withdraw. counts: {slot: (count,
        rounded) or None}, needed: items per slot per trip, or {slot: items}, taken: the withdraw went
        fine."""
        if not self.active:
            return
        per_slot = needed if isinstance(needed, dict) else dict.fromkeys(counts, needed)
        for slot, found in counts.items():
            needed = per_slot[slot]
            if found:
                left, rounded = found
                if taken and not rounded:
                    left = max(0, left - needed)
                self.supplies[slot] = [left, rounded, needed, 0]
            elif not taken:                 # this trip shows that the old number is wrong
                self.supplies.pop(slot, None)
            elif slot in self.supplies:
                self.supplies[slot][3] += 1
                if self.supplies[slot][3] > self.MAX_UNREAD:
                    del self.supplies[slot]
        self.slots = len(per_slot)                  # not all are looked at every time
        self.ran_out = not taken

    def snapshot(self, real_seconds_left=None):
        """For the dashboard, or None if this script doesn't say how far it is."""
        if not self.active:
            return None
        stretch, since = 1 + self.break_share, time.time() - self.at
        supplies = {slot: list(x) for slot, x in self.supplies.items()}
        trips_left = supply_seconds = None
        if self.ran_out:
            trips_left = 0
        elif supplies and len(supplies) == self.slots:      # one unread stack could be the lowest
            trips_left = min(left // max(1, needed) for left, _, needed, _ in supplies.values())
        if trips_left == 0:
            supply_seconds = 0
        elif trips_left and self.per_trip:
            supply_seconds = trips_left * self.per_trip * stretch

        limits = []
        if self.goal and self.per_item:
            limits.append((max(0, self.goal - self.made) * self.per_item * stretch - since, 'goal'))
        if self.ends_at:
            limits.append(((self.ends_at - self.at) * stretch - since, 'time'))
        if real_seconds_left is not None and real_seconds_left != float('inf'):
            limits.append((real_seconds_left, 'time'))
        if supply_seconds is not None:
            limits.append((supply_seconds, 'supplies'))
        left, limit = min(limits) if limits else (None, None)
        run_left = None
        if self.run_ends_at:
            run_left = max(0, (self.run_ends_at - self.at) * stretch - since)
            if real_seconds_left is not None:
                run_left = min(run_left, max(0, real_seconds_left))
        return {'made': self.made, 'goal': self.goal, 'unit': self.unit, 'step': self.step,
                'seconds_left': None if left is None else max(0, round(left)), 'limit': limit,
                # before the first trip nobody knows whether the amount or the run time comes first
                'at_most': bool(self.goal and not self.per_item),
                'run_seconds_left': None if run_left is None else round(run_left),
                'seconds_done': round(time.time() - self.started),
                'run_seconds_done': round(time.time() - self.run_started),
                'break': self._break(),
                'supplies': [{'slot': slot, 'left': x[0], 'rounded': x[1]} for slot, x in sorted(supplies.items())],
                'trips_left': trips_left,
                'supply_seconds': None if supply_seconds is None else round(supply_seconds),
                'left_out': list(self.left_out)}

    def _break(self):
        b = self.long_break
        if not b or 'off' in b:
            return b
        return {'on': b['on'], 'seconds_left': max(0, round(b['until'] - time.time())),
                'seconds_done': round(time.time() - b['since'])}
