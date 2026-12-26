import copy
import json
from pathlib import Path
import subprocess
import tempfile
import unittest

import verify as v

NOW = 1800000000


class TransitionTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)/"repo"
        self.root.mkdir()
        self.keydir = Path(self.tmp.name)/"keys"
        self.keydir.mkdir()
        self.private = self.keydir/"synthetic.pem"
        self.public = self.keydir/"public.pem"
        v.openssl("genpkey", "-algorithm", "ED25519", "-out", str(self.private))
        v.openssl("pkey", "-in", str(self.private), "-pubout", "-out", str(self.public))
        self.git("init", "-q")
        self.git("config", "user.name", "Synthetic")
        self.git("config", "user.email", "synthetic@example.invalid")
        self.write("scripts/check.py", "old core\n")
        self.write("experiments/go-test/go.mod", "old experiment\n")
        self.write("README.md", "docs\n")
        self.make_manifest()
        self.base = self.commit()
        self.write("scripts/check.py", "new core\n")
        self.make_manifest()
        self.candidate = self.commit()
        self.payload = {
            "format": v.FORMAT, "repository": "synthetic/repo", "purpose": "core-maintenance",
            "sequence": 1, "issued_at": NOW-1, "expires_at": NOW+60,
            "key_sha256": v.key_identity(self.public), "review_id": "synthetic-review-1",
            "transition": v.derive(self.root, self.base, self.candidate),
        }
        self.trust = {
            "repository": "synthetic/repo", "key_sha256": self.payload["key_sha256"],
            "next_sequence": 1, "review_id": "synthetic-review-1",
            "current_base": self.base, "allowed_paths": [v.MANIFEST, "scripts/check.py"],
        }

    def write(self, name, data):
        path = self.root/name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(data)

    def git(self, *args):
        return v.git(self.root, *args).strip().decode()

    def make_manifest(self):
        rows = []
        for path in sorted(self.root.rglob("*")):
            name = path.relative_to(self.root).as_posix()
            if path.is_file() and not name.startswith(".git/") and v.core_path(name):
                data = path.read_bytes()
                rows.append(dict(path=name, mode="100644", size=len(data), sha256=v.sha(data)))
        self.write(v.MANIFEST, json.dumps({"format": v.CORE_FORMAT, "files": rows}, indent=2)+"\n")

    def commit(self):
        self.git("add", "-A")
        self.git("commit", "-qm", "synthetic")
        return self.git("rev-parse", "HEAD")

    def sign(self, data, key=None):
        payload, sig = self.keydir/"payload", self.keydir/"sig"
        payload.write_bytes(data)
        v.openssl("pkeyutl", "-sign", "-inkey", str(key or self.private),
                  "-rawin", "-in", str(payload), "-out", str(sig))
        return sig.read_bytes()

    def check(self, receipt=None, trust=None, candidate=None, now=NOW):
        data = v.canonical(receipt or self.payload)
        return v.verify(self.root, candidate or self.candidate, data, self.sign(data),
                        self.public, trust or self.trust, now)

    def test_real_signature(self):
        receipt = self.check()
        self.assertEqual(receipt["next_sequence"], 2)
        self.assertEqual(receipt["next_base"], self.candidate)
        self.assertEqual(receipt["status"], "RESEARCH_SIGNATURE_VERIFIED_ONLY")

    def test_exact_signed_message(self):
        encoded = v.canonical(self.payload)
        signature = self.sign(encoded)
        altered = copy.deepcopy(self.payload)
        altered["review_id"] = "tampered"
        with self.assertRaisesRegex(ValueError, "invalid receipt signature"):
            v.verify(self.root, self.candidate, v.canonical(altered), signature,
                     self.public, self.trust, NOW)

    def test_wrong_external_trust_key(self):
        other = dict(self.trust, key_sha256="0"*64)
        with self.assertRaisesRegex(ValueError, "unknown trust key"):
            self.check(trust=other)

    def test_replay_after_external_state_advance(self):
        accepted = self.check()
        updated = dict(self.trust, next_sequence=accepted["next_sequence"],
                       current_base=accepted["next_base"])
        with self.assertRaisesRegex(ValueError, "unexpected sequence"):
            self.check(trust=updated)

    def test_expired_and_future(self):
        for now in (NOW-2, NOW+60):
            with self.subTest(now=now), self.assertRaisesRegex(ValueError, "validity"):
                self.check(now=now)

    def test_correct_signature_but_wrong_scope(self):
        trust = dict(self.trust, allowed_paths=[v.MANIFEST])
        with self.assertRaisesRegex(ValueError, "unauthorized path"):
            self.check(trust=trust)

    def test_signed_incorrect_transition(self):
        for field, value in (("candidate_tree", "a"*40), ("old_manifest_sha256", "a"*64),
                             ("new_manifest_sha256", "a"*64), ("changes", []),
                             ("base", "a"*40)):
            with self.subTest(field=field), self.assertRaisesRegex(ValueError, "identity differs"):
                payload = copy.deepcopy(self.payload)
                payload["transition"][field] = value
                self.check(receipt=payload)

    def test_signed_noncanonical(self):
        data = json.dumps(self.payload, indent=2).encode()
        with self.assertRaisesRegex(ValueError, "not canonical"):
            v.verify(self.root, self.candidate, data, self.sign(data), self.public, self.trust, NOW)

    def test_duplicate_signed_member(self):
        data = v.canonical(self.payload)[:-1]+b',"sequence":1}'
        with self.assertRaisesRegex(ValueError, "duplicate receipt member"):
            v.verify(self.root, self.candidate, data, self.sign(data), self.public, self.trust, NOW)

    def test_mixed_experiment_rejected(self):
        self.write("experiments/go-test/go.mod", "mixed experiment\n")
        candidate = self.commit()
        with self.assertRaisesRegex(ValueError, "mixed transition scope"):
            self.check(candidate=candidate)

    def test_incomplete_inventory_rejected(self):
        self.write("scripts/other.py", "unknown core addition\n")
        candidate = self.commit()
        with self.assertRaisesRegex(ValueError, "incomplete or inconsistent"):
            self.check(candidate=candidate)

    def test_non_regular_core_path_rejected(self):
        (self.root/"scripts/link").symlink_to("check.py")
        self.make_manifest()
        candidate = self.commit()
        with self.assertRaisesRegex(ValueError, "non-regular core path"):
            self.check(candidate=candidate)

    def test_wrong_signed_purpose_or_review(self):
        for field, value in (("purpose", "release"), ("repository", "other/repo"),
                             ("review_id", "other-review")):
            with self.subTest(field=field), self.assertRaises(ValueError):
                receipt = copy.deepcopy(self.payload)
                receipt[field] = value
                self.check(receipt=receipt)

    def test_different_candidate_tree_rejected(self):
        self.write("scripts/check.py", "different candidate\n")
        self.make_manifest()
        candidate = self.commit()
        with self.assertRaisesRegex(ValueError, "identity differs"):
            self.check(candidate=candidate)


if __name__ == "__main__":
    unittest.main()
