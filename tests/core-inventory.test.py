#!/usr/bin/env python3
"""Actual small Git repositories exercise inventory/path policy, not Guest."""
import importlib.util
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from unittest.mock import patch

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/check-core-inventory.py"
SPEC = importlib.util.spec_from_file_location("core_inventory", SCRIPT)
core = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(core)


class CoreInventory(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.git("init", "-q")
        self.git("config", "user.name", "Synthetic test")
        self.git("config", "user.email", "synthetic@example.invalid")
        self.git("config", "core.filemode", "true")
        for path in ("runner/contract/contract.md", "scripts/check.py", "README.md",
                     "experiments/product-registry.json", "experiments/go-lab/go.mod",
                     "docs/audits/old-receipt.json", "research/demo/README.md"):
            self.write(path, "original\n")
        self.git("add", ".")
        self.rebuild_manifest()
        self.base = self.commit()

    def git(self, *args):
        return core.git(self.root, *args).strip().decode()

    def write(self, path, text):
        file = self.root / path
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_text(text)

    def rebuild_manifest(self):
        file = self.root / core.MANIFEST
        file.write_bytes(core.encode(core.inventory(self.root, core.tracked(self.root))))

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "synthetic")
        return self.git("rev-parse", "HEAD")

    def expect_rejected(self, detail):
        with self.assertRaisesRegex(core.Rejected, detail):
            core.verify(self.root, self.base)

    def test_inventory_is_complete_and_deterministic(self):
        result = core.verify(self.root, self.base)
        self.assertEqual(result["files"], 2)
        self.assertEqual(result["scope"], "unchanged")
        self.assertEqual(result, core.verify(self.root, self.base))

    def test_experiment_and_append_only_evidence(self):
        self.write("experiments/go-new/go.mod", "module new\n")
        self.write("experiments/product-registry.json", "new declaration\n")
        self.write("docs/audits/go-new-receipt.json", "new evidence\n")
        self.commit()
        self.assertEqual(core.verify(self.root, self.base)["scope"], "experiment")

    def test_documentation_only(self):
        self.write("README.md", "new text\n")
        self.commit()
        self.assertEqual(core.verify(self.root, self.base)["scope"], "documentation")

    def test_research_only(self):
        self.write("research/demo/new.md", "research only\n")
        self.commit()
        self.assertEqual(core.verify(self.root, self.base)["scope"], "research")

    def test_core_byte_drift(self):
        self.write("scripts/check.py", "changed\n")
        self.commit()
        self.expect_rejected("SHA-256 drift")

    def test_added_unknown_core_path(self):
        self.write("new-executable.sh", "changed\n")
        self.commit()
        self.expect_rejected("SHA-256 drift")

    def test_deleted_core_path(self):
        (self.root / "scripts/check.py").unlink()
        self.commit()
        self.expect_rejected("SHA-256 drift")

    def test_core_mode_drift(self):
        (self.root / "scripts/check.py").chmod(0o755)
        self.commit()
        self.expect_rejected("SHA-256 drift")

    def test_manifest_regeneration_is_not_maintenance_approval(self):
        self.write("scripts/check.py", "changed\n")
        self.git("add", ".")
        self.rebuild_manifest()
        self.commit()
        self.expect_rejected("independent reviewed transition")

    def test_old_evidence_mutation(self):
        self.write("docs/audits/old-receipt.json", "changed\n")
        self.commit()
        self.expect_rejected("append-only")

    def test_old_evidence_deletion(self):
        (self.root / "docs/audits/old-receipt.json").unlink()
        self.commit()
        self.expect_rejected("append-only")

    def test_mixed_research_and_experiment(self):
        self.write("research/demo/README.md", "new\n")
        self.write("experiments/go-lab/go.mod", "new\n")
        self.commit()
        self.expect_rejected("mixed change scopes")

    def test_declaration_removed(self):
        (self.root / "experiments/product-registry.json").unlink()
        self.commit()
        self.expect_rejected("shared declaration must remain present")

    def test_symlink_in_experiment_rejected(self):
        (self.root / "experiments/go-lab/link").symlink_to("../../scripts/check.py")
        self.commit()
        self.expect_rejected("non-regular tracked mode")

    def test_invalid_base(self):
        with self.assertRaisesRegex(core.Rejected, "invalid base commit"):
            core.verify(self.root, "HEAD")

    def test_web_next_is_independent(self):
        self.write("web-next/src/app.js", "candidate\n")
        self.commit()
        self.assertEqual(core.verify(self.root, self.base)["scope"], "web-next")

    def test_web_next_mixed_and_cross_directory_move(self):
        self.write("web-next/src/app.js", "candidate\n")
        self.commit()
        self.base = self.git("rev-parse", "HEAD")
        (self.root / "web-next/src/app.js").rename(self.root / "research/moved.js")
        self.commit()
        self.expect_rejected("mixed change scopes")

    def test_web_next_symlink_rejected(self):
        (self.root / "web-next").mkdir()
        (self.root / "web-next/link").symlink_to("../scripts/check.py")
        self.commit()
        self.expect_rejected("non-regular tracked mode")

    def prepare_transition(self, record_changes=None, extra_path=None, review=True, review_extra=None):
        # Use real commits and Git trees, with synthetic anchors for this repository.
        paths = ("scripts/check-core-inventory.py", "tests/core-inventory.test.py",
                 "docs/core-inventory.md", core.MANIFEST)
        for path in paths[:-1]:
            self.write(path, "before\n")
        self.git("add", ".")
        self.rebuild_manifest()
        baseline = self.commit()
        old_digest = hashlib.sha256((self.root / core.MANIFEST).read_bytes()).hexdigest()
        baseline_tree = self.git("rev-parse", "HEAD^{tree}")
        for path in paths[:-1]:
            self.write(path, "after\n")
        self.git("add", ".")
        self.rebuild_manifest()
        self.git("add", core.MANIFEST)
        candidate_tree = self.git("write-tree")
        new_digest = hashlib.sha256((self.root / core.MANIFEST).read_bytes()).hexdigest()
        self.git("restore", "--staged", "--", *paths)
        record = {"format": "forgelab-f2-web-next-scope-v1", "baseline_commit": baseline,
                  "old_inventory_sha256": old_digest, "new_inventory_sha256": new_digest,
                  "candidate_tree": candidate_tree}
        if record_changes:
            record.update(record_changes)
        if review:
            self.write(core.TRANSITION_RECORD, json.dumps(record, indent=2) + "\n")
            self.git("add", core.TRANSITION_RECORD)
            if review_extra:
                self.write(review_extra, "unreviewed\n")
                self.git("add", review_extra)
            self.git("commit", "-qm", "review")
        else:
            self.git("commit", "--allow-empty", "-qm", "no review")
        self.base = self.git("rev-parse", "HEAD")
        if extra_path:
            self.write(extra_path, "extra\n")
        self.commit()
        for name, value in (("TRANSITION_PARENT", baseline), ("TRANSITION_OLD_SHA256", old_digest),
                            ("TRANSITION_BASE_TREE", baseline_tree)):
            patcher = patch.object(core, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)

    def test_reviewed_transition_and_shallow_clone(self):
        self.prepare_transition()
        self.assertEqual(core.verify(self.root, self.base)["scope"], "web-next-transition")
        with tempfile.TemporaryDirectory() as directory:
            clone = Path(directory) / "clone"
            subprocess.run(["git", "clone", "-q", "--depth=2", self.root.as_uri(), str(clone)],
                           check=True)
            self.assertEqual(core.verify(clone, self.base)["scope"], "web-next-transition")

    def test_transition_requires_review(self):
        self.prepare_transition(review=False)
        self.expect_rejected("transition")

    def test_transition_rejects_wrong_new_digest(self):
        self.prepare_transition(record_changes={"new_inventory_sha256": "0" * 64})
        self.expect_rejected("transition")

    def test_transition_rejects_wrong_candidate_tree(self):
        self.prepare_transition(record_changes={"candidate_tree": "0" * 40})
        self.expect_rejected("transition")

    def test_transition_rejects_review_with_extra_research(self):
        self.prepare_transition(review_extra="research/demo/unreviewed.md")
        self.expect_rejected("transition review tree mismatch")

    def test_transition_rejects_wrong_review_parent(self):
        self.prepare_transition()
        with patch.object(core, "TRANSITION_PARENT", "0" * 40):
            self.expect_rejected("transition review parent mismatch")

    def test_web_next_modification_and_deletion(self):
        path = "web-next/src/app.js"
        self.write(path, "initial\n")
        self.commit()
        self.base = self.git("rev-parse", "HEAD")
        self.write(path, "updated\n")
        self.commit()
        self.assertEqual(core.verify(self.root, self.base)["scope"], "web-next")
        self.base = self.git("rev-parse", "HEAD")
        (self.root / path).unlink()
        self.commit()
        self.assertEqual(core.verify(self.root, self.base)["scope"], "web-next")

    def test_web_next_mixed_with_documentation(self):
        self.write("web-next/src/app.js", "candidate\n")
        self.write("README.md", "updated\n")
        self.commit()
        self.expect_rejected("mixed change scopes")

    def test_transition_rejects_mixed_change(self):
        self.prepare_transition(extra_path="web-next/src/app.js")
        self.expect_rejected("transition")

    def test_transition_cannot_be_replayed(self):
        self.prepare_transition()
        self.write("web-next/src/app.js", "later\n")
        self.commit()
        self.expect_rejected("transition")


if __name__ == "__main__":
    unittest.main()
