import unittest
from collections import Counter
from io import StringIO

from audit import SNAPSHOT, audit, parse, reconcile

START = ("received", "2026-12-01T03:30:00Z")


def check(*rows, stage="pre", now=SNAPSHOT):
    return reconcile(("X", stage), list(rows), parse(now))


class TestEvidence(unittest.TestCase):
    def test_totals(self):
        with open("events.csv") as stream:
            results = audit(stream, parse(SNAPSHOT))
        self.assertEqual(Counter(r["status"] for r in results),
                         dict(within=3, late=2, open=1, open_overdue=1, hold=3))

    def test_boundary(self):
        for stage, hour in [("pre", "04"), ("final", "06")]:
            for sec, expected in [("00", "within"), ("01", "late")]:
                end = ("decision", f"2026-12-01T{hour}:30:{sec}Z")
                self.assertEqual(check(START, end, stage=stage)["status"], expected)

    def test_future_decision(self):
        r = check(START, ("decision", "2026-12-01T04:31:00Z"), now="2026-12-01T04:30:00Z")
        self.assertEqual((r["status"], r["open_age_s"]), ("open", 3600))

    def test_future_only(self):
        self.assertIsNone(check(START, now="2026-12-01T03:00:00Z"))

    def test_retry_offsets(self):
        r = check(START, ("received", "2026-12-01T09:00:00+05:30"))
        self.assertEqual((r["duplicate_rows"], r["status"]), (1, "open_overdue"))

    def test_conflict(self):
        self.assertEqual(check(START, ("received", "2026-12-01T03:31:00Z"))["status"], "hold")

    def test_missing_or_bad_evidence(self):
        for event in [("ack", SNAPSHOT), ("decision", "2026-12-01T03:29:00Z"),
                      ("sent", "2026-12-01T09:00:00")]:
            self.assertEqual(check(START, event)["status"], "hold")

    def test_delivery_separate(self):
        r = check(START, ("decision", "2026-12-01T04:00:00Z"), ("ack", SNAPSHOT))
        self.assertEqual((r["status"], r["insurer_s"], r["delivery_s"]), ("within", 1800, 12600))

    def test_schema(self):
        with self.assertRaises(ValueError):
            audit(StringIO("request,name\n"), parse(SNAPSHOT))

    def test_stage_keys(self):
        rows = "request,stage,event,timestamp\n" + "".join(
            f"X,{s},received,{SNAPSHOT}\n" for s in ("pre", "final"))
        self.assertEqual(len(audit(StringIO(rows), parse(SNAPSHOT))), 2)
