"""Browser acceptance checks for the isolated F1 candidate."""
from playwright.sync_api import expect


def require(condition, detail):
    if not condition:
        raise AssertionError(detail)


def wait_for_heading(page, title):
    heading = page.get_by_role("heading", name=title, level=1, exact=True)
    expect(heading).to_be_visible()
    return heading


def navigate_hash(page, route):
    # The listener resolves after the application's registered hash handler.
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


def verify_route(page, route, heading, area):
    navigate_hash(page, route)
    title = wait_for_heading(page, heading)
    expect(title).to_be_focused()
    require(page.evaluate("location.hash") == route, f"route identity: {route}")
    current = page.locator('[aria-current="page"]')
    expect(current).to_have_count(1)
    expect(page.locator(f'[data-area="{area}"]')).to_have_attribute("aria-current", "page")
    if area == "catalog":
        expect(page.locator(".cards li")).to_have_count(5)
        expect(page.get_by_role("searchbox", name="Search experiments")).to_be_visible()
        expect(page.get_by_text("Execution is not connected in this research build.", exact=False)).to_be_visible()
    elif route.startswith("#workspace/"):
        require(page.locator("dl").count() == 1, "workspace details")
        expect(page.get_by_text(route.split("/")[-1], exact=True)).to_be_visible()
        if heading == "Go errgroup cancellation":
            expect(page.get_by_text("src/taskgroup/run.go", exact=True)).to_be_visible()
        expect(page.get_by_text("Source editor, Run, Stop, reset and history are not connected in this candidate. No action can start a Guest.", exact=True)).to_be_visible()
    elif area == "workspace":
        expect(page.locator(".workspace-list li")).to_have_count(5)
        require(page.locator("dl").count() == 0, "unselected workspace has no detail")
    else:
        messages = {
            "home": "This candidate has not read local progress or saved drafts.",
            "evidence": "No run evidence has been read or generated.",
            "environment": "Environment readiness and offline cache have not been measured.",
            "account": "No identity provider or entitlement has been queried.",
        }
        expect(page.get_by_text(messages[area], exact=False)).to_be_visible()
    for action in ("Run", "Stop", "Reset"):
        require(page.get_by_role("button", name=action, exact=True).count() == 0, f"no {action} control")
    verify_isolation(page)


def layout_state(page):
    # Check rendered controls, including expanded menus and card links. Closed
    # details do not contribute visible descendants to the geometry check.
    return page.evaluate("""() => {
        const root = document.documentElement;
        const controls = [...document.querySelectorAll('a, button, input, select, summary, h1')];
        const offscreen = controls.filter(e => {
            if (!e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})) return false;
            for (let p = e.parentElement; p; p = p.parentElement) {
                if (p.tagName === 'DETAILS' && !p.open && !p.querySelector('summary')?.contains(e)) return false;
            }
            return e.getClientRects().length > 0;
        }).map(e => {
            const r = e.getBoundingClientRect();
            return {label:e.id || e.textContent.trim().slice(0,65) || e.tagName, x:r.left, right:r.right};
        }).filter(r => r.x < -1 || r.right > innerWidth + 1);
        return {width:innerWidth, scroll:root.scrollWidth, root:parseFloat(getComputedStyle(root).fontSize),
            theme:root.dataset.theme, current:document.querySelectorAll('[aria-current=page]').length, offscreen};
    }""")


def verify_layout(page, width, size, theme, route):
    result = layout_state(page)
    expected = {"width":width,"scroll":width,"root":size,"theme":theme,"current":1,"offscreen":[]}
    require(result == expected, f"layout mismatch: {width} {theme} {size} {route} {result}")
    return result


def verify_settings(page, width, size, theme):
    toggle = page.locator("#settings-toggle")
    panel = page.locator("#settings-panel")
    expect(toggle).to_have_attribute("aria-expanded", "false")
    toggle.click()
    expect(toggle).to_have_attribute("aria-expanded", "true")
    expect(panel).to_be_visible()
    verify_layout(page, width, size, theme, "expanded settings")
    page.locator('#settings-panel a[href="#account"]').focus()
    page.keyboard.press("Escape")
    expect(panel).to_be_hidden()
    expect(toggle).to_be_focused()
    expect(toggle).to_have_attribute("aria-expanded", "false")


def verify_first_dark_view(page, base, evidence):
    page.set_viewport_size({"width":390,"height":844})
    page.emulate_media(color_scheme="dark")
    page.goto(base)
    wait_for_heading(page, "Experiment Catalog")
    expect(page.locator("#theme")).to_have_value("system")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    require(page.evaluate("parseFloat(getComputedStyle(document.documentElement).fontSize)") == 16,
            "initial root font size")
    first = page.locator(".cards li").first
    expect(first.locator("h2 a")).to_have_text("Go errgroup cancellation")
    expect(first.locator('a[aria-label^="Open experiment"]')).to_be_in_viewport(ratio=1)
    radius = page.locator(".cards").evaluate("""e => {
        const style = getComputedStyle(e);
        return [style.borderTopLeftRadius, style.borderTopRightRadius,
            style.borderBottomRightRadius, style.borderBottomLeftRadius];
    }""")
    require(radius == ["10px"] * 4, f"catalog panel corner radii: {radius}")
    require(page.evaluate("scrollY") == 0, "first action must be visible before scrolling")
    page.screenshot(path=str(evidence / "f1c-first-dark-390.png"))
    verify_isolation(page)


def verify_matrix(page, base, evidence):
    rows = []
    page.goto(base)
    wait_for_heading(page, "Experiment Catalog")
    expect(page.locator(".cards li")).to_have_count(5)
    digest_url = page.locator(".cards h2 a").first.get_attribute("href")
    routes = [
        ("#home", "Workspace Home", "home"),
        ("#catalog", "Experiment Catalog", "catalog"),
        (digest_url, "Go errgroup cancellation", "workspace"),
        ("#evidence", "Runs & Evidence", "evidence"),
        ("#environment", "Environment & System", "environment"),
        ("#account", "Account & Access", "account"),
    ]
    for width, height in [(1440,900),(1280,800),(768,1024),(390,844)]:
        page.set_viewport_size({"width":width,"height":height})
        for theme in ("light", "dark"):
            page.select_option("#theme", theme)
            expect(page.locator("html")).to_have_attribute("data-theme", theme)
            for size in (16, 32):
                page.evaluate("(size) => document.documentElement.style.fontSize = size + 'px'", size)
                for route, heading, area in routes:
                    verify_route(page, route, heading, area)
                    result = verify_layout(page, width, size, theme, route)
                    rows.append({"viewport":[width,height],"theme":theme,"root_px":size,
                                 "area":heading,"observed":result})
                    if size == 16 and width in (1440, 390):
                        page.evaluate("window.scrollTo(0, 0)")
                        page.screenshot(path=str(evidence / f"f1c-{width}-{theme}-{area}.png"))
                verify_settings(page, width, size, theme)
                verify_layout(page, width, size, theme, "#account with settings dismissed")
    require(len(rows) == 96, "layout matrix must contain 96 cases")
    return rows, digest_url


def verify_search_and_history(page, digest_url):
    navigate_hash(page, "#catalog")
    wait_for_heading(page, "Experiment Catalog")
    search = page.get_by_role("searchbox", name="Search experiments")
    search.fill("sample summary")
    expect(page.locator(".cards li")).to_have_count(1)
    expect(page.locator(".cards h2 a")).to_have_text("Go sample summary")
    search.fill("no matching experiment xyz")
    expect(page.locator(".cards li")).to_have_count(0)
    expect(page.get_by_text("No matching experiments.", exact=True)).to_be_visible()
    verify_isolation(page)
    search.fill("")
    page.locator(".cards h2 a").first.click()
    expect(wait_for_heading(page, "Go errgroup cancellation")).to_be_focused()
    require(page.evaluate("location.hash") == digest_url, "clicked detail identity")
    expect(page.get_by_text("src/taskgroup/run.go", exact=True)).to_be_visible()
    verify_isolation(page)
    page.go_back()
    expect(wait_for_heading(page, "Experiment Catalog")).to_be_focused()
    page.go_forward()
    expect(wait_for_heading(page, "Go errgroup cancellation")).to_be_focused()
    page.go_back()
    expect(wait_for_heading(page, "Experiment Catalog")).to_be_focused()
    navigate_hash(page, "#workspace/" + "0" * 64)
    wait_for_heading(page, "Choose an experiment")
    expect(page.get_by_text("This experiment identity is not in the registered catalog.")).to_be_visible()
    require(page.locator("dl").count() == 0, "invalid route does not resolve default")
    verify_isolation(page)
    page.get_by_role("link", name="Return to catalog").click()
    wait_for_heading(page, "Experiment Catalog")
    page.locator("#skip").focus()
    page.keyboard.press("Enter")
    expect(page.locator("h1")).to_be_focused()
    verify_isolation(page)


def verify_shell_controls(page):
    for shortcut, origin in [("Control+k", "#home"), ("Meta+k", "#evidence")]:
        navigate_hash(page, origin)
        page.keyboard.press(shortcut)
        wait_for_heading(page, "Experiment Catalog")
        expect(page.locator("#search")).to_be_focused()
    toggle = page.locator("#settings-toggle")
    panel = page.locator("#settings-panel")
    for area, title in [("environment","Environment & System"),("account","Account & Access")]:
        toggle.click()
        panel.locator(f'a[href="#{area}"]').click()
        expect(wait_for_heading(page, title)).to_be_focused()
        expect(panel).to_be_hidden()
        expect(page.locator(f'[data-area="{area}"]')).to_have_attribute("aria-current", "page")
    toggle.click()
    panel.locator('a[href="#account"]').click()
    expect(panel).to_be_hidden()
    expect(wait_for_heading(page, "Account & Access")).to_be_focused()
    toggle.click()
    panel.locator('a[href="#account"]').focus()
    page.keyboard.press("Tab")
    expect(panel).to_be_hidden()
    require(page.evaluate("!document.querySelector('#settings-panel').contains(document.activeElement)"),
            "Tab must move focus outside the closed settings panel")
    page.emulate_media(color_scheme="light")
    page.select_option("#theme", "system")
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    page.emulate_media(color_scheme="dark")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.select_option("#theme", "light")
    expect(page.locator("html")).to_have_attribute("data-theme", "light")
    page.select_option("#theme", "dark")
    expect(page.locator("html")).to_have_attribute("data-theme", "dark")
    page.select_option("#theme", "light")
    verify_isolation(page)


def card_for(page, title):
    return page.locator(".cards li").filter(has=page.get_by_role("heading", name=title, exact=True))


def verify_source(page, row):
    card = card_for(page, row["title"])
    details = card.locator("details")
    expect(details).to_have_count(1)
    details.locator("summary").click()
    expect(details).to_have_attribute("open", "")
    for value in [row["source"]["repository"], row["source"]["commit"], row["source"]["tree"]]:
        expect(details).to_contain_text(value)
    for path in row["editableFiles"]:
        expect(details).to_contain_text(path)
    if row["source"]["stage_tag"]:
        expect(details).to_contain_text(row["source"]["stage_tag"])
    details.locator("summary").click()
    expect(details).not_to_have_attribute("open", "")


def verify_catalog_filters(page, catalog):
    navigate_hash(page, "#catalog")
    wait_for_heading(page, "Experiment Catalog")
    search, topic, path = (page.locator(s) for s in ("#search", "#topic", "#path"))
    favorites = page.locator("#favorites")
    clear = page.locator("#clear-filters")
    first, module, storage, table, summary = catalog
    for row in catalog:
        verify_source(page, row)
    for row in (first, storage):
        favorite = card_for(page, row["title"]).locator(".fav")
        expect(favorite).to_have_attribute("aria-pressed", "false")
        favorite.click()
        expect(favorite).to_have_attribute("aria-pressed", "true")
    topic.select_option("Storage")
    expect(page.locator(".cards li")).to_have_count(2)
    path.select_option("Storage")
    favorites.check()
    expect(page.locator(".cards li")).to_have_count(1)
    expect(card_for(page, storage["title"])).to_be_visible()
    search.fill(table["title"])
    expect(page.locator(".cards li")).to_have_count(0)
    expect(page.get_by_text("No matching experiments.", exact=True)).to_be_visible()
    clear.click()
    expect(search).to_have_value("")
    expect(topic).to_have_value("")
    expect(path).to_have_value("")
    expect(favorites).not_to_be_checked()
    expect(page.locator(".cards li")).to_have_count(5)
    for row in (first, storage):
        expect(card_for(page, row["title"]).locator(".fav")).to_have_attribute("aria-pressed", "true")
    path.select_option("Module")
    expect(page.locator(".cards li")).to_have_count(2)
    expect(card_for(page, module["title"])).to_be_visible()
    expect(card_for(page, summary["title"])).to_be_visible()
    topic.select_option("Storage")
    expect(page.locator(".cards li")).to_have_count(0)
    clear.click()


def verify_catalog_session(page, catalog):
    first, _, storage, _, _ = catalog
    card_for(page, first["title"]).locator("h2 a").click()
    expect(wait_for_heading(page, first["title"])).to_be_focused()
    navigate_hash(page, "#catalog")
    expect(card_for(page, first["title"]).locator(".fav")).to_have_attribute("aria-pressed", "true")
    expect(card_for(page, storage["title"]).locator(".fav")).to_have_attribute("aria-pressed", "true")
    expect(card_for(page, first["title"])).to_contain_text("Current experiment")
    page.locator("#favorites").check()
    expect(page.locator(".cards li")).to_have_count(2)
    card_for(page, first["title"]).locator(".fav").click()
    expect(page.locator(".cards li")).to_have_count(1)
    expect(card_for(page, storage["title"]).locator(".fav")).to_be_focused()
    card_for(page, storage["title"]).locator(".fav").click()
    expect(page.locator(".cards li")).to_have_count(0)
    expect(page.locator("#favorites")).to_be_focused()
    page.reload()
    wait_for_heading(page, "Experiment Catalog")
    expect(page.locator("#favorites")).not_to_be_checked()
    expect(page.locator(".cards li")).to_have_count(5)
    for row in catalog:
        expect(card_for(page, row["title"]).locator(".fav")).to_have_attribute("aria-pressed", "false")
    require(page.get_by_text("Current experiment", exact=True).count() == 0, "refresh clears selection")
    verify_isolation(page)


def verify_unselected_workspace(page):
    # A fresh document has no selected experiment.
    page.reload()
    navigate_hash(page, "#workspace")
    expect(wait_for_heading(page, "Experiment Workspace")).to_be_focused()
    expect(page.locator(".workspace-list li")).to_have_count(5)
    require(page.locator("dl").count() == 0, "unselected workspace has no detail")
    expect(page.locator('[data-area="workspace"]')).to_have_attribute("aria-current", "page")
    verify_isolation(page)


def verify_navigation_links(page):
    for area, title in [("home","Workspace Home"),("catalog","Experiment Catalog"),
                        ("workspace","Experiment Workspace"),("evidence","Runs & Evidence"),
                        ("environment","Environment & System"),("account","Account & Access")]:
        nav = page.locator(f'[data-area="{area}"]')
        nav.click()
        expect(wait_for_heading(page, title)).to_be_focused()
        expect(nav).to_have_attribute("aria-current", "page")
        expect(page.locator('[aria-current="page"]')).to_have_count(1)
        verify_isolation(page)


def verify_expanded_source_and_offline(page, catalog):
    navigate_hash(page, "#catalog")
    page.set_viewport_size({"width":390,"height":844})
    page.select_option("#theme", "dark")
    page.evaluate("document.documentElement.style.fontSize = '32px'")
    expect(wait_for_heading(page, "Experiment Catalog")).to_be_visible()
    details = card_for(page, catalog[0]["title"]).locator("details")
    details.locator("summary").click()
    expect(details).to_have_attribute("open", "")
    verify_layout(page, 390, 32, "dark", "expanded source")
    details.locator("summary").click()
    page.evaluate("document.documentElement.style.fontSize = '16px'")
    page.context.set_offline(True)
    try:
        page.locator('[data-area="home"]').click()
        expect(wait_for_heading(page, "Workspace Home")).to_be_focused()
        page.keyboard.press("Control+k")
        expect(page.locator("#search")).to_be_focused()
        page.locator("#search").fill("sample summary")
        expect(page.locator(".cards li")).to_have_count(1)
        expect(page.locator(".cards h2 a")).to_have_text("Go sample summary")
        verify_isolation(page)
    finally:
        page.context.set_offline(False)
    page.locator("#clear-filters").click()


def verify_selected_navigation(page, catalog):
    for row in (catalog[1], catalog[3]):
        navigate_hash(page, "#catalog")
        card_for(page, row["title"]).locator("h2 a").click()
        expect(wait_for_heading(page, row["title"])).to_be_focused()
        digest_route = "#workspace/" + row["digest"]
        require(page.evaluate("location.hash") == digest_route, "selected catalog identity")
        page.locator('[data-area="home"]').click()
        wait_for_heading(page, "Workspace Home")
        resume = page.get_by_role("link", name="Resume " + row["title"], exact=True)
        expect(resume).to_have_attribute("href", digest_route)
        resume.click()
        expect(wait_for_heading(page, row["title"])).to_be_focused()
        require(page.evaluate("location.hash") == digest_route, "resume identity")
        expect(page.get_by_text(row["digest"], exact=True)).to_be_visible()
        page.locator('[data-area="catalog"]').click()
        wait_for_heading(page, "Experiment Catalog")
        page.locator('[data-area="workspace"]').click()
        expect(wait_for_heading(page, row["title"])).to_be_focused()
        require(page.evaluate("location.hash") == digest_route, "current lab identity")
        expect(page.get_by_text(row["digest"], exact=True)).to_be_visible()
        expect(page.locator('[data-area="workspace"]')).to_have_attribute("aria-current", "page")
        verify_isolation(page)
