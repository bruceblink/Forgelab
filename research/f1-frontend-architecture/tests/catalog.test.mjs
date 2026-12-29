import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {catalog,workspaces} from "../../../web/src/runtime/product.mjs";
import {projectCatalog} from "../scripts/catalog-projection.mjs";
import {readCatalog} from "../scripts/read-catalog.mjs";
import {parseRoute,workspaceHref,filterCatalog} from "../src/model.ts";

const rows = await readCatalog();
const {entries} = JSON.parse(await readFile(new URL("../../../experiments/product-registry.json",import.meta.url),"utf8"));
test("all five actual registered experiments are projected, with exact digests and edit scope",()=>{
  assert.equal(rows.length,5);
  for (const row of rows) {
    const b = workspaces.resolve(row.digest);
    assert.equal(row.experiment,b.experiment);
    assert.equal(row.revision,b.revision);
    assert.deepEqual(row.editableFiles,b.editable_files);
    assert.equal(row.checkCount,b.checks.length);
    assert.equal(row.source.commit,b.source.commit);
  }
  assert.deepEqual(rows.flatMap(r=>r.editableFiles),["src/taskgroup/run.go"]);
});
test("projection refuses missing or duplicated source declaration",()=>{
  assert.throws(()=>projectCatalog(catalog.registry,workspaces,entries.slice(1)),/count/);
  assert.throws(()=>projectCatalog(catalog.registry,workspaces,[...entries.slice(1),entries[1]]),/Duplicate/);
});
test("projection refuses provenance and edit scope drift",()=>{
  const changed = structuredClone(entries);
  changed[0].source.commit = "a".repeat(40);
  assert.throws(()=>projectCatalog(catalog.registry,workspaces,changed),/provenance/);
  const edits = structuredClone(entries); edits[1].editable_files = ["other.go"];
  assert.throws(()=>projectCatalog(catalog.registry,workspaces,edits),/edit scope/);
});
test("projection refuses spoofed digest and does not expose capabilities",()=>{
  const bindings = [...catalog.registry]; bindings[0] = {...bindings[0],manifest_sha256:bindings[1].manifest_sha256};
  assert.throws(()=>projectCatalog(bindings,workspaces,entries),/identity/);
  assert.ok(rows.every(r=>Object.keys(r).sort().join(",")==="checkCount,description,digest,editableFiles,experiment,revision,source,title"));
});
test("catalog is default; other five areas require known routing shape",()=>{
  assert.deepEqual(parseRoute("",rows),{region:"catalog"});
  assert.deepEqual(parseRoute("#",rows),{region:"catalog"});
  for (const region of ["home","catalog","evidence","environment","account"]) assert.equal(parseRoute("#"+region,rows).region,region);
  assert.deepEqual(parseRoute("#workspace",rows),{region:"workspace",experiment:null});
});
test("all real digest routes resolve without identity substitution",()=>{
  for (const row of rows) assert.deepEqual(parseRoute(workspaceHref(row),rows),{region:"workspace",experiment:row});
});
test("unknown, forged and non-canonical routes fail closed",()=>{
  for (const hash of ["#admin","#workspace/"+"0".repeat(64),"#workspace/"+rows[0].digest.toUpperCase(),"#home/"+rows[0].digest,"#https://example.org","#workspace/"+rows[0].digest+"/extra"]) {
    assert.equal(parseRoute(hash,rows).region,"invalid",hash);
  }
});
test("search is case insensitive and returns no fake matches",()=>{
  assert.equal(filterCatalog(rows,"  ").length,5);
  assert.deepEqual(filterCatalog(rows,"SAMPLE SUMMARY").map(r=>r.experiment),["go-sample-summary"]);
  assert.equal(filterCatalog(rows,"not a known experiment").length,0);
});
