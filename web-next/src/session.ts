import type {AccessSnapshot} from "./access-adapter.ts";

export function createSession(issuer:string) {
  const listeners=new Set<()=>void>();
  const channel=typeof BroadcastChannel==="function" ? new BroadcastChannel("forgelab.account") : null;
  let generation=0, expires=0, timer:number|undefined, redirecting=false;
  function snapshot(status:NonNullable<AccessSnapshot["status"]>,error?:string):AccessSnapshot {
    const authenticated=status==="authenticated";
    return {configured:true,provider:"keylo",authenticated,status,error,
      username:authenticated?"Keylo member":undefined,plan:authenticated?"Public labs":"guest",
      capabilities:{read:false,run:false,premium:false,admin:false}};
  }
  let current=snapshot("checking");
  function publish(next:AccessSnapshot){
    current=next;
    for(const listener of listeners)listener();
  }
  async function post(path:string,body=""){
    const response=await fetch("/auth/"+path,{method:"POST",body,credentials:"same-origin",mode:"same-origin",
      cache:"no-store",redirect:"error",headers:{"X-ForgeLab":"account"},signal:AbortSignal.timeout(30000)});
    if(response.status===400 && path==="callback")return {denied:true};
    if(!response.ok)throw Error("Account unavailable");
    return response.json();
  }
  function checkExpiry(){
    clearTimeout(timer);
    if(!current.authenticated)return;
    const remaining=expires-Date.now();
    if(remaining<=0)publish(snapshot("signed_out","session_expired"));
    else timer=window.setTimeout(checkExpiry,Math.min(remaining,2147483647));
  }
  async function initializeAuth(){
    const url=new URL(location.href);
    const callback=["code","state","error"].some(k=>url.searchParams.has(k));
    if(callback)history.replaceState(null,"","/#account");
    const id=++generation;
    redirecting=false;
    try {
      if(callback){
        if(url.pathname!=="/")return publish(snapshot("denied"));
        const result=await post("callback",url.search.slice(1));
        if(id!==generation)return;
        if(result.denied)return publish(snapshot("denied"));
      }
      // Read back the HttpOnly cookie; a successful exchange alone is not a session.
      const result=await post("session");
      if(id!==generation)return;
      if(!Number.isSafeInteger(result.expires))throw Error("Invalid session");
      const priorExpiry=expires;
      expires=result.expires*1000;
      if(expires<=Date.now()){
        if(callback)throw Error("Cookie unavailable");
        publish(snapshot("signed_out",current.authenticated && Date.now()>=priorExpiry?"session_expired":undefined));
      }else{
        publish(snapshot("authenticated"));
        if(callback)channel?.postMessage("changed");
      }
      checkExpiry();
    }catch{if(id===generation)publish(snapshot("unavailable"))}
  }
  async function login(){
    if(current.status==="checking")return;
    const id=++generation;
    publish(snapshot("checking"));
    try {
      const target=new URL((await post("start")).url);
      if(id!==generation)return;
      if(target.origin!==issuer)throw Error("Unexpected issuer");
      redirecting=true;
      location.assign(target);
    } catch {if(id===generation)publish(snapshot("unavailable"))}
  }
  async function logout(){
    const id=++generation;
    clearTimeout(timer);
    publish(snapshot("checking"));
    try {
      await post("logout");
      if(id!==generation)return;
      expires=0;
      publish(snapshot("signed_out"));
      channel?.postMessage("changed");
    }catch{if(id===generation)publish(snapshot("unavailable","logout_unconfirmed"))}
  }
  function resume(){
    if(redirecting || current.status!=="checking")void initializeAuth();
  }
  channel?.addEventListener("message",resume);
  return {initializeAuth,login,logout,checkExpiry,resume,
    getAuthSnapshot:()=>current.authenticated && expires<=Date.now()?snapshot("signed_out","session_expired"):current,
    onAuthChange(fn:()=>void){listeners.add(fn);return ()=>listeners.delete(fn)}
  };
}
