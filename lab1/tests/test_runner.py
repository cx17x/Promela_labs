"""Check observable trace semantics and prevent false-positive test results."""

import importlib.util
from pathlib import Path
import shutil
import tempfile
import unittest


ROOT = Path(__file__).resolve().parents[1]
SPEC = importlib.util.spec_from_file_location("lab1_runner", ROOT / "run.py")
runner = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(runner)


class VerificationResultTests(unittest.TestCase):
    def test_finished_search_confirms_property(self):
        self.assertTrue(runner.parse_result("depth reached 7, errors: 0", 0, False))

    def test_counterexample_is_not_a_technical_failure(self):
        text = "pan:1: acceptance cycle (at depth 4)\nWarning: Search not completed\nerrors: 1"
        self.assertFalse(runner.parse_result(text, 0, True))

    def test_depth_limit_cannot_count_as_counterexample(self):
        text = "pan:1: max search depth too small\nerrors: 1"
        with self.assertRaises(RuntimeError):
            runner.parse_result(text, 0, True)

    def test_missing_trail_cannot_count_as_counterexample(self):
        with self.assertRaises(RuntimeError):
            runner.parse_result("pan:1: assertion violated x\nerrors: 1", 0, False)

    def test_incomplete_search_cannot_confirm_property(self):
        with self.assertRaises(RuntimeError):
            runner.parse_result("Warning: Search not completed\nerrors: 0", 0, False)

    def test_crash_cannot_count_as_expected_violation(self):
        with self.assertRaises(RuntimeError):
            runner.parse_result("pan:1: assertion violated x\nerrors: 1", 1, True)


@unittest.skipUnless(shutil.which("spin") and shutil.which("cc"), "SPIN and cc are required")
class TraceSemanticsTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.template = (ROOT / "model.pml.template").read_text(encoding="utf-8")
        cls.spin = shutil.which("spin")
        cls.cc = shutil.which("cc")

    def check_trace(self, formula, predicates, prefix, loop, expected=True, **options):
        task = {"id": "9.1", "formula": formula, "predicates": predicates}
        case = {"name": "probe", "note": "Semantic regression test", "prefix": prefix,
                "loop": loop, "expected": expected}
        with tempfile.TemporaryDirectory() as directory:
            return runner.run_test(task, case, self.template, Path(directory) / "case",
                                   self.spin, self.cc, **options)

    def assert_pass(self, *args, **kwargs):
        result = self.check_trace(*args, **kwargs)
        self.assertEqual(result["status"], "PASS", result)

    def test_initial_state_is_visible(self):
        self.assert_pass("p && X !p", ["p"], [{"p": 1}], [{"p": 0}])

    def test_adjacent_equal_states_are_separate_time_steps(self):
        self.assert_pass("X (p && X (p && X !p))", ["p"],
                         [{"p": 0}, {"p": 1}, {"p": 1}], [{"p": 0}])

    def test_two_predicates_change_in_one_time_step(self):
        self.assert_pass("X (a && b) && [] (a <-> b)", ["a", "b"],
                         [{"a": 0, "b": 0}, {"a": 1, "b": 1}], [{"a": 0, "b": 0}])

    def test_loop_has_no_extra_guard_step(self):
        self.assert_pass("[] ((p -> X !p) && (!p -> X p))", ["p"],
                         [{"p": 0}], [{"p": 1}, {"p": 0}])

    def test_singleton_loop_can_repeat_forever(self):
        self.assert_pass("[] p", ["p"], [{"p": 1}], [{"p": 1}])

    def test_expected_violation_passes_and_has_a_trace(self):
        result = self.check_trace("<> p", ["p"], [{"p": 0}], [{"p": 0}], expected=False)
        self.assertEqual(result["status"], "PASS", result)
        self.assertIn("p=0", result["trace"])

    def test_wrong_expectation_fails(self):
        result = self.check_trace("<> p", ["p"], [{"p": 0}], [{"p": 0}])
        self.assertEqual(result["status"], "FAIL", result)

    def test_exhausted_search_depth_is_an_error(self):
        result = self.check_trace("<> p", ["p"], [{"p": 0}, {"p": 1}],
                                  [{"p": 0}], expected=False, depth=1)
        self.assertEqual(result["status"], "ERROR", result)


if __name__ == "__main__":
    unittest.main()
