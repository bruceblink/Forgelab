type Source = {path:string; text:string};
type Main = Source & {pkg:string; dir:string; tests:string[]};
declare const __EXAMPLE_FILES__: Record<string, {files:(Source & {entry:boolean})[]; mains:Main[]}>;

export function mountProject(root:HTMLElement, digest:string, editable?:string) {
  const {files, mains} = __EXAMPLE_FILES__[digest];
  const project = root.querySelector<HTMLDetailsElement>("#project-files")!;
  const tree = root.querySelector<HTMLElement>("#example-file")!;
  const edit = root.querySelector<HTMLElement>(".workspace-editor")!;
  const read = root.querySelector<HTMLElement>(".example-reader")!;
  const code = read.querySelector("code")!;
  const pathLabel = read.querySelector("h2")!;
  const narrow = matchMedia("(max-width: 58em)");
  project.open = !narrow.matches;
  const folders = new Map([["", tree]]);
  const positions = new Map<string,number>();
  const scroll = read.querySelector("pre")!;
  let current = "";
  function show(file:Source, focus:boolean) {
    if (current && current !== editable) positions.set(current, scroll.scrollTop);
    current = file.path;
    const related = mains.findIndex(m => current.slice(0, current.lastIndexOf("/")) === m.dir);
    if (related >= 0 && related !== target.selectedIndex) {
      target.selectedIndex = related;
      displayEntry();
    }
    for (const button of tree.querySelectorAll("button")) {
      button.setAttribute("aria-current", String(button.dataset.path === current));
    }
    edit.hidden = current !== editable;
    read.hidden = !edit.hidden;
    if (edit.hidden) {
      const generated = mains.find(m => m.path === current);
      pathLabel.textContent = generated ? generated.dir + " · generated test main()" : current;
      const lines = file.text.split("\n");
      const content = document.createDocumentFragment();
      for (const [index, line] of lines.entries()) {
        const item = document.createElement("span");
        item.dataset.line = String(index + 1);
        item.textContent = line + (index + 1 === lines.length ? "" : "\n");
        content.append(item);
      }
      code.replaceChildren(content);
      scroll.scrollTop = positions.get(current) ?? 0;
    }
    if (focus && narrow.matches) {
      project.open = false;
      (edit.hidden ? scroll : edit).focus();
    }
  }
  project.querySelector("summary")!.textContent = "Project files · " + files.length;
  for (const file of files) {
    const parts = file.path.split("/");
    const name = parts.pop()!;
    let parent = tree;
    let key = "";
    for (const part of parts) {
      key += "/" + part;
      if (!folders.has(key)) {
        const folder = document.createElement("details");
        const title = document.createElement("summary");
        title.textContent = part;
        folder.open = true;
        folder.append(title);
        parent.append(folder);
        folders.set(key, folder);
      }
      parent = folders.get(key)!;
    }
    const button = document.createElement("button");
    button.type = "button";
    button.dataset.path = file.path;
    if (file.path === editable) button.dataset.editable = "true";
    button.textContent = name + (file.path === editable ? " · Edit" : "");
    button.setAttribute("aria-label", file.path + (file.path === editable ? " · Editable" : " · Read only"));
    button.onclick = () => show(file, true);
    parent.append(button);
  }
  const target = root.querySelector<HTMLSelectElement>("#entry-target")!;
  const controls = root.querySelector<HTMLButtonElement>("#entry-tests")!;
  for (const main of mains) target.add(new Option(main.dir, main.pkg));
  const selected = () => mains[target.selectedIndex];
  function displayEntry() {
    const main = selected();
    const start = main.text.search(/^func main\(\) \{/m);
    root.querySelector("#entry-main")!.textContent = main.text.slice(start).trimEnd();
    controls.disabled = !main.tests.length;
  }
  target.onchange = () => {
    displayEntry();
    if (mains.some(m => m.path === current)) show(selected(), false);
  };
  root.querySelector<HTMLButtonElement>("#entry-full")!.onclick = () => {
    show(selected(), true);
    scroll.focus();
  };
  controls.onclick = () => {
    const file = files.find(f => f.path === selected().tests[0]);
    if (file) { show(file, true); scroll.focus(); }
  };
  const initial = files.find(f => f.path === editable) ??
    files.find(f => f.entry) ??
    files.find(f => f.path.endsWith(".go") && !f.path.endsWith("_test.go")) ?? files[0];
  target.selectedIndex = Math.max(0, mains.findIndex(m => initial.path.startsWith(m.dir + "/")));
  displayEntry();
  show(initial, false);
  // Scroll only the explorer, never the page or the user's editor.
  function revealCurrent() {
    if (!project.open) return;
    const active = tree.querySelector<HTMLElement>('[aria-current="true"]');
    if (!active) return;
    const rect = active.getBoundingClientRect();
    const bounds = tree.getBoundingClientRect();
    if (rect.bottom > bounds.bottom || rect.top < bounds.top) {
      tree.scrollTop += rect.top - bounds.top - bounds.height / 2;
    }
  }
  project.ontoggle = revealCurrent;
  requestAnimationFrame(revealCurrent);
}
