import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "pre_roll_audit.py"
SPEC = importlib.util.spec_from_file_location("pre_roll_audit", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def row(i=1, mode="contact", start=99.0, onset=100.0, **extra):
    value = {"i": i, "start": start, "own_first": onset,
             "boundary_mode": mode, "lead": round(onset - start, 3), "conf": 0.85}
    value.update(extra)
    return value


class PreRollAuditTests(unittest.TestCase):
    def test_normal_contact_lead_passes(self):
        report = MODULE.audit_table([row()])
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["groups"]["contact"]["median_lead"], 1.0)

    def test_old_zero_lead_contact_fails(self):
        report = MODULE.audit_table([row(start=100.0)])
        self.assertFalse(report["ok"])
        self.assertIn("short-contact-lead", {e["kind"] for e in report["errors"]})

    def test_late_cut_fails_even_with_exception(self):
        report = MODULE.audit_table([row(start=100.2, pre_roll_exception="documented",
                                         review_required=True, conf=0.7)])
        self.assertFalse(report["ok"])
        self.assertIn("late-cut", {e["kind"] for e in report["errors"]})

    def test_structured_exception_is_warning(self):
        report = MODULE.audit_table([row(start=99.8, pre_roll_exception="false start; earcheck",
                                         review_required=True, conf=0.7)])
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["warnings"][0]["kind"], "short-contact-lead")

    def test_exception_requires_review_and_low_confidence(self):
        report = MODULE.audit_table([row(start=99.8, pre_roll_exception="unreviewed")])
        self.assertFalse(report["ok"])
        self.assertIn("exception-review", {e["kind"] for e in report["errors"]})
        self.assertIn("exception-confidence", {e["kind"] for e in report["errors"]})

    def test_systematic_short_contact_exceptions_fail(self):
        table = [row(i=i) for i in range(1, 10)]
        table.append(row(i=10, start=99.8, pre_roll_exception="one", review_required=True, conf=0.7))
        table.append(row(i=11, start=99.8, pre_roll_exception="two", review_required=True, conf=0.7))
        report = MODULE.audit_table(table)
        self.assertFalse(report["ok"])
        self.assertIn("exception-rate", {e["kind"] for e in report["errors"]})

    def test_missing_structured_fields_fail(self):
        report = MODULE.audit_table([{"i": 1, "start": 100.0}])
        self.assertFalse(report["ok"])
        self.assertEqual(report["errors"][0]["kind"], "schema")

    def test_pause_lead_is_reported_separately(self):
        report = MODULE.audit_table([row(mode="pause", start=99.5)])
        self.assertTrue(report["ok"], report["errors"])
        self.assertEqual(report["groups"]["pause"]["median_lead"], 0.5)


if __name__ == "__main__":
    unittest.main()
