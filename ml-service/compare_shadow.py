
"""Compare live model with shadow model predictions."""

import json
import sys
from pathlib import Path
from main import label_for


path = Path(
    sys.argv[1] if len(sys.argv) > 1 else "predictions.jsonl"
)

if not path.exists():
    sys.exit(f"{path} not found. Send some traffic first.")

records = [
    json.loads(line)
    for line in path.read_text().splitlines()
    if line.strip()
]

records = [r for r in records if "shadow" in r]

if not records:
    sys.exit(
        "No shadow records found. "
        "Start the service with SHADOW_VERSION=v2 first."
    )

live_version = records[0]["model_version"]
shadow_version = records[0]["shadow"]["version"]

diffs = [
    abs(r["probability"] - r["shadow"]["probability"])
    for r in records
]

disagree = sum(
    1 for r in records
    if label_for(r["probability"])
    != label_for(r["shadow"]["probability"])
)

live_avg = sum(r["probability"] for r in records) / len(records)

shadow_avg = sum(
    r["shadow"]["probability"] for r in records
) / len(records)

print(f"Live model: {live_version}")
print(f"Shadow model: {shadow_version}")
print(f"Requests compared: {len(records)}")
print(f"Average probability (live): {live_avg:.3f}")
print(f"Average probability (shadow): {shadow_avg:.3f}")
print(f"Average difference: {sum(diffs) / len(diffs):.3f}")
print(f"Biggest difference: {max(diffs):.3f}")

percent = 100 * disagree / len(records)

print(
    f"Labels that disagree: "
    f"{disagree} of {len(records)} ({percent:.0f}%)"
)
