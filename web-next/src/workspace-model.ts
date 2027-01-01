import type {RunBinding, RunSnapshot} from "./run-adapter.ts";

type Binding = RunBinding & {limits: {timeout_ms:number}};
type EditorName = "starter" | "solution";
type EditorReader = (binding:Binding, name:EditorName) => Promise<{path:string; source:string}>;
type Session = {source?:string; terminal?:RunSnapshot; testedVersion?:number; version:number; loadId:number};

/** Keep each tab's drafts and observed terminal results under its full registered identity. */
export function createWorkspaceStore(resolve:(digest:string)=>Binding, readEditor:EditorReader) {
  const sessions = new Map<string, Session>();

  function session(digest:string):Session {
    resolve(digest);
    let value = sessions.get(digest);
    if (!value) {
      value = {version:0, loadId:0};
      sessions.set(digest, value);
    }
    return value;
  }

  function editable(digest:string):Binding {
    const binding = resolve(digest);
    if (!binding.editable_files.length) throw Error("Fixed workspace does not allow editing");
    return binding;
  }

  return {
    get(digest:string):Readonly<Session> {
      return {...session(digest)};
    },
    restore(digest:string, source:string):boolean {
      editable(digest);
      const value = session(digest);
      if (value.source !== undefined) return false;
      value.source = source;
      value.version++;
      return true;
    },
    async load(digest:string, name:EditorName):Promise<boolean> {
      const binding = editable(digest);
      const value = session(digest);
      const version = value.version;
      const loadId = ++value.loadId;
      const editor = await readEditor(binding, name);
      if (editor.path !== binding.editable_files[0]) throw Error("Editor path is not authorized");
      // A slow response must never replace typing or a more recent load.
      if (value.version !== version || value.loadId !== loadId) return false;
      value.source = editor.source;
      value.version++;
      return true;
    },
    setSource(digest:string, source:string):void {
      editable(digest);
      const value = session(digest);
      if (value.source === undefined) throw Error("Editor has not loaded");
      value.source = source;
      value.version++;
    },
    record(digest:string, terminal:RunSnapshot):void {
      if (terminal.digest !== digest || ["queued", "running"].includes(terminal.state)) {
        throw Error("Terminal workspace identity mismatch");
      }
      const value = session(digest);
      value.terminal = structuredClone(terminal);
      value.testedVersion = value.version;
    }
  };
}
