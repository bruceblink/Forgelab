import {readFile, writeFile} from "node:fs/promises";
import {pathToFileURL} from "node:url";
import {catalog, workspaces} from "../../../web/src/runtime/product.mjs";
import {projectCatalog} from "./catalog-projection.mjs";

export async function readCatalog() {
  const {entries} = JSON.parse(await readFile(new URL("../../../experiments/product-registry.json", import.meta.url), "utf8"));
  return projectCatalog(catalog.registry, workspaces, entries);
}
if (process.argv[1] && import.meta.url === pathToFileURL(process.argv[1]).href) {
  const rows = await readCatalog();
  await writeFile(new URL("../src/catalog.generated.json", import.meta.url), JSON.stringify(rows, null, 2) + "\n");
  console.log(`Projected ${rows.length} registered experiments from existing product wiring (presentation only).`);
}
