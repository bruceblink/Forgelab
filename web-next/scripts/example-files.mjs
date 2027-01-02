import {createHash} from "node:crypto";
import {readFile} from "node:fs/promises";
import {join} from "node:path";
import {catalog} from "../../web/src/runtime/product.mjs";
import {verifyBinding, verifyArtifact} from "../../runner/contract/validation.mjs";

async function original(root, path, sha256) {
  const bytes = await readFile(new URL("../../" + root + "/" + path, import.meta.url));
  if (createHash("sha256").update(bytes).digest("hex") !== sha256) throw Error("Source mismatch: " + path);
  return {path:"src/" + path, text:new TextDecoder("utf-8", {fatal:true}).decode(bytes)};
}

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
    let source = files.map(({path}) => ({
      path, entry:path === entry, text:decoder.decode(verified.readFile(path))
    }));
    // The runner transforms starter/main.go into a library. Browse the original
    // module rather than mixing that library and generated test mains into it.
    if (binding.experiment === "go-errgroup-cancellation") {
      const audit = JSON.parse(await readFile(new URL("../../docs/audits/g2-errgroup-input-20261209.json", import.meta.url), "utf8"));
      const root = "experiments/go-errgroup-cancellation";
      source = await Promise.all(audit.origin_files.map(async f => {
        const file = await original(root, f.path, f.sha256);
        // Only the teaching copy changes names. Never change the G2 inputs.
        file.path = file.path.replace(/^src\/(starter|solution)\/main(_test)?\.go$/, "src/$1/task_cancellation$2.go");
        return file;
      }));
    } else if (binding.experiment === "g3-real-module-reference") {
      source.push(await original("runner/contract/fixtures/real-go-module", "report/testdata/expected.txt",
        "cac911bd53569f3b509914583ceb9b75ecee11aaff242a32297e490b9f39db61"));
    }
    result[binding.manifest_sha256] = {projectName:binding.experiment, files:source};
  }
  return result;
}
