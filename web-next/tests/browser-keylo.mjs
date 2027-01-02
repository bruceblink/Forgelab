// Run after building with VITE_KEYLO_ISSUER=https://id.invalid VITE_KEYLO_CLIENT_ID=synthetic-lab.
// All traffic is fulfilled in memory. No actual account, consent or token endpoint.
import {chromium} from "../../web/node_modules/playwright/index.mjs";
import {generateKeyPairSync,sign,createHash} from "node:crypto";
import assert from "node:assert/strict";
import {readFile} from "node:fs/promises";
const app="https://lab.invalid", issuer="https://id.invalid", client="synthetic-lab";
const {publicKey,privateKey}=generateKeyPairSync("rsa",{modulusLength:2048});
const jwk={...publicKey.export({format:"jwk"}),kid:"lab",alg:"RS256"};
const encode=value=>Buffer.from(JSON.stringify(value)).toString("base64url");
const browser=await chromium.launch({headless:true});
try {
  const page=await browser.newPage({serviceWorkers:"block"});
  const errors=[];
  page.on("pageerror",e=>errors.push(e.message));
  page.setDefaultTimeout(5000);
  let request, mode="cancel", exchanges=0;
  await page.route("**/*",async route=>{
    const req=route.request(), url=new URL(req.url()), path=url.pathname;
    if(url.origin===app && (path==="/" || /^\/assets\/[\w.-]+\.(js|css)$/.test(path))){
      const file=path==="/" ? "/index.html" : path;
      const contentType=file.endsWith(".js")?"text/javascript":file.endsWith(".css")?"text/css":"text/html";
      return route.fulfill({contentType,body:await readFile(new URL("../dist"+file,import.meta.url))});
    }
    if(url.origin!==issuer) return route.abort();
    const headers={"Access-Control-Allow-Origin":app};
    const json=value=>route.fulfill({headers,json:value});
    if(path==="/.well-known/openid-configuration")return json({issuer,authorization_endpoint:issuer+"/authorize",
      token_endpoint:issuer+"/token",jwks_uri:issuer+"/keys",authorization_response_iss_parameter_supported:true});
    if(path==="/keys")return json({keys:[jwk]});
    if(path==="/authorize"){
      request=url.searchParams;
      assert.equal(request.get("scope"),"openid");
      assert.equal(request.get("client_id"),client);
      assert.equal(request.get("redirect_uri"),app+"/");
      const params=new URLSearchParams({iss:issuer,state:request.get("state")});
      params.set(mode==="cancel"?"error":"code",mode==="cancel"?"access_denied":"fixture");
      return route.fulfill({contentType:"text/html",body:`<script>location.replace(${JSON.stringify(app+"/?"+params)})</script>`});
    }
    if(path==="/token"){
      exchanges++;
      if(mode==="offline")return route.abort();
      const verifier=new URLSearchParams(req.postData()).get("code_verifier");
      assert.equal(createHash("sha256").update(verifier).digest("base64url"),request.get("code_challenge"));
      const iat=Math.floor(Date.now()/1000);
      const input=encode({alg:"RS256",kid:"lab"})+"."+encode({iss:issuer,aud:client,sub:"fixture",
        iat,exp:iat+120,nonce:request.get("nonce")});
      return json({token_type:"Bearer",access_token:"fixture-access",
        id_token:input+"."+sign("RSA-SHA256",Buffer.from(input),privateKey).toString("base64url")});
    }
    return route.abort();
  });
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  const login="Sign in with Keylo", logout="Sign out of ForgeLab";
  await page.goto(app+"/#account");
  await click(login);
  await page.getByText(/Sign-in not completed/).waitFor();
  assert.equal(exchanges,0);
  mode="offline";
  await click(login);
  await page.getByText(/Identity service unavailable/).waitFor();
  mode="ok";
  await click("Retry");
  await page.waitForURL(app+"/#home",{timeout:4000});
  await page.locator('[data-area="account"]').click();
  await page.getByText("Keylo member · Public labs").waitFor();
  assert.equal(page.url(),app+"/#account");
  assert.doesNotMatch(await page.evaluate(()=>JSON.stringify([sessionStorage,localStorage])),/fixture-access|pending.v1|eyJ/);
  await click(logout);
  await page.goto(app+"/#environment");
  await page.locator('[data-area="account"]').click();
  await click(login);
  await page.waitForURL(app+"/#environment",{timeout:4000});
  await page.locator('[data-area="account"]').click();
  await page.getByText("Keylo member · Public labs").waitFor();
  await page.reload();
  await page.getByText(/Guest · Public labs available/).waitFor();
  assert.equal(exchanges,3);
  assert.deepEqual(errors,[]);
  console.log("Keylo synthetic callback, cancellation, retry, sign-out and reload passed.");
} finally {await browser.close()}
