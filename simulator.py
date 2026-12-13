"""Simulated sensor moving along a straight path past the two regions."""

import math
import random


def region_points(name, region):
    """Turn a region from the config into a list of corner points (every shape becomes a polygon).

    rectangle -> its 4 corners
    circle    -> 90 points around it (the error is under 0.1% of the radius)
    polygon   -> the points as given
    """
    shape = region.get("shape", "rectangle")

    if shape == "rectangle":
        x1, x2, y1, y2 = region["x_min"], region["x_max"], region["y_min"], region["y_max"]
        if x1 >= x2 or y1 >= y2:
            raise ValueError(f"Region {name}: rectangle needs x_min < x_max and y_min < y_max")
        return [(x1, y1), (x2, y1), (x2, y2), (x1, y2)]

    if shape == "circle":
        cx, cy = region["center"]
        r = region["radius"]
        if r <= 0:
            raise ValueError(f"Region {name}: circle radius must be positive")
        angles = [2 * math.pi * i / 90 for i in range(90)]
        return [(cx + r * math.cos(a), cy + r * math.sin(a)) for a in angles]

    if shape == "polygon":
        if len(region["points"]) < 3:
            raise ValueError(f"Region {name}: polygon needs at least 3 points")
        return [tuple(p) for p in region["points"]]

    raise ValueError(f"Region {name}: unknown shape '{shape}' (use rectangle, circle or polygon)")


def distance_to_boundary(x, y, points):
    """Shortest distance from (x, y) to the edge of the polygon (never negative)."""
    best = None
    for i in range(len(points)):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % len(points)]       # the last point joins back to the first
        dx, dy = x2 - x1, y2 - y1
        # how far along this edge the closest point is (0 = start, 1 = end)
        t = ((x - x1) * dx + (y - y1) * dy) / (dx * dx + dy * dy)
        t = max(0.0, min(1.0, t))
        d = math.hypot(x - (x1 + t * dx), y - (y1 + t * dy))
        if best is None or d < best:
            best = d
    return best


def is_inside(x, y, points):
    """True if (x, y) is inside the polygon. Only used to check answers, never by the classifier."""
    inside = False
    for i in range(len(points)):
        x1, y1 = points[i]
        x2, y2 = points[(i + 1) % len(points)]
        if (y1 > y) != (y2 > y):                     # does a ray going right from (x, y) cross this edge?
            if x < x1 + (y - y1) * (x2 - x1) / (y2 - y1):
                inside = not inside
    return inside


def check_journey(shapes, s):
    """Stop early if the configured path is not the journey the classifier expects.

    The path must start outside, go through A, then B, and end outside.
    This only checks the config. The classifier itself still uses nothing but the distances.
    """
    if s["start_x"] >= s["stop_x"]:
        raise ValueError("sensor: start_x must be smaller than stop_x")

    # walk along the path in small steps and note which region it is in
    order = []                                       # e.g. ["Outside", "In A", "Outside", "In B", "Outside"]
    x = s["start_x"]
    while x <= s["stop_x"]:
        state = "Outside"
        for name, points in shapes.items():
            if is_inside(x, s["path_y"], points):
                state = "In " + name
        if not order or order[-1] != state:
            order.append(state)
        x += 0.01

    if order[0] != "Outside":
        raise ValueError(f"sensor: the path starts inside a region ({order[0]}). Move start_x so it starts outside")
    if order[-1] != "Outside":
        raise ValueError(f"sensor: the path ends inside a region ({order[-1]}). Move stop_x so it ends outside")
    visited = [state for state in order if state != "Outside"]
    if visited != ["In A", "In B"]:
        raise ValueError(f"sensor: the path must go through A and then B, but it goes through {visited or 'nothing'}. "
                         "Check path_y and the region positions")


class Sensor:
    def __init__(self, config):
        s = config["sensor"]
        self.shapes = {name: region_points(name, r) for name, r in config["regions"].items()}
        check_journey(self.shapes, s)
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

    def _read(self, name):
        d = distance_to_boundary(self.x, self.s["path_y"], self.shapes[name])
        d += self.rng.uniform(-self.s["noise"], self.s["noise"])
        return max(d, 0.0)

    # the only two things the classifier is allowed to call (no inputs)
    def get_dist_a(self):
        return self._read("A")

    def get_dist_b(self):
        return self._read("B")

    def finished(self):
        return self.x >= self.s["stop_x"]

    def true_state(self):
        """Only used to check the answer, never given to the classifier."""
        for name, points in self.shapes.items():
            if is_inside(self.x, self.s["path_y"], points):
                return "In " + name
        return "Outside"
