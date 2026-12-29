import "./catalog.css";
import {type Experiment, workspaceHref} from "./model.ts";
import {catalogDetails, filterExperiments} from "./catalog-filter.ts";

const paths: Readonly<Record<string, string>> = {
  concurrency:"M5 6h8l6 10h8M5 26h8l6-10M5 16h8M22 11l5 5-5 5",
  module:"M4 9l12-6 12 6-12 6zM4 16l12 6 12-6M4 23l12 6 12-6",
  storage:"M5 8a11 4 0 1 0 22 0 11 4 0 1 0-22 0v16a11 4 0 0 0 22 0V8M5 16a11 4 0 0 0 22 0",
  table:"M4 5h24v22H4zM4 12h24M4 19h24M12 12v15",
  summary:"M4 27h24M7 21v-6M14 21V5M21 21V9M27 21v-4",
  generic:"M5 5h22v22H5zM10 12h12M10 18h12"
};

function element<K extends keyof HTMLElementTagNameMap>(tag: K, text?: string, className?: string): HTMLElementTagNameMap[K] {
  const node = document.createElement(tag);
  if (text !== undefined) node.textContent = text;
  if (className) node.className = className;
  return node;
}

function symbol(row: Experiment): HTMLElement {
  const icon = catalogDetails(row).icon;
  const box = element("span", undefined, "catalog-symbol");
  box.dataset.icon = icon;
  const svg = document.createElementNS("http://www.w3.org/2000/svg", "svg");
  svg.setAttribute("viewBox", "0 0 32 32");
  svg.setAttribute("aria-hidden", "true");
  svg.setAttribute("fill", "none");
  svg.setAttribute("stroke", "currentColor");
  svg.setAttribute("stroke-width", "2");
  svg.setAttribute("stroke-linejoin", "round");
  svg.setAttribute("stroke-linecap", "round");
  const path = document.createElementNS("http://www.w3.org/2000/svg", "path");
  path.setAttribute("d", paths[icon] ?? paths.generic);
  svg.append(path);
  box.setAttribute("aria-hidden", "true");
  box.append(svg);
  return box;
}

function sourceDetails(row: Experiment): HTMLDetailsElement {
  const details = element("details", undefined, "catalog-source");
  details.append(element("summary", `${row.checkCount} checks · Source & scope`));
  const facts = element("dl");
  const values = [
    ["Experiment ID", row.experiment],
    ["Manifest SHA-256", row.digest],
    ["Source repository", row.source.repository],
    ["Source commit", row.source.commit],
    ["Source tree", row.source.tree],
    ["Stage tag", row.source.stage_tag || "None"],
    ["Declared editable files", row.editableFiles.join(", ") || "None (read-only)"],
    ["Cache status", "Unknown"]
  ];
  for (const [label, value] of values) facts.append(element("dt", label), element("dd", value));
  details.append(facts);
  return details;
}

function selectField(id: string, label: string, options: readonly (readonly [string, string])[]): HTMLLabelElement {
  const field = element("label", undefined, "catalog-field");
  field.htmlFor = id;
  field.append(element("span", label, "catalog-field-label"));
  const select = element("select");
  select.id = id;
  for (const [value, name] of options) {
    const option = element("option", name);
    option.value = value;
    select.append(option);
  }
  field.append(select);
  return field;
}

function card(row: Experiment, current: boolean, saved: boolean, toggle: () => void): HTMLLIElement {
  const item = element("li", undefined, "catalog-item" + (current ? " current-lab" : ""));
  const info = element("div", undefined, "catalog-info");
  const title = element("h2");
  const titleLink = element("a", row.title);
  titleLink.href = workspaceHref(row);
  title.append(titleLink);
  const badges = element("div", undefined, "catalog-badges");
  const topic = catalogDetails(row).topic;
  for (const value of [topic || "Unclassified", row.revision,
    row.editableFiles.length ? "Editable source declared" : "Fixed source · read-only"]) {
    badges.append(element("span", value, "catalog-badge"));
  }
  if (current) badges.append(element("span", "Current experiment", "catalog-badge current-badge"));
  info.append(title, element("p", row.description), badges, sourceDetails(row));
  const actions = element("div", undefined, "catalog-actions");
  const favorite = element("button", saved ? "★ Saved" : "☆ Save", "btn fav");
  favorite.type = "button";
  favorite.setAttribute("aria-label", `${saved ? "Saved" : "Save"} ${row.title}`);
  favorite.setAttribute("aria-pressed", String(saved));
  favorite.addEventListener("click", toggle);
  const open = element("a", current ? "Resume experiment →" : "Open experiment →", "btn");
  open.href = workspaceHref(row);
  open.setAttribute("aria-label", `${current ? "Resume experiment" : "Open experiment"} → ${row.title}`);
  actions.append(favorite, open);
  item.append(symbol(row), info, actions);
  return item;
}

// State lives in this instance only. No browser storage or runtime access.
export function createCatalog(experiments: readonly Experiment[]): {
  render(currentDigest?: string): HTMLElement;
  focusSearch(): void;
} {
  const favorites = new Set<string>();
  let filters = {query:"", topic:"", path:"", favoritesOnly:false};
  let search: HTMLInputElement | undefined;

  function render(currentDigest?: string): HTMLElement {
    const view = element("section", undefined, "catalog-view");
    const description = element("p",
      `${experiments.length} registered experiments. Open a workspace to run and inspect evidence locally.`, "muted catalog-description");
    const toolbar = element("div", undefined, "catalog-toolbar");
    const searchLabel = element("label", "Search experiments", "catalog-sr");
    searchLabel.htmlFor = "search";
    const input = element("input");
    input.id = "search";
    input.type = "search";
    input.placeholder = "Search by title, ID or topic";
    input.value = filters.query;
    search = input;
    const topics = selectField("topic", "Topic filter", [
      ["", "All topics"], ["Concurrency", "Concurrency"], ["Storage", "Storage"], ["Module", "Module architecture"]
    ]);
    const topic = topics.querySelector("select")!;
    topic.value = filters.topic;
    toolbar.append(searchLabel, input, topics);
    const options = element("div", undefined, "catalog-options");
    const favoriteLabel = element("label", undefined, "catalog-favorite-filter");
    const favorite = element("input");
    favorite.type = "checkbox";
    favorite.id = "favorites";
    favorite.checked = filters.favoritesOnly;
    favoriteLabel.append(favorite, document.createTextNode("Favorites"));
    const pathsField = selectField("path", "Learning path", [
      ["", "All paths"], ["Concurrency", "Cancellation"], ["Storage", "Memory KV → Table"], ["Module", "Module → Summary"]
    ]);
    const path = pathsField.querySelector("select")!;
    path.value = filters.path;
    const clear = element("button", "Clear filters", "btn");
    clear.id = "clear-filters";
    clear.type = "button";
    options.append(pathsField, favoriteLabel, clear);
    const status = element("p", undefined, "catalog-count muted");
    status.setAttribute("role", "status");
    const results = element("div", undefined, "catalog-results");

    function updateResults(): void {
      const rows = filterExperiments(experiments, filters, favorites);
      const filtered = Boolean(filters.query.trim() || filters.topic || filters.path || filters.favoritesOnly);
      clear.hidden = !filtered;
      status.classList.toggle("catalog-sr", !filtered);
      status.textContent = `${rows.length} experiment${rows.length === 1 ? "" : "s"}`;
      if (!rows.length) {
        const empty = element("div", undefined, "catalog-empty");
        empty.append(element("p", "No matching experiments."));
        results.replaceChildren(empty);
        return;
      }
      const list = element("ul", undefined, "cards");
      list.setAttribute("role", "list");
      for (const row of rows) {
        const item: HTMLLIElement = card(row, row.digest === currentDigest, favorites.has(row.digest), () => {
          if (favorites.has(row.digest)) favorites.delete(row.digest);
          else favorites.add(row.digest);
          if (filters.favoritesOnly) {
            updateResults();
            const buttons = results.querySelectorAll<HTMLButtonElement>(".fav");
            const next = buttons[Math.min(rows.indexOf(row), buttons.length - 1)];
            (next ?? favorite).focus();
          } else {
            const button = item.querySelector<HTMLButtonElement>(".fav")!;
            const saved = favorites.has(row.digest);
            button.textContent = saved ? "★ Saved" : "☆ Save";
            button.setAttribute("aria-label", `${saved ? "Saved" : "Save"} ${row.title}`);
            button.setAttribute("aria-pressed", String(saved));
          }
        });
        list.append(item);
      }
      results.replaceChildren(list);
    }

    input.addEventListener("input", () => { filters.query = input.value; updateResults(); });
    topic.addEventListener("change", () => { filters.topic = topic.value; updateResults(); });
    path.addEventListener("change", () => { filters.path = path.value; updateResults(); });
    favorite.addEventListener("change", () => { filters.favoritesOnly = favorite.checked; updateResults(); });
    clear.addEventListener("click", () => {
      filters = {query:"", topic:"", path:"", favoritesOnly:false};
      input.value = topic.value = path.value = "";
      favorite.checked = false;
      updateResults();
      input.focus();
    });
    view.append(description, toolbar, options, status, results);
    updateResults();
    return view;
  }

  return {render, focusSearch: () => search?.focus()};
}
