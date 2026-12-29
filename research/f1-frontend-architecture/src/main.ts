import "./style.css";
import tokens from "../../f0-frontend-prototype-v8-1/tokens.json";
import raw from "./catalog.generated.json";
import {filterCatalog, parseRoute, workspaceHref, type Experiment, type Region} from "./model.ts";

const experiments: readonly Experiment[] = raw;
const content = document.querySelector<HTMLElement>("#content")!;
const theme = document.querySelector<HTMLSelectElement>("#theme")!;
const system = matchMedia("(prefers-color-scheme: dark)");
const labels: Record<Region,string> = {
  catalog:"Experiment Catalog",home:"Workspace Home",workspace:"Experiment Workspace",
  evidence:"Runs & Evidence",environment:"Environment & System",account:"Account & Access"
};

function element<K extends keyof HTMLElementTagNameMap>(tag:K, text?: string):HTMLElementTagNameMap[K] {
  const result = document.createElement(tag);
  if (text !== undefined) result.textContent = text;
  return result;
}
function link(text:string, href:string):HTMLAnchorElement {
  const a = element("a",text);
  a.href = href;
  return a;
}
function heading(title:string):void {
  const h = element("h1",title);
  h.tabIndex = -1;
  content.append(h);
  document.title = title + " · ForgeLab";
}
function rowList(rows:readonly Experiment[]):HTMLUListElement {
  const list = element("ul");
  list.className = "cards";
  list.setAttribute("role","list");
  for (const row of rows) {
    const li = element("li");
    const h = element("h2");
    h.append(link(row.title,workspaceHref(row)));
    const desc = element("p",row.description);
    const identity = element("p",row.experiment + " / " + row.revision);
    identity.className = "identity";
    const info = element("p",`${row.checkCount} registered checks · ${row.editableFiles.length ? "Editable source declared" : "Fixed source"}`);
    info.className = "badge";
    li.append(h,desc,identity,info);
    list.append(li);
  }
  return list;
}
function renderCatalog():void {
  heading(labels.catalog);
  content.append(element("p","Browse the experiment identities registered in the current product. Execution is not connected in this research build."));
  const label = element("label","Search experiments");
  label.htmlFor = "search";
  const input = element("input");
  input.id = "search"; input.type = "search";
  const count = element("p");
  count.setAttribute("role","status");
  const container = element("div");
  function renderResults() {
    const rows = filterCatalog(experiments,input.value);
    count.textContent = `${rows.length} experiment${rows.length === 1 ? "" : "s"}`;
    container.replaceChildren(rows.length ? rowList(rows) : element("p","No matching experiments."));
  }
  input.addEventListener("input",renderResults);
  content.append(label,input,count,container);
  renderResults();
}
function renderWorkspace(row:Experiment):void {
  heading(row.title);
  content.append(link("Back to catalog","#catalog"),element("p",row.description));
  const dl = element("dl");
  for (const [name,value] of [
    ["Experiment",row.experiment],["Revision",row.revision],["Manifest SHA-256",row.digest],
    ["Source repository",row.source.repository],["Source commit",row.source.commit],
    ["Source tree",row.source.tree],["Registered checks",String(row.checkCount)],
    ["Declared editable files",row.editableFiles.join(", ") || "None (read-only)"]
  ]) dl.append(element("dt",name),element("dd",value));
  content.append(dl,element("p","Source editor, Run, Stop, reset and history are not connected in this candidate. No action can start a Guest."));
}
function render():void {
  const route = parseRoute(location.hash,experiments);
  content.replaceChildren();
  for (const a of document.querySelectorAll<HTMLAnchorElement>("[data-area]")) {
    if (a.dataset.area === route.region) a.setAttribute("aria-current","page");
    else a.removeAttribute("aria-current");
  }
  if (route.region === "catalog") renderCatalog();
  else if (route.region === "workspace") {
    if (route.experiment) renderWorkspace(route.experiment);
    else {
      heading(labels.workspace);
      content.append(element("p","Select a registered experiment to inspect."),rowList(experiments));
    }
  }
  else if (route.region === "invalid") {
    heading("Choose an experiment");
    content.append(element("p",route.reason),link("Return to catalog","#catalog"));
  } else {
    heading(labels[route.region]);
    const empty: Record<"home"|"evidence"|"environment"|"account",string> = {
      home:"No local progress has been read. Open the catalog to inspect an experiment.",
      evidence:"No run evidence has been read or generated.",
      environment:"Environment readiness and offline cache have not been measured.",
      account:"No identity provider or entitlement has been queried. Administrator actions are unavailable."
    };
    content.append(element("p",empty[route.region]),link("Open experiment catalog","#catalog"));
  }
}
function applyTheme():void {
  const name = theme.value === "system" ? (system.matches ? "dark" : "light") : theme.value === "dark" ? "dark" : "light";
  for (const [key,value] of Object.entries(tokens.themes[name])) document.documentElement.style.setProperty("--"+key,value);
  document.documentElement.style.colorScheme = name;
  document.documentElement.dataset.theme = name;
}
theme.addEventListener("change",applyTheme);
system.addEventListener("change",applyTheme);
window.addEventListener("hashchange",() => {render();content.querySelector("h1")?.focus();});
document.querySelector("#skip")!.addEventListener("click",event => {event.preventDefault();content.querySelector("h1")?.focus();});
applyTheme();
render();
