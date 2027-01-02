import test from "node:test";
import assert from "node:assert/strict";
import {createAccessAdapter} from "../src/access-adapter.ts";
import {createKeystoneAuth} from "../../web/src/keystone-auth.ts";

const caps = (extra = {}) => ({read:true,run:true,premium:true,admin:true,...extra});
const empty = () => ({read:false,run:false,premium:false,admin:false});
const authenticated = (extra = {}) => ({
  configured:true,authenticated:true,provider:"keystone",status:"authenticated",
  username:"fixture",plan:"pro",roles:["admin"],entitlements:["pro"],
  capabilities:caps(),error:undefined,...extra
});

function source(initial) {
  let current = initial;
  const listeners = new Set();
  const adapter = createAccessAdapter({
    getAuthSnapshot:() => current,
    onAuthChange:listener => {listeners.add(listener);return () => listeners.delete(listener)}
  });
  return {adapter,listeners,update(next){current=next;for(const listener of listeners)listener()}};
}

test("unconfigured guest retains public local experiments without privileges", () => {
  const {adapter} = source(authenticated({configured:false,authenticated:false,provider:"guest",status:undefined}));
  assert.deepEqual(adapter.snapshot(), {
    status:"local",provider:"guest",username:undefined,plan:undefined,
    publicLocalExperiments:true,capabilities:empty()
  });
  assert.equal(adapter.allows("admin"),false);
});

test("only minimal display fields and explicit Keystone capabilities are exposed", () => {
  const {adapter} = source(authenticated({user:{email:"private"},token:"secret"}));
  const view = adapter.snapshot();
  assert.deepEqual(view, {
    status:"authenticated",provider:"keystone",username:"fixture",plan:"pro",
    publicLocalExperiments:true,capabilities:caps()
  });
  view.capabilities.admin = false;
  assert.equal(adapter.allows("admin"),true);
  assert.equal(adapter.allows("constructor"),false);
});

test("roles, entitlements and plans cannot grant missing server capabilities", () => {
  const {adapter,update} = source(authenticated({capabilities:empty()}));
  for (const key of ["read","run","premium","admin"]) assert.equal(adapter.allows(key),false);
  update(authenticated({provider:"auth0",status:undefined}));
  assert.equal(adapter.snapshot().status,"authenticated");
  assert.deepEqual(adapter.snapshot().capabilities,empty());
  assert.equal(adapter.allows("admin"),false);
});

test("unknown, stale, degraded and malformed snapshots fail closed", () => {
  const cases = [
    [authenticated({status:"unknown"}),"unavailable"],
    [authenticated({status:undefined}),"unavailable"],
    [authenticated({status:"unavailable",error:"session_expired"}),"unavailable"],
    [authenticated({status:"denied",error:"permission_denied"}),"denied"],
    [authenticated({status:"checking"}),"checking"],
    [authenticated({status:"signed_out"}),"signed_out"],
    [authenticated({error:"authorization_unavailable"}),"unavailable"],
    [authenticated({provider:"other"}),"unavailable"],
    [authenticated({capabilities:{...caps(),admin:"true"}}),"unavailable"],
    [authenticated({capabilities:{admin:true}}),"unavailable"]
  ];
  for (const [state,status] of cases) {
    const {adapter} = source(state);
    const view = adapter.snapshot();
    assert.equal(view.status,status);
    assert.equal(view.username,undefined);
    assert.equal(view.plan,undefined);
    assert.deepEqual(view.capabilities,empty());
    assert.equal(view.publicLocalExperiments,true);
    assert.equal(adapter.allows("admin"),false);
  }
});

test("administrator access is read again after revocation and subscriptions can be removed", () => {
  const h = source(authenticated());
  const seen = [];
  const unsubscribe = h.adapter.subscribe(view => seen.push(view.status));
  assert.equal(h.adapter.allows("admin"),true);
  h.update(authenticated({capabilities:caps({admin:false})}));
  assert.equal(h.adapter.allows("admin"),false);
  h.update(authenticated({status:"unavailable",error:"session_expired"}));
  assert.deepEqual(seen,["authenticated","unavailable"]);
  unsubscribe();
  h.update(authenticated());
  assert.deepEqual(seen,["authenticated","unavailable"]);
  assert.equal(h.listeners.size,0);
});

test("real Keystone state clears access on expiry and notifies the adapter", async () => {
  let now = 1_800_000_000_000, notify = () => {}, timer;
  const access = {
    authenticated:true,provider:"keystone",userId:"fixture-user",username:"fixture",
    roles:["admin"],entitlements:["pro"],plan:"pro",capabilities:caps()
  };
  const token = "fixture." + Buffer.from(JSON.stringify({exp:(now+60_000)/1000})).toString("base64url") + ".fixture";
  const auth = createKeystoneAuth({
    bridge:async () => ({type:"fixture",authenticated:true,status:"authenticated",accessToken:token,access}),
    access:async () => Response.json({success:true,data:access}),
    now:() => now,changed:() => notify(),
    schedule:callback => {timer=callback;return () => {timer=undefined}}
  });
  const listeners = new Set();
  notify = () => {for (const listener of listeners) listener()};
  const adapter = createAccessAdapter({
    getAuthSnapshot:() => ({...auth.snapshot(),configured:true,provider:"keystone"}),
    onAuthChange:listener => {listeners.add(listener);return () => listeners.delete(listener)}
  });
  const states = [];
  const unsubscribe = adapter.subscribe(view => states.push(view.status));
  await auth.initialize();
  assert.equal(adapter.allows("admin"),true);
  now += 60_000;
  assert.equal(adapter.allows("admin"),false);
  assert.equal(adapter.snapshot().status,"unavailable");
  timer();
  assert.deepEqual(states,["checking","authenticated","unavailable"]);
  unsubscribe();
});

test("real Keystone state uses fresh REST capabilities and clears them on outage", async () => {
  const now = 1_800_000_000_000;
  const access = {
    authenticated:true,provider:"keystone",userId:"fixture-user",username:"fixture",
    roles:["admin"],entitlements:["pro"],plan:"pro",capabilities:caps()
  };
  const token = "fixture." + Buffer.from(JSON.stringify({exp:(now+60_000)/1000})).toString("base64url") + ".fixture";
  const responses = [
    Response.json({success:true,data:{...access,capabilities:empty()}}),
    Response.json({success:true,data:access}),
    Response.json({success:false,error:{code:"authorization_unavailable"}},{status:503})
  ];
  const listeners = new Set();
  const auth = createKeystoneAuth({
    bridge:async () => ({type:"fixture",authenticated:true,status:"authenticated",accessToken:token,access}),
    access:async () => responses.shift(),now:() => now,
    changed:() => {for (const listener of listeners) listener()}
  });
  const adapter = createAccessAdapter({
    getAuthSnapshot:() => ({...auth.snapshot(),configured:true,provider:"keystone"}),
    onAuthChange:listener => {listeners.add(listener);return () => listeners.delete(listener)}
  });
  const admin = [];
  const unsubscribe = adapter.subscribe(() => admin.push(adapter.allows("admin")));
  await auth.initialize();
  assert.equal(adapter.allows("admin"),false);
  await auth.initialize();
  assert.equal(adapter.allows("admin"),true);
  await auth.initialize();
  assert.equal(adapter.snapshot().status,"unavailable");
  assert.equal(adapter.allows("admin"),false);
  assert.deepEqual(admin,[false,false,false,true,false,false]);
  unsubscribe();
});

test("a verified Keylo identity is not a grant for any privileged capability", () => {
  const {adapter} = source(authenticated({provider:"keylo"}));
  assert.equal(adapter.snapshot().status,"authenticated");
  assert.deepEqual(adapter.snapshot().capabilities,empty());
});
