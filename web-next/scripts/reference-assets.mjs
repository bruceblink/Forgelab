import {createHash} from "node:crypto";
import {mkdir, readFile, writeFile} from "node:fs/promises";
import {dirname, isAbsolute, join, resolve} from "node:path";

const rootFiles = new Set(["opensource.txt", "_headers", "THIRD-PARTY-BROWSER.md"]);
const resourcePrefixes = ["vendor/unkernel/", "runner-v2/", "runner-notices/"];

/** Require an explicit reference so a stale production directory is never selected implicitly. */
export function referenceDirectory(env = process.env) {
  const directory = env.FORGELAB_REFERENCE_DIST;
  if (!directory) throw Error("FORGELAB_REFERENCE_DIST must point to a verified reference dist");
  if (!isAbsolute(directory)) throw Error("FORGELAB_REFERENCE_DIST must be absolute");
  return resolve(directory);
}

/** Select only resources from the verified inventory. Entry points are rebuilt by Vite. */
export function selectReferenceAssets(files) {
  return files.filter(({path}) => rootFiles.has(path) || resourcePrefixes.some(prefix => path.startsWith(prefix)));
}

/** Copy verified bytes without overwriting build outputs. Fail if the reference changed. */
export async function copyReferenceAssets(reference, destination, files) {
  for (const file of selectReferenceAssets(files)) {
    const bytes = await readFile(join(reference, file.path));
    const hash = createHash("sha256").update(bytes).digest("hex");
    if (bytes.length !== file.size || hash !== file.sha256) throw Error("Reference asset changed: " + file.path);
    const target = join(destination, file.path);
    await mkdir(dirname(target), {recursive:true});
    await writeFile(target, bytes, {flag:"wx"});
  }
}
