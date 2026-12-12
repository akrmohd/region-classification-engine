"""Simulated sensor moving along a straight path past the two regions."""

import random


def distance_to_boundary(x, y, r):
    """Shortest distance from the point (x, y) to the edge of rectangle r (never negative)."""
    inside = r["x_min"] <= x <= r["x_max"] and r["y_min"] <= y <= r["y_max"]
    if inside:
        return min(x - r["x_min"], r["x_max"] - x, y - r["y_min"], r["y_max"] - y)
    dx = x - min(max(x, r["x_min"]), r["x_max"])
    dy = y - min(max(y, r["y_min"]), r["y_max"])
    return (dx * dx + dy * dy) ** 0.5


class Sensor:
    def __init__(self, config):
        s = config["sensor"]
        self.regions = config["regions"]
        self.s = s
        self.x = s["start_x"]
        self.time = 0.0
        self.rng = random.Random(s["seed"])

    def move(self):
        """Advance one sample. The speed is different every time (average_speed +/- variation)."""
        s = self.s
        speed = s["average_speed"] * (1 + self.rng.uniform(-s["speed_variation"], s["speed_variation"]))
        self.x = min(self.x + speed * s["sample_interval"], s["stop_x"])
        self.time += s["sample_interval"]

    def _read(self, region):
        d = distance_to_boundary(self.x, self.s["path_y"], region)
        d += self.rng.uniform(-self.s["noise"], self.s["noise"])
        return max(d, 0.0)

    # the only two things the classifier is allowed to call (no inputs)
    def get_dist_a(self):
        return self._read(self.regions["A"])

    def get_dist_b(self):
        return self._read(self.regions["B"])

    def finished(self):
        return self.x >= self.s["stop_x"]

    def true_state(self):
        """Only used to check the answer, never given to the classifier."""
        for name, r in self.regions.items():
            if r["x_min"] < self.x < r["x_max"]:
                return "In " + name
        return "Outside"
