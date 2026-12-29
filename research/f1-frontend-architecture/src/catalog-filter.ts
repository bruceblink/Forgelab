import {filterCatalog, type Experiment} from "./model.ts";

type Topic = "" | "Concurrency" | "Storage" | "Module";
type CatalogDetails = Readonly<{topic: Topic; path: Topic; icon: string}>;
export type CatalogFilters = Readonly<{
  query: string;
  topic: string;
  path: string;
  favoritesOnly: boolean;
}>;

// Display metadata from the approved prototype. Registration and permissions
// remain owned by the supplied catalog.
const details: Readonly<Record<string, CatalogDetails>> = {
  "go-errgroup-cancellation": {topic:"Concurrency", path:"Concurrency", icon:"concurrency"},
  "g3-real-module-reference": {topic:"Module", path:"Module", icon:"module"},
  "go-sqldb-stage01": {topic:"Storage", path:"Storage", icon:"storage"},
  "go-sqldb-stage05": {topic:"Storage", path:"Storage", icon:"table"},
  "go-sample-summary": {topic:"Module", path:"Module", icon:"summary"}
};
const unclassified: CatalogDetails = {topic:"", path:"", icon:"generic"};

export function catalogDetails(row: Experiment): CatalogDetails {
  return Object.hasOwn(details, row.experiment) ? details[row.experiment] : unclassified;
}

// Favorites identify a particular manifest, including when names are reused.
export function filterExperiments(
  rows: readonly Experiment[], filters: CatalogFilters, favorites: ReadonlySet<string>
): readonly Experiment[] {
  return filterCatalog(rows, filters.query, row => [catalogDetails(row).topic]).filter(row => {
    const meta = catalogDetails(row);
    return (!filters.topic || meta.topic === filters.topic)
      && (!filters.path || meta.path === filters.path)
      && (!filters.favoritesOnly || favorites.has(row.digest));
  });
}
