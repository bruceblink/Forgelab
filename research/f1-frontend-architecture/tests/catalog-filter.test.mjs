import test from "node:test";
import assert from "node:assert/strict";
import {readCatalog} from "../scripts/read-catalog.mjs";
import {catalogDetails, filterExperiments} from "../src/catalog-filter.ts";

const rows = await readCatalog();
const all = {query:"", topic:"", path:"", favoritesOnly:false};
const select = (filters, favorites = new Set()) => filterExperiments(rows, {...all, ...filters}, favorites);

test("catalog metadata describes only the actual registered rows", () => {
  assert.deepEqual(rows.map(row => catalogDetails(row).topic),
    ["Concurrency", "Module", "Storage", "Storage", "Module"]);
  assert.deepEqual(rows.map(row => catalogDetails(row).path),
    ["Concurrency", "Module", "Storage", "Storage", "Module"]);
  const unknown = {...rows[0], experiment:"unlisted", digest:"f".repeat(64)};
  assert.equal(catalogDetails(unknown).topic, "");
  assert.equal(catalogDetails(unknown).path, "");
  assert.deepEqual(filterExperiments([unknown], all, new Set()), [unknown]);
});

test("search trims and ignores case across title, identity, description and topic", () => {
  assert.equal(select({query:"  "}).length, rows.length);
  assert.deepEqual(select({query:" SAMPLE SUMMARY "}).map(row => row.experiment), ["go-sample-summary"]);
  assert.deepEqual(select({query:"GO-SQLDB-STAGE01"}).map(row => row.experiment), ["go-sqldb-stage01"]);
  assert.equal(select({query:"cancellation propagation"}).length, 1);
  assert.equal(select({query:"storage"}).length, 2);
  assert.equal(select({query:"no matching experiment xyz"}).length, 0);
  const split = {...rows[0], title:"Alpha", description:"Beta"};
  assert.deepEqual(filterExperiments([split], {...all, query:"Alpha Beta"}, new Set()), []);
});

test("topic, path, search and favorite filters intersect", () => {
  const favorites = new Set([rows[1].digest, rows[4].digest]);
  assert.deepEqual(select({topic:"Module", path:"Module", favoritesOnly:true}, favorites), [rows[1],rows[4]]);
  assert.deepEqual(select({topic:"Module", path:"Storage"}, favorites), []);
  assert.deepEqual(select({topic:"Module", query:"sample", favoritesOnly:true}, favorites), [rows[4]]);
  assert.deepEqual(select({topic:"Storage", favoritesOnly:true}, favorites), []);
});

test("favorites use the entire digest even when experiment names match", () => {
  const changed = {...rows[0], digest:rows[0].digest.slice(0, 63) + (rows[0].digest.endsWith("0") ? "1" : "0")};
  const favorites = new Set([rows[0].digest]);
  assert.deepEqual(filterExperiments([rows[0], changed], {...all, favoritesOnly:true}, favorites), [rows[0]]);
  favorites.delete(rows[0].digest);
  assert.deepEqual(filterExperiments([rows[0], changed], {...all, favoritesOnly:true}, favorites), []);
});
