from pathlib import Path
import sys
import unittest
from unittest.mock import Mock

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from patch_app import (
    CALLER_FAMILIES, CONNECTED, PEER_USER, READ_RESPONSE,
    RUNTIME_APP_26, RUNTIME_APP_LEGACY,
    authorization_peer, caller_family, standalone_runtime,
)
from macho_patterns import branch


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


class AuthorizationPeerTests(unittest.TestCase):
    def plan(self, *, peer_user=False):
        image = Mock()
        image.references.return_value = [0x180]
        image.function_bounds.return_value = (0, 0x400)
        sites = {CONNECTED: 0x80, PEER_USER: 0x100, READ_RESPONSE: 0x200}
        image.unique.side_effect = lambda pattern, bounds: sites[pattern]
        image.branch_target.side_effect = {0x90: 0x100, 0x108: 0x500,
                                           0x10C: 0x300}.__getitem__
        image.symbol.return_value = 0x500
        words = {0x100: 0xAA1403E0 if peer_user else 0x6F00E400,
                 0x110: 0x6F00E400}
        image.word.side_effect = words.__getitem__
        return Mock(image=image)

    def test_original_layout_branches_from_signing_check(self):
        plan = self.plan()
        authorization_peer(plan)
        self.assertEqual(plan.edit.call_args.args[:2], (0x100, branch(0x100, 0x200)))
        plan.image.symbol.assert_not_called()

    def test_new_layout_preserves_peer_user_prelude(self):
        plan = self.plan(peer_user=True)
        authorization_peer(plan)
        self.assertEqual(plan.edit.call_args.args[:2], (0x110, branch(0x110, 0x200)))
        plan.image.symbol.assert_called_once_with("_CUALoginAuthorizationPeerIsUser")

    def test_unreviewed_peer_user_call_fails(self):
        plan = self.plan(peer_user=True)
        plan.image.symbol.return_value = 0x504
        with self.assertRaisesRegex(ValueError, "peer-user prelude"):
            authorization_peer(plan)
        plan.edit.assert_not_called()

    def test_unreviewed_signing_check_entry_fails(self):
        plan = self.plan(peer_user=True)
        plan.image.word.side_effect = {0x100: 0xAA1403E0, 0x110: 0}.__getitem__
        with self.assertRaisesRegex(ValueError, "validation entry"):
            authorization_peer(plan)
        plan.edit.assert_not_called()


class StandaloneRuntimeTests(unittest.TestCase):
    def test_unreviewed_duplicate_and_mixed_layouts_fail_before_editing(self):
        for legacy, newer in (([], []), ([0x100, 0x200], []),
                              ([0x100], [0x100]), ([], [0x200])):
            with self.subTest(legacy=legacy, newer=newer):
                image = Mock()
                image.references.return_value = [0x100]
                image.function_bounds.return_value = (0, 0x400)
                sites = {RUNTIME_APP_LEGACY: legacy, RUNTIME_APP_26: newer}
                image.find.side_effect = lambda pattern, bounds: sites[pattern]
                plan = Mock(image=image)
                with self.assertRaisesRegex(ValueError, "runtime-discovery family"):
                    standalone_runtime(plan)
                plan.edit.assert_not_called()
                plan.address_pair.assert_not_called()


if __name__ == "__main__":
    unittest.main()
