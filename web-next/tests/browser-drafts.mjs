// Run with Node 24 after installing web's locked Playwright and Chromium.
// Use an isolated origin; never open a user's profile or a product URL.
import {chromium} from "../../web/node_modules/playwright/index.mjs";
import {stripTypeScriptTypes} from "node:module";
import {readFile} from "node:fs/promises";
import assert from "node:assert/strict";
import {catalog} from "../../web/src/runtime/product.mjs";

const source = stripTypeScriptTypes(await readFile(new URL("../src/drafts.ts", import.meta.url), "utf8"));
const browser = await chromium.launch({headless:true});
try {
  const page = await browser.newPage();
  await page.route("**/*", async route => {
    const url = new URL(route.request().url());
    if (url.origin !== "https://draft.invalid") return route.abort();
    if (url.pathname === "/") return route.fulfill({contentType:"text/html",body:"<!doctype html>"});
    if (url.pathname === "/drafts.js") return route.fulfill({contentType:"text/javascript",body:source});
    if (!/^\/(web\/src\/runtime\/workspace-selection\.mjs|runner\/contract\/(validation\.mjs|schema\/[a-z.-]+\.json))$/.test(url.pathname)) return route.abort();
    return route.fulfill({body:await readFile(new URL("../.." + url.pathname, import.meta.url)),
      contentType:url.pathname.endsWith(".json") ? "application/json" : "text/javascript"});
  });
  await page.goto("https://draft.invalid");
  const setup = async () => page.evaluate(async entries => {
    const {createWorkspaceSelection} = await import("/web/src/runtime/workspace-selection.mjs");
    const {draftStorage} = await import("/drafts.js");
    const selection = createWorkspaceSelection(entries);
    const digest = selection.defaultBinding.manifest_sha256;
    window.store = draftStorage(selection, digest);
    window.fixed = draftStorage(selection, entries.find(e => !e.editable_files.length).manifest_sha256);
    window.oldKey = selection.keysFor(selection.defaultBinding).pending;
  }, catalog.registry);
  await setup();
  await page.evaluate(() => localStorage.setItem(oldKey, "legacy"));
  assert.equal(await page.evaluate(() => store.read()), null);
  assert.equal(await page.evaluate(() => store.save("first", 0)), 1);
  await page.reload();
  await setup();
  assert.deepEqual(await page.evaluate(() => store.read()), {source:"first",version:1});
  await assert.rejects(page.evaluate(() => fixed.save("bad", 0)), /Fixed workspace/);
  await assert.rejects(page.evaluate(() => store.save("stale", 0)), /conflict/);
  await assert.rejects(page.evaluate(async () => {
    const put = IDBObjectStore.prototype.put;
    IDBObjectStore.prototype.put = function(...args) {
      const request = put.apply(this, args);
      request.onsuccess = () => this.transaction.abort();
      return request;
    };
    try { await store.save("retry", 1); } finally { IDBObjectStore.prototype.put = put; }
  }), /abort/i);
  assert.deepEqual(await page.evaluate(() => store.read()), {source:"first",version:1});
  assert.equal(await page.evaluate(() => store.save("retry", 1)), 2);
  assert.equal(await page.evaluate(() => localStorage.getItem(oldKey)), "legacy");
  console.log("Chromium", browser.version(), "draft persistence, stale write, abort, retry and isolation passed");
} finally {
  await browser.close();
}
