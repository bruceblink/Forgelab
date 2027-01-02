import {readFile} from "node:fs/promises";
import {join} from "node:path";
import {catalog} from "../../web/src/runtime/product.mjs";
import {verifyBinding, verifyArtifact} from "../../runner/contract/validation.mjs";

// Project only the registered module's source files. No dependency archives,
// unrelated build recipes, private drafts or additional runtime fetches.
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
    if (!files.some(f => f.path === "src/go.mod") || files.some(f => !f.path.startsWith("src/")) || binding.editable_files.some(path => !files.some(f => f.path === path))) {
      throw Error("Incomplete example: " + binding.experiment);
    }
    const entry = candidate.manifest.packages.find(p => p.import_path === binding.targets.at(-1))?.go_files[0];
    const mains = candidate.manifest.test_targets.map(target => {
      const unit = candidate.manifest.compile_units.find(u => u.id === target.main_unit);
      if (unit?.kind !== "testmain" || unit.files.length !== 1) throw Error("Missing test entry");
      const path = unit.files[0];
      const text = decoder.decode(verified.readFile(path));
      if (!/^func main\(\) \{/m.test(text)) throw Error("Missing generated main function");
      const pkg = candidate.manifest.packages.find(p => p.import_path === target.package);
      return {path, text, dir:pkg.dir};
    });
    result[binding.manifest_sha256] = {projectName:binding.experiment, mains, files:files.map(({path}) => ({
      path, entry:path === entry, text:decoder.decode(verified.readFile(path))
    }))};
  }
  return result;
}
