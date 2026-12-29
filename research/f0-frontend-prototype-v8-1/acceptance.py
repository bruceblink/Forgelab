import os,json,sys,hashlib,traceback,platform
from pathlib import Path
from datetime import datetime,timezone
from playwright.sync_api import sync_playwright,expect
ROOT=Path(__file__).resolve().parent
HTML=ROOT/'ForgeLab-F0-V8.html'
OUT=ROOT/'evidence';OUT.mkdir(exist_ok=True)
SHOTS=OUT/'screenshots';SHOTS.mkdir(exist_ok=True)
result={'html_sha256':hashlib.sha256(HTML.read_bytes()).hexdigest(),'started_utc':datetime.now(timezone.utc).isoformat(),'host':platform.platform(),'workflow':[],'layouts':[],'page_errors':[],'network_requests':[],'screenshots':[]}
def report():
 (OUT/'acceptance.json').write_text(json.dumps(result,indent=2,ensure_ascii=False))
def check(name,fn):
 try:fn();result['workflow'].append({'name':name,'pass':True})
 except Exception as e:result['workflow'].append({'name':name,'pass':False,'detail':str(e)[:1800]});print('FAIL',name,str(e)[:500],flush=True)
 report()
def ok(v,msg='assertion failed'):
 assert v,msg
with sync_playwright() as pw:
 b=pw.chromium.launch(executable_path=os.getenv('CHROMIUM') or None)
 result['browser']=b.version
 print('browser',b.version,flush=True)
 def page(w,h,mobile=False):
  c=b.new_context(viewport={'width':w,'height':h},device_scale_factor=1,has_touch=mobile,is_mobile=mobile,accept_downloads=True,reduced_motion='reduce')
  p=c.new_page();p.set_default_timeout(3500)
  p.on('pageerror',lambda e:result['page_errors'].append(str(e)))
  p.on('request',lambda req:result['network_requests'].append(req.url) if req.url.startswith(('http:','https:')) else None)
  p.goto(HTML.as_uri());return c,p
 c,p=page(1440,900)
 q=p.locator
 def active(selector):return q(selector+':visible').first
 def click(selector):active(selector).click()
 def nav(name):
  s=f'[data-page="{name}"]'
  if not q(s+':visible').count():click('#settingsMenu summary')
  click(s);expect(q('#'+name)).to_be_visible()
 def lab(id):
  nav('catalog');click(f'[data-open="{id}"]');expect(q('#workspace')).to_be_visible()
 ids=['go-errgroup-cancellation','g3-real-module-reference','go-sqldb-stage01','go-sqldb-stage05','go-sample-summary']
 def initial():
  expect(q('#labGrid [data-open]')).to_have_count(5)
  expect(q('#railLab')).to_be_disabled()
  q('#catalogSearch').fill('sample');expect(q('#labGrid [data-open]')).to_have_count(1)
  q('#catalogSearch').fill('');q('#path').select_option('Storage');expect(q('#labGrid [data-open]')).to_have_count(2);q('#path').select_option('')
  click('#labGrid .fav');q('#stars').check();expect(q('#labGrid [data-open]')).to_have_count(1);q('#stars').uncheck()
  p.keyboard.press('Control+k');expect(q('#catalogSearch')).to_be_focused()
 check('catalog IDs, search, learning path, favorite, keyboard search',initial)
 def reset():
  lab(ids[0]);q('#source').fill('package taskgroup // local draft');click('#saveDraft');expect(q('#draftState')).to_contain_text('saved')
  click('#resetCode');expect(q('#cancelReset')).to_be_focused();p.keyboard.press('Escape');expect(q('#resetDialog')).not_to_be_visible();expect(q('#resetCode')).to_be_focused()
  click('#resetCode');p.keyboard.press('Enter');expect(q('#resetDialog')).not_to_be_visible();expect(q('#source')).to_have_value('package taskgroup // local draft')
 check('draft save, keyboard dialog cancel, focus restitution',reset)
 def readonly():
  for id in ids[1:]:
   lab(id);ok(q('#source').evaluate('e=>e.readOnly'));expect(q('#saveDraft')).to_be_disabled();expect(q('#reference')).to_be_disabled();expect(q('#resetCode')).to_be_disabled()
  lab(ids[0]);expect(q('#source')).to_have_value('package taskgroup // local draft')
 check('four read-only labs, editable draft isolation',readonly)
 def options(mode):
  if not q('#runSettings').evaluate('e=>e.open'):click('#runSettings summary')
  q('#scenario').select_option(mode)
 def run(mode):
  options('success' if mode=='stop' else mode)
  count=p.evaluate('records.length')
  click('#run');expect(q('#stop')).to_be_visible();expect(q('#stop')).to_be_focused()
  expect(q('#reference')).to_be_disabled();ok(q('#source').evaluate('e=>e.readOnly'))
  if mode=='stop':
   click('#stop');expect(q('#run')).to_be_focused()
  p.wait_for_function('!running',timeout=8000)
  expect(q('#run')).to_be_visible()
  ok(p.evaluate('records.length')==count+1)
  ok(p.evaluate('records[0].state')==dict(success='succeeded',failure='failed',stop='cancelled',timeout='timeout')[mode])
 for i in ids:
  check('open '+i,lambda i=i:lab(i))
  for mode in ['stop','failure','timeout','success']:check(i+' '+mode,lambda mode=mode:run(mode))
 def history():
  click('#openRunEvidence');expect(q('#evidenceTitle')).to_be_focused()
  expect(q('[aria-label="Compare same revision"] option')).to_have_count(3)
  with p.expect_download() as dl:click('#evidenceDetail .actions .primary')
  dl.value.save_as(OUT/'synthetic-export.json')
  data=json.loads((OUT/'synthetic-export.json').read_text());ok(data['synthetic'] and not data['verified'] and data['experiment']==ids[-1] and data['effective_module_sha256'] is None and 'snapshot' not in data)
  click('#backHistory');q('#byLab').select_option(ids[-1]);q('#resultFilter').select_option('failed');expect(q('[data-record]')).to_have_count(1);click('[data-record]');expect(q('#evidenceDetail')).to_contain_text('TEST_EXIT')
  q('#evidenceDetail h2').scroll_into_view_if_needed()
 check('evidence filter, same-version comparison, focus, JSON download',history)
 def dock():
  lab(ids[0]);q('#outputTab').focus();p.keyboard.press('ArrowRight');expect(q('#debugTab')).to_be_focused();expect(q('#debugTab')).to_have_attribute('aria-selected','true');expect(q('#debugPanel')).to_be_visible();p.keyboard.press('Home');expect(q('#outputTab')).to_be_focused()
 check('keyboard roving focus in output/debug tabs',dock)
 def fail_save():
  nav('account');q('#failSave').scroll_into_view_if_needed() if q('#failSave').is_visible() else p.evaluate('document.getElementById("failSave").closest("details").open=true')
  q('#failSave').check();lab(ids[0]);q('#source').fill('package taskgroup // unsaved');click('#saveDraft');expect(q('#draftState')).to_contain_text('Save failed')
  nav('account');q('#failSave').uncheck();lab(ids[0]);expect(q('#source')).to_have_value('package taskgroup // unsaved');click('#saveDraft');expect(q('#draftState')).to_contain_text('saved')
 check('save failure retains draft, retry succeeds',fail_save)
 def theme():
  nav('account');click('#darkPref');expect(q('html')).to_have_attribute('data-theme','dark');click('#lightPref');expect(q('html')).to_have_attribute('data-theme','light');click('#systemPref');p.emulate_media(color_scheme='dark');expect(q('html')).to_have_attribute('data-theme','dark');p.emulate_media(color_scheme='light');expect(q('html')).to_have_attribute('data-theme','light')
 check('manual and system themes',theme)
 check('no external network or page errors',lambda:ok(not result['page_errors'] and not result['network_requests']))
 c.close()
 for w,h in [(1440,900),(1280,800),(768,1024),(390,844)]:
  c,p=page(w,h,w<=768);q=p.locator
  # Seed one real UI-generated synthetic run for history/evidence layout.
  click('#labGrid [data-open]');click('#run');p.wait_for_function('!running',timeout=8000)
  for t in ['light','dark']:
   p.emulate_media(color_scheme=t)
   expect(q('html')).to_have_attribute('data-theme',t)
   for scale in [100,200]:
    p.evaluate('n=>document.documentElement.style.fontSize=n+"%"',scale)
    for name in ['home','catalog','workspace','evidence','environment','account']:
     row={'viewport':[w,h],'theme':t,'root_font_percent':scale,'page':name}
     try:
      p.evaluate('n=>changePage(n)',name)
      p.evaluate('window.scrollTo(0,0)')
      p.evaluate('document.fonts.ready')
      geo=p.evaluate('''()=>{const root=document.documentElement,active=document.querySelector(".page.active");return {innerWidth,innerHeight,scrollWidth:root.scrollWidth,activePage:active?.id,theme:root.dataset.theme,rootFont:getComputedStyle(root).fontSize,heading:active?.querySelector("h1")?.textContent,offscreen:[...document.querySelectorAll("button,input,select,textarea,summary")].filter(e=>e.checkVisibility({checkOpacity:true,checkVisibilityCSS:true})&&e.getClientRects().length&&e.getBoundingClientRect().width>0).map(e=>({label:e.textContent?.trim().slice(0,75)||e.id,x:e.getBoundingClientRect().x,right:e.getBoundingClientRect().right})).filter(e=>e.x < -1 || e.right>innerWidth+1)}}''')
      row['observed_theme']=geo['theme'];row.update({k:v for k,v in geo.items() if k!='theme'});row['pass']=geo['innerWidth']==w and geo['scrollWidth']<=w+1 and geo['activePage']==name and geo['theme']==t and len(geo['offscreen'])==0
      if scale==100:
       path=SHOTS/f'{w}x{h}-{t}-{name}.png';p.screenshot(path=str(path),full_page=False);result['screenshots'].append(str(path.relative_to(OUT)))
     except Exception as e:row.update({'pass':False,'error':str(e)[:800]})
     result['layouts'].append(row);report()
     if not row['pass']:print('LAYOUT FAIL',row,flush=True)
  for t in ['light','dark']:
   p.emulate_media(color_scheme=t);expect(q('html')).to_have_attribute('data-theme',t)
   for scale in [100,200]:
    p.evaluate('n=>document.documentElement.style.fontSize=n+"%"',scale)
    def expanded():
     p.evaluate('changePage("workspace")')
     click('#settingsMenu summary')
     menu=q('#settingsMenu .menu-items')
     expect(menu).to_be_visible();r=menu.bounding_box()
     ok(r['x']>=-1 and r['x']+r['width']<=w+1,str(r))
     q('#settingsMenu [data-page="account"]').focus()
     p.keyboard.press('Escape');expect(menu).not_to_be_visible();expect(q('#settingsMenu summary')).to_be_focused()
    check(f'{w}x{h} {t} {scale}% expanded menu and keyboard dismissal',expanded)
  c.close()
 c,p=page(390,844,True);q=p.locator
 def mobile():
  click('#labGrid [data-open]');expect(q('#guideToggle')).to_be_visible();click('#guideToggle');expect(q('#guideToggle')).to_have_attribute('aria-expanded','true')
  click('#guideToggle');expect(q('#guideToggle')).to_have_attribute('aria-expanded','false')
  click('#runSettings summary');expect(q('#scenario')).to_be_visible()
  for s in ['#run','#saveDraft','#resetCode','#guideToggle','#theme']:
   rect=q(s).bounding_box();ok(rect and rect['height']>=44 and rect['width']>=44,s+str(rect))
  click('#run');expect(q('#stop')).to_be_visible();click('#stop');expect(q('#run')).to_be_visible();click('#openRunEvidence');expect(q('#evidenceDetail')).to_be_visible()
 check('390 touch context, guide, options, 44px controls, cancellation and evidence',mobile)
 c.close();b.close()
result['ended_utc']=datetime.now(timezone.utc).isoformat();result['summary']={'workflow_pass':sum(x['pass'] for x in result['workflow']),'workflow_total':len(result['workflow']),'layout_pass':sum(x['pass'] for x in result['layouts']),'layout_total':len(result['layouts']),'page_errors':len(result['page_errors']),'external_requests':len(result['network_requests']),'screenshots':len(result['screenshots'])};report();print(json.dumps(result['summary']),flush=True)
sys.exit(0 if result['summary']['workflow_pass']==result['summary']['workflow_total'] and result['summary']['layout_pass']==96 and not(result['page_errors'] or result['network_requests']) else 1)
