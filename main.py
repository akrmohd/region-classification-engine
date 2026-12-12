import json

from classifier import Classifier
from simulator import Sensor


def main():
    with open("config.json") as f:
        config = json.load(f)

    sensor = Sensor(config)
    classifier = Classifier(config["dip_gate"])
    right = 0
    count = 0

    print(f"{'time':>6} {'dist A':>8} {'dist B':>8}   state")
    while not sensor.finished():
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
