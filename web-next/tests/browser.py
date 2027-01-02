"""F2 headless browser acceptance. Run with --chromium PATH [--suite layout|runs|all]."""
import argparse
from contextlib import contextmanager
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
import json
from pathlib import Path
from threading import Thread
from urllib.parse import urlsplit

from playwright.sync_api import sync_playwright

from browser_layout import verify_layout
from browser_runs import verify_runs
from browser_sources import verify_sources

ROOT = Path(__file__).resolve().parents[1]

WORKER_TRACE = """() => {
  const Native = window.Worker;
  if (!Native) return;
  window.__f2Workers = [];
  window.Worker = class extends Native {
    constructor(...args) {
      super(...args);
      this.record = {url:new URL(String(args[0]), location.href).href, terminated:0};
      window.__f2Workers.push(this.record);
    }
    terminate() {
      this.record.terminated++;
      return super.terminate();
    }
  };
}"""


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


class Handler(SimpleHTTPRequestHandler):
    extensions_map = {**SimpleHTTPRequestHandler.extensions_map, ".wasm": "application/wasm"}

    def end_headers(self):
        self.send_header("Cross-Origin-Opener-Policy", "same-origin")
        self.send_header("Cross-Origin-Embedder-Policy", "require-corp")
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def log_message(self, format, *args):
        pass


@contextmanager
def serve():
    require((ROOT / "dist/index.html").is_file(), "Build web-next/dist first")
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(Handler, directory=ROOT / "dist"))
    thread = Thread(target=server.serve_forever, daemon=True)
    thread.start()
    try:
        yield f"http://127.0.0.1:{server.server_port}"
    finally:
        server.shutdown()
        server.server_close()
        thread.join()


def catalog():
    raw = (ROOT.parent / "web/src/runtime/catalog.generated.mjs").read_text(encoding="utf-8")
    require("export default " in raw, "Unexpected compiled catalog format")
    return [entry["binding"] for entry in json.loads(raw.split("export default ", 1)[1].strip().removesuffix(";"))]


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--chromium", required=True)
    parser.add_argument("--suite", choices=("layout", "runs", "sources", "all"), default="all")
    args = parser.parse_args()
    require(version("playwright") == "1.65.2", "Playwright 1.65.2 is required")
    evidence = ROOT / "evidence"
    evidence.mkdir(exist_ok=True)
    errors, unexpected = [], []
    with serve() as base, sync_playwright() as playwright:
        browser = playwright.chromium.launch(executable_path=args.chromium, headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage"])
        try:
            def guard(route):
                request = route.request
                url = urlsplit(request.url)
                if request.method == "GET" and f"{url.scheme}://{url.netloc}" == base:
                    route.continue_()
                else:
                    unexpected.append({"method":request.method, "origin":f"{url.scheme}://{url.netloc}"})
                    route.abort()

            # A saved layout draft must not mask the missing-starter recovery test.
            def fresh_page():
                context = browser.new_context(service_workers="block", has_touch=True)
                context.add_init_script(f"({WORKER_TRACE})()")

                context.route("**/*", guard)
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("websocket", lambda socket: unexpected.append({"websocket":True}))
                page.set_default_timeout(15000)
                page.goto(base + "/")
                require(page.evaluate("crossOriginIsolated"), "Cross-origin isolation required")
                return page

            rows = catalog()
            result = {"playwright":version("playwright"), "chromium":browser.version, "headless":True}
            if args.suite in ("sources", "all"):
                page = fresh_page()
                result["sources"] = verify_sources(page, base, rows, ROOT / "dist", require)
                page.context.close()
            if args.suite in ("layout", "all"):
                page = fresh_page()
                result["layout"] = verify_layout(page, base, rows, evidence, require)
                page.context.close()
            if args.suite in ("runs", "all"):
                page = fresh_page()
                result["runs"] = verify_runs(page, base, rows, ROOT / "dist", require)
                page.context.close()
            require(not errors and not unexpected, f"Page errors: {errors}; unexpected requests: {unexpected}")
            result.update(page_errors=errors, unexpected_requests=unexpected)
            output = evidence / f"f2a-browser-{args.suite}.json"
            output.write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
            print(f"F2 browser acceptance passed: {output}")
        finally:
            browser.close()


if __name__ == "__main__":
    main()
