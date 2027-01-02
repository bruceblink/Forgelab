/// <reference types="vite/client" />
import {createSession} from "./session.ts";
import {createKeylo} from "./keylo.ts";
import {mountAccount} from "./account.ts";
import "./style.css";
import tokens from "./tokens.json";
import raw from "./catalog.generated.json";
import {createCatalog} from "./catalog.ts";
import {parseRoute, workspaceHref, type Experiment, type Region} from "./model.ts";
import {createWorkspaceView} from "./workspace-view.ts";

const identity = import.meta.env.VITE_KEYLO_SESSION === "pages"
  ? createSession(import.meta.env.VITE_KEYLO_ISSUER)
  : createKeylo(import.meta.env.VITE_KEYLO_ISSUER, import.meta.env.VITE_KEYLO_CLIENT_ID);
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
let acceptedHash = location.hash;
let lastPage = "#home";
const returnKey = "forgelab.login.destination";

function destination(hash: string): string {
  if (!hash) return "#catalog";
  const route = parseRoute(hash, experiments);
  if (!hash.startsWith("#") || route.region === "invalid" || route.region === "account") return "#home";
  return hash;
}

// This is only a tab-local navigation hint, never an authorization input.
function takeDestination(): string {
  try {
    const raw = sessionStorage.getItem(returnKey);
    sessionStorage.removeItem(returnKey);
    if (raw) {
      const entry = JSON.parse(raw);
      const age = Date.now() - entry.at;
      if (typeof entry.hash === "string" && age >= 0 && age < 600_000) return destination(entry.hash);
    }
  } catch { /* A blocked or malformed store must not break sign-in. */ }
  return "#home";
}
const workspace = createWorkspaceView(digest => { location.hash = "workspace/" + digest; });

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
  document.title = row.title + " · ForgeLab";
  content.append(workspace.mount(row));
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

let disposeAccount: (() => void) | undefined;
function renderAccount(): void {
  heading(labels.account, "ForgeLab / Account");
  const section = panel("Identity and permissions", "Public labs run locally. Signing in does not upload your drafts.");
  content.append(section);
  disposeAccount = mountAccount(section, {...identity, async login() {
    try { sessionStorage.setItem(returnKey, JSON.stringify({hash:lastPage, at:Date.now()})); }
    catch { /* Pages login can still succeed without tab storage. */ }
    await identity.login();
  }});
}

function renderUnavailable(region: "evidence" | "environment"): void {
  const messages = {
    evidence: ["Run history", "Open the corresponding workspace to view its latest run. Saved history is not connected in this candidate."],
    environment: ["Readiness checks", "Environment readiness and offline cache have not been measured."],
  };
  heading(labels[region], "ForgeLab / Local research");
  const [title, message] = messages[region];
  const section = panel(title, message);
  section.append(link("Open experiment catalog", "#catalog"));
  content.append(section);
}

function render(): void {
  disposeAccount?.();
  disposeAccount = undefined;
  workspace.unmount();
  const route = parseRoute(location.hash, experiments);
  if (route.region !== "account") lastPage = destination(location.hash);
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
  else if (route.region === "account") renderAccount();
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
  if (anchor && workspace.busy && anchor.hash !== location.hash) {
    event.preventDefault();
    return;
  }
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
    if (workspace.busy) return;
    setSettingsOpen(false);
    if (parseRoute(location.hash, experiments).region === "catalog") catalog.focusSearch();
    else {
      window.addEventListener("hashchange", () => catalog.focusSearch(), {once: true});
      location.hash = "catalog";
    }
  }
});
window.addEventListener("hashchange", () => {
  // Browser history and direct hash changes must not detach a live run.
  if (workspace.busy) {
    window.history.replaceState(null, "", acceptedHash || location.pathname + location.search);
    return;
  }
  acceptedHash = location.hash;
  setSettingsOpen(false);
  render();
  content.querySelector("h1")?.focus();
});
window.addEventListener("beforeunload", event => {
  if (workspace.busy) { event.preventDefault(); event.returnValue = ""; }
});
document.querySelector("#skip")!.addEventListener("click", event => {
  event.preventDefault();
  content.querySelector("h1")?.focus();
});
window.addEventListener("pageshow", event => {
  if (event.persisted) identity.resume();
});
document.addEventListener("visibilitychange", () => {
  if (!document.hidden) identity.checkExpiry();
});
const accountLink = document.querySelector<HTMLAnchorElement>('a[data-area="account"]')!;
identity.onAuthChange(() => {
  const signedIn = identity.getAuthSnapshot().authenticated;
  accountLink.textContent = signedIn ? "Account ✓" : "Account";
  accountLink.setAttribute("aria-label", signedIn ? "Account & Access · Signed in" : "Account & Access");
});
const hasCode = new URLSearchParams(location.search).has("code");
const returning = hasCode || ["state", "error"].some(key => new URLSearchParams(location.search).has(key));
if (returning) lastPage = takeDestination();
const returnPage = lastPage;
void identity.initializeAuth().then(() => {
  if (!hasCode || !identity.getAuthSnapshot().authenticated ||
      location.hash !== "#account") return;
  history.replaceState(null, "", "/" + returnPage);
  acceptedHash = returnPage;
  render();
});
acceptedHash = location.hash;
applyTheme();
render();
