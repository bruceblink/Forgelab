"""Exercise the real Supervisor, Worker and Guest through the product UI."""
import hashlib
import json
from pathlib import Path
import subprocess

from playwright.sync_api import expect

HEX = "0123456789abcdef"


def digest(data):
    return hashlib.sha256(data).hexdigest()


def verified_digests(dist):
    # Reuse the production contract for canonical module identities.
    script = """
      import {readFile} from 'node:fs/promises';
      import {join} from 'node:path';
      import entries from './web/src/runtime/catalog.generated.mjs';
      import {verifyBinding,moduleDigest} from './runner/contract/validation.mjs';
      const result = {};
      for (const {binding:b} of entries) {
        const dir = join(process.argv[1], 'runner-v2', b.manifest_sha256);
        const candidate = await verifyBinding(new Uint8Array(await readFile(join(dir,'manifest.json'))), b);
        const base = await moduleDigest(candidate);
        let effective = base;
        if (b.editable_files.length) {
          const source = await readFile(join(dir,'solution.go.txt'),'utf8');
          effective = await moduleDigest(candidate,[{path:b.editable_files[0],source}]);
        }
        result[b.manifest_sha256] = {base,effective};
      }
      console.log(JSON.stringify(result));
    """
    result = subprocess.run(["node", "--input-type=module", "-e", script, str(dist)],
        cwd=Path(__file__).resolve().parents[2], capture_output=True, text=True, check=True)
    return json.loads(result.stdout)


def identity(binding, dist, expected, require):
    directory = dist / "runner-v2" / binding["manifest_sha256"]
    raw = (directory / "manifest.json").read_bytes()
    require(digest(raw) == binding["manifest_sha256"], "Manifest digest")
    manifest = json.loads(raw)
    require((manifest["experiment"], manifest["revision"]) ==
            (binding["experiment"], binding["revision"]), "Manifest binding")
    artifact = hashlib.sha256()
    for chunk in manifest["artifact"]["chunks"]:
        data = (directory / f'part-{chunk["index"]:02d}.bin').read_bytes()
        require(digest(data) == chunk["sha256"] and len(data) == chunk["bytes"], "Chunk identity")
        artifact.update(data)
    require(artifact.hexdigest() == manifest["artifact"]["sha256"], "Artifact identity")
    return directory, manifest, artifact.hexdigest(), expected[binding["manifest_sha256"]]["base"]


def terminal(page, state, require):
    expect(page.locator("#state")).to_have_attribute("data-state", state, timeout=125000)
    event = json.loads(page.locator("#result").text_content())
    require(event["state"] == state and event["contract_version"] == 2, "Terminal contract")
    expect(page.locator("#run")).to_be_enabled()
    trace = page.evaluate("""id => {
      const pending = window.__f2Workers.filter(w => !w.runId);
      for (const w of pending) w.runId = id;
      return pending;
    }""", event["run_id"])
    require(len(trace) == 1 and "/assets/worker-v2-" in trace[0]["url"]
            and trace[0]["url"].endswith(".js") and trace[0]["terminated"] == 1,
            f"Native Worker lifecycle for {event['run_id']}: {trace}")
    # Long-running executions must also be observed by Playwright's Worker event.
    real_execution = state in ("succeeded", "cancelled") or event["result"].get("error_code") == "TEST_EXIT"
    if real_execution:
        for _ in range(40):
            if len(page._f2_worker_urls) > page._f2_observed:
                break
            page.wait_for_timeout(50)
        require(len(page._f2_worker_urls) > page._f2_observed and
                page._f2_worker_urls[-1] == trace[0]["url"], "Playwright Worker event missing")
    page._f2_observed = len(page._f2_worker_urls)
    for _ in range(40):
        if not page.workers:
            break
        page.wait_for_timeout(50)
    require(not page.workers, "Worker still active after terminal")
    event["_worker"] = {"url":trace[0]["url"].split("/")[-1],"terminated":1,"event":real_execution}
    return event


def check_event(event, binding, artifact, base, effective, require, accepted=True):
    require(event["experiment"] == binding["experiment"] and event["revision"] == binding["revision"],
            "Terminal experiment identity")
    r = event["result"]
    require(r["manifest_sha256"] == binding["manifest_sha256"] and r["artifact_sha256"] == artifact
            and r["base_module_sha256"] == base and r["effective_module_sha256"] == effective,
            "Terminal input identity")
    require(r["toolchain_verified"] and r["cleanup"] == {"guest_stop":"stopped", "worker_terminate":"called"},
            "Guest verification and cleanup")
    require([u["id"] for u in r["compile_units"]] == binding["units"], "Compile unit identity")
    require([t["package"] for t in r["test_binaries"]] == binding["targets"], "Test target identity")
    require([c["name"] for c in r["checks"]] == binding["checks"], "Check identity")
    require(all(u["state"] == "compiled" and u["exit_code"] == 0 and valid_hash(u["sha256"])
                for u in r["compile_units"]), "Compile evidence")
    require(all(t["link_state"] == "linked" and t["link_exit_code"] == 0 and valid_hash(t["sha256"])
                for t in r["test_binaries"]), "Link evidence")
    require(not r["output_truncated"] and r["resource_measurements"]["output_bytes"] <= 65536,
            "Output budget")
    require(r["resource_measurements"]["output_bytes"] == len(r["output"].encode()), "Output byte count")
    if accepted:
        require(event["state"] == "succeeded" and r["reason"] == "accepted" and r["exit_code"] == 0,
                "Expected success")
        require(all(t["test_state"] == "passed" and t["test_exit_code"] == 0 for t in r["test_binaries"])
                and all(c["state"] == "passed" for c in r["checks"]), "Test evidence")
    else:
        require(event["state"] == "failed" and r["error_code"] == "TEST_EXIT" and r["exit_code"] == 1,
                "Expected starter failure")
        require(sum(c["state"] == "passed" for c in r["checks"]) == 1 and
                sum(c["state"] == "failed" for c in r["checks"]) == 4, "Starter checks")


def valid_hash(value):
    return isinstance(value, str) and len(value) == 64 and all(c in HEX for c in value)


def summary(event):
    r = event["result"]
    return {"run_id":event["run_id"], "worker":event["_worker"], "state":event["state"], "error":r.get("error_code"),
            "manifest":r.get("manifest_sha256"), "artifact":r.get("artifact_sha256"),
            "base":r.get("base_module_sha256"), "effective":r.get("effective_module_sha256"),
            "exit":r["exit_code"], "duration_ms":r["duration_ms"], "cleanup":r["cleanup"],
            "units":len(r["compile_units"]), "targets":len(r["test_binaries"]),
            "checks":{s:sum(c["state"] == s for c in r["checks"]) for s in ("passed","failed","not_run")}}


def navigate(page, base, binding):
    page.goto(base + "/#workspace/" + binding["manifest_sha256"])
    expect(page.locator("#workspace-select")).to_have_value(binding["manifest_sha256"])
    expect(page.locator("#run")).to_be_enabled()
    expect(page.locator("#timeout")).to_be_visible()
    page.locator("#timeout").fill("120000")


def start(page):
    page.locator("#run").click()


def editor_recovery(page, base_url, binding, dist, require):
    directory = dist / "runner-v2" / binding["manifest_sha256"]
    url = "**/runner-v2/" + binding["manifest_sha256"] + "/starter.go.txt"
    workers = []
    page.on("worker", lambda worker: workers.append(worker.url))
    # Drop any tab-local draft left by the layout suite before testing startup.
    page.goto("about:blank")
    page.route(url, lambda route: route.fulfill(status=404, body="missing"))
    try:
        page.goto(base_url + "/#workspace/" + binding["manifest_sha256"])
        expect(page.locator("#workspace-message")).to_contain_text("Source could not be verified or loaded")
        expect(page.locator("#starter")).to_be_enabled()
        expect(page.locator("#run")).to_be_disabled()
    finally:
        page.unroute(url)
    page.locator("#starter").click()
    starter = (directory / "starter.go.txt").read_text(encoding="utf-8")
    source = page.locator("#source")
    expect(source).to_have_value(starter)
    for invalid in ("  ", "界" * 22000):
        source.fill(invalid)
        start(page)
        expect(source).to_have_attribute("aria-invalid", "true")
        expect(page.locator("#workspace-message")).to_contain_text("65,536 UTF-8 bytes")
        require(not workers, "Invalid source must not start a Worker")
    source.fill(starter)
    page.locator("#solution").click()
    page.locator('#workspace-confirm button[value="cancel"]').click()
    expect(source).to_have_value(starter)
    page.locator("#reset").click()
    page.keyboard.press("Escape")
    expect(source).to_have_value(starter)


def no_guest(event, code, require):
    r = event["result"]
    require(r["error_code"] == code and r["exit_code"] is None and not r["toolchain_verified"],
            "Pre-Guest failure")
    require(r["cleanup"] == {"guest_stop":"not_started", "worker_terminate":"called"}, "Pre-Guest cleanup")
    require(all(u["state"] == "not_run" for u in r["compile_units"]) and
            all(c["state"] == "not_run" for c in r["checks"]), "No fabricated execution")


def run_identity(page, base_url, binding, dist, expected, require):
    directory, manifest, artifact, base = identity(binding, dist, expected, require)
    url = "**/runner-v2/" + binding["manifest_sha256"] + "/manifest.json"
    page.route(url, lambda route: route.fulfill(status=404, body="missing"))
    try:
        navigate(page, base_url, binding)
        start(page)
        missing = terminal(page, "failed", require)
        no_guest(missing, "MANIFEST_UNAVAILABLE", require)
    finally:
        page.unroute(url)
    events = [missing]
    start(page)
    editable = bool(binding["editable_files"])
    initial = terminal(page, "failed" if editable else "succeeded", require)
    check_event(initial, binding, artifact, base, base, require, not editable)
    events.append(initial)
    require(page.locator("#checks li[data-state]").count() == len(binding["checks"]), "Rendered checks")
    require(page.locator("#output").text_content() == initial["result"]["output"], "Rendered output")
    if editable:
        page.locator("#solution").click()
        page.locator('#workspace-confirm button[value="confirm"]').click()
        solution = (directory / "solution.go.txt").read_bytes()
        expect(page.locator("#source")).to_have_value(solution.decode())
        start(page)
        solved = terminal(page, "succeeded", require)
        effective = expected[binding["manifest_sha256"]]["effective"]
        require(effective != base, "Edited module must differ")
        check_event(solved, binding, artifact, base, effective, require)
        events.append(solved)
    return [summary(e) for e in events]


def raw_terminal(event):
    # terminal() adds Playwright observations outside the Runner contract.
    return {key: value for key, value in event.items() if key != "_worker"}


def save_evidence(page, event, require):
    button = page.locator("#save-run")
    status = page.locator("#run-storage")
    button.click()
    expect(status).to_have_text("Saved in this browser.")
    button.click()
    expect(status).to_have_text("Already saved in this browser.")
    saved = page.evaluate("""id => new Promise((resolve, reject) => {
      const open = indexedDB.open("forgelab-web-next-runs");
      open.onerror = () => reject(open.error);
      open.onsuccess = () => {
        const db = open.result;
        const get = db.transaction("terminals").objectStore("terminals").get(id);
        get.onsuccess = () => resolve(JSON.parse(get.result).event);
        get.onerror = () => reject(get.error);
        db.close();
      };
    })""", event["run_id"])
    require(saved == raw_terminal(event), "Saved event differs from the actual Worker result")


def lifecycle(page, base_url, binding, dist, expected, require):
    _, _, artifact, base = identity(binding, dist, expected, require)
    url = "**/runner-v2/" + binding["manifest_sha256"] + "/manifest.json"
    held = []
    page.route(url, lambda route: held.append(route))
    try:
        navigate(page, base_url, binding)
        page.locator("#timeout").fill("1000")
        start(page)
        expired = terminal(page, "timeout", require)
        require(bool(held) and expired["result"]["duration_ms"] >= 1000, "Actual loading deadline")
        no_guest(expired, "DEADLINE", require)
    finally:
        for route in held:
            try:
                route.abort()
            except Exception:
                pass
        page.unroute(url)
    page.locator("#timeout").fill("120000")
    # Observe the actual compile phase and use the normal Stop button.
    page.evaluate("""() => {
      window.__cancelPhase = null;
      const phase = document.querySelector('#phase');
      const observer = new MutationObserver(() => {
        if (phase.textContent.includes('Compiling')) {
          observer.disconnect(); window.__cancelPhase = phase.textContent;
          window.__busyChecks = {
            run:document.querySelector('#run').disabled,
            select:document.querySelector('#workspace-select').disabled
          };
          const original = location.hash;
          document.querySelector('[data-area="catalog"]').click();
          window.__busyChecks.link = location.hash === original;
          document.dispatchEvent(new KeyboardEvent('keydown', {key:'k',ctrlKey:true,bubbles:true}));
          window.__busyChecks.shortcut = location.hash === original;
          window.addEventListener('hashchange', () => {
            window.__busyChecks.hash = location.hash === original;
            document.querySelector('#stop').click();
          }, {once:true});
          location.hash = 'catalog';
        }
      });
      observer.observe(phase, {childList:true,subtree:true,characterData:true});
    }""")
    start(page)
    cancelled = terminal(page, "cancelled", require)
    require(bool(page.evaluate("window.__cancelPhase")), "Cancellation occurred during compile")
    require(page.evaluate("window.__busyChecks") == {"run":True,"select":True,"link":True,
            "shortcut":True,"hash":True}, "Busy navigation and action rejection")
    require(cancelled["result"]["error_code"] == "ABORTED" and
            cancelled["result"]["cleanup"]["worker_terminate"] == "called", "Cancellation cleanup")
    page.evaluate("""() => {
      const open = indexedDB.open;
      indexedDB.open = function(name, ...args) {
        if (name !== "forgelab-web-next-runs") return open.call(this, name, ...args);
        delete indexedDB.open;
        throw new DOMException("Synthetic storage denial", "SecurityError");
      };
    }""")
    page.locator("#save-run").click()
    expect(page.locator("#run-storage")).to_contain_text("Run not saved")
    require(json.loads(page.locator("#result").text_content()) == raw_terminal(cancelled), "Storage changed terminal")
    save_evidence(page, cancelled, require)
    start(page)
    rerun = terminal(page, "succeeded", require)
    check_event(rerun, binding, artifact, base, base, require)
    save_evidence(page, rerun, require)
    return [summary(e) for e in (expired, cancelled, rerun)]


def verify_runs(page, base_url, bindings, dist, require):
    expected = verified_digests(dist)
    editable = next(b for b in bindings if b["editable_files"])
    editor_recovery(page, base_url, editable, dist, require)
    workers = []
    page._f2_worker_urls = workers
    page._f2_observed = 0
    page.on("worker", lambda worker: workers.append(worker.url))
    results = {}
    for binding in bindings:
        results[binding["experiment"]] = run_identity(page, base_url, binding, dist, expected, require)
    fixed = next(b for b in bindings if b["experiment"] == "go-sample-summary")
    results["lifecycle"] = lifecycle(page, base_url, fixed, dist, expected, require)
    require(all("/assets/worker-v2-" in url and url.endswith(".js") for url in workers), "Worker identity")
    ids = [event["run_id"] for events in results.values() for event in events]
    require(len(ids) == len(set(ids)), "Unique run identities")
    return {"worker_events":len(workers), "native_workers":len(ids), "experiments":results}
