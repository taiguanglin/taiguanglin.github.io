import importlib.util
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "audit_alignment.py"
SPEC = importlib.util.spec_from_file_location("audit_alignment", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(MODULE)


def para(start, end, confirmed=False):
    value = {"pid": f"p-{start}", "text": "測試", "start": start, "end": end}
    if confirmed:
        value["confirmed"] = True
    return value


class AuditAlignmentTests(unittest.TestCase):
    def lecture(self):
        return {"duration": 30.0, "reviewed": False,
                "paragraphs": [para(0.0, 10.0, True), para(9.0, 20.0), para(20.0, 30.0)]}

    def test_confirmed_overlap_is_defect_without_explicit_allowance(self):
        report = MODULE.audit_lecture("17", self.lecture())
        self.assertEqual(len(report["chain_defects"]), 1)
        self.assertEqual(report["chain_defects"][0]["kind"], "overlap")

    def test_documented_confirmed_overlap_is_allowed(self):
        report = MODULE.audit_lecture("17", self.lecture(), {(0, 1)})
        self.assertEqual(report["chain_defects"], [])
        self.assertEqual(report["invalid_allowed_confirmed_boundaries"], [])
        self.assertEqual(report["allowed_confirmed_boundary_deltas"][0]["delta"], 1.0)
        self.assertEqual(report["defect_count"], 0)

    def test_allowance_cannot_hide_unconfirmed_chain_break(self):
        lecture = self.lecture()
        lecture["paragraphs"][0].pop("confirmed")
        report = MODULE.audit_lecture("17", lecture, {(0, 1)})
        self.assertEqual(len(report["chain_defects"]), 1)
        self.assertEqual(len(report["invalid_allowed_confirmed_boundaries"]), 1)


if __name__ == "__main__":
    unittest.main()
