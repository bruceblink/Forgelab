import {createHandler} from "./session.mjs";
const auth=createHandler("https://lab.likanug.top","https://keylo.likanug.top","forgelab-web");
export default {
  fetch(request,env){
    return new URL(request.url).pathname.startsWith("/auth/") ? auth(request,env) : env.ASSETS.fetch(request);
  }
};
