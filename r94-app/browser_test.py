from pathlib import Path
from playwright.sync_api import sync_playwright
import json,hashlib
p=Path(__file__).resolve().parent
html=p/'Integral_Review_Studio_R94.html'
checks=[]
def check(label,cond):
    assert cond,label
    checks.append(label)
with sync_playwright() as pw:
    browser=pw.chromium.launch(executable_path='/usr/bin/chromium',args=['--no-sandbox','--disable-dev-shm-usage'])
    context=browser.new_context(offline=True,viewport={'width':1360,'height':960},accept_downloads=True)
    page=context.new_page();errors=[];external=[]
    page.on('pageerror',lambda e:errors.append(str(e)));page.on('request',lambda r:external.append(r.url) if r.url.startswith(('http://','https://')) and not r.url.startswith('http://localhost:8765/') else None)
    # Managed Chromium denies file:// and loopback navigation. Inject the exact
    # standalone document bytes into the initial blank document for functional QA.
    page.set_content(html.read_text(encoding='utf-8'));page.wait_for_function("document.querySelector('#verdict strong').textContent==='UNRESOLVED'",timeout=10000)
    check('Standalone document bytes initialize in blank page with network disabled',page.locator('#sourceLabel').inner_text().endswith('9 rows'))
    check('Synthetic interval equals [-3,3]',page.locator('#metrics').inner_text().find('Initial lower bound\n-3')>=0 and 'Initial upper bound\n3' in page.locator('#metrics').inner_text())
    check('Shorter-side request rows 1 and 7', 'requests 2 additional row(s): 1, 7' in page.locator('#planText').inner_text())
    page.screenshot(path=str(p/'studio_desktop.png'),full_page=True)
    page.locator('summary').filter(has_text='Offline minimum-disclosure').click();page.locator('#minimum').click();check('Exact common-set minimum', 'Exact realized minimum: 2 additional row(s)' in page.locator('#minimumResult').inner_text())
    page.locator('#complete').click();page.wait_for_function("document.querySelector('#verdict strong').textContent==='PASS'")
    check('Exact completion and cache hit','Exact value recovered: 0' in page.locator('#completionText').inner_text() and '"cache_hit": true' in page.locator('#exact').text_content())
    with page.expect_download() as d:page.locator('#exportEvidence').click()
    ep=p/'browser_test_evidence.json';d.value.save_as(ep)
    with page.expect_download() as d:page.locator('#excel').click()
    downloaded=p/'download_test.xlsx';d.value.save_as(downloaded)
    check('Embedded Excel download identical',downloaded.read_bytes()==(p/'R94_Example_Trace.xlsx').read_bytes())
    page.locator('#file').set_input_files(str(downloaded));page.wait_for_function("document.querySelector('#sourceLabel').textContent.startsWith('download_test.xlsx')")
    page.wait_for_function("!document.querySelector('#exportEvidence').disabled")
    page.locator('#start').fill('2');page.locator('#end').fill('6');page.locator('#run').click();page.wait_for_function("document.querySelector('#verdict strong').textContent==='UNRESOLVED'")
    check('XLSX round trip exact interval', 'Initial lower bound\n-3' in page.locator('#metrics').inner_text() and 'Initial upper bound\n3' in page.locator('#metrics').inner_text())
    page.locator('#compareGrid').click();check('Grid comparison works','Recorded time' in page.locator('#gridResult').inner_text())
    page.locator('#auth').select_option('none');page.locator('#run').click();page.wait_for_function("document.querySelector('#verdict strong').textContent==='UNRESOLVED'");check('No authorized completion stays unresolved',page.locator('#complete').is_disabled() and 'No fully authorized' in page.locator('#planText').inner_text())
    page.locator('[data-tab=receiver]').click();page.locator('#evidenceFile').set_input_files(str(ep));page.wait_for_function("document.querySelector('#receiverVerdict strong').textContent==='PASS'")
    check('Independent receiver accepts exported evidence','Cache miss' in page.locator('#receiverMetrics').inner_text());page.locator('#recheck').click();page.wait_for_function("document.querySelector('#receiverMetrics').textContent.includes('Cache hit')");check('Repeated admission reused', 'Archive checks\n0' in page.locator('#receiverMetrics').inner_text())
    page.locator('#receiverInvalid').click();page.wait_for_function("document.querySelector('#receiverVerdict strong').textContent==='EVIDENCE REJECTED'");check('Impossible total rejected','Infeasible total' in page.locator('#receiverError').inner_text())
    page.locator('[data-tab=research]').click();page.locator('#realCheck').click();check('All saved verdicts checked','PASS: 1012/1012' in page.locator('#realQA').inner_text());page.locator('#witness').click();check('Common-set counterexample','PASS — [0,2], [1,2], [0,1], [1,1]' in page.locator('#witnessResult').inner_text())
    for v in ['0','1','2']:
        page.locator('#realCase').select_option(v);check('Real example '+v,page.locator('#realResult strong').inner_text()==['PASS','FAIL','UNRESOLVED'][int(v)])
    page.locator('[data-tab=record]').click();page.locator('summary').filter(has_text='Match separate').click();page.locator('#pFile').set_input_files({'name':'p.csv','mimeType':'text/csv','buffer':b'timestamp,p\n0.0,0\n0.5,1\n1.00,2\n2,4\n'});page.locator('#qFile').set_input_files({'name':'q.csv','mimeType':'text/csv','buffer':b'timestamp,q\n0,0\n1,2\n1.5,3\n2.0,4\n'});page.locator('#match').click();page.wait_for_function("document.querySelector('#matchInfo').textContent.includes('3 exact pairs')");check('Exact common-grid join', 'unmatched p: 1, unmatched q: 1' in page.locator('#matchInfo').inner_text())
    page.wait_for_function("!document.querySelector('#exportEvidence').disabled")
    page.locator('#file').set_input_files({'name':'bad.csv','mimeType':'text/csv','buffer':b'p,q\n0,1\n2,NaN\n'});page.wait_for_function("document.querySelector('#sourceLabel').textContent==='No valid recording loaded'");check('Invalid CSV rejected',bool(page.locator('#error').inner_text()))
    page.locator('#demo').click();page.wait_for_function("document.querySelector('#verdict strong').textContent==='UNRESOLVED'")
    page.set_viewport_size({'width':390,'height':844});page.screenshot(path=str(p/'studio_mobile.png'),full_page=True)
    check('No horizontal page overflow at 390 px',page.evaluate('document.documentElement.scrollWidth<=innerWidth+1'))
    check('No runtime errors',not errors);check('No network requests',not external)
    print(json.dumps({'status':'PASS','checks':checks,'browser':browser.version,'network_disabled':True,'file_url_test':'BLOCKED by managed Chromium policy; exact HTML DOM-content test used instead','external_requests':external,'runtime_errors':errors,'html_sha256':hashlib.sha256(html.read_bytes()).hexdigest()},indent=2))
    browser.close()
