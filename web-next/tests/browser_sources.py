"""Match every displayed example against its registered source digest."""
from hashlib import sha256
import json
from playwright.sync_api import expect


def verify_sources(page, base, rows, dist, require):
    checked = 0
    for width in (390, 1440):
        page.set_viewport_size({"width": width, "height": 844})
        for row in rows:
            digest = row["manifest_sha256"]
            manifest = json.loads((dist / "runner-v2" / digest / "manifest.json").read_bytes())
            files = {f["path"]: f["sha256"] for f in manifest["files"] if f["role"] == "source"}
            project = row["experiment"]
            editable = row["editable_files"]
            if editable:
                original = json.loads((dist.parents[1] / "docs/audits/g2-errgroup-input-20261209.json").read_bytes())
                files = {"src/" + f["path"].replace("/main.go", "/task_cancellation.go")
                         .replace("/main_test.go", "/task_cancellation_test.go"): f["sha256"]
                         for f in original["origin_files"]}
                starter = "src/starter/task_cancellation.go"
            if project == "g3-real-module-reference":
                files["src/report/testdata/expected.txt"] = sha256(b"total=9\n").hexdigest()
            page.goto(base + "/#workspace/" + digest)
            expect(page.locator("#workspace-select")).to_have_value(digest)
            picker = page.locator("#example-file")
            def reveal():
                if not page.locator("#project-files").evaluate("e=>e.open"):
                    page.locator("#project-files > summary").click()
            reveal()
            expect(picker).to_be_visible(timeout=3000)
            expect(page.locator("#project-files > summary")).to_contain_text(row["experiment"], timeout=800)
            expect(picker.locator(':scope > button[data-path="src/go.mod"]')).to_have_text("go.mod")
            expect(picker.locator("[data-generated]")).to_have_count(0, timeout=1000)
            paths = picker.locator("button").evaluate_all("opts => opts.map(o => o.dataset.path)")
            require(sorted(paths) == sorted(files), "Missing or unexpected source files")
            initial = starter if editable else picker.locator('[aria-current="true"]').get_attribute("data-path")
            def select(path):
                reveal()
                if path.startswith("src/vendor/"):
                    vendor = picker.get_by_text("vendor", exact=True)
                    if not vendor.evaluate("e=>e.parentElement.open"):
                        vendor.click()
                picker.locator(f'button[data-path="{path}"]').click()
            require(initial.endswith(".go") and not initial.endswith("_test.go"), "Open implementation first")
            page.locator("#view-output").click()
            expect(page.locator("#console-title")).to_be_focused()
            page.locator("#view-code").click()
            if not row["editable_files"]:
                expect(page.locator(".example-reader pre")).to_be_focused()
            if width == 1440:
                require(page.locator(".workspace-evidence").bounding_box()["x"] >
                        picker.bounding_box()["x"] + picker.bounding_box()["width"], "Console beside source")
            for path in paths:
                select(path)
                src = page.locator("#example-code")
                expect(src).to_be_visible()
                text = src.text_content()
                button = picker.locator('[aria-current="true"]')
                visible_path = button.evaluate("""b => {
                    const parts = [b.textContent];
                    for (let p = b.parentElement; p.tagName === 'DETAILS'; p = p.parentElement)
                        parts.unshift(p.querySelector(':scope > summary').textContent);
                    return parts.join('/');
                }""")
                require(visible_path == path.removeprefix("src/"), "Unexpected hierarchy: " + visible_path)
                require(sha256(text.encode()).hexdigest() == files[path], f"Source mismatch: {path}")
                require(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Page overflow")
                checked += 1
            if editable:
                page.locator("#view-code").click()
                expect(page.locator(".workspace-editor h2")).to_have_text("Task cancellation", timeout=1000)
                page.locator("#source").fill("// draft kept across files")
                select(initial)
                page.locator("#view-code").click()
                expect(page.locator("#source")).to_have_value("// draft kept across files")
                page.reload()
    return {"source_files": checked}
