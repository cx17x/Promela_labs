"""Require operation completion in its own visit, not in a later visit."""

from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


@unittest.skipUnless(shutil.which("spin") and shutil.which("cc"), "SPIN and cc are required")
class SameVisitTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.temporary = tempfile.TemporaryDirectory(prefix="peterson-same-visit-")
        cls.addClassCleanup(cls.temporary.cleanup)
        base = Path(cls.temporary.name)
        model = (ROOT / "model.pml").read_text(encoding="utf-8")
        properties = (ROOT / "properties.pml").read_text(encoding="utf-8")
        cls.healthy = cls.build(base / "healthy", model, properties)

        # First visit skips DONE; all subsequent visits complete normally.
        # Legacy <> done incorrectly accepts completion of a later visit.
        assert model.count("phase[me] = DONE;") == 1
        mutant = model.replace("proctype Manipulator(byte me)",
                               "bool skipped_done[2];\nproctype Manipulator(byte me)")
        mutant = mutant.replace("phase[me] = DONE;", """if
       :: !skipped_done[me] -> skipped_done[me] = true
       :: skipped_done[me] -> phase[me] = DONE
       fi;""")
        legacy = "\n".join(
            f"ltl legacy_finishes_{i} {{ [] (work({i}) -> <> done({i})) }}"
            for i in (0, 1))
        cls.mutant = cls.build(base / "skip_first_completion", mutant,
                               properties + "\n" + legacy + "\n")

    @staticmethod
    def command(folder, args):
        result = subprocess.run(args, cwd=folder, capture_output=True, text=True,
                                encoding="utf-8", timeout=60)
        if result.returncode != 0:
            raise AssertionError(result.stdout + result.stderr)
        return result.stdout + result.stderr

    @classmethod
    def build(cls, folder, model, properties):
        folder.mkdir()
        (folder / "model.pml").write_text(model, encoding="utf-8")
        (folder / "properties.pml").write_text(properties, encoding="utf-8")
        cls.command(folder, ["spin", "-a", "model.pml"])
        cls.command(folder, ["cc", "-O2", "-DNOREDUCE", "-o", "pan", "pan.c"])
        return folder

    def satisfies(self, folder, claim):
        trail = folder / "model.pml.trail"
        trail.unlink(missing_ok=True)
        output = self.command(folder, [str(folder / "pan"), "-a", "-f", "-b",
                                       "-m100000", "-w18", "-N", claim])
        self.assertNotRegex(output, r"(?i)max search depth too small|out of memory|VECTORSZ.*too small")
        summary = re.search(r"\berrors:\s*(\d+)", output)
        self.assertIsNotNone(summary, output)
        if int(summary.group(1)) == 0:
            self.assertNotIn("search not completed", output.lower())
            return True
        self.assertRegex(output, r"pan:\d+:\s*(acceptance cycle|assertion violated)")
        self.assertTrue(trail.is_file(), output)
        return False

    def test_healthy_visit_completes_for_each_robot(self):
        for robot in (0, 1):
            with self.subTest(robot=robot):
                self.assertTrue(self.satisfies(self.healthy, f"p11_operation_finishes_{robot}"))

    def test_later_visit_cannot_repair_missing_completion(self):
        for robot in (0, 1):
            with self.subTest(robot=robot):
                self.assertTrue(self.satisfies(self.mutant, f"legacy_finishes_{robot}"))
                self.assertFalse(self.satisfies(self.mutant, f"p11_operation_finishes_{robot}"))


if __name__ == "__main__":
    unittest.main()
