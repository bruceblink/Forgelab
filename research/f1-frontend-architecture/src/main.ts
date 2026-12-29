import "./style.css";
import tokens from "../../f0-frontend-prototype-v8-1/tokens.json";
import raw from "./catalog.generated.json";
import {createCatalog} from "./catalog.ts";
import {parseRoute, workspaceHref, type Experiment, type Region} from "./model.ts";

const experiments: readonly Experiment[] = raw;
const catalog = createCatalog(experiments);
const content = document.querySelector<HTMLElement>("#content")!;
const theme = document.querySelector<HTMLSelectElement>("#theme")!;
const system = matchMedia("(prefers-color-scheme: dark)");
const settingsToggle = document.querySelector<HTMLButtonElement>("#settings-toggle")!;
const settingsPanel = document.querySelector<HTMLElement>("#settings-panel")!;
const settings = settingsToggle.parentElement!;
const workspaceNav = document.querySelector<HTMLAnchorElement>('[data-area="workspace"]')!;
let selected: Experiment | undefined;

const labels: Record<Region, string> = {
  catalog: "Experiment Catalog",
  home: "Workspace Home",
  workspace: "Experiment Workspace",
  evidence: "Runs & Evidence",
  environment: "Environment & System",
  account: "Account & Access"
};

function element<K extends keyof HTMLElementTagNameMap>(tag: K, text?: string): HTMLElementTagNameMap[K] {
  const result = document.createElement(tag);
  if (text !== undefined) result.textContent = text;
  return result;
}

function link(text: string, href: string, className = "btn"): HTMLAnchorElement {
  const a = element("a", text);
  a.href = href;
  a.className = className;
  return a;
}

function heading(title: string, context: string): void {
  const eyebrow = element("p", context);
  eyebrow.className = "eyebrow";
  const h = element("h1", title);
  h.tabIndex = -1;
  content.append(eyebrow, h);
  document.title = title + " · ForgeLab";
}

function panel(title: string, description: string): HTMLElement {
  const section = element("section");
  section.className = "info-panel";
  section.append(element("h2", title), element("p", description));
  return section;
}

function renderWorkspaceList(): void {
  heading(labels.workspace, "ForgeLab / Local research");
  content.append(element("p", "Select a registered experiment to inspect."));
  const list = element("ul");
  list.className = "workspace-list";
  for (const row of experiments) {
    const item = element("li");
    const title = element("h2");
    title.append(link(row.title, workspaceHref(row), "workspace-link"));
    const revision = element("p", row.experiment + " / " + row.revision);
    revision.className = "muted data";
    item.append(title, revision);
    list.append(item);
  }
  content.append(list);
}

function renderWorkspace(row: Experiment): void {
  heading(row.title, "Experiment workspace / Source inspection");
  content.append(element("p", row.description));
  const section = element("section");
  section.className = "info-panel source-details";
  section.append(element("h2", "Registered source"));
  const dl = element("dl");
  for (const [name, value] of [
    ["Experiment", row.experiment], ["Revision", row.revision], ["Manifest SHA-256", row.digest],
    ["Source repository", row.source.repository], ["Source commit", row.source.commit],
    ["Source tree", row.source.tree], ["Registered checks", String(row.checkCount)],
    ["Declared editable files", row.editableFiles.join(", ") || "None (read-only)"]
  ]) {
    dl.append(element("dt", name), element("dd", value));
  }
  section.append(dl);
  const notice = element("p", "Source editor, Run, Stop, reset and history are not connected in this candidate. No action can start a Guest.");
  notice.className = "notice";
  content.append(section, notice, link("Back to catalog", "#catalog"));
}

function renderHome(): void {
  heading(labels.home, "ForgeLab / Local research");
  const section = panel("Continue research", "This candidate has not read local progress or saved drafts.");
  const actions = element("div");
  actions.className = "action-row";
  if (selected) actions.append(link("Resume " + selected.title, workspaceHref(selected), "btn primary"));
  actions.append(link("Browse experiment catalog", "#catalog", selected ? "btn" : "btn primary"));
  section.append(actions);
  content.append(section);
}

function renderUnavailable(region: "evidence" | "environment" | "account"): void {
  const messages = {
    evidence: ["Run history", "No run evidence has been read or generated."],
    environment: ["Readiness checks", "Environment readiness and offline cache have not been measured."],
    account: ["Identity and permissions", "No identity provider or entitlement has been queried. Administrator actions are unavailable."]
  };
  heading(labels[region], "ForgeLab / Local research");
  const [title, message] = messages[region];
  const section = panel(title, message);
  section.append(link("Open experiment catalog", "#catalog"));
  content.append(section);
}

function render(): void {
  const route = parseRoute(location.hash, experiments);
  if (route.region === "workspace" && route.experiment) selected = route.experiment;
  workspaceNav.href = selected ? workspaceHref(selected) : "#workspace";
  workspaceNav.textContent = selected ? "Current lab" : "Choose lab";
  workspaceNav.setAttribute("aria-label", selected ? "Current lab — Experiment Workspace" : "Choose lab — Experiment Workspace");
  document.body.dataset.region = route.region;
  content.replaceChildren();
  for (const a of document.querySelectorAll<HTMLAnchorElement>("[data-area]")) {
    if (a.dataset.area === route.region) a.setAttribute("aria-current", "page");
    else a.removeAttribute("aria-current");
  }
  if (route.region === "catalog") {
    heading(labels.catalog, "ForgeLab / Local research");
    content.append(catalog.render(selected?.digest));
  } else if (route.region === "workspace") {
    if (route.experiment) renderWorkspace(route.experiment);
    else renderWorkspaceList();
  } else if (route.region === "invalid") {
    heading("Choose an experiment", "ForgeLab / Route unavailable");
    content.append(element("p", route.reason), link("Return to catalog", "#catalog"));
  } else if (route.region === "home") renderHome();
  else renderUnavailable(route.region);
}

function applyTheme(): void {
  const name = theme.value === "system" ? (system.matches ? "dark" : "light") : theme.value === "dark" ? "dark" : "light";
  for (const [key, value] of Object.entries(tokens.themes[name])) {
    document.documentElement.style.setProperty("--" + key, value);
  }
  document.documentElement.style.colorScheme = name;
  document.documentElement.dataset.theme = name;
}

function setSettingsOpen(open: boolean): void {
  settingsToggle.setAttribute("aria-expanded", String(open));
  settingsPanel.hidden = !open;
}

theme.addEventListener("change", applyTheme);
system.addEventListener("change", applyTheme);
settingsToggle.addEventListener("click", () => setSettingsOpen(settingsPanel.hidden));
settings.addEventListener("focusout", event => {
  if (!(event.relatedTarget instanceof Node) || !settings.contains(event.relatedTarget)) setSettingsOpen(false);
});
document.addEventListener("click", event => {
  if (!(event.target instanceof Node)) return;
  if (!settingsToggle.contains(event.target) && !settingsPanel.contains(event.target)) setSettingsOpen(false);
  if (settingsPanel.contains(event.target) && event.target instanceof Element && event.target.closest("a")) {
    setSettingsOpen(false);
  }
  if (!(event.target instanceof Element) || event.ctrlKey || event.metaKey || event.shiftKey || event.altKey) return;
  const anchor = event.target.closest<HTMLAnchorElement>("a[href^='#']");
  if (anchor && anchor.hash === location.hash && anchor.hash !== "#content") {
    event.preventDefault();
    content.querySelector("h1")?.focus();
  }
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && !settingsPanel.hidden) {
    setSettingsOpen(false);
    settingsToggle.focus();
  }
  if ((event.ctrlKey || event.metaKey) && event.key.toLowerCase() === "k") {
    event.preventDefault();
    setSettingsOpen(false);
    if (parseRoute(location.hash, experiments).region === "catalog") catalog.focusSearch();
    else {
      window.addEventListener("hashchange", () => catalog.focusSearch(), {once: true});
      location.hash = "catalog";
    }
  }
});
window.addEventListener("hashchange", () => {
  setSettingsOpen(false);
  render();
  content.querySelector("h1")?.focus();
});
document.querySelector("#skip")!.addEventListener("click", event => {
  event.preventDefault();
  content.querySelector("h1")?.focus();
});
applyTheme();
render();
