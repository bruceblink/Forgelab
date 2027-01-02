import * as oauth from "oauth4webapi";
import type {AccessSnapshot} from "./access-adapter.ts";

const pendingKey = "forgelab.keylo.pending.v1";
const lifetime = 600_000;
const options = () => ({signal:AbortSignal.timeout(12_000)});
type Status = NonNullable<AccessSnapshot["status"]>;

// Only a public SPA client. Identity alone never authorizes premium or admin actions.
export function createKeylo(issuer: string, clientId: string) {
  const configured = !!issuer && !!clientId;
  const redirect = location.origin + "/";
  const client: oauth.Client = {client_id:clientId,id_token_signed_response_alg:"RS256",[oauth.clockTolerance]:0};
  const listeners = new Set<() => void>();
  const blank = (status: Status): AccessSnapshot => ({
    configured,provider:configured?"keylo":"guest",authenticated:false,plan:"guest",username:undefined,
    status:configured?status:undefined,error:undefined,
    capabilities:{read:false,run:false,premium:false,admin:false}
  });
  let current = blank("signed_out");
  let expires = 0;
  let timer: number | undefined;
  let generation = 0;
  let redirecting = false;
  function discardPending() {
    redirecting = false;
    try { sessionStorage.removeItem(pendingKey); } catch { /* Storage may be disabled. */ }
  }
  function checkExpiry() {
    if (!current.authenticated) return;
    clearTimeout(timer);
    const remaining = expires - Date.now();
    if (remaining > 0) {
      timer = window.setTimeout(checkExpiry, Math.min(remaining, 2147483647));
      return;
    }
    expires = 0;
    publish({...blank("signed_out"),error:"session_expired"});
  }
  function resume() {
    // The back-forward cache can restore the page as it was just before navigation.
    if (redirecting) logout();
    else checkExpiry();
  }
  function publish(next: AccessSnapshot) {
    current = next;
    for (const fn of listeners) fn();
  }
  async function discover() {
    const url = new URL(issuer);
    if (url.protocol !== "https:" || url.origin !== issuer) throw Error("Invalid issuer");
    const server = await oauth.processDiscoveryResponse(url,await oauth.discoveryRequest(url,options()));
    for (const endpoint of [server.authorization_endpoint,server.token_endpoint,server.jwks_uri]) {
      if (!endpoint || new URL(endpoint).origin !== issuer) throw Error("Unexpected provider endpoint");
    }
    return server;
  }
  async function login() {
    if (!configured || current.status === "checking") return;
    const id = ++generation;
    publish(blank("checking"));
    try {
      const server = await discover();
      const verifier = oauth.generateRandomCodeVerifier();
      const challenge = await oauth.calculatePKCECodeChallenge(verifier);
      if (id !== generation) return;
      const state = oauth.generateRandomState();
      const nonce = oauth.generateRandomNonce();
      const url = new URL(server.authorization_endpoint!);
      url.search = new URLSearchParams({client_id:clientId,redirect_uri:redirect,scope:"openid",
        response_type:"code",state,nonce,code_challenge:challenge,code_challenge_method:"S256"}).toString();
      sessionStorage.setItem(pendingKey,JSON.stringify({state,nonce,verifier,issuer,clientId,time:Date.now()}));
      redirecting = true;
      location.assign(url);
    } catch {if (id === generation) {discardPending(); publish(blank("unavailable"))}}
  }
  async function initializeAuth() {
    const url = new URL(location.href);
    const params = url.searchParams;
    if (!params.has("code") && !params.has("error") && !params.has("state")) {
      if (configured) discardPending();
      if (!current.authenticated) publish(blank("signed_out"));
      return;
    }
    history.replaceState(null,"", "/#account");
    const id = ++generation;
    publish(blank("checking"));
    try {
      const raw = sessionStorage.getItem(pendingKey);
      sessionStorage.removeItem(pendingKey);
      redirecting = false;
      const p = raw && JSON.parse(raw);
      if (!configured || !p || url.pathname !== "/" || p.issuer !== issuer || p.clientId !== clientId ||
          !Number.isFinite(p.time) || Date.now()<p.time || Date.now()-p.time>lifetime ||
          ![p.state,p.verifier,p.nonce].every(v=>typeof v === "string" && v.length >= 32) ||
          params.getAll("iss").length !== 1 || params.get("iss") !== issuer ||
          params.getAll("state").length !== 1 || params.get("state") !== p.state ||
          params.has("error") || params.getAll("code").length !== 1 || !params.get("code")) {
        publish(blank("denied"));
        return;
      }
      const server = await discover();
      const code = oauth.validateAuthResponse(server,client,params,p.state);
      const response = await oauth.authorizationCodeGrantRequest(server,client,oauth.None(),code,redirect,p.verifier,options());
      const result = await oauth.processAuthorizationCodeResponse(server,client,response,{expectedNonce:p.nonce,requireIdToken:true});
      await oauth.validateApplicationLevelSignature(server,response,options());
      const claims = oauth.getValidatedIdTokenClaims(result);
      const now = Date.now();
      if (!claims || !claims.sub || claims.iat*1000 > now+30_000 || claims.iat*1000 < p.time-30_000 ||
          claims.exp*1000 <= now) throw Error("Invalid identity");
      if (id !== generation) return;
      expires = claims.exp*1000;

      publish({...blank("authenticated"),authenticated:true,username:"Keylo member",plan:"Public labs"});
      checkExpiry();
    } catch {if (id === generation) publish(blank("unavailable"))}
  }
  function logout() {
    generation++;
    discardPending();
    clearTimeout(timer);
    expires = 0;
    publish(blank("signed_out"));
  }
  return {login,logout,initializeAuth,resume,checkExpiry,
    getAuthSnapshot:()=>current.authenticated && Date.now()>=expires ? {...blank("signed_out"),error:"session_expired"} : current,
    onAuthChange(fn:()=>void){listeners.add(fn);return ()=>listeners.delete(fn)}
  };
}
