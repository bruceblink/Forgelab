import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {catalog,workspaces} from "../../../web/src/runtime/product.mjs";
import {readWorkspace} from "../src/storage.ts";

const bindings = catalog.registry;
const editable = workspaces.defaultBinding;
const activity = i => ({time: `time-${i}`, title: `title-${i}`, detail: `detail-${i}`});
const run = (binding, i = 0) => ({contract_version: 2, run_id: `run-${i}`,
  experiment: binding.experiment, revision: binding.revision, state: "failed", message: "stored",
  result: {manifest_sha256: binding.manifest_sha256}});
const draft = (binding, source = "saved") => ({schema_version: 2, experiment: binding.experiment,
  revision: binding.revision, manifest_sha256: binding.manifest_sha256,
  edit: binding.editable_files.length ? {path: binding.editable_files[0], source} : null,
  activities: [activity(0)], history: [run(binding)]});

// A read-only synthetic store. Any unexpected key fails the test through the recorded calls.
function store(primary = new Map(), local = new Map()) {
  const calls = [];
  return {calls,
    async readPrimary(key) { calls.push(["primary", key]); return primary.get(key); },
    async readLocal(key) { calls.push(["local", key]); return local.get(key) ?? null; }};
}
const read = (binding, source) => readWorkspace(binding.manifest_sha256, workspaces, source);

test("all five real bindings read only their own v2 keys and authorized edit scope", async () => {
  assert.equal(bindings.length, 5);
  for (const binding of bindings) {
    const keys = workspaces.keysFor(binding), saved = draft(binding);
    const source = store(new Map([[keys.primary, saved]]));
    const result = await read(binding, source);
    assert.equal(result.origin, "primary");
    assert.deepEqual(result.draft.edit, saved.edit);
    assert.deepEqual(result.activities, saved.activities);
    assert.deepEqual(result.history, saved.history);
    assert.equal(result.historyTrust, "display-only");
    assert.equal(result.reads.primary, "present");
    assert.deepEqual(source.calls.filter(([kind]) => kind === "primary").map(([, key]) => key),
      binding === editable ? [keys.primary, "source", "activities"] : [keys.primary]);
    assert.deepEqual(source.calls.filter(([kind]) => kind === "local").map(([, key]) => key),
      [keys.pending, keys.fallback]);
    assert.equal(result.reads.legacyLocalActivities, "not-read");
    assert.deepEqual(saved, draft(binding));
  }
});

test("pending outranks primary and fallback; old records remain available without mutation", async () => {
  const keys = workspaces.keysFor(editable);
  const primary = draft(editable, "primary"), pending = draft(editable, "pending"), fallback = draft(editable, "old");
  const source = store(new Map([[keys.primary, primary], ["source", "old source"], ["activities", [activity(7)]]]),
    new Map([[keys.pending, JSON.stringify(pending)], [keys.fallback, JSON.stringify(fallback)]]));
  const result = await read(editable, source);
  assert.equal(result.origin, "pending");
  assert.equal(result.draft.edit.source, "pending");
  assert.deepEqual(result.historical.find(row => row.origin === "primary-before-recovery").value, primary);
  assert.deepEqual(result.historical.find(row => row.origin === "previous-fallback").value, fallback);
  assert.deepEqual(result.historical.find(row => row.origin === "legacy-source").value, "old source");
  assert.deepEqual(primary, draft(editable, "primary"));
});

test("valid primary outranks unordered fallback; fallback recovers only without a valid primary or pending", async () => {
  const keys = workspaces.keysFor(editable), fallback = draft(editable, "fallback");
  const local = new Map([[keys.fallback, JSON.stringify(fallback)], [keys.pending, JSON.stringify({...draft(editable), revision: "other"})]]);
  const first = await read(editable, store(new Map([[keys.primary, draft(editable, "primary")]]), local));
  assert.equal(first.origin, "primary");
  assert.equal(first.historical.find(row => row.origin === "unrecognized-pending").value.revision, "other");
  const broken = {...draft(editable), manifest_sha256: "0".repeat(64)};
  const second = await read(editable, store(new Map([[keys.primary, broken]]), local));
  assert.equal(second.origin, "fallback");
  assert.deepEqual(second.historical.find(row => row.origin === "unrecognized-workspace").value, broken);
});

test("unavailable, missing, malformed, legacy and unvisited data are distinguishable", async () => {
  const keys = workspaces.keysFor(editable);
  const source = store(new Map(), new Map([[keys.pending, "{bad"], [keys.fallback, JSON.stringify({schema_version: 1})],
    ["forgelab.activities", JSON.stringify([activity(9)])]]));
  source.readPrimary = async () => { throw Error("unavailable"); };
  const result = await read(editable, source);
  assert.equal(result.origin, null);
  assert.equal(result.reads.primary, "unavailable");
  assert.equal(result.reads.pending, "invalid");
  assert.equal(result.reads.fallback, "present");
  assert.equal(result.reads.legacySource, "not-read");
  assert.equal(result.reads.legacyLocalActivities, "present");
  assert.equal(result.historical.find(row => row.origin === "invalid-pending").value, "{bad");
  assert.deepEqual(result.historical.find(row => row.origin === "unrecognized-fallback").value, {schema_version: 1});
  const empty = await read(bindings[1], store());
  assert.equal(empty.reads.primary, "missing");
  assert.equal(empty.reads.legacySource, "not-read");
});

test("cross-experiment, revision, digest and edit scope mismatches never become drafts", async () => {
  for (const binding of bindings) {
    const keys = workspaces.keysFor(binding), saved = draft(binding);
    for (const bad of [{...saved, experiment: "other"}, {...saved, revision: "v0"},
      {...saved, manifest_sha256: "0".repeat(64)}, {...saved, schema_version: 1},
      {...saved, edit: {path: "src/other.go", source: "malicious"}},
      {...saved, activities: null}, {...saved, history: null}]) {
      const result = await read(binding, store(new Map([[keys.primary, bad]])));
      assert.equal(result.origin, null);
      assert.equal(result.draft, null);
      assert.deepEqual(result.historical.find(row => row.origin === "unrecognized-workspace").value, bad);
    }
  }
  const keys = workspaces.keysFor(editable);
  for (const source of ["x".repeat(65537), "\ud800"]) {
    const result = await read(editable, store(new Map([[keys.primary, draft(editable, source)]])));
    assert.equal(result.origin, null);
  }
  const fixed = bindings.find(b => !b.editable_files.length), fixedKeys = workspaces.keysFor(fixed);
  const result = await read(fixed, store(new Map([[fixedKeys.primary, {...draft(fixed), edit: {path: "src/taskgroup/run.go", source: "x"}}]])));
  assert.equal(result.origin, null);
});

test("activities and stored history are bounded, identity-filtered and never verified", async () => {
  const keys = workspaces.keysFor(editable), saved = draft(editable);
  saved.activities = [null, {}, ...Array.from({length: 60}, (_, i) => activity(i))];
  saved.history = [{...run(editable), revision: "other"}, {...run(editable), result: {manifest_sha256: "0".repeat(64)}},
    {...run(editable), state: "running"}, ...Array.from({length: 15}, (_, i) => run(editable, i))];
  const result = await read(editable, store(new Map([[keys.primary, saved]])));
  assert.equal(result.activities.length, 50);
  assert.equal(result.history.length, 10);
  assert.equal(result.history[0].run_id, "run-0");
  assert.equal(result.historyTrust, "display-only");
  assert.equal(result.historical.find(row => row.origin === "unrecognized-history").value.length, 3);
  assert.equal(saved.history.length, 18);
  assert.equal(saved.activities.length, 62);
});

test("unknown identities fail before storage access and failed local reads do not hide valid primary", async () => {
  const source = store();
  await assert.rejects(readWorkspace("0".repeat(64), workspaces, source), /registered/);
  assert.deepEqual(source.calls, []);
  const keys = workspaces.keysFor(editable);
  const partial = store(new Map([[keys.primary, draft(editable)]]));
  partial.readLocal = async () => { throw Error("blocked"); };
  const result = await read(editable, partial);
  assert.equal(result.origin, "primary");
  assert.equal(result.reads.pending, "unavailable");
  assert.equal(result.reads.fallback, "unavailable");
});

test("real archived terminal runs remain display-only and early failures need no manifest", async () => {
  const audit = JSON.parse(await readFile(new URL("../../../docs/audits/g5-errgroup-learning-loop-20261211.json", import.meta.url), "utf8"));
  const keys = workspaces.keysFor(editable), saved = draft(editable);
  saved.history = audit.observed.runs;
  const earlyFailure = {contract_version: 2, run_id: "early", experiment: editable.experiment,
    revision: editable.revision, state: "failed", message: "REQUEST_SCHEMA", error: {reason: "request_error", error_code: "REQUEST_SCHEMA"}};
  const beforeManifest = {...earlyFailure, run_id: "before-manifest", result: {reason: "manifest_error"}};
  delete beforeManifest.error;
  saved.history.push(earlyFailure, beforeManifest);
  const result = await read(editable, store(new Map([[keys.primary, saved]])));
  assert.deepEqual(result.history, saved.history);
  assert.equal(result.historyTrust, "display-only");
  assert.equal(result.historical.some(row => row.origin === "unrecognized-history"), false);
});

test("missing or incompatible run identity and missing success results are unrecognized", async () => {
  const keys = workspaces.keysFor(editable), saved = draft(editable), valid = run(editable);
  const invalid = [{...valid, run_id: undefined}, {...valid, run_id: "  "}, {...valid, contract_version: 1},
    {...valid, contract_version: undefined}, {...valid, state: "succeeded", result: undefined},
    {...valid, state: "succeeded", result: null}, {...valid, state: "succeeded", result: {}},
    {...valid, state: "succeeded", result: {manifest_sha256: editable.manifest_sha256}},
    {...valid, state: "succeeded", result: {manifest_sha256: "0".repeat(64)}}];
  saved.history = [...invalid, valid];
  const result = await read(editable, store(new Map([[keys.primary, saved]])));
  assert.deepEqual(result.history, [valid]);
  assert.deepEqual(result.historical.find(row => row.origin === "unrecognized-history").value, invalid);
});

test("collection stops when activity and both history limits have been reached", async () => {
  const keys = workspaces.keysFor(editable), saved = draft(editable);
  saved.activities = Array.from({length: 51}, (_, i) => activity(i));
  saved.history = Array.from({length: 21}, (_, i) => i % 2 ? run(editable, i) : null);
  // A read beyond the required items would expose an unbounded traversal.
  Object.defineProperty(saved.activities, 50, {get() { throw Error("extra activity read"); }});
  Object.defineProperty(saved.history, 20, {get() { throw Error("extra history read"); }});
  const result = await read(editable, store(new Map([[keys.primary, saved]])));
  assert.equal(result.activities.length, 50);
  assert.equal(result.history.length, 10);
  assert.equal(result.historical.find(row => row.origin === "unrecognized-history").value.length, 10);
});
