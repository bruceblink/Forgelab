/** Narrow ports for the existing product wiring. No worker or execution logic lives here. */
export type RunBinding = Readonly<{
  manifest_sha256:string;
  experiment:string;
  revision:string;
  editable_files:readonly string[];
}>;

export type RunRequest = {
  contract_version:2;
  run_id:string;
  experiment:string;
  revision:string;
  timeout_ms:number;
  edits:Array<{path:string; source:string}>;
};

export type WorkspaceRunPort = {
  resolve(digest:string):RunBinding;
  requestFor(binding:RunBinding, runId:string, timeoutMs:number, source?:string):RunRequest;
};

export type SupervisorRunPort = {
  readonly active:boolean;
  run(request:RunRequest, emit:(event:unknown)=>void, signal:AbortSignal,
    onPhase:(phase:string)=>void):Promise<unknown>;
};

const phases = ["loading_manifest","loading_artifact","guest_starting","workspace_verified",
  "compile","link","test"] as const;
export type RunPhase = typeof phases[number];
export type TerminalState = "succeeded"|"failed"|"timeout"|"cancelled";
export type RunEvent = Readonly<{
  contract_version:2;
  run_id:string;
  experiment:string;
  revision:string;
  state:"queued"|"running"|TerminalState;
  message:string;
  result?:Readonly<{manifest_sha256?:string; [key:string]:unknown}>;
  error?:Readonly<{reason:string; error_code:string}>;
}>;

export type RunSnapshot = Readonly<{
  digest:string;
  runId:string;
  state:"queued"|"running"|TerminalState|"unavailable";
  phase?:RunPhase;
  cancelRequested:boolean;
  event?:RunEvent;
  issue?:"RUN_PROTOCOL"|"RUN_UNAVAILABLE";
}>;

export type RunOptions = Readonly<{digest:string; runId:string; timeoutMs:number; source?:string}>;
type Ports = {
  workspaces:WorkspaceRunPort;
  supervisor:SupervisorRunPort;
  validateEventShape:(event:unknown)=>void;
  onChange?:(snapshot:RunSnapshot)=>void;
};
type Session = {
  controller:AbortController;
  request:RunRequest;
  digest:string;
  cancelRequested:boolean;
  state?:"queued"|"running";
  phase?:RunPhase;
  terminal?:RunEvent;
  issue?:"RUN_PROTOCOL";
};

const isTerminal = (state:RunEvent["state"]):state is TerminalState =>
  state==="succeeded"||state==="failed"||state==="timeout"||state==="cancelled";
const isPhase = (phase:string):phase is RunPhase => (phases as readonly string[]).includes(phase);

/**
 * Connect one UI session to the existing Supervisor. The Supervisor owns admission,
 * cancellation and the terminal result. Callback tokens prevent old runs from
 * changing the current view. Validation is supplied by the existing contract.
 */
export function createRunAdapter({workspaces,supervisor,validateEventShape,onChange}:Ports) {
  let current:Session|undefined;
  let latest:RunSnapshot|undefined;

  function publish(snapshot:RunSnapshot) {
    latest=structuredClone(snapshot);
    // A view callback must not interfere with execution or cleanup.
    try { onChange?.(structuredClone(snapshot)); } catch { /* View errors stay in the view. */ }
  }
  function invalidate(session:Session) {
    session.issue="RUN_PROTOCOL";
    session.controller.abort();
  }
  function checkedEvent(session:Session, value:unknown):RunEvent {
    validateEventShape(value);
    const event=value as RunEvent;
    const req=session.request;
    if(event.contract_version!==2||event.run_id!==req.run_id||
       event.experiment!==req.experiment||event.revision!==req.revision||
       (event.result?.manifest_sha256!==undefined&&event.result.manifest_sha256!==session.digest))
      throw Error("Run identity mismatch");
    return structuredClone(event);
  }
  function progress(session:Session) {
    if(!session.state)return;
    publish({digest:session.digest,runId:session.request.run_id,state:session.state,
      phase:session.phase,cancelRequested:session.cancelRequested});
  }
  function receive(session:Session,value:unknown) {
    if(current!==session||session.issue)return;
    try {
      if(session.terminal)throw Error("Duplicate terminal event");
      const event=checkedEvent(session,value);
      if(isTerminal(event.state)){
        const rejected=!session.state&&event.state==="failed"&&Boolean(event.error)&&!event.result;
        const admitted=session.state==="running"&&Boolean(event.result)&&!event.error;
        if(!rejected&&!admitted)throw Error("Unexpected terminal event");
        session.terminal=event;return;
      }
      if(event.state!=="queued"&&event.state!=="running")throw Error("Unknown run state");
      if((event.state==="queued"&&session.state!==undefined)||
         (event.state==="running"&&session.state!=="queued"))throw Error("Invalid run sequence");
      session.state=event.state;
      progress(session);
    } catch { invalidate(session); }
  }
  function receivePhase(session:Session,phase:string) {
    if(current!==session||session.terminal||session.issue)return;
    if(session.state!=="running"||!isPhase(phase)){invalidate(session);return}
    session.phase=phase;
    progress(session);
  }
  function finish(session:Session,value:unknown,failed=false):RunSnapshot {
    let snapshot:RunSnapshot;
    try {
      if(session.issue||failed)throw Error("Run unavailable");
      if(!session.terminal||JSON.stringify(session.terminal)!==JSON.stringify(value))
        throw Error("Terminal events disagree");
      const event=session.terminal;
      if(!isTerminal(event.state))throw Error("Missing terminal state");
      snapshot={digest:session.digest,runId:session.request.run_id,state:event.state,
        phase:session.phase,cancelRequested:session.cancelRequested,event};
    } catch {
      snapshot={digest:session.digest,runId:session.request.run_id,state:"unavailable",
        phase:session.phase,cancelRequested:session.cancelRequested,
        issue:session.issue||!failed?"RUN_PROTOCOL":"RUN_UNAVAILABLE"};
    }
    if(current===session){current=undefined;publish(snapshot)}
    return structuredClone(snapshot);
  }

  function start(options:RunOptions):Promise<RunSnapshot> {
    if(current||supervisor.active)throw Error("Run is busy");
    const binding=workspaces.resolve(options.digest);
    // The existing workspace validates edit permission and request limits.
    const request=workspaces.requestFor(binding,options.runId,options.timeoutMs,options.source);
    const session:Session={controller:new AbortController(),request:structuredClone(request),
      digest:binding.manifest_sha256,cancelRequested:false};
    current=session;
    try {
      const pending=supervisor.run(request,e=>receive(session,e),session.controller.signal,
        p=>receivePhase(session,p));
      return Promise.resolve(pending).then(value=>finish(session,value),()=>finish(session,undefined,true));
    } catch {
      return Promise.resolve(finish(session,undefined,true));
    }
  }
  function cancel():boolean {
    if(!current||current.controller.signal.aborted||current.terminal)return false;
    current.cancelRequested=true;
    current.controller.abort();
    progress(current);
    return true;
  }
  return {
    start,cancel,
    get busy(){return Boolean(current)||supervisor.active},
    get snapshot(){return latest?structuredClone(latest):undefined}
  };
}
