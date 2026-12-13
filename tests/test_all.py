import json
import subprocess
import sys
from pathlib import Path

import pytest

from classifier import Classifier
from simulator import Sensor, distance_to_boundary, is_inside, region_points

ROOT = Path(__file__).parents[1]

# distance to a region while the sensor passes through it:
# approach, dip at entry, rise, fall, dip at exit, rise again
PASS = [5, 4, 3, 2, 1, 0.4, 1, 2, 1, 0.4, 1, 2, 3]
FAR = 30

RECT = region_points("A", {"shape": "rectangle", "x_min": 0, "x_max": 4, "y_min": -3, "y_max": 3})
CIRCLE = region_points("A", {"shape": "circle", "center": [10, 0], "radius": 2})
TRIANGLE = region_points("A", {"shape": "polygon", "points": [[0, 0], [4, 0], [0, 3]]})   # right angle at the origin


# ---------------------------------------------------------------- shapes -----------------------------------------------------------------------------------------------

def test_distance_to_rectangle():
    assert distance_to_boundary(-2, 0, RECT) == 2     # outside
    assert distance_to_boundary(0, 0, RECT) == 0      # on the edge
    assert distance_to_boundary(1, 0, RECT) == 1      # inside


def test_distance_to_circle():
    # the circle is a 90-sided polygon, so allow a tiny error
    assert distance_to_boundary(5, 0, CIRCLE) == pytest.approx(3, abs=0.01)    # outside
    assert distance_to_boundary(10, 0, CIRCLE) == pytest.approx(2, abs=0.01)   # at the centre: a full radius
    assert distance_to_boundary(12, 0, CIRCLE) == pytest.approx(0, abs=0.01)   # on the edge


def test_distance_to_polygon():
    assert distance_to_boundary(-2, 1, TRIANGLE) == pytest.approx(2)           # outside, nearest to the left side
    assert distance_to_boundary(1, 1, TRIANGLE) == pytest.approx(1)            # inside, 1 from both short sides
    assert distance_to_boundary(0, 0, TRIANGLE) == pytest.approx(0, abs=1e-12)  # on a corner
    assert distance_to_boundary(4, 3, TRIANGLE) == pytest.approx(2.4)          # beyond the slanted side: |3*4 + 4*3 - 12| / 5


def test_is_inside():
    assert is_inside(1, 0, RECT) and not is_inside(5, 0, RECT)
    assert is_inside(10, 1, CIRCLE) and not is_inside(10, 3, CIRCLE)
    assert is_inside(1, 1, TRIANGLE) and not is_inside(3, 2, TRIANGLE)
    assert not is_inside(1, 5, RECT)                              # outside in y even though x is in range


def test_bad_regions_are_rejected():
    with pytest.raises(ValueError, match="unknown shape"):
        region_points("A", {"shape": "star"})
    with pytest.raises(ValueError, match="radius"):
        region_points("A", {"shape": "circle", "center": [0, 0], "radius": -1})
    with pytest.raises(ValueError, match="3 points"):
        region_points("A", {"shape": "polygon", "points": [[0, 0], [1, 1]]})
    with pytest.raises(ValueError, match="x_min"):
        region_points("A", {"shape": "rectangle", "x_min": 4, "x_max": 0, "y_min": -1, "y_max": 1})


# ---------------------------------------------------------------- classifier on hand-made readings ----------------------------------------------------------------------

def test_a_then_b():
    c = Classifier(0.05)
    readings = [(d, FAR) for d in PASS] + [(FAR, d) for d in PASS]
    states = [c.update(a, b) for a, b in readings]
    assert states.index("In A") < states.index("In B")
    assert states[-1] == "Outside"


def test_turning_around_far_from_the_edge_is_not_a_crossing():
    c = Classifier(0.05)
    states = [c.update(d, FAR) for d in [5, 4, 3, 2, 3, 4, 5]]
    assert set(states) == {"Outside"}


def test_noise_wiggles_do_not_flip_the_state():
    c = Classifier(0.1)
    states = [c.update(d, FAR) for d in [10, 9.97, 10.03, 9.96, 10.04, 9.98]]
    assert set(states) == {"Outside"}


def test_b_dips_while_approaching_a_are_ignored():
    c = Classifier(0.05)
    states = [c.update(FAR, d) for d in PASS]       # dist_b dips, but A has not been reached
    assert set(states) == {"Outside"}


def test_extra_a_dips_after_a_is_finished_are_ignored():
    c = Classifier(0.05)
    states = [c.update(d, FAR) for d in PASS + PASS]
    assert "In A" in states[:len(PASS)]
    assert set(states[len(PASS):]) == {"Outside"}   # the second pass through A's signal does nothing


def test_missing_the_exit_from_a_recovers_when_b_is_reached():
    c = Classifier(0.05)
    a_enter_no_exit = [(d, FAR) for d in PASS[:8] + [3, 4, 5]]       # enters A, exit dip never seen
    b_pass = [(FAR, d) for d in PASS]
    states = [c.update(a, b) for a, b in a_enter_no_exit + b_pass]
    assert "In B" in states
    assert states[-1] == "Outside"


# ---------------------------------------------------------------- whole simulation ---------------------------------------------------------------------------------

def load(name="config.json"):
    return json.loads((ROOT / name).read_text())


def run(config, max_wrong_in_a_row=2, seeds=40):
    for seed in range(seeds):
        config["sensor"]["seed"] = seed
        sensor = Sensor(config)
        c = Classifier(config["dip_gate"])
        visited = []
        wrong_in_a_row = 0
        while not sensor.finished():
            sensor.move()
            state = c.update(sensor.get_dist_a(), sensor.get_dist_b())
            wrong_in_a_row = wrong_in_a_row + 1 if state != sensor.true_state() else 0
            assert wrong_in_a_row <= max_wrong_in_a_row, (seed, sensor.x)
            if state != "Outside" and (not visited or visited[-1] != state):
                visited.append(state)
        assert visited == ["In A", "In B"], seed


def test_rectangle_then_circle():
    run(load("config.json"))


def test_polygons():
    run(load("config_polygons.json"))


def test_circle_with_the_path_off_centre():
    config = load("config.json")
    config["sensor"]["path_y"] = 1.0           # a shorter chord through the circle
    run(config)


def test_regions_with_no_gap_between_them():
    config = load("config.json")
    config["regions"]["A"] = {"shape": "rectangle", "x_min": 0.0, "x_max": 4.0, "y_min": -3.0, "y_max": 3.0}
    config["regions"]["B"] = {"shape": "circle", "center": [6.0, 0.0], "radius": 2.0}   # touches A at x = 4
    config["sensor"]["stop_x"] = 15.0
    run(config)


# ---------------------------------------------------------------- the path is checked before running --------------------------------------------------------------------------------------

def _config_with(**changes):
    config = json.loads((ROOT / "config.json").read_text())
    config["sensor"].update(changes)
    return config


def test_path_starting_inside_a_region_is_rejected():
    with pytest.raises(ValueError, match="starts inside"):
        Sensor(_config_with(start_x=2.0))


def test_path_ending_inside_a_region_is_rejected():
    with pytest.raises(ValueError, match="ends inside"):
        Sensor(_config_with(stop_x=14.0))


def test_path_that_misses_a_region_is_rejected():
    with pytest.raises(ValueError, match="through A and then B"):
        Sensor(_config_with(path_y=5.0))                 # above both regions


def test_regions_in_the_wrong_order_are_rejected():
    config = json.loads((ROOT / "config.json").read_text())
    config["regions"]["A"], config["regions"]["B"] = config["regions"]["B"], config["regions"]["A"]
    with pytest.raises(ValueError, match="through A and then B"):
        Sensor(config)


def test_start_must_be_before_stop():
    with pytest.raises(ValueError, match="start_x"):
        Sensor(_config_with(start_x=30.0))


# ---------------------------------------------------------------- main.py reports config problems clearly --------------------------------------------------------------------------------------

def test_missing_config_file_gives_a_clear_error():
    result = subprocess.run([sys.executable, str(ROOT / "main.py"), "nope.json"], capture_output=True, text=True)
    assert result.returncode != 0
    assert "config file not found" in result.stderr
    assert "Traceback" not in result.stderr
