"""Works out Outside / In A / In B from the two distance readings only.

The sensor always travels the same way: outside -> A -> between -> B -> outside.
The distances are never negative, so one reading can't tell inside from outside.
But each time the sensor crosses a region's edge, that region's distance falls to
about zero and then rises again (a "dip"). So we just follow the journey:

    phase 0  approaching A   (Outside)     -- dip in dist_a -->
    phase 1  inside A        (In A)        -- dip in dist_a -->
    phase 2  between A and B (Outside)     -- dip in dist_b -->
    phase 3  inside B        (In B)        -- dip in dist_b -->
    phase 4  after B         (Outside)
"""


class DipDetector:
    def __init__(self, gate):
        self.gate = gate        # how far the distance must rise to be sure it turned (bigger than the noise)
        self.falling = True
        self.last = None
        self.low = None         # lowest reading so far on the way down
        self.high = None        # highest reading so far on the way up
        self.step = 0.0         # biggest drop between two readings on the way down

    def update(self, d):
        """Give it the next reading. Returns True when a dip at an edge is confirmed."""
        if self.last is None:
            self.last = self.low = self.high = d
            return False

        dip = False
        if self.falling:
            self.step = max(self.step, self.last - d)
            if d < self.low:
                self.low = d
            elif d - self.low > self.gate:
                # rose far enough above the low point, so the low point was a real turn.
                # It was an edge crossing only if it got down to about one step from zero
                # (if the sensor just turned around far away, the low point stays high).
                dip = self.low <= max(self.gate, self.step)
                self.falling = False
                self.high = d
        else:
            if d > self.high:
                self.high = d
            elif self.high - d > self.gate:
                self.falling = True
                self.low = d
                self.step = 0.0

        self.last = d
        return dip


STATE_OF_PHASE = ["Outside", "In A", "Outside", "In B", "Outside"]


class Classifier:
    def __init__(self, gate):
        self.dip_a = DipDetector(gate)
        self.dip_b = DipDetector(gate)
        self.phase = 0          # we start outside, before A

    def update(self, dist_a, dist_b):
        dip_a = self.dip_a.update(dist_a)
        dip_b = self.dip_b.update(dist_b)

        # A's edges are the first two dips in dist_a (entering A, then leaving A)
        if dip_a and self.phase <= 1:
            self.phase += 1

        # B's edges are the dips in dist_b, but only once we have reached A (phase 1) or are
        # past it (phase 2). A dip in dist_b while still approaching A (phase 0) can't be
        # real, so it is ignored. Accepting it from phase 1 as well covers two cases: the
        # regions touching (both dips arrive together) and a missed dip when leaving A.
        if dip_b and self.phase in (1, 2):
            self.phase = 3
        elif dip_b and self.phase == 3:
            self.phase = 4

        return STATE_OF_PHASE[self.phase]
