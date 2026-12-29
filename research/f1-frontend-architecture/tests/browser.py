"""Real Chromium checks for the isolated F1 catalog candidate (not product E2E)."""
import argparse
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
import json
from pathlib import Path
from threading import Thread
from playwright.sync_api import sync_playwright

ROOT = Path(__file__).resolve().parents[1]

def require(condition, detail):
    if not condition:
        raise AssertionError(detail)

def wait_for_heading(page, title):
    page.get_by_role("heading", name=title, level=1, exact=True).wait_for()

def navigate_hash(page, route):
    # Wait for the application's hashchange handler to render the new route.
    page.evaluate("""async (hash) => {
        if (location.hash === hash) return;
        await new Promise(resolve => {
            window.addEventListener('hashchange', resolve, {once:true});
            location.hash = hash;
        });
    }""", route)

def verify_isolation(page):
    state = page.evaluate("""async () => ({
        local: localStorage.length, session: sessionStorage.length,
        databases: typeof indexedDB.databases === 'function' ? (await indexedDB.databases()).length : null,
        workers: window.__workers, serviceWorkers: (await navigator.serviceWorker.getRegistrations()).length
    })""")
    require(state == {"local":0,"session":0,"databases":0,"workers":0,"serviceWorkers":0},
            f"unexpected persistent/runtime access: {state}")
    activity = page.evaluate("window.__activity")
    require(activity == {"storage":0,"indexedDB":0,"serviceWorker":0},
            f"unexpected storage or service worker activity: {activity}")
    return state

def verify_route(page, route, heading, digest):
    navigate_hash(page, route)
    wait_for_heading(page, heading)
    require(page.evaluate("location.hash") == route, f"route identity: {route}")
    require(page.locator("h1").evaluate("(h)=>document.activeElement===h"), f"route focus: {route}")
    area = "catalog" if route == "#catalog" else "workspace"
    require(page.locator(f'[data-area="{area}"]').get_attribute("aria-current") == "page", area)
    if area == "catalog":
        require(page.locator(".cards li").count() == 5, "catalog entries")
        require(page.get_by_role("searchbox",name="Search experiments").is_visible(), "catalog search")
        require(page.get_by_text("Execution is not connected in this research build.",exact=False).is_visible(),
                "catalog execution boundary")
    else:
        require(page.locator("dl").count() == 1, "workspace details")
        require(page.get_by_text(digest,exact=True).is_visible(), "workspace manifest identity")
        require(page.get_by_text("src/taskgroup/run.go",exact=True).is_visible(), "edit scope")
        require(page.get_by_text("Source editor, Run, Stop, reset and history are not connected in this candidate. No action can start a Guest.",exact=True).is_visible(),
                "workspace execution boundary")
    for action in ("Run", "Stop", "Reset"):
        require(page.get_by_role("button",name=action,exact=True).count() == 0, f"no {action} control")
    verify_isolation(page)

def verify(page, base, evidence):
    rows = []
    page.goto(base)
    wait_for_heading(page, "Experiment Catalog")
    require(page.locator(".cards li").count() == 5, "five actual entries")
    digest_url = page.locator(".cards h2 a").first.get_attribute("href")
    for width, height in [(1440, 900), (1280, 800), (768, 1024), (390, 844)]:
        page.set_viewport_size({"width": width, "height": height})
        for theme in ("light", "dark"):
            page.select_option("#theme", theme)
            for size in (16, 32):
                page.evaluate("(size) => document.documentElement.style.fontSize = size + 'px'", size)
                for route, heading in [("#catalog", "Experiment Catalog"), (digest_url, "Go errgroup cancellation")]:
                    verify_route(page, route, heading, digest_url.split("/")[-1])
                    result = page.evaluate("""() => ({
                        width: innerWidth, scroll: document.documentElement.scrollWidth,
                        root: parseFloat(getComputedStyle(document.documentElement).fontSize),
                        theme: document.documentElement.dataset.theme,
                        current: document.querySelectorAll('[aria-current=page]').length
                    })""")
                    require(result == {"width": width, "scroll": width, "root": size, "theme": theme, "current": 1},
                            f"layout mismatch: {width} {theme} {size} {route} {result}")
                    rows.append({"viewport": [width,height],"theme":theme,"root_px":size,"area":heading,"observed":result})
                    if size == 16 and width in (1440, 390):
                        page.screenshot(path=str(evidence / f"{width}-{theme}-{route.split('/')[0][1:]}.png"))
    page.set_viewport_size({"width": 390, "height": 844})
    navigate_hash(page, "#catalog")
    wait_for_heading(page, "Experiment Catalog")
    search = page.get_by_role("searchbox", name="Search experiments")
    search.fill("sample summary")
    require(page.locator(".cards li").count() == 1, "real search match")
    search.fill("no matching experiment xyz")
    require(page.locator(".cards li").count() == 0, "empty search")
    require(page.get_by_text("No matching experiments.", exact=True).is_visible(), "empty message")
    verify_isolation(page)
    search.fill("")
    page.locator(".cards h2 a").first.click()
    wait_for_heading(page, "Go errgroup cancellation")
    require(page.locator("h1").evaluate("(h)=>document.activeElement===h"), "route focus")
    require(page.get_by_text("src/taskgroup/run.go", exact=True).is_visible(), "edit scope")
    verify_isolation(page)
    page.go_back()
    wait_for_heading(page, "Experiment Catalog")
    navigate_hash(page, "#workspace/" + "0" * 64)
    wait_for_heading(page, "Choose an experiment")
    page.get_by_text("This experiment identity is not in the registered catalog.").wait_for()
    require(page.locator("dl").count() == 0, "invalid route does not resolve default")
    verify_isolation(page)
    page.get_by_role("link",name="Return to catalog").click()
    wait_for_heading(page, "Experiment Catalog")
    page.locator("#skip").focus()
    page.keyboard.press("Enter")
    require(page.locator("h1").evaluate("(h)=>document.activeElement===h"), "keyboard skip")
    verify_isolation(page)
    for area, title in [("home","Workspace Home"),("workspace","Experiment Workspace"),("evidence","Runs & Evidence"),
                        ("environment","Environment & System"),("account","Account & Access")]:
        page.locator(f'[data-area="{area}"]').click()
        wait_for_heading(page, title)
        require(page.locator("h1").evaluate("(h)=>document.activeElement===h"), f"{area} focus")
        require(page.locator(f'[data-area="{area}"]').get_attribute("aria-current") == "page", area)
        verify_isolation(page)
    require(page.get_by_text("No identity provider or entitlement has been queried.",exact=False).is_visible(),"unknown identity")
    require(page.get_by_role("button",name="Run",exact=True).count() == 0,"no execution control")
    state = verify_isolation(page)
    return rows,state

def main():
    parser=argparse.ArgumentParser()
    parser.add_argument("--chromium",required=True)
    args=parser.parse_args()
    evidence=ROOT/"evidence"; evidence.mkdir(exist_ok=True)
    server=ThreadingHTTPServer(("127.0.0.1",0),partial(SimpleHTTPRequestHandler,directory=ROOT/"dist"))
    Thread(target=server.serve_forever,daemon=True).start()
    base=f"http://127.0.0.1:{server.server_port}/"
    errors=[]; external=[]
    try:
        with sync_playwright() as playwright:
            browser=playwright.chromium.launch(executable_path=args.chromium,args=["--no-sandbox","--disable-dev-shm-usage"])
            try:
                context=browser.new_context()
                context.add_init_script("""(() => {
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
                })()""")
                page=context.new_page()
                page.on("pageerror",lambda error: errors.append(str(error)))
                def reject_external(route):
                    if route.request.url.startswith(base): route.continue_()
                    else: external.append(route.request.url); route.abort()
                context.route("**/*",reject_external)
                rows,state=verify(page,base,evidence)
                require(not errors and not external,f"errors={errors}; external={external}")
                result={"browser":browser.version,"layouts":rows,"interaction":"passed","state":state,
                        "errors":errors,"external_requests":external}
                (evidence/"browser.json").write_text(json.dumps(result,indent=2)+"\n",encoding="utf-8")
                print(f"Chromium {browser.version}: {len(rows)}/{len(rows)} layout cases; workflow and isolation assertions passed")
            finally:
                browser.close()
    finally:
        server.shutdown(); server.server_close()

if __name__ == "__main__":
    main()
