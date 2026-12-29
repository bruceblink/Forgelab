#!/usr/bin/env python3
"""Read-only G6 release-candidate evidence probe; never creates tags or releases."""
import argparse
import base64
import hashlib
import json
import os
from pathlib import Path, PurePosixPath
import re
import stat
import struct
import subprocess
import sys
import tempfile
import zipfile

REPO = "bruceblink/forgelab"
REPO_ID = 1473943689
WORKFLOWS = {
    432546563: (".github/workflows/ci.yml", {
        "native-reference": {
            "Run go vet -mod=vendor ./...",
            "Run go test -mod=vendor -race -count=100 ./solution",
            "Check independent G6 source candidate (host only)",
        },
        "web": {
            "Run python3 scripts/check-platform-environment.py --profile web",
            "Run pnpm install --frozen-lockfile", "Run pnpm test",
            "Run pnpm run typecheck", "Verify reviewed experiment declarations",
        },
        "contract-reference": {
            "Verify core inventory and independent change scope",
            "Enforce frozen platform environment",
            "Verify G2 Go archive auditor regressions (synthetic files)",
            "Verify G2 private raw evidence index (not raw bytes)",
            "Verify G2 retained historical WAL bytes",
            "Verify G2 errgroup source-only input and native reference",
            "Verify G2 independent real Go module and external tests",
            "Verify G3 common Go module graph stage",
            "Verify real G3 bundles and host compile-link recipes",
            "Verify G4 trusted Go edit admission",
            "Replay fixed canonical and raw parser vectors",
            "Check G1 candidate fixed corpus and contract component",
            "Independent schema and synthetic fixture review",
            "Independent Go artifact reference and USTAR repack",
        },
    }),
    433589555: (".github/workflows/browser-runtime.yml", {
        "browser": {
            "Run python3 scripts/check-platform-environment.py --profile browser",
            "Build the reviewed v2 product asset set",
            "Run pnpm install --frozen-lockfile",
            'Run FORGELAB_G4_PRODUCT_PUBLIC="$PWD/public" pnpm test',
            "Run pnpm run build",
            "Run pnpm exec playwright install --with-deps chromium",
            "Run python3 scripts/check-platform-environment.py --profile browser --assets --chromium",
            "Replay fixed G1 artifact vectors in Chromium (test-only loopback)",
            "Verify G4 Supervisor and verified Guest components with real private candidates",
            "Verify G6 independent source revisions in private Unkernel Guest",
            "Verify registered Stage 05 in actual product Worker and Guest",
            "Full v2 product acceptance (positive, negative and lifecycle)",
            "Actual v2 workspace acceptance",
            "Verify and inventory reference static site",
            "Run python3 scripts/check-platform-environment.py --profile offline",
            "Offline artifact reliability (isolated loopback, not deployed)",
            "Archive verified static site (not deployed)",
        },
    }),
}
WORKFLOW_SHA256 = {
    432546563: "e4d073f268f67d5a63bdab8ac54355bd35de9120000885d97e5b0e36c0010920",
    433589555: "fdcf39bd11c3fd4cbeb352ca7cd4370cec868de0e56ce1a73fb9291572a4e00c",
}
PR_ONLY_STEP = "Archive verified PR inventory (not deployed)"
DIGEST = re.compile(r"[0-9a-f]{64}")
SHA = re.compile(r"[0-9a-f]{40}")
MAX_MEMBER = 25 * 1024 * 1024
MAX_TOTAL = 512 * 1024 * 1024
MAX_ARCHIVE = MAX_TOTAL + 64 * 1024 * 1024
# Historical verified static inventories contain 57 files. These limits leave
# substantial headroom while bounding metadata retained by the ZIP/JSON readers.
MAX_INVENTORY_FILES = 1024
MAX_ZIP_MEMBERS = MAX_INVENTORY_FILES + 1
MAX_RELATIVE_PATH_BYTES = 1024
MAX_ZIP_PATH_BYTES = MAX_RELATIVE_PATH_BYTES + len(b"web/dist/")
MAX_CENTRAL_DIRECTORY = 2 * 1024 * 1024
MAX_INVENTORY_BYTES = 1024 * 1024


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def unique_rows(rows, label, key="name"):
    result = {}
    for row in rows:
        name = row[key]
        require(name not in result, f"duplicate {label}: {name}")
        result[name] = row
    return result


def reject_duplicate_members(pairs):
    obj = {}
    for key, value in pairs:
        require(key not in obj, f"duplicate JSON member: {key}")
        obj[key] = value
    return obj


def load_json(data):
    return json.loads(data, object_pairs_hook=reject_duplicate_members)


def api(endpoint):
    return load_json(subprocess.check_output(
        ["gh", "api", "--method", "GET", f"repos/{REPO}/{endpoint}"],
        timeout=45,
    ))


def verify_workflow(workflow_id, document):
    path, _ = WORKFLOWS[workflow_id]
    require(document["path"] == path and document["type"] == "file"
            and document["encoding"] == "base64", "invalid workflow file")
    data = base64.b64decode(document["content"].replace("\n", ""), validate=True)
    require(len(data) == document["size"]
            and hashlib.sha256(data).hexdigest() == WORKFLOW_SHA256[workflow_id],
            "unreviewed workflow bytes")


def exact_runs(sha, workflow_id, run, job_response):
    path, expected = WORKFLOWS[workflow_id]
    require(run["workflow_id"] == workflow_id and run["path"] == path, "wrong workflow")
    require(run["repository"]["id"] == REPO_ID and run["head_repository"]["id"] == REPO_ID,
            "wrong repository")
    require(run["head_branch"] == "main" and run["event"] == "push" and run["head_sha"] == sha,
            "not exact main push")
    require(run["status"] == "completed" and run["conclusion"] == "success", "run not successful")
    # GitHub artifact metadata binds run ID but not the attempt number.
    require(run["run_attempt"] == 1, "retry attempt needs independent receipt")
    jobs = unique_rows(job_response["jobs"], "job")
    require(job_response["total_count"] == len(jobs) and set(jobs) == set(expected),
            "incomplete or unexpected job set")
    receipt = []
    for name, required_steps in expected.items():
        job = jobs[name]
        require(job["run_id"] == run["id"] and job["run_attempt"] == run["run_attempt"]
                and job["head_sha"] == sha and job["head_branch"] == "main", "wrong job identity")
        require(job["status"] == "completed" and job["conclusion"] == "success", "job not successful")
        steps = unique_rows(job["steps"], "step")
        require(required_steps <= steps.keys(), f"missing required step: {name}")
        for step_name, step in steps.items():
            result = "skipped" if name == "browser" and step_name == PR_ONLY_STEP else "success"
            require(step["status"] == "completed" and step["conclusion"] == result,
                    f"step not {result}: {step_name}")
        receipt.append({"job": name, "job_id": job["id"], "steps": len(steps)})
    return {"run_id": run["id"], "attempt": run["run_attempt"], "workflow": path, "jobs": receipt}


def artifact_identity(sha, run_id, artifact):
    require(artifact["name"] == f"forgelab-static-reference-{sha}" and not artifact["expired"],
            "wrong/expired artifact")
    identity = artifact["workflow_run"]
    require(identity["id"] == run_id and identity["head_sha"] == sha
            and identity["head_branch"] == "main" and identity["repository_id"] == REPO_ID
            and identity["head_repository_id"] == REPO_ID, "wrong artifact source")
    value = artifact["digest"]
    require(re.fullmatch(r"sha256:[0-9a-f]{64}", value), "missing artifact SHA-256")
    return value[7:]


def _central_directory_budget(snapshot):
    """Bound actual ZIP metadata before ZipFile allocates its ZipInfo list.

    CPython's bounded EOCD reader handles classic and ZIP64 directory locations;
    scan the actual directory as its entry counts may be forged. This does not
    promise a CPU time or wall-clock bound.
    """
    end = zipfile._EndRecData(snapshot)
    if end is None:
        raise zipfile.BadZipFile("missing ZIP end record")
    require(end[zipfile._ECD_DISK_NUMBER] == 0 and end[zipfile._ECD_DISK_START] == 0,
            "multi-disk ZIP unsupported")
    declared = end[zipfile._ECD_ENTRIES_TOTAL]
    require(declared == end[zipfile._ECD_ENTRIES_THIS_DISK] and
            declared <= MAX_ZIP_MEMBERS, "ZIP member count limit")
    length = end[zipfile._ECD_SIZE]
    require(0 <= length <= MAX_CENTRAL_DIRECTORY, "ZIP central directory limit")
    start = end[zipfile._ECD_LOCATION] - length
    require(start >= 0, "invalid ZIP central directory offset")
    snapshot.seek(start)
    scanned = 0
    count = 0
    while scanned < length:
        header = snapshot.read(zipfile.sizeCentralDir)
        if len(header) != zipfile.sizeCentralDir:
            raise zipfile.BadZipFile("truncated ZIP central directory")
        record = struct.unpack(zipfile.structCentralDir, header)
        if record[zipfile._CD_SIGNATURE] != zipfile.stringCentralDir:
            raise zipfile.BadZipFile("invalid ZIP central directory entry")
        name_length = record[zipfile._CD_FILENAME_LENGTH]
        extra_length = record[zipfile._CD_EXTRA_FIELD_LENGTH]
        comment_length = record[zipfile._CD_COMMENT_LENGTH]
        require(0 < name_length <= MAX_ZIP_PATH_BYTES, "ZIP path length limit")
        size = zipfile.sizeCentralDir + name_length + extra_length + comment_length
        require(scanned + size <= length, "truncated ZIP central directory entry")
        name = snapshot.read(name_length)
        require(len(name) == name_length and b"\0" not in name, "invalid ZIP path")
        snapshot.seek(extra_length + comment_length, os.SEEK_CUR)
        count += 1
        require(count <= MAX_ZIP_MEMBERS, "ZIP member count limit")
        scanned += size
    require(scanned == length and count == declared, "ZIP member count mismatch")


def _archive_contents(snapshot, artifact):
    _central_directory_budget(snapshot)
    with zipfile.ZipFile(snapshot) as archive:
        members = {i.filename: i for i in archive.infolist()}
        require(len(members) == len(archive.infolist()), "duplicate ZIP member")
        require(all(len(name.encode("utf-8")) <= MAX_ZIP_PATH_BYTES for name in members),
                "ZIP path length limit")
        require(all(not i.is_dir() and stat.S_IFMT(i.external_attr >> 16) in (0, stat.S_IFREG)
                    and i.file_size <= MAX_MEMBER for i in members.values()), "invalid ZIP member")
        require(sum(i.file_size for i in members.values()) <= MAX_TOTAL, "ZIP expansion limit")
        require("static-site-inventory.json" in members, "missing inventory")
        require(members["static-site-inventory.json"].file_size <= MAX_INVENTORY_BYTES,
                "inventory byte limit")
        raw = archive.read("static-site-inventory.json")
        inv = load_json(raw)
        require(inv["format"] == 3 and inv["build_mode"] == "reference", "not reference inventory")
        require(type(inv["files"]) is list and type(inv["file_count"]) is int and
                0 < inv["file_count"] <= MAX_INVENTORY_FILES and
                len(inv["files"]) == inv["file_count"], "inventory count limit or mismatch")
        for row in inv["files"]:
            require(type(row) is dict and type(row.get("path")) is str and
                    len(row["path"].encode("utf-8")) <= MAX_RELATIVE_PATH_BYTES,
                    "inventory path length limit")
        rows = unique_rows(inv["files"], "inventory path", "path")
        require(len(rows) == inv["file_count"] and len(rows) > 0, "inventory count mismatch")
        require(set(members) == {"web/dist/" + name for name in rows} | {"static-site-inventory.json"},
                "unexpected/missing archive files")
        total = 0
        for name, row in rows.items():
            require(name == PurePosixPath(name).as_posix() and not name.startswith("/")
                    and not any(p in ("", ".", "..") for p in name.split("/"))
                    and "\\" not in name, "unsafe inventory path")
            require(DIGEST.fullmatch(row["sha256"]), "invalid file digest")
            member = members["web/dist/" + name]
            require(member.file_size == row["size"], "member size mismatch")
            digest = hashlib.sha256()
            size = 0
            with archive.open(member) as file:
                for block in iter(lambda: file.read(1024 * 1024), b""):
                    size += len(block)
                    digest.update(block)
            require(size == row["size"] and digest.hexdigest() == row["sha256"], "file byte mismatch")
            total += size
        require(total == inv["total_bytes"], "inventory byte count mismatch")
        return {"artifact_id": artifact["id"], "zip_sha256": artifact["digest"][7:],
                "inventory_sha256": hashlib.sha256(raw).hexdigest(),
                "files": len(rows), "bytes": total}


def archive_evidence(path, artifact):
    """Copy and verify one bounded input, then parse only the private snapshot."""
    expected_size = artifact["size_in_bytes"]
    digest = artifact["digest"]
    require(type(expected_size) is int and 0 <= expected_size <= MAX_ARCHIVE,
            "invalid or oversized ZIP")
    require(type(digest) is str and re.fullmatch(r"sha256:[0-9a-f]{64}", digest),
            "missing artifact SHA-256")
    identity = {"id": artifact["id"], "digest": digest}
    fd = os.open(path, os.O_RDONLY | os.O_NONBLOCK | os.O_NOFOLLOW | os.O_CLOEXEC)
    with os.fdopen(fd, "rb") as source:
        before = os.fstat(source.fileno())
        require(stat.S_ISREG(before.st_mode), "ZIP must be a regular file")
        require(before.st_size == expected_size, "ZIP size mismatch")
        with tempfile.TemporaryFile(mode="w+b") as snapshot:
            seen = 0
            hasher = hashlib.sha256()
            while True:
                block = source.read(min(1024 * 1024, expected_size - seen + 1))
                if not block:
                    break
                seen += len(block)
                require(seen <= expected_size, "ZIP size mismatch")
                snapshot.write(block)
                hasher.update(block)
            after = os.fstat(source.fileno())
            require((before.st_dev, before.st_ino, before.st_size, before.st_mtime_ns,
                     before.st_ctime_ns) ==
                    (after.st_dev, after.st_ino, after.st_size, after.st_mtime_ns,
                     after.st_ctime_ns), "ZIP changed during copy")
            require(seen == expected_size, "ZIP size mismatch")
            require(hasher.hexdigest() == digest[7:], "ZIP digest mismatch")
            snapshot.seek(0)
            return _archive_contents(snapshot, identity)


def live(sha, ci_id, browser_id, artifact_id, archive):
    require(SHA.fullmatch(sha), "exact SHA required")
    before = api("commits/main")
    require(before["sha"] == sha, "main changed")
    receipts = []
    for workflow, run_id in zip(WORKFLOWS, (ci_id, browser_id), strict=True):
        path, _ = WORKFLOWS[workflow]
        verify_workflow(workflow, api(f"contents/{path}?ref={sha}"))
        run = api(f"actions/runs/{run_id}")
        require(run["id"] == run_id and run["run_attempt"] > 0, "incorrect run ID")
        jobs = api(f"actions/runs/{run_id}/attempts/{run['run_attempt']}/jobs?per_page=100")
        receipts.append(exact_runs(sha, workflow, run, jobs))
    artifact = api(f"actions/artifacts/{artifact_id}")
    require(artifact["id"] == artifact_id, "wrong artifact ID")
    artifact_identity(sha, browser_id, artifact)
    receipt = archive_evidence(archive, artifact)
    require(api("commits/main")["sha"] == sha, "main changed during verification")
    return {"status": "TECHNICAL_CANDIDATE_EVIDENCE_ONLY", "sha": sha,
            "tree": before["commit"]["tree"]["sha"], "runs": receipts, "archive": receipt,
            "release_blocked": ["release version and authorization not checked",
                                "tag uniqueness and trusted signing not checked",
                                "artifact provenance and release signature not checked",
                                "CORE_FROZEN and deployment authorization not established"]}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--sha", required=True)
    parser.add_argument("--ci", type=int, required=True)
    parser.add_argument("--browser", type=int, required=True)
    parser.add_argument("--artifact", type=int, required=True)
    parser.add_argument("--zip", type=Path, required=True)
    args = parser.parse_args()
    try:
        print(json.dumps(live(args.sha, args.ci, args.browser, args.artifact, args.zip), indent=2))
    except (OSError, ValueError, KeyError, TypeError, subprocess.SubprocessError, zipfile.BadZipFile) as exc:
        print(f"BLOCKED: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
