import {test} from "node:test";
import assert from "node:assert/strict";
import {createKeylo} from "../src/keylo.ts";
import {createHash,generateKeyPairSync,sign} from "node:crypto";

test("Keylo public client uses discovery, one-use PKCE, verified identity and local sign-out",async t=>{
  const issuer="https://id.invalid", origin="https://app.invalid", client="lab";
  const {publicKey,privateKey}=generateKeyPairSync("rsa",{modulusLength:2048});
  const jwk={...publicKey.export({format:"jwk"}),kid:"test",alg:"RS256"};
  let destination, exchanges=0, mode="ok";
  const data=new Map();
  globalThis.window=globalThis;
  globalThis.location={origin,href:origin+"/",assign:url=>{destination=url}};
  globalThis.history={replaceState:(_a,_b,path)=>{location.href=origin+path}};
  globalThis.sessionStorage={getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)};
  const encode=value=>Buffer.from(JSON.stringify(value)).toString("base64url");
  const json=value=>Response.json(value);
  t.mock.method(globalThis,"fetch",async (url,init)=>{
    assert.equal(new URL(url).origin,issuer);
    switch(new URL(url).pathname){
      case "/.well-known/openid-configuration":return json({issuer,authorization_endpoint:issuer+"/authorize",
        token_endpoint:issuer+"/token",jwks_uri:issuer+"/keys"});
      case "/keys":return json({keys:[jwk]});
      case "/token":{
        exchanges++;
        const body=new URLSearchParams(init.body);
        assert.equal(body.get("client_id"),client);
        assert.equal(body.get("redirect_uri"),origin+"/");
        assert.equal(body.has("client_secret"),false);
        assert.equal(createHash("sha256").update(body.get("code_verifier")).digest("base64url"),
          destination.searchParams.get("code_challenge"));
        const iat=Math.floor(Date.now()/1000);
        const input=encode({alg:"RS256",kid:"test"})+"."+encode({iss:issuer,aud:client,sub:"example",iat,exp:iat+120,
          nonce:mode==="nonce"?"mismatch":destination.searchParams.get("nonce")});
        const signature=sign("RSA-SHA256",Buffer.from(input),privateKey);
        if(mode==="signature")signature[0]^=1;
        return json({token_type:"Bearer",access_token:"synthetic",id_token:input+"."+signature.toString("base64url")});
      }
      default:throw Error("Unexpected request");
    }
  });
  const auth=createKeylo(issuer,client);
  t.after(()=>auth.logout());
  for(mode of ["state","issuer","nonce","signature","expiry","ok"]){
    await auth.login();
    assert.equal(destination.searchParams.get("code_challenge_method"),"S256");
    const params=new URLSearchParams({code:"synthetic",iss:mode==="issuer"?origin:issuer,
      state:mode==="state"?"wrong":destination.searchParams.get("state")});
    const callback=origin+"/?"+params;
    location.href=callback;
    await auth.initializeAuth();
    assert.equal(location.href,origin+"/#account");
    assert.equal(data.size,0);
    assert.equal(auth.getAuthSnapshot().authenticated,mode==="ok" || mode==="expiry",mode);
    if (mode==="expiry") {
      const now=Date.now();
      const time=t.mock.method(Date,"now",()=>now+121000);
      auth.checkExpiry();
      assert.equal(auth.getAuthSnapshot().error,"session_expired");
      assert.equal(auth.getAuthSnapshot().authenticated,false);
      time.mock.restore();
    }
    auth.logout();
    assert.equal(auth.getAuthSnapshot().authenticated,false);
    location.href=callback;
    await auth.initializeAuth();
    assert.equal(auth.getAuthSnapshot().status,"denied");
  }
  assert.equal(exchanges,4);
});

test("Returning from Keylo using Back releases the pending screen and clears the verifier",async t=>{
  const issuer="https://id.invalid";
  globalThis.location={origin:"https://app.invalid",assign:()=>{}};
  t.mock.method(globalThis,"fetch",async()=>Response.json({issuer,authorization_endpoint:issuer+"/authorize",
    token_endpoint:issuer+"/token",jwks_uri:issuer+"/keys"}));
  const auth=createKeylo("https://id.invalid","lab");
  const storage=new Map();
  globalThis.sessionStorage={setItem:(k,v)=>storage.set(k,v),removeItem:k=>storage.delete(k)};
  await auth.login();
  assert.equal(storage.size,1);
  auth.resume();
  assert.equal(auth.getAuthSnapshot().status,"signed_out");
  assert.equal(storage.size,0);
});
