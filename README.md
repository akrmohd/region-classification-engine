# Region classification engine

A simulated sensor moves in a straight line past two regions, A and B. At every sample it gets two numbers,
`get_dist_a()` and `get_dist_b()`: the shortest distance to the boundary of region A and of region B.
The classifier uses only those two numbers to say, live, whether the sensor is **In A**, **In B** or **Outside**.

## Requirements
Python 3.9 or newer. The program itself needs no packages. Tests need `pytest`.

## Run
    python main.py                        # bundled example: a rectangle (A) then a circle (B)
    python main.py config_polygons.json   # another example: a pentagon (A) then a triangle (B)
    python main.py my_config.json         # your own config

It prints one line per sample and a summary at the end:

    time   dist A   dist B   state
     0.2     4.78    16.83   Outside
     ...
     6.0     0.41    10.12   In A

To watch it run live, set `"realtime": true` in the config. The program then waits one `sample_interval`
between samples (about 30 s for the default run). It is off by default.

## Configuration
Everything is in a JSON file, no code changes needed.

**Regions** (`"A"` and `"B"`), each with a `shape`:

    {"shape": "rectangle", "x_min": 0, "x_max": 4, "y_min": -3, "y_max": 3}
    {"shape": "circle",    "center": [14, 0], "radius": 2}
    {"shape": "polygon",   "points": [[0, -2], [2, -3], [6, -1], [6, 2], [1, 3]]}

**Sensor**

| setting | meaning |
|---|---|
| `start_x`, `stop_x`, `path_y` | the sensor moves along the line `y = path_y`, from `start_x` to `stop_x` |
| `average_speed` | average speed (units per second) |
| `speed_variation` | speed changes every sample by up to this fraction, e.g. 0.25 = plus or minus 25% |
| `sample_interval` | seconds between samples |
| `noise` | each reading gets random noise up to plus or minus this value |
| `seed` | random seed, so a run can be repeated |
| `realtime` | `true` to wait `sample_interval` between samples |

**Classifier**: `dip_gate` (top level), set to about twice `noise`.

The program checks the config when it starts and stops with a clear message for a missing file, bad JSON,
a missing setting, a bad region, or a path that doesn't match the journey described below.

## How it works
The distances are never negative, so a single reading can't tell inside from outside. But each time the sensor
crosses a region's boundary, that region's distance falls to about zero and then rises again (a "dip").
The classifier follows the journey with five phases:

| phase | state | moves on at |
|---|---|---|
| 0 approaching A | Outside | a dip in `dist_a` (entering A) |
| 1 inside A | In A | a dip in `dist_a` (leaving A) |
| 2 between A and B | Outside | a dip in `dist_b` (entering B) |
| 3 inside B | In B | a dip in `dist_b` (leaving B) |
| 4 after B | Outside | (end) |

A dip is confirmed once the distance has risen more than `dip_gate` above its lowest point, so noise doesn't
count. It is a boundary crossing only if the lowest point got to about one step from zero.

A dip in `dist_b` is accepted only once the sensor has reached A (phase 1 or later), so a false dip while still
approaching A is ignored. Accepting it from phase 1 also covers regions that touch and a missed dip when leaving A.

The classifier never sees the shapes or the sensor's position, only the two distances, so any shape works the same way.
`true_state()` in the simulator is used only to score the result at the end. The classifier never receives it.

The tests cover the shapes, the classifier on hand-made readings, whole simulations (rectangle + circle,
polygons, an off-centre path, touching regions) over many random seeds, and the config checks.

## Tests
    pip install -r requirements.txt
    python -m pytest -q

## Project layout
    main.py              runs a simulation and prints the state at every sample
    simulator.py         the simulated sensor (variable speed, noise) and the region geometry
    classifier.py        the classifier (dip detector and the five phases)
    config.json          default example: rectangle + circle
    config_polygons.json example: pentagon + triangle
    tests/               pytest tests

## Limits
- The sensor must follow the journey above: start outside, go through A, then B, then end outside, moving forward only.
  The program checks this when it starts.
- The path must go well into each region, so the distance inside rises clearly above `dip_gate`.
  A path that only clips a region's edge (for example a chord only 0.2 deep) is too shallow to detect.
- The state shows up one or two samples after the real crossing, which is the main source of the roughly 2% of
  samples that differ from the real state in the default run.
- If the entry dip of A is missed, the exit dip is read as the entry, so the state is wrong until the sensor reaches B.
  If both of A's dips are missed, dips in `dist_b` are ignored and the state stays Outside.
- If the sensor turns around within about one step of a boundary, it looks like a crossing.
