import json
import sys
import time
from pathlib import Path

from classifier import Classifier
from simulator import Sensor


def main():
    # python main.py                       -> uses config.json (next to this file)
    # python main.py config_polygons.json  -> uses another config file
    if len(sys.argv) > 1:
        config_path = Path(sys.argv[1])
    else:
        config_path = Path(__file__).with_name("config.json")
    try:
        with open(config_path) as f:
            config = json.load(f)
        sensor = Sensor(config)
        classifier = Classifier(config["dip_gate"])
    except FileNotFoundError:
        sys.exit(f"error: config file not found: {config_path}")
    except json.JSONDecodeError as err:
        sys.exit(f"error: {config_path} is not valid JSON: {err}")
    except KeyError as err:
        sys.exit(f"error: {config_path} is missing the setting {err}")
    except ValueError as err:
        sys.exit(f"error: {err}")
    right = 0
    count = 0

    print(f"{'time':>6} {'dist A':>8} {'dist B':>8}   state")
    while not sensor.finished():
        if config["sensor"].get("realtime", False):
            time.sleep(config["sensor"]["sample_interval"])     # wait one sample interval so it runs live
        sensor.move()
        dist_a = sensor.get_dist_a()
        dist_b = sensor.get_dist_b()
        state = classifier.update(dist_a, dist_b)      # the state is shown live, every sample
        print(f"{sensor.time:6.1f} {dist_a:8.2f} {dist_b:8.2f}   {state}")

        count += 1
        if state == sensor.true_state():
            right += 1

    print(f"\nmatched the real state on {100 * right / count:.1f}% of samples")


if __name__ == "__main__":
    main()

