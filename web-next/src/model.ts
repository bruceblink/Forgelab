export type Experiment = Readonly<{
  experiment: string;
  revision: string;
  digest: string;
  title: string;
  description: string;
  editableFiles: readonly string[];
  checkCount: number;
  source: Readonly<{repository: string; commit: string; tree: string; stage_tag: string}>;
}>;

export const routes = ["catalog", "home", "workspace", "evidence", "environment", "account"] as const;
export type Region = typeof routes[number];
export type Route = {region: Exclude<Region,"workspace">}
  | {region:"workspace"; experiment: Experiment | null}
  | {region:"invalid"; reason: string};

export function parseRoute(hash: string, experiments: readonly Experiment[]): Route {
  if (hash === "" || hash === "#") return {region:"catalog"};
  const actual = hash.startsWith("#") ? hash.slice(1) : hash;
  if (actual === "workspace") return {region:"workspace",experiment:null};
  if (actual !== "workspace" && routes.includes(actual as Region)) {
    return {region:actual as Exclude<Region,"workspace">};
  }
  const match = /^workspace\/([a-f0-9]{64})$/.exec(actual);
  if (!match) return {region:"invalid",reason:"Unknown route."};
  const experiment = experiments.find(row => row.digest === match[1]);
  return experiment ? {region:"workspace",experiment}
    : {region:"invalid",reason:"This experiment identity is not in the registered catalog."};
}

export function workspaceHref(row: Experiment): string {
  return "#workspace/" + row.digest;
}
export function filterCatalog(
  rows: readonly Experiment[], query: string, extraFields?: (row: Experiment) => readonly string[]
): readonly Experiment[] {
  const needle = query.trim().toLowerCase();
  return rows.filter(row => [row.title,row.description,row.experiment,row.revision,...(extraFields?.(row) ?? [])]
    .some(x => x.toLowerCase().includes(needle)));
}
