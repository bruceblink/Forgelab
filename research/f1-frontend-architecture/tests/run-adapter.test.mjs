import test from "node:test";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
import {catalog,workspaces,supervisor} from "../../../web/src/runtime/product.mjs";
import {createSupervisor} from "../../../web/src/runtime/supervisor.mjs";
import {validateEventShape} from "../../../runner/contract/validation.mjs";
import {createRunAdapter} from "../src/run-adapter.ts";

const editable=catalog.registry.find(b=>b.editable_files.length);
const fixed=catalog.registry.find(b=>!b.editable_files.length);
const options=(binding=editable,runId="test-run")=>({digest:binding.manifest_sha256,runId,timeoutMs:1000});
const adapterFor=(runner=supervisor,onChange=()=>{})=>createRunAdapter({
  workspaces,supervisor:runner,validateEventShape,onChange
});
async function productEvents(request){
  const events=[];
  const terminal=await supervisor.run(request,e=>events.push(e));
  return {events,terminal};
}

test("real product request failure retains the exact identity and lifecycle",async()=>{
  const updates=[], adapter=adapterFor(supervisor,s=>updates.push(s));
  const terminal=await adapter.start(options());
  assert.equal(terminal.state,"failed");
  assert.equal(terminal.event.experiment,editable.experiment);
  assert.equal(terminal.event.revision,editable.revision);
  assert.equal(terminal.event.run_id,"test-run");
  assert.equal(terminal.event.result.error_code,"GUEST_START");
  assert.deepEqual(updates.map(s=>s.state),["queued","running","failed"]);
  assert.equal(adapter.busy,false);
});

test("unknown bindings and fixed edits fail before the supervisor is called",()=>{
  let calls=0;
  const adapter=adapterFor({active:false,run(){calls++;throw Error("unexpected")}});
  assert.throws(()=>adapter.start({...options(),digest:"0".repeat(64)}),/registered/);
  assert.throws(()=>adapter.start({...options(fixed),source:""}),/does not allow/);
  assert.throws(()=>adapter.start({...options(),timeoutMs:1}),/TIMEOUT_LIMIT/);
  assert.equal(calls,0);
  assert.equal(adapter.busy,false);
});

test("real supervisor cancellation owns the terminal and releases admission",async()=>{
  let terminated=0;
  const runner=createSupervisor({
    registry:catalog.registry,
    createWorker:()=>({postMessage(){},terminate(){terminated++}}),
    readManifest:()=>new Promise(()=>{}),
    readChunks:()=>{throw Error("unexpected")}
  });
  const updates=[], adapter=adapterFor(runner,s=>updates.push(s));
  const pending=adapter.start(options());
  assert.equal(adapter.busy,true);
  assert.throws(()=>adapter.start(options(fixed,"other")),/busy/i);
  assert.equal(adapter.cancel(),true);
  const terminal=await pending;
  assert.equal(terminal.state,"cancelled");
  assert.equal(terminal.event.result.error_code,"ABORTED");
  assert.equal(terminated,1);
  assert.equal(adapter.cancel(),false);
  assert.equal(updates.at(-1).state,"cancelled");
  assert.equal(adapter.busy,false);
});

test("late events and phases cannot affect a later run",async()=>{
  const calls=[];
  const runner={active:false,run(req,emit,signal,phase){
    return new Promise(resolve=>calls.push({req,emit,signal,phase,resolve}));
  }};
  const updates=[], adapter=adapterFor(runner,s=>updates.push(s));
  const first=adapter.start(options());
  const firstEvents=await productEvents(calls[0].req);
  for(const event of firstEvents.events)calls[0].emit(event);
  calls[0].resolve(firstEvents.terminal);
  await first;
  const second=adapter.start(options(fixed,"other"));
  const count=updates.length;
  calls[0].emit(firstEvents.events[1]);calls[0].phase("compile");
  assert.equal(updates.length,count);
  const secondEvents=await productEvents(calls[1].req);
  calls[1].emit(secondEvents.events[0]);calls[1].emit(secondEvents.events[1]);calls[1].phase("compile");
  assert.equal(updates.at(-1).phase,"compile");
  calls[1].emit(secondEvents.terminal);calls[1].resolve(secondEvents.terminal);
  assert.equal((await second).event.run_id,"other");
});

test("foreign and unknown events fail closed without manufacturing a result",async()=>{
  let call;
  const runner={active:false,run(req,emit,signal,phase){
    call={req,emit,signal,phase};
    return new Promise(resolve=>{call.resolve=resolve});
  }};
  const adapter=adapterFor(runner);
  const pending=adapter.start(options());
  call.emit({contract_version:2,run_id:"foreign",experiment:call.req.experiment,
    revision:call.req.revision,state:"running",message:"running"});
  assert.equal(call.signal.aborted,true);
  call.resolve({state:"mystery"});
  const terminal=await pending;
  assert.equal(terminal.state,"unavailable");
  assert.equal(terminal.event,undefined);
  assert.equal(adapter.busy,false);
});

test("all registered identities use their own real request and edit permissions",async()=>{
  for(const binding of catalog.registry){
    let captured;
    const runner={active:false,run(req,emit,signal,phase){
      captured=req;
      return supervisor.run(req,emit,signal,phase);
    }};
    const source=binding.editable_files.length?"package taskgroup\n":undefined;
    const terminal=await adapterFor(runner).start({...options(binding),source});
    assert.equal(captured.experiment,binding.experiment);
    assert.equal(captured.revision,binding.revision);
    assert.deepEqual(captured.edits,source===undefined?[]:[{path:binding.editable_files[0],source}]);
    assert.equal(terminal.event.experiment,binding.experiment);
    assert.equal(terminal.event.result.error_code,"GUEST_START");
  }
});

test("unknown phases and conflicting terminal results fail closed",async()=>{
  let call;
  const runner={active:false,run(req,emit,signal,phase){
    call={req,emit,signal,phase};
    return new Promise(resolve=>{call.resolve=resolve});
  }};
  const adapter=adapterFor(runner);
  const first=adapter.start(options());
  const base={contract_version:2,run_id:call.req.run_id,experiment:call.req.experiment,
    revision:call.req.revision,message:"running"};
  call.emit({...base,state:"queued"});
  call.emit({...base,state:"running"});
  call.phase("unknown_phase");
  assert.equal(call.signal.aborted,true);
  call.resolve(null);
  assert.equal((await first).issue,"RUN_PROTOCOL");
  const second=adapter.start(options());
  const {events,terminal:failure}=await productEvents(call.req);
  for(const event of events)call.emit(event);
  assert.equal(adapter.cancel(),false);
  call.resolve({...failure,message:"different"});
  assert.equal((await second).issue,"RUN_PROTOCOL");
});

test("snapshots are isolated and runner exceptions do not become results",async()=>{
  let call;
  const runner={active:false,run(req,emit,signal,phase){
    call={req,emit,signal,phase};
    return new Promise((resolve,reject)=>{call.reject=reject});
  }};
  const adapter=adapterFor(runner,s=>{s.state="succeeded"});
  const pending=adapter.start(options());
  call.emit({contract_version:2,run_id:call.req.run_id,experiment:call.req.experiment,
    revision:call.req.revision,state:"queued",message:"queued"});
  const snapshot=adapter.snapshot;
  assert.equal(snapshot.state,"queued");
  snapshot.state="succeeded";
  assert.equal(adapter.snapshot.state,"queued");
  call.reject(Error("private details"));
  const terminal=await pending;
  assert.equal(terminal.state,"unavailable");
  assert.equal(terminal.issue,"RUN_UNAVAILABLE");
  assert.equal(terminal.event,undefined);
});

test("missing, repeated, and regressing lifecycle events are rejected",async()=>{
  const request=workspaces.requestFor(editable,"test-run",1000);
  const {events,terminal}=await productEvents(request);
  for(const order of [[1,2],[0,2],[0,0,1,2],[0,1,0,2],[0,1,2,2]]){
    const runner={active:false,run(req,emit){
      for(const index of order)emit(events[index]);
      return Promise.resolve(terminal);
    }};
    assert.equal((await adapterFor(runner).start(options())).issue,"RUN_PROTOCOL",String(order));
  }
});

test("deadline uses the real Supervisor terminal and releases the slot",async()=>{
  let now=0,timer;
  const runner=createSupervisor({
    registry:catalog.registry,now:()=>now,setTimer:fn=>(timer=fn,1),clearTimer(){},
    createWorker:()=>({postMessage(){},terminate(){}}),
    readManifest:()=>new Promise(()=>{}),readChunks:()=>{throw Error("unexpected")}
  });
  const adapter=adapterFor(runner);
  const pending=adapter.start(options());
  now=1000;timer();
  const terminal=await pending;
  assert.equal(terminal.state,"timeout");
  assert.equal(terminal.event.result.error_code,"DEADLINE");
  assert.equal(adapter.busy,false);
});

test("historical terminal replay preserves output and identity without new execution evidence",async()=>{
  const audit=JSON.parse(await readFile(new URL("../../../docs/audits/g5-errgroup-learning-loop-20261211.json",import.meta.url),"utf8"));
  const binding=workspaces.defaultBinding;
  const runs=audit.observed.runs;
  assert.ok(runs.some(e=>e.state==="succeeded")&&runs.some(e=>e.state==="failed"));
  for(const recorded of runs){
    assert.equal(recorded.result.manifest_sha256,binding.manifest_sha256);
    const runner={active:false,run(req,emit){
      // Lifecycle markers are supplied for replay only. The terminal is an
      // existing historical record and does not attest to a new execution.
      const identity={contract_version:2,run_id:req.run_id,experiment:req.experiment,revision:req.revision};
      emit({...identity,state:"queued",message:"queued"});
      emit({...identity,state:"running",message:"running"});
      emit(recorded);
      return Promise.resolve(recorded);
    }};
    const result=await adapterFor(runner).start(options(binding,recorded.run_id));
    assert.equal(result.state,recorded.state);
    assert.equal(result.digest,recorded.result.manifest_sha256);
    assert.deepEqual(result.event,recorded);
    assert.equal(result.event.result.output,recorded.result.output);
    assert.equal(result.event.experiment,binding.experiment);
    assert.equal(result.event.revision,binding.revision);
  }
  const wrong=structuredClone(runs[0]);
  wrong.result.manifest_sha256=fixed.manifest_sha256;
  const runner={active:false,run(req,emit,signal){
    const identity={contract_version:2,run_id:req.run_id,experiment:req.experiment,revision:req.revision};
    emit({...identity,state:"queued",message:"queued"});
    emit({...identity,state:"running",message:"running"});
    emit(wrong);
    assert.equal(signal.aborted,true);
    return Promise.resolve(wrong);
  }};
  assert.equal((await adapterFor(runner).start(options(binding,wrong.run_id))).issue,"RUN_PROTOCOL");
});

test("a real rejected request may emit failed with error directly",async()=>{
  const runner={active:false,run(req,emit,signal,phase){
    return supervisor.run({...req,contract_version:1},emit,signal,phase);
  }};
  const result=await adapterFor(runner).start(options());
  assert.equal(result.state,"failed");
  assert.equal(result.event.error.error_code,"CONTRACT_VERSION");
  assert.equal(result.event.result,undefined);
});
