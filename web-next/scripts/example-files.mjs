import {readFile} from "node:fs/promises";
import {join} from "node:path";
import {catalog} from "../../web/src/runtime/product.mjs";
import {verifyBinding, verifyArtifact} from "../../runner/contract/validation.mjs";

// Project only the registered module's source files. No dependency archives,
// generated build recipes, private drafts or additional runtime fetches.
export async function exampleFiles(reference) {
  const result = {};
  const decoder = new TextDecoder("utf-8", {fatal:true, ignoreBOM:true});
  for (const binding of catalog.registry) {
    const dir = join(reference, "runner-v2", binding.manifest_sha256);
    const candidate = await verifyBinding(new Uint8Array(await readFile(join(dir, "manifest.json"))), binding);
    const chunks = [];
    for (const {index} of candidate.manifest.artifact.chunks) {
      const name = "part-" + String(index).padStart(2, "0") + ".bin";
      chunks.push({index, data:new Uint8Array(await readFile(join(dir, name)))});
    }
    const verified = await verifyArtifact(candidate, chunks);
    const files = verified.files.filter(f => f.role === "source");
    if (!files.length || binding.editable_files.some(path => !files.some(f => f.path === path))) {
      throw Error("Incomplete example: " + binding.experiment);
    }
    const entry = candidate.manifest.packages.find(p => p.import_path === binding.targets.at(-1))?.go_files[0];
    result[binding.manifest_sha256] = files.map(({path}) => ({
      path, entry:path === entry, text:decoder.decode(verified.readFile(path))
    }));
  }
  return result;
}
