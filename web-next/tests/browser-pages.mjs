// Build with VITE_KEYLO_SESSION=pages, VITE_KEYLO_ISSUER=https://id.invalid.
// Only the issuer is synthetic. Chromium processes real Set-Cookie headers on loopback.
import {chromium} from "../../web/node_modules/playwright/index.mjs";
import {createHandler} from "../functions-src/session.mjs";
import {generateKeyPairSync,randomBytes,sign,createHash} from "node:crypto";
import {createServer} from "node:http";
import {readFile} from "node:fs/promises";
import assert from "node:assert/strict";
const issuer="https://id.invalid", client="synthetic-lab";
const env={FORGELAB_SESSION_KEY:randomBytes(32).toString("base64url")};
const {publicKey,privateKey}=generateKeyPairSync("rsa",{modulusLength:2048});
const jwk={...publicKey.export({format:"jwk"}),kid:"lab",alg:"RS256"};
const encode=value=>Buffer.from(JSON.stringify(value)).toString("base64url");
let request, mode="cancel", exchanges=0;
globalThis.fetch=async (input,init)=>{
  const url=new URL(input);
  assert.equal(url.origin,issuer);
  if(url.pathname==="/.well-known/openid-configuration")return Response.json({issuer,authorization_endpoint:issuer+"/authorize",
    token_endpoint:issuer+"/token",jwks_uri:issuer+"/keys",authorization_response_iss_parameter_supported:true});
  if(url.pathname==="/keys")return Response.json({keys:[jwk]});
  assert.equal(url.pathname,"/token");
  exchanges++;
  if(mode==="offline")throw Error("test offline");
  const verifier=new URLSearchParams(init.body).get("code_verifier");
  assert.equal(createHash("sha256").update(verifier).digest("base64url"),request.get("code_challenge"));
  const iat=Math.floor(Date.now()/1000);
  const data=encode({alg:"RS256",kid:"lab"})+"."+encode({iss:issuer,aud:client,sub:"fixture",
    iat,exp:iat+(mode==="short"?3:120),nonce:request.get("nonce")});
  return Response.json({token_type:"Bearer",access_token:"fixture-access",
    id_token:data+"."+sign("RSA-SHA256",Buffer.from(data),privateKey).toString("base64url")});
};
const server=createServer(async(req,res)=>{
  if(req.url.startsWith("/auth/")){
    let body="";
    for await (const chunk of req)body+=chunk;
    const response=await handler(new Request(app+req.url,{method:req.method,headers:req.headers,body}),env);
    assert.match(response.headers.get("Cache-Control"),/no-store/);
    res.writeHead(response.status,{"Content-Type":"application/json","Set-Cookie":response.headers.getSetCookie()});
    return res.end(await response.text());
  }
  const file=new URL(req.url,app).pathname;
  if(file!=="/" && !/^\/assets\/[\w.-]+\.(js|css)$/.test(file))return res.writeHead(404).end();
  res.setHeader("Content-Type",file.endsWith(".js")?"text/javascript":file.endsWith(".css")?"text/css":"text/html");
  res.end(await readFile(new URL("../dist"+(file==="/"?"/index.html":file),import.meta.url)));
});
await new Promise(resolve=>server.listen(0,"127.0.0.1",resolve));
const app="http://127.0.0.1:"+server.address().port;
const handler=createHandler(app,issuer,client);
const browser=await chromium.launch({headless:true});
try {
  const context=await browser.newContext({serviceWorkers:"block"});
  context.setDefaultTimeout(6000);
  await context.route("**/*",route=>{
    const url=new URL(route.request().url());
    if(url.origin===app)return route.continue();
    if(url.origin!==issuer || url.pathname!=="/authorize")return route.abort();
    request=url.searchParams;
    assert.equal(request.get("scope"),"openid");
    assert.equal(request.get("redirect_uri"),app+"/");
    const params=new URLSearchParams({iss:issuer,state:request.get("state")});
    params.set(mode==="cancel"?"error":"code",mode==="cancel"?"access_denied":"fixture");
    return route.fulfill({contentType:"text/html",body:`<script>location.replace(${JSON.stringify(app+"/?"+params)})</script>`});
  });
  const page=await context.newPage();
  const click=name=>page.getByRole("button",{name,exact:true}).click();
  const login="Sign in with Keylo", logout="Sign out of ForgeLab";
  const member=p=>p.getByText("Keylo member · Public labs").waitFor();
  const [lab]=JSON.parse(await readFile(new URL("../src/catalog.generated.json",import.meta.url),"utf8"));
  const workspace=app+"/#workspace/"+lab.digest;
  await page.goto(workspace);
  await page.locator('[data-area="account"]').click();
  await click(login);
  await page.getByText(/Sign-in not completed/).waitFor();
  assert.equal(exchanges,0);
  mode="offline";
  await click(login);
  await page.getByText(/Identity service unavailable/).waitFor();
  mode="ok";
  await click("Retry");
  await page.waitForURL(workspace,{timeout:4000});
  assert.equal(await page.evaluate(()=>sessionStorage.getItem("forgelab.login.destination")),null);
  await page.locator('[data-area="account"]').click();
  await member(page);
  assert.equal(page.url(),app+"/#account");
  const cookies=await context.cookies();
  assert.equal(cookies.length,1);
  assert.ok(cookies[0].httpOnly && cookies[0].secure && cookies[0].sameSite==="Lax");
  assert.equal(await page.evaluate(()=>document.cookie),"");
  await page.reload();
  await member(page);
  const second=await context.newPage();
  await second.goto(app+"/#account");
  await member(second);
  await click(logout);
  await second.getByText(/Guest · Public labs available/).waitFor();
  assert.equal((await context.cookies()).length,0);
  mode="short";
  await page.goto(app+"/#environment");
  await page.locator('[data-area="account"]').click();
  await click(login);
  await page.waitForURL(app+"/#environment",{timeout:4000});
  await page.locator('[data-area="account"]').click();
  await member(page);
  await page.getByText(/Session expired/).waitFor();
  await page.reload();
  await page.getByText(/Guest · Public labs available/).waitFor();
  assert.equal(exchanges,3);
  console.log("Pages: consent refusal, retry, cookie, reload, cross-tab logout and expiry passed.");
} finally {server.close();await browser.close()}
