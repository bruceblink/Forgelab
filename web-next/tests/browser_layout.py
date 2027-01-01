"""Layout and interaction checks for the isolated F2 application."""
from playwright.sync_api import expect


def navigate(page, route, title):
    page.evaluate("""async hash => {
      if (location.hash === hash) return;
      await new Promise(resolve => {
        window.addEventListener('hashchange', resolve, {once:true});
        location.hash = hash;
      });
    }""", route)
    expect(page.get_by_role("heading", name=title, level=1, exact=True)).to_be_visible()


def geometry(page):
    return page.evaluate("""() => {
      const root = document.documentElement;
      const offscreen = [...document.querySelectorAll('a,button,input,select,textarea,summary,h1')]
        .filter(e => {
          if (e.id === 'skip' && document.activeElement !== e) return false;
          if (!e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})) return false;
          for (let p=e.parentElement;p;p=p.parentElement)
            if (p.tagName==='DETAILS' && !p.open && !p.querySelector('summary')?.contains(e)) return false;
          return e.getClientRects().length > 0;
        }).map(e => {
          const r=e.getBoundingClientRect();
          return {name:e.id || e.tagName, left:r.left, right:r.right};
        }).filter(r => r.left < -1 || r.right > innerWidth + 1);
      return {width:innerWidth, scroll:root.scrollWidth, root:parseFloat(getComputedStyle(root).fontSize),
        theme:root.dataset.theme, current:document.querySelectorAll('[aria-current=page]').length, offscreen};
    }""")


def matrix(page, base, rows, evidence, require):
    from pathlib import Path
    import json
    titles = {r["experiment"]:r["title"] for r in json.loads(
        (Path(__file__).resolve().parents[1] / "src/catalog.generated.json").read_text(encoding="utf-8"))}
    first = rows[0]
    routes = [("#home","Workspace Home","home"), ("#catalog","Experiment Catalog","catalog"),
              ("#workspace/" + first["manifest_sha256"],titles[first["experiment"]],"workspace"),
              ("#evidence","Runs & Evidence","evidence"), ("#environment","Environment & System","environment"),
              ("#account","Account & Access","account")]
    observations = []
    for width, height in [(1440,900),(1280,800),(768,1024),(390,844)]:
        page.set_viewport_size({"width":width,"height":height})
        for theme in ("light","dark"):
            page.locator("#theme").select_option(theme)
            expect(page.locator("html")).to_have_attribute("data-theme", theme)
            for size in (16,32):
                page.evaluate("(n) => document.documentElement.style.fontSize = n + 'px'", size)
                for route, title, area in routes:
                    navigate(page, route, title)
                    expect(page.locator(f'[data-area="{area}"]')).to_have_attribute("aria-current", "page")
                    state = geometry(page)
                    require(state == {"width":width,"scroll":width,"root":size,"theme":theme,
                                      "current":1,"offscreen":[]}, f"Layout {route} {state}")
                    observations.append({"width":width,"height":height,"theme":theme,"root_px":size,"area":area})
                    if size == 16 and width in (1440,390) and area in ("catalog","workspace"):
                        page.evaluate("window.scrollTo(0,0)")
                        page.screenshot(path=str(evidence / f"f2a-{width}-{theme}-{area}.png"))
    require(len(observations) == 96, "Complete layout matrix")
    return observations


def interaction(page, base, rows, require):
    page.evaluate("document.documentElement.style.fontSize = '16px'")
    navigate(page, "#catalog", "Experiment Catalog")
    search = page.locator("#search")
    search.fill("sample summary")
    expect(page.locator(".cards li")).to_have_count(1)
    expect(page.locator(".cards h2 a")).to_have_text("Go sample summary")
    search.fill("no such experiment xyz")
    expect(page.get_by_text("No matching experiments.", exact=True)).to_be_visible()
    page.locator("#clear-filters").click()
    expect(search).to_be_focused()
    page.locator("#topic").select_option("Storage")
    expect(page.locator(".cards li")).to_have_count(2)
    page.locator(".cards .fav").first.click()
    page.locator("#favorites").check()
    expect(page.locator(".cards li")).to_have_count(1)
    page.locator(".cards .fav").first.click()
    expect(page.locator(".cards li")).to_have_count(0)
    expect(page.locator("#favorites")).to_be_focused()
    page.locator("#clear-filters").click()
    page.locator(".cards h2 a").first.click()
    expect(page.locator("h1")).to_be_focused()
    page.go_back()
    expect(page.get_by_role("heading", name="Experiment Catalog", level=1)).to_be_focused()
    navigate(page, "#workspace/" + "0"*64, "Choose an experiment")
    expect(page.get_by_text("This experiment identity is not in the registered catalog.")).to_be_visible()
    page.locator("#skip").focus()
    page.keyboard.press("Enter")
    expect(page.locator("h1")).to_be_focused()
    page.keyboard.press("Control+k")
    expect(page.locator("#search")).to_be_focused()
    toggle = page.locator("#settings-toggle")
    toggle.tap()
    expect(page.locator("#settings-panel")).to_be_visible()
    page.keyboard.press("Escape")
    expect(toggle).to_be_focused()
    expect(page.locator("#settings-panel")).to_be_hidden()
    # The mobile touch path uses the same controls and normal navigation.
    page.locator(".cards h2 a").first.tap()
    expect(page.locator("#source")).to_be_enabled()
    source = page.locator("#source")
    original = source.input_value()
    draft = original + "\n// tab-local draft\n"
    source.fill(draft)
    page.locator("#solution").click()
    expect(page.locator("#workspace-confirm")).to_be_visible()
    page.locator('#workspace-confirm button[value="cancel"]').click()
    expect(source).to_have_value(draft)
    page.locator("#reset").click()
    page.keyboard.press("Escape")
    expect(source).to_have_value(draft)
    page.locator("#workspace-select").select_option(rows[1]["manifest_sha256"])
    expect(page.get_by_text("This registered experiment does not authorize source edits.")).to_be_visible()
    require(page.locator("#source,#solution,#reset,#save-draft").count() == 0, "Fixed module has no editor")
    page.locator("#workspace-select").select_option(rows[0]["manifest_sha256"])
    expect(page.locator("#source")).to_have_value(draft)
    page.locator("#reset").click()
    page.locator('#workspace-confirm button[value="confirm"]').click()
    expect(page.locator("#source")).to_have_value(original)
    source.fill(draft)
    page.evaluate("""() => {
      const put = IDBObjectStore.prototype.put;
      IDBObjectStore.prototype.put = function(...args) {
        if (this.transaction.db.name === 'forgelab-web-next-drafts') {
          IDBObjectStore.prototype.put = put;
          throw new DOMException("full", "QuotaExceededError");
        }
        return put.apply(this, args);
      };
    }""")
    save = page.locator("#save-draft")
    expect(save).to_be_enabled()
    save.click()
    status = page.locator("#draft-status")
    expect(status).to_contain_text("Retry")
    expect(source).to_have_value(draft)
    save.click()
    expect(status).to_contain_text("Saved")
    page.reload()
    expect(source).to_have_value(draft)
    expect(status).to_contain_text("Restored")
    page.locator("#reset").click()
    page.locator('#workspace-confirm button[value="confirm"]').click()
    expect(source).to_have_value(original)
    save.click()
    expect(status).to_contain_text("Saved")
    page.reload()
    expect(source).to_have_value(original)


def verify_layout(page, base, rows, evidence, require):
    observations = matrix(page, base, rows, evidence, require)
    interaction(page, base, rows, require)
    return {"cases":observations,"interaction":"passed"}
