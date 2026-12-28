"""Create a deterministic, entirely synthetic event log."""
import csv
from datetime import datetime, timedelta

BASE = datetime.fromisoformat("2026-12-01T09:00:00+05:30")
# Times in minutes since BASE. Multiple entries model retries or conflicts.
CASES = [
    ("A1", "pre", [0], [20], [75], [80]),
    ("A2", "pre", [0], [5], [66], [67]),
    ("A3", "final", [0], [5], [185], [191]),
    ("A4", "final", [0], [1], [], []),
    ("A5", "pre", [220], [230], [], []),
    ("A6", "pre", [0], [], [50], [55]),
    ("A7", "final", [0], [5, 10], [187], [190]),
    ("A8", "pre", [0], [10], [30, 30], [105]),
    ("A9", "final", [0], [4], [190], [195]),
    ("A10", "pre", [15], [10], [55], [60]),
]


def generate():
    with open("events.csv", "w", newline="", encoding="utf-8") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["request", "stage", "event", "timestamp"])
        for key, stage, *columns in CASES:
            for event, offsets in zip(("sent", "received", "decision", "ack"), columns):
                for minutes in offsets:
                    writer.writerow([key, stage, event, (BASE + timedelta(minutes=minutes)).isoformat()])


if __name__ == "__main__":
    generate()
