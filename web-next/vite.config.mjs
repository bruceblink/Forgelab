import {defineConfig} from "vite";
const headers = {
  "Cross-Origin-Opener-Policy":"same-origin",
  "Cross-Origin-Embedder-Policy":"require-corp"
};
export default defineConfig({
  base: "/",
  publicDir: false,
  worker: {format:"es", rollupOptions:{output:{entryFileNames:"assets/worker-v2-[hash].js"}}},
  server: {host: "127.0.0.1", port: 4188, strictPort: true, headers},
  preview: {host: "127.0.0.1", port: 4188, strictPort: true, headers}
});
