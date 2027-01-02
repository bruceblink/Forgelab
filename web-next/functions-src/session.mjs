import * as oauth from "oauth4webapi";
import {EncryptJWT, jwtDecrypt, base64url} from "jose";

const pending="__Host-forgelab-flow", session="__Host-forgelab-session";
const options=()=>({signal:AbortSignal.timeout(12000)});
const now=()=>Math.floor(Date.now()/1000);
function cookie(name,value,seconds){
  return name+"="+value+"; Max-Age="+seconds+"; Path=/; Secure; HttpOnly; SameSite=Lax";
}
function read(request,name){
  const pairs=(request.headers.get("cookie")||"").split(";").map(s=>s.trim()).filter(s=>s.startsWith(name+"="));
  return pairs.length===1 ? pairs[0].slice(name.length+1) : "";
}
async function seal(key,audience,data,exp){
  return new EncryptJWT(data).setProtectedHeader({alg:"dir",enc:"A256GCM"})
    .setAudience(audience).setIssuedAt().setExpirationTime(exp).encrypt(key);
}
async function open(key,audience,value){
  const {payload}=await jwtDecrypt(value,key,{audience,keyManagementAlgorithms:["dir"],
    contentEncryptionAlgorithms:["A256GCM"],requiredClaims:["iat","exp"]});
  return payload;
}

export function createHandler(origin,issuer,clientId){
  const redirect=origin+"/";
  const client={client_id:clientId,id_token_signed_response_alg:"RS256",[oauth.clockTolerance]:0};
  async function discover(){
    const url=new URL(issuer);
    const server=await oauth.processDiscoveryResponse(url,await oauth.discoveryRequest(url,options()));
    for(const endpoint of [server.authorization_endpoint,server.token_endpoint,server.jwks_uri]){
      if(!endpoint || new URL(endpoint).origin!==issuer)throw Error("Unexpected endpoint");
    }
    return server;
  }
  async function begin(key,reply){
    const server=await discover();
    const verifier=oauth.generateRandomCodeVerifier(), state=oauth.generateRandomState(), nonce=oauth.generateRandomNonce();
    const target=new URL(server.authorization_endpoint);
    target.search=new URLSearchParams({client_id:clientId,redirect_uri:redirect,scope:"openid",response_type:"code",
      state,nonce,code_challenge:await oauth.calculatePKCECodeChallenge(verifier),code_challenge_method:"S256"});
    const flow=await seal(key,pending,{state,nonce,verifier},now()+600);
    return reply({url:target.href},200,cookie(pending,flow,600));
  }
  async function finish(key,request,reply){
    const clear=cookie(pending,"",0);
    const deny=()=>reply({error:"denied"},400,clear);
    let flow;
    try {flow=await open(key,pending,read(request,pending))} catch {return deny()}
    const raw=await request.text();
    if(raw.length>8192)return deny();
    const params=new URLSearchParams(raw);
    if(["state","iss","code"].some(k=>params.getAll(k).length!==1 || !params.get(k)) ||
       params.get("state")!==flow.state || params.get("iss")!==issuer || params.has("error"))return deny();
    try {
      const server=await discover();
      const code=oauth.validateAuthResponse(server,client,params,flow.state);
      const response=await oauth.authorizationCodeGrantRequest(server,client,oauth.None(),code,redirect,flow.verifier,options());
      const result=await oauth.processAuthorizationCodeResponse(server,client,response,{expectedNonce:flow.nonce,requireIdToken:true});
      await oauth.validateApplicationLevelSignature(server,response,options());
      const claims=oauth.getValidatedIdTokenClaims(result);
      if(!claims?.sub || claims.iat<flow.iat-30 || claims.iat>now()+30 || claims.exp<=now())return deny();
      // Retain only the verified subject, never the provider tokens or permissions.
      const expires=Math.floor(claims.exp);
      const value=await seal(key,session,{sub:claims.sub},expires);
      return reply({expires},200,clear,cookie(session,value,expires-now()));
    } catch {return reply({error:"unavailable"},503,clear)}
  }
  return async (request,env)=>{
    const url=new URL(request.url);
    function reply(data,status=200,...cookies){
      const headers=new Headers({"Cache-Control":"private, no-store","X-Content-Type-Options":"nosniff"});
      for(const value of cookies)headers.append("Set-Cookie",value);
      return Response.json(data,{status,headers});
    }
    if(url.origin!==origin || request.method!=="POST" || request.headers.get("Origin")!==origin ||
       request.headers.get("X-ForgeLab")!=="account" || url.search)return reply({},403);
    if(url.pathname==="/auth/logout")return reply({},200,cookie(session,"",0),cookie(pending,"",0));
    try {
      const key=base64url.decode(env.FORGELAB_SESSION_KEY||"");
      if(key.length!==32)throw Error("Missing binding");
      if(url.pathname==="/auth/start")return await begin(key,reply);
      if(url.pathname==="/auth/callback")return await finish(key,request,reply);
      if(url.pathname!=="/auth/session")return reply({},404);
      const value=read(request,session);
      if(!value)return reply({expires:0});
      try {
        const identity=await open(key,session,value);
        if(!identity.sub)throw Error("Missing identity");
        return reply({expires:identity.exp});
      } catch {return reply({expires:0},200,cookie(session,"",0))}
    } catch {return reply({error:"unavailable"},503)}
  };
}
