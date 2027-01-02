// Isolated component test. Never contact a provider or load a user profile.
import {chromium} from "../../web/node_modules/playwright/index.mjs";
import {stripTypeScriptTypes} from "node:module";
import {readFile} from "node:fs/promises";
import assert from "node:assert/strict";

const browser = await chromium.launch({headless:true});
try {
  const page = await browser.newPage();
  const modules = new Map();
  for (const name of ["account","access-adapter"]) {
    modules.set("/"+name+".ts",stripTypeScriptTypes(await readFile(new URL("../src/"+name+".ts",import.meta.url),"utf8")));
  }
  await page.route("**/*",route=>{
    const url = new URL(route.request().url());
    if (url.origin !== "https://account.invalid") return route.abort();
    if (url.pathname === "/") return route.fulfill({contentType:"text/html",body:"<main></main>"});
    if (!modules.has(url.pathname)) return route.abort();
    return route.fulfill({contentType:"text/javascript",body:modules.get(url.pathname)});
  });
  await page.goto("https://account.invalid/");
  await page.evaluate(async()=>{
    const {mountAccount} = await import("/account.ts");
    let state = {provider:"keystone",configured:true,status:"signed_out",authenticated:false};
    const listeners = new Set();
    window.publish = patch=>{state={...state,...patch};for(const listener of listeners) listener()};
    window.dispose = mountAccount(document.querySelector("main"),{
      getAuthSnapshot:()=>state,
      onAuthChange:fn=>{listeners.add(fn);return ()=>listeners.delete(fn)},
      initializeAuth:async()=>window.publish({status:"signed_out",authenticated:false,error:undefined}),
      login:async()=>window.publish({status:"authenticated",authenticated:true,username:"<b>tester</b>",plan:"pro",
        capabilities:{admin:true,read:true,premium:false,run:true}}),
      logout:()=>window.publish({status:"signed_out",authenticated:false,error:undefined})
    });
    window.listenerCount = ()=>listeners.size;
  });
  const button = name=>page.getByRole("button",{name,exact:true});
  await button("Sign in with Keylo").click();
  assert.match(await page.innerText("main"),/<b>tester<\/b>/);
  assert.equal(await page.locator("main b").count(),0);
  assert.match(await page.innerText("main"),/Administrator/);
  await button("Sign out of ForgeLab").click();
  assert.doesNotMatch(await page.innerText("main"),/Administrator|tester/);
  await button("Sign in with Keylo").click();
  await page.evaluate(()=>window.publish({status:"denied"}));
  assert.doesNotMatch(await page.innerText("main"),/Administrator|tester/);
  await page.evaluate(()=>window.publish({status:"unavailable",error:"logout_unconfirmed"}));
  await button("Retry sign out").click();
  await button("Sign in with Keylo").waitFor({timeout:2000});
  await page.evaluate(()=>window.dispose());
  assert.equal(await page.evaluate(()=>window.listenerCount()),0);
  console.log("Account controls, revocation and cleanup passed (synthetic).");
} finally {await browser.close()}
