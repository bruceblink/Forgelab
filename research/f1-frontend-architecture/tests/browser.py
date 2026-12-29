"""Headless Chromium checks for the isolated F1 candidate."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from importlib.metadata import version
import json
from pathlib import Path
from threading import Thread

from playwright.sync_api import sync_playwright

from browser_checks import (
    require, verify_catalog_filters, verify_catalog_session, verify_expanded_source_and_offline, verify_first_dark_view,
    verify_isolation, verify_matrix, verify_navigation_links, verify_search_and_history,
    verify_selected_navigation, verify_shell_controls, verify_unselected_workspace,
)

ROOT = Path(__file__).resolve().parents[1]


class QuietHandler(SimpleHTTPRequestHandler):
    def log_message(self, format, *args):
        pass


ACTIVITY_WATCH = """(() => {
    window.__workers=0;
    window.__activity={storage:0,indexedDB:0,serviceWorker:0};
    for (const name of ['Worker','SharedWorker']) {
        if (!window[name]) continue;
        const Original=window[name];
        window[name]=class extends Original {
            constructor(...args){window.__workers++;super(...args)}
        };
    }
    function watch(prototype, names, activity) {
        for (const name of names) {
            const original=prototype[name];
            if (!original) continue;
            prototype[name]=function(...args) {
                window.__activity[activity]++;
                return original.apply(this,args);
            };
        }
    }
    watch(Storage.prototype,['getItem','setItem','removeItem','clear'],'storage');
    watch(IDBFactory.prototype,['open','deleteDatabase'],'indexedDB');
    watch(ServiceWorkerContainer.prototype,['register'],'serviceWorker');
})()"""


def verify(page, base, evidence):
    catalog = json.loads((ROOT / "src/catalog.generated.json").read_text(encoding="utf-8"))
    verify_first_dark_view(page, base, evidence)
    rows, digest_url = verify_matrix(page, base, evidence)
    verify_search_and_history(page, digest_url)
    verify_unselected_workspace(page)
    verify_navigation_links(page)
    verify_shell_controls(page)
    verify_catalog_filters(page, catalog)
    verify_catalog_session(page, catalog)
    verify_expanded_source_and_offline(page, catalog)
    verify_selected_navigation(page, catalog)
    return rows, verify_isolation(page)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--chromium", required=True)
    args = parser.parse_args()
    evidence = ROOT / "evidence"
    evidence.mkdir(exist_ok=True)
    server = ThreadingHTTPServer(("127.0.0.1", 0), partial(QuietHandler, directory=ROOT / "dist"))
    Thread(target=server.serve_forever, daemon=True).start()
    base = f"http://127.0.0.1:{server.server_port}/"
    errors, unexpected = [], []
    try:
        with sync_playwright() as playwright:
            browser = playwright.chromium.launch(
                executable_path=args.chromium, headless=True, args=["--no-sandbox", "--disable-dev-shm-usage"])
            try:
                context = browser.new_context()
                context.add_init_script(ACTIVITY_WATCH)

                def reject_unexpected(route):
                    request = route.request
                    static = request.method == "GET" and request.resource_type in ("document", "script", "stylesheet", "image")
                    if request.url.startswith(base) and static:
                        route.continue_()
                    else:
                        unexpected.append(request.url)
                        route.abort()

                context.route("**/*", reject_unexpected)
                page = context.new_page()
                page.on("pageerror", lambda error: errors.append(str(error)))
                page.on("websocket", lambda socket: unexpected.append(socket.url))
                rows, state = verify(page, base, evidence)
                require(not errors and not unexpected, f"errors={errors}; unexpected requests={unexpected}")
                result = {"playwright":version("playwright"),"browser":browser.version,"headless":True,
                          "layouts":rows,"interaction":"passed","state":state,
                          "errors":errors,"unexpected_requests":unexpected}
                (evidence / "f1c-browser.json").write_text(json.dumps(result, indent=2) + "\n", encoding="utf-8")
                print(f"Chromium {browser.version}: {len(rows)}/96 layouts; workflow and isolation passed")
            finally:
                browser.close()
    finally:
        server.shutdown()
        server.server_close()


if __name__ == "__main__":
    main()
