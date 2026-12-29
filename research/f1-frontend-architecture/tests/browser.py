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

def verify(page, base, evidence):
    rows = []
    page.goto(base)
    page.get_by_role("heading", name="Experiment Catalog", exact=True).wait_for()
    require(page.locator(".cards li").count() == 5, "five actual entries")
    digest_url = page.locator(".cards h2 a").first.get_attribute("href")
    for width, height in [(1440, 900), (1280, 800), (768, 1024), (390, 844)]:
        page.set_viewport_size({"width": width, "height": height})
        for theme in ("light", "dark"):
            page.select_option("#theme", theme)
            for size in (16, 32):
                page.evaluate("(size) => document.documentElement.style.fontSize = size + 'px'", size)
                for route, heading in [("#catalog", "Experiment Catalog"), (digest_url, "Go errgroup cancellation")]:
                    page.evaluate("(hash) => location.hash = hash", route)
                    page.get_by_role("heading", name=heading, exact=True).wait_for()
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
    page.evaluate("location.hash = '#catalog'")
    page.get_by_role("heading", name="Experiment Catalog", exact=True).wait_for()
    search = page.get_by_role("searchbox", name="Search experiments")
    search.fill("sample summary")
    require(page.locator(".cards li").count() == 1, "real search match")
    search.fill("no matching experiment xyz")
    require(page.locator(".cards li").count() == 0, "empty search")
    require(page.get_by_text("No matching experiments.", exact=True).is_visible(), "empty message")
    search.fill("")
    page.locator(".cards h2 a").first.click()
    page.get_by_role("heading", name="Go errgroup cancellation").wait_for()
    require(page.locator("h1").evaluate("(h)=>document.activeElement===h"), "route focus")
    require(page.get_by_text("src/taskgroup/run.go", exact=True).is_visible(), "edit scope")
    page.go_back()
    page.get_by_role("heading", name="Experiment Catalog").wait_for()
    page.evaluate("location.hash='#workspace/'+'0'.repeat(64)")
    page.get_by_text("This experiment identity is not in the registered catalog.").wait_for()
    require(page.locator("dl").count() == 0, "invalid route does not resolve default")
    page.get_by_role("link",name="Return to catalog").click()
    page.get_by_role("heading",name="Experiment Catalog").wait_for()
    page.locator("#skip").focus()
    page.keyboard.press("Enter")
    require(page.locator("h1").evaluate("(h)=>document.activeElement===h"), "keyboard skip")
    for area, title in [("home","Workspace Home"),("workspace","Experiment Workspace"),("evidence","Runs & Evidence"),
                        ("environment","Environment & System"),("account","Account & Access")]:
        page.locator(f'[data-area="{area}"]').click()
        page.get_by_role("heading",name=title,exact=True).wait_for()
        require(page.locator(f'[data-area="{area}"]').get_attribute("aria-current") == "page", area)
    require(page.get_by_text("No identity provider or entitlement has been queried.",exact=False).is_visible(),"unknown identity")
    require(page.get_by_role("button",name="Run",exact=True).count() == 0,"no execution control")
    state = page.evaluate("""async () => ({
        local: localStorage.length, session: sessionStorage.length,
        databases: typeof indexedDB.databases === 'function' ? (await indexedDB.databases()).length : null,
        workers: window.__workers, serviceWorkers: (await navigator.serviceWorker.getRegistrations()).length
    })""")
    require(state == {"local":0,"session":0,"databases":0,"workers":0,"serviceWorkers":0}, f"unexpected persistent/runtime access: {state}")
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
                context.add_init_script("""window.__workers=0; const Original=window.Worker;
                    window.Worker=class extends Original {constructor(...a){window.__workers++;super(...a)}};""")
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
