import {build} from "vite";
import {exampleFiles} from "./example-files.mjs";
import {spawnSync} from "node:child_process";
import {lstat, realpath} from "node:fs/promises";
import {isAbsolute, relative, resolve, sep} from "node:path";
import {fileURLToPath} from "node:url";
import {verifyStaticSite} from "../../scripts/verify-static-site.mjs";
import {copyReferenceAssets, referenceDirectory} from "./reference-assets.mjs";

const root = fileURLToPath(new URL("../", import.meta.url));
const output = resolve(root, "dist");

function contains(parent, child) {
  const path = relative(parent, child);
  return path === "" || (!isAbsolute(path) && path !== ".." && !path.startsWith(".." + sep));
}

function run(command, args) {
  const result = spawnSync(command, args, {cwd:root, stdio:"inherit", env:process.env});
  if (result.error) throw result.error;
  if (result.status !== 0) throw Error(command + " failed with status " + result.status);
}

// Validate the reference before Vite can replace the candidate output.
const reference = await realpath(referenceDirectory());
const outputStat = await lstat(output).catch(error => {
  if (error.code !== "ENOENT") throw error;
  return null;
});
if (outputStat?.isSymbolicLink()) throw Error("Candidate output must not be a symlink");
const outputPath = outputStat ? await realpath(output) : resolve(await realpath(root), "dist");
if (contains(reference, outputPath) || contains(outputPath, reference)) {
  throw Error("Reference and candidate output must be separate directories");
}
const inventory = await verifyStaticSite(reference);
console.log("Verified reference static site:", inventory.file_count, "files");
run(process.execPath, ["scripts/read-catalog.mjs"]);
run("pnpm", ["exec", "tsc", "--noEmit"]);
await build({root, define:{__EXAMPLE_FILES__:JSON.stringify(await exampleFiles(reference))}});
await copyReferenceAssets(reference, output, inventory.files);
const candidate = await verifyStaticSite(output);
console.log("Verified candidate static site:", candidate.file_count, "files;", candidate.worker);
