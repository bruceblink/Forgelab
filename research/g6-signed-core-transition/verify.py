"""Independent, read-only signed core transition verifier research."""
import hashlib
import json
from pathlib import Path
import re
import subprocess
import tempfile

MANIFEST = "runner/core-inventory.json"
FORMAT = "forgelab-core-transition-v1"
CORE_FORMAT = "forgelab-core-inventory-v1"
DOCUMENTS = {
    "README.md", "DESIGN.md", "DEVELOPMENT_PLAN.md", "docs/design.md",
    "docs/mvp.md", "docs/skeleton.md", "docs/diagrams/development-progress.png",
    "docs/diagrams/development-progress.svg", "docs/diagrams/runner-v2-target.png",
    "docs/diagrams/runner-v2-target.svg",
}
DECLARATIONS = {"experiments/product-registry.json", "experiments/runner-notices.json"}
SLUG = r"[a-z0-9][a-z0-9-]{0,127}"
EVIDENCE = re.compile(rf"docs/audits/(?:{SLUG}/){{0,4}}{SLUG}(?:\.[a-z0-9-]+)*\.(?:json|jsonl|md|txt)")
OID = re.compile(r"[a-f0-9]{40}")
HOUR = 3600


def require(ok, detail):
    if not ok:
        raise ValueError(detail)


def sha(data):
    return hashlib.sha256(data).hexdigest()


def git(root, *args):
    return subprocess.check_output(["git", "-C", str(root), "--no-replace-objects", *args],
                                   stderr=subprocess.PIPE, timeout=20)


def safe_path(path):
    require(path and not path.startswith("/") and "\\" not in path
            and all(part not in ("", ".", "..") for part in path.split("/"))
            and all(ord(c) >= 32 and ord(c) != 127 for c in path), "invalid Git path")
    return path


def core_path(path):
    safe_path(path)
    return not (path == MANIFEST or path in DOCUMENTS or path in DECLARATIONS
                or re.fullmatch(rf"experiments/{SLUG}/.+", path)
                or EVIDENCE.fullmatch(path) or path.startswith("research/"))


def tree(root, commit):
    require(OID.fullmatch(commit), "exact commit required")
    require(git(root, "rev-parse", "--verify", commit+"^{commit}").strip().decode() == commit,
            "not exact commit")
    oid = git(root, "rev-parse", commit+"^{tree}").strip().decode()
    rows = {}
    for entry in git(root, "ls-tree", "-r", "-z", oid).split(b"\0"):
        if not entry:
            continue
        meta, raw = entry.split(b"\t", 1)
        mode, kind, blob = meta.decode().split()
        path = safe_path(raw.decode())
        require(path not in rows, "duplicate path")
        rows[path] = (mode, kind, blob)
    return oid, rows


def row(root, path, entry):
    mode, kind, blob = entry
    require(kind == "blob" and mode in ("100644", "100755"), "non-regular core path: "+path)
    data = git(root, "cat-file", "blob", blob)
    return {"path": path, "mode": mode, "size": len(data), "sha256": sha(data)}


def core_manifest(root, rows):
    require(MANIFEST in rows, "missing core manifest")
    require(rows[MANIFEST][:2] == ("100644", "blob"), "manifest not regular")
    actual = git(root, "cat-file", "blob", rows[MANIFEST][2])
    computed = {"format": CORE_FORMAT, "files": [
        row(root, path, rows[path]) for path in sorted(rows) if core_path(path)
    ]}
    expected = (json.dumps(computed, ensure_ascii=True, indent=2)+"\n").encode("ascii")
    require(actual == expected, "incomplete or inconsistent core manifest")
    return sha(actual)


def derive(root, base, candidate):
    _, old = tree(root, base)
    candidate_tree, new = tree(root, candidate)
    require(base != candidate, "same candidate as base")
    try:
        git(root, "merge-base", "--is-ancestor", base, candidate)
    except subprocess.CalledProcessError as exc:
        raise ValueError("base not ancestor") from exc
    changed = sorted(path for path in old.keys() | new.keys() if old.get(path) != new.get(path))
    require(MANIFEST in changed and len(changed) > 1, "not a core transition")
    require(all(path == MANIFEST or core_path(path) for path in changed), "mixed transition scope")
    return {
        "base": base, "candidate_tree": candidate_tree,
        "old_manifest_sha256": core_manifest(root, old),
        "new_manifest_sha256": core_manifest(root, new),
        "changes": [
            {"path": path,
             "before": row(root, path, old[path]) if path in old else None,
             "after": row(root, path, new[path]) if path in new else None}
            for path in changed
        ],
    }


def canonical(data):
    return json.dumps(data, sort_keys=True, separators=(",", ":"),
                      ensure_ascii=True, allow_nan=False).encode("ascii")


def unique(pairs):
    out = {}
    for key, value in pairs:
        require(key not in out, "duplicate receipt member")
        out[key] = value
    return out


def openssl(*args):
    return subprocess.check_output(["openssl", *args], stderr=subprocess.PIPE, timeout=10)


def key_identity(public):
    der = openssl("pkey", "-pubin", "-in", str(public), "-outform", "DER")
    # RFC 8410 Ed25519 SPKI: fixed algorithm OID, no parameters, 32-byte key.
    require(len(der) == 44 and der.startswith(bytes.fromhex("302a300506032b6570032100")),
            "trust key not Ed25519")
    return sha(der)


def verify_signature(data, signature, public):
    require(len(signature) == 64, "invalid signature size")
    with tempfile.TemporaryDirectory() as directory:
        payload = Path(directory)/"receipt.json"
        sig = Path(directory)/"receipt.sig"
        payload.write_bytes(data)
        sig.write_bytes(signature)
        try:
            openssl("pkeyutl", "-verify", "-pubin", "-inkey", str(public),
                    "-rawin", "-in", str(payload), "-sigfile", str(sig))
        except subprocess.CalledProcessError as exc:
            raise ValueError("invalid receipt signature") from exc


def verify(root, candidate, encoded, signature, public, trust, now):
    """trust is independent external state, not obtained from candidate tree."""
    require(type(now) is int and 0 < now, "invalid clock")
    require(len(encoded) <= 1024*1024, "receipt too large")
    # Copy the exact public key once; both fingerprint and signature verification
    # use this same snapshot, never a reread of a mutable external path.
    key = public.read_bytes()
    require(len(key) <= 4096, "public key too large")
    with tempfile.TemporaryDirectory() as directory:
        pinned = Path(directory)/"public.pem"
        pinned.write_bytes(key)
        actual_key = key_identity(pinned)
        require(actual_key == trust["key_sha256"], "unknown trust key")
        verify_signature(encoded, signature, pinned)
    receipt = json.loads(encoded, object_pairs_hook=unique)
    require(encoded == canonical(receipt), "receipt not canonical")
    record_keys = {"format", "repository", "purpose", "sequence", "issued_at",
                   "expires_at", "key_sha256", "review_id", "transition"}
    require(set(receipt) == record_keys and receipt["format"] == FORMAT, "receipt schema")
    require(receipt["repository"] == trust["repository"] and receipt["purpose"] == "core-maintenance",
            "wrong repository or purpose")
    require(type(receipt["sequence"]) is int and receipt["sequence"] == trust["next_sequence"],
            "unexpected sequence")
    require(receipt["review_id"] == trust["review_id"], "wrong independent review")
    require(receipt["key_sha256"] == actual_key, "wrong receipt key")
    issued, expires = receipt["issued_at"], receipt["expires_at"]
    require(type(issued) is int and type(expires) is int
            and issued <= now < expires <= issued + HOUR, "expired/future or excessive validity")
    actual = derive(root, trust["current_base"], candidate)
    require(canonical(receipt["transition"]) == canonical(actual), "transition identity differs")
    require(set(trust["allowed_paths"]) == {change["path"] for change in actual["changes"]},
            "unauthorized path")
    return {"status": "RESEARCH_SIGNATURE_VERIFIED_ONLY", "candidate_tree": actual["candidate_tree"],
            "next_sequence": receipt["sequence"]+1, "next_base": candidate,
            "new_manifest_sha256": actual["new_manifest_sha256"]}
