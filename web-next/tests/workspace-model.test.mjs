import test from "node:test";
import assert from "node:assert/strict";
import {catalog, workspaces} from "../../web/src/runtime/product.mjs";
import {createWorkspaceStore} from "../src/workspace-model.ts";

const editable = catalog.registry.find(binding => binding.editable_files.length);
const fixed = catalog.registry.find(binding => !binding.editable_files.length);
const digest = editable.manifest_sha256;
const makeStore = readEditor => createWorkspaceStore(workspaces.resolve, readEditor);

test("only registered identities and authorized editor paths can enter a workspace", async () => {
  const store = makeStore(async () => ({path:"other.go", source:"unexpected"}));
  assert.throws(() => store.get("0".repeat(64)), /registered/);
  await assert.rejects(store.load(fixed.manifest_sha256, "starter"), /fixed/i);
  await assert.rejects(store.load(digest, "starter"), /path/i);
  assert.throws(() => store.setSource(fixed.manifest_sha256, "code"), /fixed/i);
  assert.equal(store.get(digest).source, undefined);
});

test("drafts and terminal evidence remain isolated by complete digest", async () => {
  const store = makeStore(async (binding, name) => ({path:binding.editable_files[0], source:name}));
  await store.load(digest, "starter");
  store.setSource(digest, "my draft");
  const terminal = {digest, runId:"r1", state:"failed", cancelRequested:false};
  store.record(digest, terminal);
  assert.equal(store.get(digest).source, "my draft");
  assert.equal(store.get(fixed.manifest_sha256).source, undefined);
  assert.equal(store.get(fixed.manifest_sha256).terminal, undefined);
  assert.throws(() => store.record(fixed.manifest_sha256, terminal), /identity/i);
  await store.load(digest, "solution");
  assert.equal(store.get(digest).source, "solution");
  assert.equal(store.get(digest).terminal.state, "failed");
});

test("an editor response cannot overwrite a later edit or a newer load", async () => {
  const pending = [];
  const store = makeStore((binding, name) => new Promise(resolve => pending.push({binding,name,resolve})));
  const initial = store.load(digest, "starter");
  pending.shift().resolve({path:editable.editable_files[0],source:"starter"});
  await initial;
  const old = store.load(digest, "solution");
  store.setSource(digest, "typed while loading");
  pending.shift().resolve({path:editable.editable_files[0],source:"solution"});
  assert.equal(await old, false);
  assert.equal(store.get(digest).source, "typed while loading");
  const first = store.load(digest, "solution");
  const second = store.load(digest, "starter");
  const [a,b] = pending.splice(0);
  b.resolve({path:editable.editable_files[0],source:"new starter"});
  a.resolve({path:editable.editable_files[0],source:"old solution"});
  assert.equal(await second, true);
  assert.equal(await first, false);
  assert.equal(store.get(digest).source, "new starter");
});

test("restore initializes only an empty editable session, never replaces edits", async () => {
  const store = makeStore(async () => ({path:editable.editable_files[0], source:"starter"}));
  assert.throws(() => store.restore(fixed.manifest_sha256, "draft"), /Fixed workspace/);
  const pending = store.load(digest, "starter");
  assert.equal(store.restore(digest, "saved"), true);
  assert.equal(await pending, false);
  store.setSource(digest, "new edit");
  assert.equal(store.restore(digest, "stale"), false);
  assert.equal(store.get(digest).source, "new edit");
});
