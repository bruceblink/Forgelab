import {test} from "node:test";
import assert from "node:assert/strict";
import {randomBytes} from "node:crypto";
import {createHandler} from "../functions-src/session.mjs";
const origin="https://lab.invalid";
const handle=createHandler(origin,"https://id.invalid","lab");
const env={FORGELAB_SESSION_KEY:randomBytes(32).toString("base64url")};
const post=(path,headers={},bindings=env)=>handle(new Request(origin+"/auth/"+path,{method:"POST",
  headers:{Origin:origin,"X-ForgeLab":"account",...headers}}),bindings);

test("Account requests require the correct origin, method, and application header",async()=>{
  assert.equal((await post("logout",{Origin:"https://other.invalid"})).status,403);
  assert.equal((await post("logout",{"X-ForgeLab":""})).status,403);
  assert.equal((await handle(new Request(origin+"/auth/session"),env)).status,403);
  assert.equal((await post("session",{},{})).status,503);
});
test("Missing or unreadable identity stays guest and cannot be cached",async()=>{
  for(const Cookie of ["","__Host-forgelab-session=invalid"]){
    const response=await post("session",{Cookie});
    assert.deepEqual(await response.json(),{expires:0});
    assert.match(response.headers.get("cache-control"),/no-store/);
  }
  assert.equal((await post("callback")).status,400);
  const logout=await post("logout");
  assert.equal(logout.headers.getSetCookie().length,2);
  for(const cookie of logout.headers.getSetCookie())assert.match(cookie,/Max-Age=0; Path=\/; Secure; HttpOnly; SameSite=Lax/);
});
