import copy
import hashlib
import json
from pathlib import Path
import tempfile
import unittest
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


if __name__ == "__main__":
    unittest.main()
