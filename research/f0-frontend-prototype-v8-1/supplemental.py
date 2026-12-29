import os,json
from pathlib import Path
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parent
out=ROOT/'evidence';out.mkdir(exist_ok=True);shots=out/'screenshots';shots.mkdir(exist_ok=True)
checks=[]
def check(name,fn):
 try:fn();checks.append(dict(name=name,passed=True))
 except Exception as e:checks.append(dict(name=name,passed=False,error=str(e)[:1600]))
def ok(v):assert v
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv("CHROMIUM") or None)
 p=b.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True)
 p.set_default_timeout(3500);p.goto((ROOT/'ForgeLab-F0-V8.html').as_uri());q=p.locator
 def click(sel):q(sel+':visible').first.click()
 def catalog():click('[data-page="catalog"]')
 def open_lab():catalog();click('[data-open="go-errgroup-cancellation"]')
 open_lab()
 def invalid():
  q('#source').fill(' ');click('#run');expect(q('#log')).to_contain_text('Provide 1–65536 bytes');expect(q('#stop')).not_to_be_visible();ok(p.evaluate('records.length')==0)
  q('#source').fill('package taskgroup')
 check('blank source rejected without creating a synthetic record',invalid)
 def duplicate():
  click('#run');p.evaluate('document.getElementById("run").click()');catalog()
  expect(q('[data-open="go-sqldb-stage05"]')).to_be_disabled()
  click('[data-open="go-errgroup-cancellation"]');click('#stop')
  p.wait_for_timeout(1200);ok(p.evaluate('records.length')==1 and p.evaluate('records[0].state')=='cancelled')
 check('duplicate launch, navigation while running, cancelled terminal latch',duplicate)
 def reset_confirm():
  open_lab();q('#source').fill('package taskgroup // change');click('#resetCode');click('#confirmReset');expect(q('#resetCode')).to_be_focused();ok('Illustrative source' in q('#source').input_value())
 check('confirmed reset restores starter and returns focus',reset_confirm)
 def reference():
  q('#source').fill('package taskgroup // changed');p.once('dialog',lambda d:d.dismiss());click('#reference');expect(q('#source')).to_have_value('package taskgroup // changed');p.once('dialog',lambda d:d.accept());click('#reference');ok('Reference pattern' in q('#source').input_value())
 check('reference cancel and confirm',reference)
 def history_reload():
  click('#openRunEvidence');expect(q('#evidenceDetail')).to_be_visible();p.reload();expect(q('#evidenceDetail')).not_to_be_visible();expect(q('#runList')).to_contain_text('No matching local example runs')
 check('history reload cannot manufacture previous evidence',history_reload)
 p.close()
 for theme in ['light','dark']:
  p=b.new_page(viewport={'width':390,'height':844},has_touch=True,is_mobile=True,color_scheme=theme)
  p.goto((ROOT/'ForgeLab-F0-V8.html').as_uri());q=p.locator;expect(q('html')).to_have_attribute('data-theme',theme)
  click('[data-open="go-errgroup-cancellation"]')
  for scale in [100,200]:
   p.evaluate('n=>document.documentElement.style.fontSize=n+"%"',scale)
   click('#settingsMenu summary');menu=q('#settingsMenu .menu-items');expect(menu).to_be_visible()
   r=menu.bounding_box();ok(r['x']>=0 and r['x']+r['width']<=391)
   p.screenshot(path=shots/f"390x844-{theme}-{scale}-settings-open.png")
   q('#settingsMenu [data-page="account"]').focus();p.keyboard.press('Escape');expect(q('#settingsMenu summary')).to_be_focused()
   p.screenshot(path=shots/f"390x844-{theme}-{scale}-keyboard-focus.png")
  p.close()
 b.close()
(out/'supplemental.json').write_text(json.dumps(checks,indent=2))
print(json.dumps(checks));raise SystemExit(0 if all(x['passed'] for x in checks) else 1)
