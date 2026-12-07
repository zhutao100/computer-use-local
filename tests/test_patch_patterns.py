from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from patch_app import CALLER_FAMILIES, caller_family


class CallerFamilyTests(unittest.TestCase):
    def image(self, counts):
        image = Mock()
        patterns = {}
        for family, (event, pid) in zip(CALLER_FAMILIES, counts):
            patterns[family[1]] = [0] * event
            patterns[family[3]] = [0] * pid
        image.find.side_effect = lambda pattern: patterns[pattern]
        return image

    def test_each_complete_family_can_be_selected(self):
        for counts, name in [([(1, 1), (0, 0)], "legacy"),
                             ([(0, 0), (1, 1)], "swift-26")]:
            with self.subTest(name=name):
                self.assertEqual(caller_family(self.image(counts))[0], name)

    def test_missing_duplicate_mixed_and_partial_layouts_fail(self):
        for counts in [[(0, 0), (0, 0)], [(2, 1), (0, 0)],
                       [(1, 1), (1, 1)], [(1, 1), (1, 0)]]:
            with self.subTest(counts=counts), self.assertRaisesRegex(ValueError, "complete"):
                caller_family(self.image(counts))


if __name__ == "__main__":
    unittest.main()
