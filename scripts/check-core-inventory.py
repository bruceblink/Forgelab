#!/usr/bin/env python3
"""Check actual core bytes and the ordinary PR scope; no runtime or deployment."""
import argparse
import hashlib
import json
import os
from pathlib import Path
import re
import stat
import subprocess
import sys
import tempfile

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = "runner/core-inventory.json"
FORMAT = "forgelab-core-inventory-v1"
BOOTSTRAP_BASE = "68db5915457c3741e5c1b98ad5bda28f3a7c8511"
TRANSITION_RECORD = "docs/audits/f2-web-next-scope-v1.json"
TRANSITION_PARENT = "e8e05d9b5c4f479176d86ed983541009aedc287c"
TRANSITION_BASE_TREE = "1e4055b96b3b9ee6e9a1a3dcdafac24ccae9d73e"
TRANSITION_OLD_SHA256 = "4210b1c57fed473270dddc4557cccd7515c58fa63c5f9f7ff08dfe0012e40ab3"
TRANSITION_PATHS = frozenset({MANIFEST, "scripts/check-core-inventory.py",
                              "tests/core-inventory.test.py", "docs/core-inventory.md"})
# These are exactly the existing paths-ignore entries, not all Markdown.
DOCUMENTS = frozenset({
    "README.md", "DESIGN.md", "DEVELOPMENT_PLAN.md", "docs/design.md",
    "docs/mvp.md", "docs/skeleton.md", "docs/diagrams/development-progress.png",
    "docs/diagrams/development-progress.svg", "docs/diagrams/runner-v2-target.png",
    "docs/diagrams/runner-v2-target.svg",
})
DECLARATIONS = frozenset({"experiments/product-registry.json", "experiments/runner-notices.json"})
BOOTSTRAP_PATHS = frozenset({
    MANIFEST, "scripts/check-core-inventory.py", "tests/core-inventory.test.py",
    ".github/workflows/ci.yml", "docs/ci-policy.md", "docs/core-inventory.md",
    "DEVELOPMENT_PLAN.md",
})
SLUG = r"[a-z0-9][a-z0-9-]{0,127}"
EVIDENCE = re.compile(rf"docs/audits/(?:{SLUG}/){{0,4}}{SLUG}(?:\.[a-z0-9-]+)*\.(?:json|jsonl|md|txt)")


class Rejected(ValueError):
    pass


def require(condition, detail):
    if not condition:
        raise Rejected(detail)


def git(root, *args, env=None):
    return subprocess.check_output(
        ["git", "-C", str(root), "--no-replace-objects", *args],
        stderr=subprocess.PIPE, timeout=45, env=env,
    )


def safe_path(path):
    require(path and not path.startswith("/") and "\\" not in path
            and all(part not in ("", ".", "..") for part in path.split("/"))
            and all(ord(c) >= 32 and ord(c) != 127 for c in path),
            f"invalid tracked path: {path!r}")
    return path


def category(path):
    safe_path(path)
    if path == MANIFEST:
        return "manifest"
    if path in DOCUMENTS:
        return "documentation"
    if path in DECLARATIONS:
        return "declaration"
    if re.fullmatch(rf"experiments/{SLUG}/.+", path):
        return "experiment"
    if EVIDENCE.fullmatch(path):
        return "evidence"
    if path.startswith("research/"):
        return "research"
    if path.startswith("web-next/"):
        return "web-next"
    # Unknown paths, technical documents, root/CI settings and shared code
    # fail closed as core, including a new top-level executable.
    return "core"


def tracked(root):
    entries = {}
    for row in git(root, "ls-files", "--stage", "-z").split(b"\0"):
        if not row:
            continue
        metadata, raw = row.split(b"\t", 1)
        mode, _oid, stage = metadata.decode("ascii").split(" ")
        path = safe_path(raw.decode("utf-8"))
        require(stage == "0" and path not in entries, f"unmerged/duplicate path: {path}")
        entries[path] = mode
    return entries


def regular_file(root, path, mode):
    require(mode in {"100644", "100755"}, f"non-regular tracked mode: {path}")
    parent = root
    for segment in path.split("/")[:-1]:
        parent = parent / segment
        require(stat.S_ISDIR(parent.lstat().st_mode), f"non-directory ancestor: {path}")
    file = root / path
    st = file.lstat()
    require(stat.S_ISREG(st.st_mode), f"non-regular working file: {path}")
    require(bool(st.st_mode & stat.S_IXUSR) == (mode == "100755"), f"working mode drift: {path}")
    return file


def inventory(root, entries):
    rows = []
    for path in sorted(entries):
        if category(path) != "core":
            continue
        file = regular_file(root, path, entries[path])
        with file.open("rb") as handle:
            digest = hashlib.file_digest(handle, "sha256").hexdigest()
        rows.append({"path": path, "mode": entries[path], "size": file.stat().st_size,
                     "sha256": digest})
    return {"format": FORMAT, "files": rows}


def encode(document):
    return (json.dumps(document, ensure_ascii=True, indent=2) + "\n").encode("ascii")


def changes(root, base):
    output = git(root, "diff", "--name-status", "--no-renames", "-z", base, "HEAD", "--")
    fields = output.decode("utf-8").split("\0")
    require(fields[-1] == "" and (len(fields) - 1) % 2 == 0, "invalid Git diff")
    return [(fields[i], safe_path(fields[i + 1])) for i in range(0, len(fields) - 1, 2)]


def commit_parents(root, commit):
    # Read the commit object directly so this also works in a depth-two checkout.
    headers = git(root, "cat-file", "commit", commit).split(b"\n\n", 1)[0]
    return [line[7:].decode("ascii") for line in headers.splitlines() if line.startswith(b"parent ")]


def tree_without_record(root, commit):
    # Isolate index changes from the checkout and its real staging area.
    with tempfile.TemporaryDirectory() as directory:
        env = {**os.environ, "GIT_INDEX_FILE": str(Path(directory) / "index")}
        git(root, "read-tree", commit, env=env)
        git(root, "update-index", "--force-remove", "--", TRANSITION_RECORD, env=env)
        return git(root, "write-tree", env=env).strip().decode("ascii")


def tree_mode(root, commit, path):
    rows = git(root, "ls-tree", "-z", commit, "--", path).split(b"\0")
    require(len(rows) == 2 and rows[1] == b"", f"missing or ambiguous tracked path: {path}")
    metadata, name = rows[0].split(b"\t", 1)
    require(name.decode("utf-8") == path, f"unexpected tracked path: {path}")
    return metadata.decode("ascii").split(" ")[0]


def unique_object(pairs):
    result = {}
    for key, value in pairs:
        require(key not in result, "duplicate transition record field")
        result[key] = value
    return result


def verify_transition(root, base, previous, manifest, diff):
    # This one-time migration binds both complete trees and the reviewed inventory.
    require(hashlib.sha256(previous).hexdigest() == TRANSITION_OLD_SHA256,
            "independent reviewed transition required: old inventory mismatch")
    require(commit_parents(root, base) == [TRANSITION_PARENT], "transition review parent mismatch")
    require(commit_parents(root, "HEAD") == [base], "transition must directly follow review")
    try:
        raw_record = git(root, "show", f"{base}:{TRANSITION_RECORD}")
    except subprocess.CalledProcessError as exc:
        raise Rejected("transition review record missing") from exc
    require(tree_mode(root, base, TRANSITION_RECORD) == "100644", "transition review mode mismatch")
    require(tree_without_record(root, base) == TRANSITION_BASE_TREE, "transition review tree mismatch")
    require(set(diff) == {("M", path) for path in TRANSITION_PATHS}, "transition paths mismatch")
    for path in TRANSITION_PATHS:
        require(tree_mode(root, base, path) == tree_mode(root, "HEAD", path) == "100644",
                f"transition file mode mismatch: {path}")
    try:
        record = json.loads(raw_record, object_pairs_hook=unique_object)
    except ValueError as exc:
        raise Rejected("invalid transition review record") from exc
    expected = {"format": "forgelab-f2-web-next-scope-v1", "baseline_commit": TRANSITION_PARENT,
                "old_inventory_sha256": TRANSITION_OLD_SHA256,
                "new_inventory_sha256": hashlib.sha256(manifest).hexdigest(),
                "candidate_tree": tree_without_record(root, "HEAD")}
    require(record == expected, "transition review record mismatch")
    return "web-next-transition"


def verify_scope(root, base, manifest, entries):
    require(re.fullmatch(r"[a-f0-9]{40}", base), "invalid base commit")
    require(git(root, "rev-parse", "--verify", base + "^{commit}").strip().decode() == base,
            "base must be an exact commit")
    # A PR review base (or previous main push) must be an ancestor of the
    # checkout, not an unrelated branch selected to evade the range.
    try:
        git(root, "merge-base", "--is-ancestor", base, "HEAD")
    except subprocess.CalledProcessError as exc:
        raise Rejected("base is not an ancestor of the checkout") from exc
    diff = changes(root, base)
    try:
        previous = git(root, "show", f"{base}:{MANIFEST}")
    except subprocess.CalledProcessError as exc:
        require(base == BOOTSTRAP_BASE, "missing previous core inventory")
        require({path for _, path in diff} == BOOTSTRAP_PATHS
                and all(status in {"A", "M"} for status, _ in diff),
                "initial inventory must be the exact isolated governance change")
        return "bootstrap"
    if previous != manifest:
        return verify_transition(root, base, previous, manifest, diff)

    lanes = set()
    for status, path in diff:
        kind = category(path)
        require(status in {"A", "M", "D"}, f"unsupported change: {status} {path}")
        require(kind not in {"core", "manifest"}, f"core/governance change: {path}")
        if kind == "evidence":
            require(status == "A", f"historical evidence is append-only: {path}")
        if kind == "declaration":
            require(status == "M", f"shared declaration must remain present: {path}")
        if status == "D":
            require(tree_mode(root, base, path) in {"100644", "100755"},
                    f"non-regular tracked mode: {path}")
        else:
            regular_file(root, path, entries[path])
        if kind == "research":
            lanes.add("research")
        elif kind == "web-next":
            lanes.add("web-next")
        elif kind in {"experiment", "declaration", "evidence"}:
            lanes.add("experiment")
        else:
            lanes.add("documentation")
    require(len(lanes) <= 1, f"mixed change scopes: {sorted(lanes)}")
    return next(iter(lanes), "unchanged")


def verify(root, base=None):
    entries = tracked(root)
    path = regular_file(root, MANIFEST, entries.get(MANIFEST))
    recorded = path.read_bytes()
    actual = inventory(root, entries)
    require(encode(actual) == recorded, "core file list, mode, byte count or SHA-256 drift")
    lane = verify_scope(root, base, recorded, entries) if base else "current-checkout"
    return {"files": len(actual["files"]), "sha256": hashlib.sha256(recorded).hexdigest(),
            "scope": lane}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", help="exact reviewed base/previous main SHA")
    parser.add_argument("--generate", action="store_true",
                        help="print candidate inventory from staged tracked paths; not acceptance")
    args = parser.parse_args()
    try:
        if args.generate:
            require(not args.base, "--generate and --base are mutually exclusive")
            sys.stdout.buffer.write(encode(inventory(ROOT, tracked(ROOT))))
        else:
            print(json.dumps(verify(ROOT, args.base), sort_keys=True))
    except (OSError, ValueError, KeyError, subprocess.SubprocessError) as exc:
        print(f"core inventory: {exc}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
