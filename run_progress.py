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
        self.active = False     # the script says how far it is

    def begin(self, goal=None, ends_at=None, unit='made', step=''):
        """A run starts, or the next step of a routine. goal: how many to make, ends_at: when the
        run time is up; None = no such limit."""
        self.goal, self.ends_at, self.unit, self.step = goal, ends_at, unit, step
        self.made = self.trips = 0
        self.started = self.at = time.time()
        self.away = 0.0
        self.per_item = self.per_trip = None        # seconds of playing time
        self.supplies = {}                          # {bank slot: [left, rounded, needed, unread]}
        self.slots = 0                              # how many bank slots a trip needs
        self.ran_out = False
        self.active = True

    def was_away(self, seconds):
        """A long break or a pause: not playing time."""
        if self.active:
            self.away += seconds

    def update(self, made, ends_at=None):
        """After every trip, before any break."""
        if made > self.made:
            self.trips += 1
        self.made, self.ends_at, self.at = made, ends_at, time.time()
        playing = max(0.0, self.at - self.started - self.away)
        if self.made:
            self.per_item, self.per_trip = playing / self.made, playing / self.trips

    def bank_counts(self, counts, needed, taken=True):
        """What the bank stacks said just before this trip's withdraw. counts: {slot: (count,
        rounded) or None}, needed: items per slot per trip, taken: the withdraw went fine."""
        if not self.active:
            return
        for slot, found in counts.items():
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
        self.slots = len(counts)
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
        # before the first trip nobody knows whether the amount or the run time comes first
        left, limit = min(limits) if limits and (self.per_item or not self.goal) else (None, None)
        return {'made': self.made, 'goal': self.goal, 'unit': self.unit, 'step': self.step,
                'seconds_left': None if left is None else max(0, round(left)), 'limit': limit,
                'supplies': [{'slot': slot, 'left': x[0], 'rounded': x[1]} for slot, x in sorted(supplies.items())],
                'trips_left': trips_left,
                'supply_seconds': None if supply_seconds is None else round(supply_seconds),
                'left_out': list(self.left_out)}
