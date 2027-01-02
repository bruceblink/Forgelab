"""Match every displayed example against its registered source digest."""
from hashlib import sha256
import json
from playwright.sync_api import expect


def verify_sources(page, base, rows, dist, require):
    checked = entries = 0
    for width in (390, 1440):
        page.set_viewport_size({"width": width, "height": 844})
        for row in rows:
            digest = row["manifest_sha256"]
            manifest = json.loads((dist / "runner-v2" / digest / "manifest.json").read_bytes())
            files = {f["path"]: f["sha256"] for f in manifest["files"] if f["role"] == "source"}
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
            expect(picker.locator('[data-editable]')).to_have_count(len(row["editable_files"]))
            paths = picker.locator("button:not([data-generated])").evaluate_all("opts => opts.map(o => o.dataset.path)")
            require(sorted(paths) == sorted(files), "Missing or unexpected source files")
            initial = picker.locator('[aria-current="true"]').get_attribute("data-path")
            def select(path):
                reveal()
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
            targets = manifest["test_targets"]
            expect(picker.locator("button[data-generated]")).to_have_count(len(targets), timeout=2000)
            for target in targets:
                unit = next(u for u in manifest["compile_units"] if u["id"] == target["main_unit"])
                record = next(f for f in manifest["files"] if f["path"] == unit["files"][0])
                package = next(p for p in manifest["packages"] if p["import_path"] == target["package"])
                reveal()
                button = picker.locator(f'button[data-path="{record["path"]}"]')
                expect(button).to_have_text("main.go")
                expect(button.locator("..").locator(":scope > summary")).to_have_text(package["dir"].split("/")[-1])
                expect(picker.locator('[data-entries] button[aria-current]').filter(has_text="main.go")).to_have_count(len(targets))
                button.click()
                expect(button).to_have_attribute("aria-current", "true")
                expect(page.locator(".example-reader h2")).to_contain_text("main.go")
                expect(page.locator("#example-code")).to_contain_text("func main()")
                text = page.locator("#example-code").text_content()
                require(sha256(text.encode()).hexdigest() == record["sha256"], "Generated main mismatch")
                require(all(name in text for name in target["checks"]), "Missing test registration")
                require(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Entry overflow")
                select((package["test_files"] + package["xtest_files"])[0])
                opened = picker.locator('[aria-current="true"]').get_attribute("data-path")
                require(opened in package["test_files"] + package["xtest_files"], "Wrong package tests")
                entries += 1
            for path in paths:
                select(path)
                if path in row["editable_files"]:
                    src = page.locator("#source")
                    expect(src).to_be_enabled()
                    text = src.input_value()
                else:
                    src = page.locator("#example-code")
                    expect(src).to_be_visible()
                    text = src.text_content()
                require(sha256(text.encode()).hexdigest() == files[path], f"Source mismatch: {path}")
                require(page.evaluate("document.documentElement.scrollWidth <= innerWidth"), "Page overflow")
                checked += 1
            if row["editable_files"]:
                select(initial)
                page.locator("#source").fill("// draft kept across files")
                select(next(p for p in paths if p != initial))
                select(initial)
                expect(page.locator("#source")).to_have_value("// draft kept across files")
                page.reload()
    return {"source_files": checked, "generated_mains": entries}
