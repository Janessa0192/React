
"""Send fake student requests to the running ML service.

Usage:
python simulate_traffic.py normal 100
python simulate_traffic.py drift 100
"""

import json
import os
import sys
import urllib.request
from data import make_data


URL = os.getenv("ML_URL", "http://localhost:8000") + "/predict"


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "normal"
    count = int(sys.argv[2]) if len(sys.argv) > 2 else 100

    if mode not in ("normal", "drift"):
        sys.exit("Mode must be 'normal' or 'drift'")

    X, _ = make_data(
        count,
        seed=7 if mode == "normal" else 8,
        drift=(mode == "drift")
    )

    ok = 0

    for row in X:
        body = {
            "cgpa": float(row[0]),
            "internships": int(row[1]),
            "projects": int(row[2]),
            "coding_score": float(row[3]),
        }

        req = urllib.request.Request(
            URL,
            data=json.dumps(body).encode(),
            headers={"Content-Type": "application/json"},
        )

        try:
            with urllib.request.urlopen(req) as res:
                if res.status == 200:
                    ok += 1

        except Exception as err:
            sys.exit(
                f"Request failed: {err}. "
                f"Is the service running on {URL}?"
            )

    print(f"Sent {count} {mode} requests, {ok} answered 200 OK")


if __name__ == "__main__":
    main()
