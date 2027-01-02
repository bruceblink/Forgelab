import {build} from "vite";
import {writeFile} from "node:fs/promises";
// Keep the private function outside the public asset manifest.
await build({configFile:false,publicDir:false,build:{outDir:".cache/login",emptyOutDir:true,
  lib:{entry:"functions-src/worker.mjs",formats:["es"],fileName:()=>"_worker.js"}}});
await writeFile(".cache/login/_routes.json",JSON.stringify({version:1,include:["/auth/*"],exclude:[]}));
