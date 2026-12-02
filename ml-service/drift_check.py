
"""Check recent inputs against training data (data drift).

Usage:
python drift_check.py predictions.jsonl v1 [how_many_recent]
"""

import json
import math
import sys
from pathlib import Path

import numpy as np
from data import FEATURES

MIN_ROWS = 30


def psi(expected, actual):
    """Population Stability Index: compares two distributions."""

    total = 0.0

    for e, a in zip(expected, actual):
        e = max(e, 0.0001)
        a = max(a, 0.0001)

        total += (a - e) * math.log(a / e)

    return total


def status_for(value):
    if value < 0.1:
        return "stable"
    if value < 0.25:
        return "WARNING"

    return "ALERT"


def main():

    if len(sys.argv) < 3:
        sys.exit(
            "Usage: python drift_check.py predictions.jsonl v1 "
            "[how_many_recent]"
        )

    log_path = Path(sys.argv[1])
    version = sys.argv[2]

    window = int(sys.argv[3]) if len(sys.argv) > 3 else 100

    meta_path = Path("models") / version / "meta.json"

    if not meta_path.exists():
        sys.exit(f"Model metadata not found: {meta_path}")

    meta = json.loads(meta_path.read_text())
    baseline = meta["baseline"]

    records = []

    if log_path.exists():
        for line in log_path.read_text().splitlines():
            if line.strip():
                records.append(json.loads(line))

    records = [
        r for r in records
        if r["model_version"] == version
    ][-window:]

    if len(records) < MIN_ROWS:
        sys.exit(
            f"Not enough predictions ({len(records)}). "
            "Send traffic first: "
            "python simulate_traffic.py normal 100"
        )

    print(
        f"Drift check for model {version}: "
        f"last {len(records)} predictions vs training data"
    )

    print()

    print(
        f"{'feature':<14}"
        f"{'train mean':>11}"
        f"{'recent mean':>13}"
        f"{'PSI':>8} status"
    )

    worst = "stable"

    for name in FEATURES:

        base = baseline["features"][name]

        values = np.array(
            [r["inputs"][name] for r in records],
            dtype=float
        )

        bins = np.searchsorted(
            np.array(base["edges"]),
            values,
            side="left"
        )

        counts = np.bincount(
            bins,
            minlength=len(base["edges"]) + 1
        )

        actual = (counts / len(values)).tolist()

        value = psi(base["expected"], actual)

        status = status_for(value)

        if status == "ALERT" or (
            status == "WARNING" and worst == "stable"
        ):
            worst = status

        train_mean = base["mean"]
        recent_mean = values.mean()

        print(
            f"{name:<14}"
            f"{train_mean:>11.2f}"
            f"{recent_mean:>13.2f}"
            f"{value:>8.3f} {status}"
        )

    recent_prob = float(
        np.mean([r["probability"] for r in records])
    )

    train_prob = baseline["mean_probability"]

    print()

    print(
        f"Average predicted probability: "
        f"training {train_prob:.3f}, recent {recent_prob:.3f}"
    )

    print()

    print(
        "PSI guide: below 0.1 stable | "
        "0.1 to 0.25 some shift | above 0.25 major shift"
    )

    if worst == "ALERT":

        print(
            "RESULT: DRIFT ALERT. "
            "The inputs look very different from the training data."
        )

        print(
            "Next: investigate the data source, "
            "then retrain on fresh data or roll back."
        )

    elif worst == "WARNING":

        print("RESULT: some shift. Keep watching.")

    else:

        print(
            "RESULT: inputs look like the training data. "
            "No action needed."
        )


if __name__ == "__main__":
    main()
