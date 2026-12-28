"""Reconcile cashless authorization events at a fixed snapshot."""
import argparse
import csv
import re
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path

LIMIT = {"pre": 3600, "final": 10800}
EVENTS = ("sent", "received", "decision", "ack")
HEADER = ["request", "stage", "event", "timestamp"]
OUTPUT = ["request", "stage", "status", "action", "deadline_utc", "intake_s",
          "insurer_s", "delivery_s", "open_age_s", "duplicate_rows"]
SNAPSHOT = "2026-12-01T13:00:00+05:30"


def parse(value):
    if not re.fullmatch(r"\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d(Z|[+-]\d\d:[0-5]\d)", value):
        raise ValueError("Use ISO timestamps with seconds and offset")
    return datetime.fromisoformat(value).astimezone(timezone.utc)


def seconds(start, end):
    return int((end - start).total_seconds()) if start and end else None


def reconcile(key, rows, snapshot):
    request, stage = key
    stamps = defaultdict(set)
    result = dict(request=request, stage=stage)

    def finish(status, action):
        return dict(result, status=status, action=action)

    seen = 0
    for event, value in rows:
        try:
            stamp = parse(value)
        except (ValueError, OverflowError):
            return finish("hold", "Fix timestamp for " + event)
        if stamp <= snapshot:
            seen += 1
            stamps[event].add(stamp)
    if not stamps:
        return None
    result["duplicate_rows"] = seen - sum(map(len, stamps.values()))
    for event in EVENTS:
        if len(stamps[event]) > 1:
            return finish("hold", "Reconcile conflicting " + event)
    sent, received, decision, ack = [next(iter(stamps[e]), None) for e in EVENTS]
    if not received:
        return finish("hold", "Obtain insurer receipt")
    if ack and not decision:
        return finish("hold", "Recover decision behind acknowledgement")
    known = [t for t in (sent, received, decision, ack) if t]
    if known != sorted(known):
        return finish("hold", "Verify chronology and clock offsets")
    deadline = received + timedelta(seconds=LIMIT[stage])
    result.update(deadline_utc=deadline.isoformat(), intake_s=seconds(sent, received),
                  insurer_s=seconds(received, decision), delivery_s=seconds(decision, ack))
    if not decision:
        result["open_age_s"] = seconds(received, snapshot)
        if snapshot > deadline:
            return finish("open_overdue", "Confirm outstanding decision with insurer")
        return finish("open", "Monitor until deadline")
    actions = []
    if decision > deadline:
        actions.append("Review insurer decision time")
    if not sent:
        actions.append("Retrieve hospital send log")
    if not ack:
        actions.append("Confirm hospital acknowledgement")
    if ack and decision <= deadline < ack:
        actions.append("Trace delivery after timely decision")
    return finish("late" if decision > deadline else "within", " / ".join(actions) or "No exception")


def audit(stream, snapshot):
    reader = csv.DictReader(stream, strict=True)
    if reader.fieldnames != HEADER:
        raise ValueError("Expected " + ",".join(HEADER))
    groups = defaultdict(list)
    for row in reader:
        if None in row or None in row.values():
            raise ValueError(f"Malformed row {reader.line_num}")
        request, stage, event, value = [row[k].strip() for k in HEADER]
        if (not re.fullmatch("[A-Za-z0-9][A-Za-z0-9_-]*", request)
                or stage not in LIMIT or event not in EVENTS):
            raise ValueError(f"Invalid request, stage or event at row {reader.line_num}")
        groups[request, stage].append((event, value))
    if not groups:
        raise ValueError("Empty event log")
    return [r for k in sorted(groups) if (r := reconcile(k, groups[k], snapshot))]


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", nargs="?", type=Path)
    p.add_argument("--as-of", type=parse)
    p.add_argument("-o", type=Path, default=Path("queue.csv"))
    args = p.parse_args()
    if args.source and not args.as_of:
        p.error("Supply --as-of for custom logs")
    source = args.source or Path("events.csv")
    if args.o.exists() and source.samefile(args.o):
        p.error("Output must differ from input")
    with source.open(encoding="utf-8-sig", newline="") as stream:
        results = audit(stream, args.as_of or parse(SNAPSHOT))
    with args.o.open("w", encoding="utf-8", newline="") as stream:
        writer = csv.DictWriter(stream, OUTPUT, lineterminator="\n")
        writer.writeheader()
        writer.writerows(results)
    counts = Counter(r["status"] for r in results)
    print(len(results), "request stages", dict(counts))
    print("Late / completed:", counts["late"], "/", counts["within"] + counts["late"])


if __name__ == "__main__":
    main()
