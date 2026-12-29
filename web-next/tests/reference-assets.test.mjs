import test from "node:test";
import assert from "node:assert/strict";
import {selectReferenceAssets, referenceDirectory} from "../scripts/reference-assets.mjs";

test("reference directory must be explicitly supplied as an absolute path", () => {
  assert.throws(() => referenceDirectory({}), /FORGELAB_REFERENCE_DIST/);
  assert.throws(() => referenceDirectory({FORGELAB_REFERENCE_DIST:"web/dist"}), /absolute/);
  assert.equal(referenceDirectory({FORGELAB_REFERENCE_DIST:"/tmp/reference"}), "/tmp/reference");
});

test("only reviewed runtime and license resources are selected", () => {
  const paths = ["index.html", "assets/worker-v2-abc.js", "assets/main-abc.js",
    "assets/main-abc.css", "sw.js", "vendor/unkernel/web.mjs", "runner-v2/a/manifest.json",
    "runner-notices/GO-LICENSE", "opensource.txt", "_headers", "THIRD-PARTY-BROWSER.md",
    "forge-mountain-banner.png", "vendor/other/file", "extra.txt"];
  assert.deepEqual(selectReferenceAssets(paths.map(path => ({path}))).map(f => f.path), [
    "vendor/unkernel/web.mjs", "runner-v2/a/manifest.json", "runner-notices/GO-LICENSE",
    "opensource.txt", "_headers", "THIRD-PARTY-BROWSER.md"
  ]);
});
