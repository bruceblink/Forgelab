import copy
import hashlib
import json
import os
from pathlib import Path
import struct
import tempfile
import unittest
from unittest.mock import patch
import zipfile

import preflight as p

SHA = "a" * 40
RUN_ID = 100
WORKFLOW = 433589555


def workflow_receipt():
    path, expected = p.WORKFLOWS[WORKFLOW]
    run = dict(id=RUN_ID, workflow_id=WORKFLOW, path=path, event="push",
               repository={"id": p.REPO_ID}, head_repository={"id": p.REPO_ID},
               head_branch="main", head_sha=SHA, status="completed", conclusion="success",
               run_attempt=1)
    steps = [dict(name=name, status="completed", conclusion="success")
             for name in expected["browser"]]
    steps.append(dict(name=p.PR_ONLY_STEP, status="completed", conclusion="skipped"))
    jobs = dict(total_count=1, jobs=[dict(id=200, run_id=RUN_ID, run_attempt=1,
                                        head_sha=SHA, head_branch="main", name="browser",
                                        status="completed", conclusion="success", steps=steps)])
    return run, jobs


class EvidenceTests(unittest.TestCase):
    @staticmethod
    def make_zip(path, data=b"static site", bad_inventory=False):
        row = dict(path="index.html", size=len(data),
                   sha256=hashlib.sha256(data).hexdigest())
        inventory = dict(format=3, build_mode="reference", files=[row], file_count=1,
                         total_bytes=len(data) + int(bad_inventory))
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("static-site-inventory.json", json.dumps(inventory))
            archive.writestr("web/dist/index.html", data)
        return dict(id=300, size_in_bytes=path.stat().st_size,
                    digest="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest())

    @staticmethod
    def metadata(path):
        return dict(id=300, size_in_bytes=path.stat().st_size,
                    digest="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest())

    @staticmethod
    def many_empty_files(path, count, file_count=None):
        names = [f"empty-{index:04d}" for index in range(count)]
        rows = [dict(path=name, size=0, sha256=hashlib.sha256(b"").hexdigest())
                for name in names]
        inventory = dict(format=3, build_mode="reference", files=rows,
                         file_count=count if file_count is None else file_count,
                         total_bytes=0)
        with zipfile.ZipFile(path, "w") as archive:
            archive.writestr("static-site-inventory.json", json.dumps(inventory))
            for name in names:
                archive.writestr("web/dist/" + name, b"")
        return EvidenceTests.metadata(path)

    def test_exact(self):
        run, jobs = workflow_receipt()
        self.assertEqual(p.exact_runs(SHA, WORKFLOW, run, jobs)["run_id"], RUN_ID)

    def test_run_mutations(self):
        for field, value in (("event", "pull_request"), ("head_sha", "b"*40),
                             ("head_branch", "dev"), ("run_attempt", 2),
                             ("conclusion", "cancelled"), ("workflow_id", 1)):
            with self.subTest(field=field):
                run, jobs = workflow_receipt()
                run[field] = value
                with self.assertRaises(ValueError):
                    p.exact_runs(SHA, WORKFLOW, run, jobs)

    def test_job_step_mutations(self):
        for action in ("missing", "skipped", "wrong_sha", "duplicate", "wrong_attempt"):
            with self.subTest(action=action):
                run, jobs = workflow_receipt()
                job = jobs["jobs"][0]
                if action == "missing":
                    job["steps"].pop(0)
                if action == "skipped":
                    job["steps"][0]["conclusion"] = "skipped"
                if action == "wrong_sha":
                    job["head_sha"] = "b"*40
                if action == "duplicate":
                    job["steps"].append(copy.copy(job["steps"][0]))
                if action == "wrong_attempt":
                    job["run_attempt"] = 2
                with self.assertRaises(ValueError):
                    p.exact_runs(SHA, WORKFLOW, run, jobs)

    def test_artifact_wrong_run_or_sha(self):
        artifact = dict(id=300, name=f"forgelab-static-reference-{SHA}", expired=False,
                        digest="sha256:"+"a"*64,
                        workflow_run=dict(id=RUN_ID, head_sha=SHA, head_branch="main",
                                          repository_id=p.REPO_ID, head_repository_id=p.REPO_ID))
        self.assertEqual(p.artifact_identity(SHA, RUN_ID, artifact), "a"*64)
        artifact["workflow_run"]["id"] += 1
        with self.assertRaises(ValueError):
            p.artifact_identity(SHA, RUN_ID, artifact)

    def test_archive_closure(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory)/"site.zip"
            data = b"static site"
            row = dict(path="index.html", size=len(data), sha256=hashlib.sha256(data).hexdigest())
            inventory = dict(format=3, build_mode="reference", files=[row], file_count=1,
                             total_bytes=len(data))
            for variant in ("valid", "wrong_file", "extra", "missing"):
                with self.subTest(variant=variant):
                    with zipfile.ZipFile(path, "w") as z:
                        z.writestr("static-site-inventory.json", json.dumps(inventory))
                        if variant != "missing":
                            z.writestr("web/dist/index.html", b"x"*len(data) if variant == "wrong_file" else data)
                        if variant == "extra":
                            z.writestr("web/dist/private.txt", b"private")
                    artifact = dict(id=300, size_in_bytes=path.stat().st_size,
                                    digest="sha256:"+hashlib.sha256(path.read_bytes()).hexdigest())
                    if variant == "valid":
                        self.assertEqual(p.archive_evidence(path, artifact)["files"], 1)
                        artifact["digest"] = "sha256:"+"0"*64
                    with self.assertRaises(ValueError):
                        p.archive_evidence(path, artifact)

    def test_archive_snapshot_survives_source_replacement_and_overwrite(self):
        for operation in ("replace", "overwrite"):
            with self.subTest(operation=operation), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "site.zip"
                artifact = self.make_zip(path, b"original data")
                with zipfile.ZipFile(path) as original_zip:
                    inventory_digest = hashlib.sha256(original_zip.read("static-site-inventory.json")).hexdigest()
                replacement = Path(directory) / "replacement.zip"
                self.make_zip(replacement, b"modified data")
                self.assertEqual(path.stat().st_size, replacement.stat().st_size)
                old_inode = path.stat().st_ino
                original_contents = p._archive_contents

                def change_source(snapshot, identity):
                    if operation == "replace":
                        os.replace(replacement, path)
                        self.assertNotEqual(old_inode, path.stat().st_ino)
                    else:
                        path.write_bytes(replacement.read_bytes())
                        self.assertEqual(old_inode, path.stat().st_ino)
                    return original_contents(snapshot, identity)

                with patch.object(p, "_archive_contents", side_effect=change_source):
                    result = p.archive_evidence(path, artifact)
                self.assertEqual(result["zip_sha256"], artifact["digest"][7:])
                self.assertEqual(result["inventory_sha256"], inventory_digest)
                self.assertEqual(result["bytes"], len(b"original data"))

    def test_archive_rejects_change_during_copy(self):
        for action in ("truncate", "grow", "overwrite"):
            with self.subTest(action=action), tempfile.TemporaryDirectory() as directory:
                path = Path(directory) / "site.zip"
                artifact = self.make_zip(path)
                real_sha256 = p.hashlib.sha256
                changed = []

                class AlteringHash:
                    def __init__(self):
                        self.real = real_sha256()

                    def update(self, data):
                        self.real.update(data)
                        if not changed:
                            changed.append(True)
                            with path.open("r+b") as target:
                                if action == "truncate":
                                    target.truncate(1)
                                elif action == "grow":
                                    target.seek(0, os.SEEK_END)
                                    target.write(b"x")
                                else:
                                    target.seek(0)
                                    target.write(b"x")

                    def hexdigest(self):
                        return self.real.hexdigest()

                with patch.object(p.hashlib, "sha256", side_effect=AlteringHash):
                    with self.assertRaisesRegex(ValueError, "ZIP (changed during copy|size mismatch)"):
                        p.archive_evidence(path, artifact)
                self.assertTrue(changed)

    def test_archive_rejects_bad_source_and_metadata(self):
        with tempfile.TemporaryDirectory() as directory:
            base = Path(directory)
            path = base / "site.zip"
            artifact = self.make_zip(path)
            fifo = base / "fifo"
            os.mkfifo(fifo)
            link = base / "link"
            link.symlink_to(path)
            for invalid in (base / "missing", fifo, link, base):
                with self.subTest(source=invalid.name), self.assertRaises((ValueError, OSError)):
                    p.archive_evidence(invalid, artifact)
            for key, value in (("size_in_bytes", True), ("size_in_bytes", -1),
                               ("size_in_bytes", p.MAX_ARCHIVE + 1),
                               ("size_in_bytes", 0), ("digest", "bad"),
                               ("digest", "sha256:" + "0" * 64)):
                with self.subTest(field=key, value=value), self.assertRaises(ValueError):
                    p.archive_evidence(path, dict(artifact, **{key: value}))

    def test_archive_rejects_corruption_and_closes_snapshot(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "site.zip"
            bad_inventory = self.make_zip(path, bad_inventory=True)
            created = []
            opened = []
            temporary = p.tempfile.TemporaryFile
            open_fd = p.os.fdopen

            def capture(*args, **kwargs):
                result = temporary(*args, **kwargs)
                created.append(result)
                return result

            def capture_source(*args, **kwargs):
                result = open_fd(*args, **kwargs)
                opened.append(result)
                return result

            with patch.object(p.tempfile, "TemporaryFile", side_effect=capture), \
                    patch.object(p.os, "fdopen", side_effect=capture_source):
                with self.assertRaisesRegex(ValueError, "inventory byte count"):
                    p.archive_evidence(path, bad_inventory)
                path.write_bytes(b"corrupt zip")
                artifact = dict(id=300, size_in_bytes=path.stat().st_size,
                                digest="sha256:" + hashlib.sha256(path.read_bytes()).hexdigest())
                with self.assertRaises(zipfile.BadZipFile):
                    p.archive_evidence(path, artifact)
                with self.assertRaisesRegex(ValueError, "ZIP digest mismatch"):
                    p.archive_evidence(path, dict(artifact, digest="sha256:" + "0" * 64))
            self.assertEqual(len(created), 3)
            self.assertTrue(all(file.closed for file in created))
            self.assertEqual(len(opened), 3)
            self.assertTrue(all(file.closed for file in opened))

    def test_archive_exact_file_budget_and_zero_byte_flood(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "site.zip"
            accepted = self.many_empty_files(path, p.MAX_INVENTORY_FILES)
            self.assertEqual(p.archive_evidence(path, accepted)["files"], p.MAX_INVENTORY_FILES)
            rejected = self.many_empty_files(path, p.MAX_INVENTORY_FILES + 1)
            with patch.object(p.zipfile, "ZipFile", side_effect=AssertionError("too late")):
                with self.assertRaisesRegex(ValueError, "ZIP member count limit"):
                    p.archive_evidence(path, rejected)

    def test_archive_forged_small_eocd_count_cannot_bypass_scan(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "site.zip"
            self.many_empty_files(path, p.MAX_INVENTORY_FILES + 1)
            contents = bytearray(path.read_bytes())
            eocd = contents.rfind(b"PK\x05\x06")
            self.assertGreaterEqual(eocd, 0)
            struct.pack_into("<HH", contents, eocd + 8, 2, 2)
            path.write_bytes(contents)
            with patch.object(p.zipfile, "ZipFile", side_effect=AssertionError("too late")):
                with self.assertRaisesRegex(ValueError, "ZIP member count limit"):
                    p.archive_evidence(path, self.metadata(path))

    def test_archive_eocd_count_mismatch_below_budget_rejected(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "site.zip"
            self.many_empty_files(path, 2)
            contents = bytearray(path.read_bytes())
            eocd = contents.rfind(b"PK\x05\x06")
            self.assertGreaterEqual(eocd, 0)
            struct.pack_into("<HH", contents, eocd + 8, 2, 2)
            path.write_bytes(contents)
            with self.assertRaisesRegex(ValueError, "ZIP member count mismatch"):
                p.archive_evidence(path, self.metadata(path))

    def test_archive_path_length_boundary_in_utf8_bytes(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "site.zip"
            for excess in (False, True):
                name = "é" * (p.MAX_RELATIVE_PATH_BYTES // 2) + ("a" if excess else "")
                row = dict(path=name, size=0, sha256=hashlib.sha256(b"").hexdigest())
                inventory = dict(format=3, build_mode="reference", files=[row],
                                 file_count=1, total_bytes=0)
                with zipfile.ZipFile(path, "w") as archive:
                    archive.writestr("static-site-inventory.json", json.dumps(inventory))
                    archive.writestr("web/dist/" + name, b"")
                if excess:
                    with self.assertRaisesRegex(ValueError, "ZIP path length limit"):
                        p.archive_evidence(path, self.metadata(path))
                else:
                    self.assertEqual(p.archive_evidence(path, self.metadata(path))["files"], 1)

    def test_archive_zip64_directory_within_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "zip64.zip"
            # Force real ZIP64 structures at small size without a huge fixture.
            with patch.object(zipfile, "ZIP64_LIMIT", 0):
                artifact = self.make_zip(path)
            with path.open("rb") as source:
                end = zipfile._EndRecData(source)
            self.assertEqual(end[zipfile._ECD_SIGNATURE], zipfile.stringEndArchive64)
            self.assertEqual(p.archive_evidence(path, artifact)["files"], 1)
            path.write_bytes(b"prepended-data" + path.read_bytes())
            self.assertEqual(p.archive_evidence(path, self.metadata(path))["files"], 1)

    def test_inventory_count_types_limits_and_actual_mismatch(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "site.zip"
            for count in (True, 0, 2, p.MAX_INVENTORY_FILES + 1):
                with self.subTest(file_count=count):
                    artifact = self.many_empty_files(path, 1, file_count=count)
                    with self.assertRaisesRegex(ValueError, "inventory count limit or mismatch"):
                        p.archive_evidence(path, artifact)

    def test_inventory_byte_and_directory_byte_budget(self):
        with tempfile.TemporaryDirectory() as directory:
            path = Path(directory) / "site.zip"
            artifact = self.make_zip(path)
            with path.open("rb") as source:
                end = zipfile._EndRecData(source)
            directory_size = end[zipfile._ECD_SIZE]
            with patch.object(p, "MAX_CENTRAL_DIRECTORY", directory_size):
                self.assertEqual(p.archive_evidence(path, artifact)["files"], 1)
            with patch.object(p, "MAX_CENTRAL_DIRECTORY", directory_size - 1):
                with patch.object(p.zipfile, "ZipFile", side_effect=AssertionError("too late")):
                    with self.assertRaisesRegex(ValueError, "ZIP central directory limit"):
                        p.archive_evidence(path, artifact)
            with zipfile.ZipFile(path) as archive:
                inventory = archive.read("static-site-inventory.json")
                payload = archive.read("web/dist/index.html")
            inventory += b" " * (p.MAX_INVENTORY_BYTES - len(inventory))
            with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("static-site-inventory.json", inventory)
                archive.writestr("web/dist/index.html", payload)
            self.assertEqual(p.archive_evidence(path, self.metadata(path))["files"], 1)
            with zipfile.ZipFile(path, "w", compression=zipfile.ZIP_DEFLATED) as archive:
                archive.writestr("static-site-inventory.json", b" " * (p.MAX_INVENTORY_BYTES + 1))
            with self.assertRaisesRegex(ValueError, "inventory byte limit"):
                p.archive_evidence(path, self.metadata(path))


if __name__ == "__main__":
    unittest.main()
