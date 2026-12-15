/* PasteArk browser tests: task state machine + clipboard sequencing.
   Headless Chromium, stubbed clipboard recording every write, CDN/model
   served by request interception from local files (Chromium here cannot
   reach jsdelivr through the proxy; the page code is untouched).
   Needs playwright-core + a Chromium build + the 4 CDN runtime files:
     PASTEARK_PLAYWRIGHT_CORE=/path/to/playwright-core/index.mjs
     PASTEARK_CHROMIUM=/path/to/chrome
     PASTEARK_CDN_DIR=/dir/with/ort.wasm.min.mjs,tokenizers.min.mjs,...
   Defaults probe the audit locations under /tmp and ~/.cache. If they are
   missing the test prints SKIP and exits 0 (engine tests still cover rules).
   Run: node tests/web/browser.test.mjs [--no-battery] */
import http from 'http'; import fs from 'fs'; import path from 'path';
import os from 'os'; import { fileURLToPath, pathToFileURL } from 'url';

const HERE=path.dirname(fileURLToPath(import.meta.url));
const ROOT=path.join(HERE,'..','..');
async function loadPlaywright(){
  const candidates=[process.env.PASTEARK_PLAYWRIGHT_CORE,
    '/tmp/pa-audit/node_modules/playwright-core/index.mjs'].filter(Boolean);
  try{ return await import('playwright-core'); }catch(e){}
  for(const c of candidates){
    if(fs.existsSync(c)) return import(pathToFileURL(c).href);
  }
  return null;
}
const pw=await loadPlaywright();
const CHROMIUM=[process.env.PASTEARK_CHROMIUM,
  path.join(os.homedir(),'.cache/ms-playwright/chromium-1248/chrome-linux64/chrome'),
  '/opt/meta-chromium/chrome'].filter(Boolean).find(p=>fs.existsSync(p));
const CDN=[process.env.PASTEARK_CDN_DIR,'/tmp/pa-audit/cdn']
  .filter(Boolean).find(p=>fs.existsSync(path.join(p,'ort.wasm.min.mjs')));
if(!pw||!CHROMIUM||!CDN){
  console.log('SKIP browser tests: playwright-core/Chromium/CDN files not found',
    {playwright:!!pw,chromium:CHROMIUM||null,cdn:CDN||null});
  process.exit(0);
}
const { chromium }=pw;
const server=http.createServer((req,res)=>{
  fs.readFile(path.join(ROOT,'web','index.html'),(e,d)=>{
    res.writeHead(e?404:200,{'content-type':'text/html; charset=utf-8'});res.end(d);});
});
await new Promise(r=>server.listen(0,'127.0.0.1',r));
const PAGEURL=`http://127.0.0.1:${server.address().port}/`;
const browser=await chromium.launch({executablePath:CHROMIUM,args:['--no-sandbox']});

let pass=0, fail=0;
const ok=(name,cond,extra='')=>{ if(cond){pass++;console.log('ok -',name);}
  else {fail++;console.log('FAIL -',name,extra);} };
const eq=(name,a,b)=>ok(name,a===b,`got ${JSON.stringify(a)} want ${JSON.stringify(b)}`);

async function newPage(opts={}){
  const ctx=await browser.newContext({locale:opts.locale||'en-US',
    viewport:opts.viewport||{width:1100,height:900},
    colorScheme:opts.colorScheme||'light',
    reducedMotion:opts.reducedMotion||'no-preference'});
  const page=await ctx.newPage();
  page.on('pageerror',e=>console.log('PAGEERROR',e.message));
  const mode={cdn:opts.cdn||'ok', delayData:opts.delayData||0};
  await page.route('**cdn.jsdelivr.net/**',async r=>{
    if(mode.cdn==='fail') return r.abort();
    const n=path.basename(new URL(r.request().url()).pathname);
    const f=path.join(CDN,n);
    await r.fulfill(fs.existsSync(f)
      ?{body:fs.readFileSync(f),contentType:'text/javascript',
        headers:{'access-control-allow-origin':'*'}}
      :{status:404,body:'nf'});
  });
  await page.route('**huggingface.co/**',async r=>{
    if(mode.cdn==='fail') return r.abort();
    const n=path.basename(new URL(r.request().url()).pathname);
    if(mode.delayData&&n==='model_int8.onnx_data')
      await new Promise(res=>setTimeout(res,mode.delayData));
    const f=path.join(ROOT,'models','astrlink-guard-int8',n);
    await r.fulfill(fs.existsSync(f)
      ?{body:fs.readFileSync(f),
        contentType:n.endsWith('.json')?'application/json':'application/octet-stream',
        headers:{'access-control-allow-origin':'*'}}
      :{status:404,body:'nf'});
  });
  await page.addInitScript((maxAge)=>{
    if(maxAge) window.__PASTEARK_TEST_AUTOCOPY_MAX_AGE_MS=maxAge;
    window.__clip=[];
    try{Object.defineProperty(navigator,'clipboard',{configurable:true,value:{
      writeText:async t=>{window.__clip.push({t:String(t),at:Date.now()});},
      readText:async()=>''}});}catch(e){}
  },opts.maxAge||0);
  await page.goto(PAGEURL,{waitUntil:'load'});
  return {ctx,page,mode};
}
const state=page=>page.evaluate(()=>window.PasteArk.getState());
const clip=page=>page.evaluate(()=>window.__clip.map(c=>c.t));
async function waitState(page,want,timeout=30000){
  const t0=Date.now();
  while(Date.now()-t0<timeout){
    const s=await state(page);
    if(s.state===want) return s;
    await page.waitForTimeout(100);
  }
  throw new Error('timeout waiting state '+want+' got '+JSON.stringify(await state(page)));
}
async function waitModel(page,want,timeout=30000){
  const t0=Date.now();
  while(Date.now()-t0<timeout){
    const s=await state(page);
    if(s.modelPhase===want) return s;
    await page.waitForTimeout(100);
  }
  throw new Error('timeout waiting model '+want);
}
const setInput=(page,text)=>page.evaluate(tx=>{
  const el=document.getElementById('in'); el.focus();
  el.value=tx; el.dispatchEvent(new Event('input',{bubbles:true}));
},text);

/* ===== A: model ready, sequencing ===== */
{
  const {ctx,page}=await newPage();
  await waitModel(page,'ready');
  await setInput(page,'李小明 13812345678 北京市朝阳区建国路88号3单元502室');
  let s=await state(page);
  eq('A1 state detecting right after input',s.state,'detecting');
  eq('A2 no clipboard write before complete',(await clip(page)).length,0);
  const status=await page.evaluate(()=>document.getElementById('taskStatusText').textContent);
  ok('A3 detecting status text',/Detecting/.test(status),status);
  s=await waitState(page,'complete');
  let c=await clip(page);
  eq('A4 exactly one write at complete',c.length,1);
  ok('A5 write masks name+phone+address',
    !c[0].includes('李小明')&&c[0].includes('138****5678')&&!c[0].includes('建国路88号'),c[0]);
  eq('A6 preview == clipboard',s.cleanText,c[0]);
  const toast=await page.evaluate(()=>document.getElementById('toast').textContent);
  ok('A7 done toast',/Done — masked result copied/.test(toast),toast);

  /* rapid pastes: latest wins, stale never writes */
  await setInput(page,'电话 13912345678 张三');
  await setInput(page,'电话 13712345678 李四');
  s=await waitState(page,'complete');
  c=await clip(page);
  eq('A8 rapid: one more write only',c.length,2);
  ok('A9 rapid: write is latest input',c[1].includes('137****5678')&&!c[1].includes('139'),c[1]);

  /* blur: complete but no auto-copy */
  await page.evaluate(()=>window.dispatchEvent(new Event('blur')));
  await setInput(page,'电话 13612345678 王五');
  s=await waitState(page,'complete');
  c=await clip(page);
  eq('A10 blurred: no auto-copy',c.length,2);
  const st=await page.evaluate(()=>document.getElementById('taskStatusText').textContent);
  ok('A11 ready-tap-copy status',/Ready — tap to copy/.test(st),st);
  await page.evaluate(()=>window.dispatchEvent(new Event('focus')));
  await page.click('#copy');
  await page.waitForTimeout(150);
  c=await clip(page);
  eq('A12 manual copy writes',c.length,3);
  eq('A13 manual preview == clipboard',s.cleanText,c[2]);

  /* mode switch: preview updates, no re-copy; manual copy matches */
  await page.click('label:has(input[name="maskMode"][value="full"])');
  await page.waitForTimeout(100);
  s=await state(page);
  ok('A14 full mode preview',s.cleanText.includes('[Phone]')||s.cleanText.includes('[Name]'),s.cleanText);
  eq('A15 mode switch does not re-copy',(await clip(page)).length,3);
  await page.click('#copy'); await page.waitForTimeout(150);
  c=await clip(page);
  eq('A16 copy after mode switch == preview',c[3],s.cleanText);
  await page.click('label:has(input[name="maskMode"][value="partial"])');

  /* manual unmask + undo/redo */
  await setInput(page,'电话 13812345678');
  s=await waitState(page,'complete');
  const before=(await clip(page)).length;
  await page.click('#out mark');
  await page.waitForTimeout(50);
  ok('A17 popover opens',await page.evaluate(()=>!document.getElementById('spanPopover').hidden));
  await page.click('#popUnmask');
  s=await state(page);
  ok('A18 unmask reveals in preview',s.cleanText.includes('13812345678'),s.cleanText);
  eq('A19 unmask does not re-copy',(await clip(page)).length,before);
  await page.click('#undoBtn');
  s=await state(page);
  ok('A20 undo re-masks',s.cleanText.includes('138****5678'),s.cleanText);
  await page.click('#redoBtn');
  s=await state(page);
  ok('A21 redo unmasks again',s.cleanText.includes('13812345678'),s.cleanText);
  await page.click('#undoBtn');

  /* mask selection from original view */
  await setInput(page,'项目代号 BlueFalcon 请保密，电话 13812345678');
  s=await waitState(page,'complete');
  ok('A22 codename not auto-masked',s.cleanText.includes('BlueFalcon'),s.cleanText);
  await page.click('label:has(input[name="viewMode"][value="original"])');
  await page.evaluate(()=>{
    const el=document.getElementById('origView');
    const node=el.firstChild, text=node.textContent;
    const start=text.indexOf('BlueFalcon');
    const range=document.createRange();
    range.setStart(node,start); range.setEnd(node,start+'BlueFalcon'.length);
    const sel=window.getSelection(); sel.removeAllRanges(); sel.addRange(range);
  });
  await page.click('#maskSelectionBtn');
  s=await state(page);
  ok('A23 manual selection masked',!s.cleanText.includes('BlueFalcon'),s.cleanText);
  await page.click('#copy'); await page.waitForTimeout(150);
  c=await clip(page);
  eq('A24 preview == clipboard after manual mask',c[c.length-1],s.cleanText);

  /* settings: custom word, ignore, category off */
  await page.click('#settingsBtn');
  await page.fill('#customWords','BlueFalcon');
  await setInput(page,'代号 BlueFalcon 电话 13812345678');
  s=await waitState(page,'complete');
  ok('A25 custom word masked',!s.cleanText.includes('BlueFalcon'),s.cleanText);
  await page.fill('#ignoreList','13812345678');
  s=await state(page);
  ok('A26 ignore list unmasks exact string',s.cleanText.includes('13812345678'),s.cleanText);
  await page.fill('#ignoreList','');
  await page.uncheck('#categoryToggles input[data-kind="mobile"]');
  s=await state(page);
  ok('A27 category off stops mobile masking',s.cleanText.includes('13812345678'),s.cleanText);
  await page.check('#categoryToggles input[data-kind="mobile"]');
  await page.fill('#customWords','');

  /* clear */
  const clipBefore=(await clip(page)).length;
  await page.click('#clearBtn');
  s=await state(page);
  eq('A28 clear -> idle',s.state,'idle');
  eq('A29 clear does not touch clipboard',(await clip(page)).length,clipBefore);
  eq('A30 clear wipes input',await page.evaluate(()=>document.getElementById('in').value),'');
  await ctx.close();
}

/* ===== B: model still downloading ===== */
{
  const {ctx,page}=await newPage({delayData:6000});
  await page.waitForTimeout(300);
  let s=await state(page);
  ok('B1 downloading phase',s.modelPhase==='downloading',s.modelPhase);
  await setInput(page,'李小明 13812345678 北京市朝阳区建国路88号');
  await page.waitForTimeout(1200);
  s=await state(page);
  eq('B2 stays detecting while model loads',s.state,'detecting');
  eq('B3 no write while loading',(await clip(page)).length,0);
  s=await waitState(page,'complete',30000);
  const c=await clip(page);
  eq('B4 one write after model ready+scan',c.length,1);
  ok('B5 name masked in that write',!c[0].includes('李小明'),c[0]);
  await ctx.close();
}

/* ===== C: model failed -> partial, retry ===== */
{
  const {ctx,page,mode}=await newPage({cdn:'fail'});
  await waitModel(page,'failed');
  ok('C1 retry button visible',
    await page.evaluate(()=>!document.getElementById('modelRetry').hidden));
  await setInput(page,'李小明 电话 13812345678 验证码 483926');
  let s=await state(page);
  eq('C2 partial immediately',s.state,'partial');
  await page.waitForTimeout(600);
  eq('C3 partial never auto-copies',(await clip(page)).length,0);
  const sub=await page.evaluate(()=>document.getElementById('taskStatusSub').textContent);
  ok('C4 partial warning mentions names/addresses',/names and addresses may be missed/.test(sub),sub);
  ok('C5 regex still masks phone+otp in partial',
    s.cleanText.includes('138****5678')&&!s.cleanText.includes('483926'),s.cleanText);
  await page.click('#copy'); await page.waitForTimeout(150);
  let c=await clip(page);
  eq('C6 manual copy in partial works',c.length,1);
  eq('C7 partial preview == clipboard',s.cleanText,c[0]);
  /* retry with network back */
  mode.cdn='ok';
  await page.click('#modelRetry');
  s=await waitState(page,'complete',30000);
  c=await clip(page);
  ok('C8 after retry completes and auto-copies masked name',
    c.length===2&&!c[1].includes('李小明'),JSON.stringify(c));
  await ctx.close();
}

/* ===== D: manual copy during detecting warns; complete re-copies ===== */
{
  const {ctx,page}=await newPage({delayData:6000});
  await page.waitForTimeout(300);
  await setInput(page,'李小明 电话 13812345678');
  await page.click('#copy');
  ok('D1 confirm bar shown during detecting',
    await page.evaluate(()=>!document.getElementById('copyConfirm').hidden));
  eq('D2 nothing copied yet',(await clip(page)).length,0);
  await page.click('#copyConfirmYes');
  await page.waitForTimeout(100);
  let c=await clip(page);
  eq('D3 confirmed early copy writes regex preview',c.length,1);
  const s=await waitState(page,'complete');
  c=await clip(page);
  eq('D4 completion auto-copies final version',c.length,2);
  ok('D5 final write masks name',!c[1].includes('李小明'),c[1]);
  await ctx.close();
}

/* ===== E: old task does not auto-copy ===== */
{
  const {ctx,page}=await newPage({maxAge:50});
  await waitModel(page,'ready');
  await setInput(page,'电话 13812345678');
  const s=await waitState(page,'complete');
  eq('E1 old task: no auto-copy',(await clip(page)).length,0);
  const st=await page.evaluate(()=>document.getElementById('taskStatusText').textContent);
  ok('E2 ready status',/Ready — tap to copy/.test(st),st);
  await ctx.close();
}

/* ===== F: i18n default by navigator.language ===== */
{
  const {ctx,page}=await newPage({locale:'zh-CN'});
  const label=await page.evaluate(()=>
    document.querySelector('[data-sample="chat"]').textContent);
  ok('F1 zh locale defaults to Chinese',label.includes('聊天记录'),label);
  await ctx.close();
  const en=await newPage({locale:'en-US'});
  const label2=await en.page.evaluate(()=>
    document.querySelector('[data-sample="chat"]').textContent);
  ok('F2 en locale defaults to English',label2.includes('Chat log'),label2);
  await en.ctx.close();
}

/* ===== G: anon person mapping with real model ===== */
{
  const {ctx,page}=await newPage({locale:'zh-CN'});
  await waitModel(page,'ready');
  await page.click('label:has(input[name="maskMode"][value="anon"])');
  await setInput(page,'张三把李四的电话发给王五，李四说明天再联系张三。');
  const s=await waitState(page,'complete');
  console.log('G anon output:',s.cleanText, JSON.stringify(s.hits));
  eq('G1 anon mapping exact',
    s.cleanText,'[人物A]把[人物B]的电话发给[人物C]，[人物B]说明天再联系[人物A]。');
  await ctx.close();
}

/* ===== I: persistence, re-detect keeps manual, popover edits, model info ===== */
{
  const {ctx,page}=await newPage({locale:'zh-CN'});
  await waitModel(page,'ready');
  /* model info dialog */
  await page.click('#modelPill');
  await page.waitForTimeout(100);
  ok('I1 model info opens',await page.evaluate(()=>document.getElementById('modelInfo').open));
  const info=await page.evaluate(()=>document.getElementById('modelInfo').textContent);
  ok('I2 model info truthful (39MB/Apache/CDN)',
    /39MB/.test(info)&&/Apache-2.0/.test(info)&&/jsdelivr/.test(info)&&/Hugging Face/.test(info),info.slice(0,120));
  await page.click('#modelInfoClose');
  /* per-span mode + kind via popover */
  await setInput(page,'电话 13812345678');
  let s=await waitState(page,'complete');
  await page.click('#out mark');
  await page.selectOption('#popMode','full');
  s=await state(page);
  ok('I3 per-span full mode',s.cleanText.includes('[手机号]'),s.cleanText);
  await page.selectOption('#popKind','account');
  s=await state(page);
  ok('I4 per-span kind change',s.cleanText.includes('[账号]'),s.cleanText);
  await page.click('#popClose');
  /* unmask survives re-detect */
  await page.click('#out mark');
  await page.click('#popUnmask');
  s=await state(page);
  ok('I5 unmasked',s.cleanText.includes('13812345678'),s.cleanText);
  await page.click('#redetectBtn');
  s=await waitState(page,'complete');
  ok('I6 re-detect keeps manual unmask',s.cleanText.includes('13812345678'),s.cleanText);
  /* settings remember opt-in persists; session-only does not */
  await page.click('#settingsBtn');
  await page.fill('#customWords','BlueFalcon');
  await page.check('#rememberSettings');
  await page.reload({waitUntil:'load'});
  await page.waitForTimeout(300);
  eq('I7 remembered custom words restored',
     await page.evaluate(()=>document.getElementById('customWords').value),'BlueFalcon');
  await page.click('#settingsBtn');
  await page.uncheck('#rememberSettings');
  await page.reload({waitUntil:'load'});
  await page.waitForTimeout(300);
  eq('I8 unremembered settings cleared on reload',
     await page.evaluate(()=>document.getElementById('customWords').value),'');
  /* UI prefs persist: mode + auto-copy */
  await page.click('label:has(input[name="maskMode"][value="anon"])');
  await page.uncheck('#autoCopyToggle');
  await page.reload({waitUntil:'load'});
  await page.waitForTimeout(300);
  ok('I9 UI prefs persist (anon + auto-copy off)',
     await page.evaluate(()=>document.querySelector('input[name="maskMode"][value="anon"]').checked
       &&!document.getElementById('autoCopyToggle').checked));
  await ctx.close();
}


/* ===== J: Phase 4 UI — theme, samples, editor, chips, shortcuts,
   import/export, drag-drop, anon restore, a11y basics ===== */
{
  const {ctx,page}=await newPage();
  await waitModel(page,'ready');
  /* theme cycle + persistence */
  eq('J1 theme starts at system',
    await page.evaluate(()=>document.documentElement.dataset.theme||'system'),'system');
  await page.click('#themeBtn');
  eq('J2 theme -> light',
    await page.evaluate(()=>document.documentElement.dataset.theme),'light');
  await page.click('#themeBtn');
  eq('J3 theme -> dark',
    await page.evaluate(()=>document.documentElement.dataset.theme),'dark');
  await page.reload({waitUntil:'load'});
  await page.waitForTimeout(200);
  eq('J4 theme persists across reload',
    await page.evaluate(()=>document.documentElement.dataset.theme),'dark');
  await page.click('#themeBtn'); /* back to system */
  await waitModel(page,'ready');

  /* scenario sample fills + completes; overwrite needs arm-confirm */
  await page.click('[data-sample="chat"]');
  let s=await waitState(page,'complete');
  ok('J5 chat sample masked',!s.cleanText.includes('483926')
    &&!s.cleanText.includes('415-555-0132'),s.cleanText);
  await setInput(page,'my own text 13812345678');
  s=await waitState(page,'complete');
  ok('J6 samples retire in working state (content-first)',
    await page.evaluate(()=>
      getComputedStyle(document.querySelector('.samples')).display==='none'));
  await page.click('#importBtn'); /* first tap only arms: no silent overwrite */
  eq('J7 import does not silently overwrite',
    await page.evaluate(()=>document.getElementById('in').value),
    'my own text 13812345678');
  ok('J7b arm toast explains',
    /replaces your current text/.test(
      await page.evaluate(()=>document.getElementById('toast').textContent)));
  await page.click('#clearBtn');
  await page.click('[data-sample="express"]');
  ok('J7c sample fills again from empty',
    (await page.evaluate(()=>document.getElementById('in').value)).includes('Deliver to'));
  s=await waitState(page,'complete');

  /* paste button inserts; permission failure explains itself */
  await page.click('#clearBtn');
  await page.evaluate(()=>{
    Object.defineProperty(navigator,'clipboard',{configurable:true,value:{
      writeText:async t=>{window.__clip.push({t:String(t),at:Date.now()});},
      readText:async()=>'call 13912345678'}});
  });
  await page.click('#pasteBtn');
  s=await waitState(page,'complete');
  ok('J8 paste button inserts + masks',s.cleanText.includes('139****5678'),s.cleanText);
  await page.evaluate(()=>{
    Object.defineProperty(navigator,'clipboard',{configurable:true,value:{
      writeText:async t=>{window.__clip.push({t:String(t),at:Date.now()});},
      readText:async()=>{throw new Error('denied');}}});
  });
  await page.click('#pasteBtn');
  await page.waitForTimeout(150);
  ok('J9 paste denial shows fallback hint',
    /blocked clipboard reading/.test(
      await page.evaluate(()=>document.getElementById('toast').textContent)));

  /* chips locate spans; highlight toggle; mark keyboard + Esc focus return */
  await setInput(page,'phones 13812345678 and 13912345678');
  s=await waitState(page,'complete');
  const chipText=await page.evaluate(()=>
    document.querySelector('.chip[data-kind="mobile"]').textContent);
  ok('J10 chip counts by kind',chipText.includes('×2'),chipText);
  await page.click('.chip[data-kind="mobile"]');
  ok('J11 chip click locates a mark',
    await page.evaluate(()=>!!document.querySelector('#out mark.located')));
  await page.click('#highlightBtn');
  ok('J12 highlight toggle -> plain',
    await page.evaluate(()=>document.body.classList.contains('plain')
      &&document.getElementById('highlightBtn').getAttribute('aria-pressed')==='false'));
  await page.click('#highlightBtn');
  await page.evaluate(()=>document.querySelector('#out mark').focus());
  await page.keyboard.press('Enter');
  ok('J13 Enter on mark opens popover',
    await page.evaluate(()=>!document.getElementById('spanPopover').hidden));
  await page.keyboard.press('Escape');
  ok('J14 Esc closes popover and focus returns to mark',
    await page.evaluate(()=>document.getElementById('spanPopover').hidden
      &&document.activeElement.tagName==='MARK'));

  /* shortcuts: Alt+2 full mode, Ctrl+Enter copies */
  await page.keyboard.press('Alt+2');
  ok('J15 Alt+2 switches to full mode',
    await page.evaluate(()=>
      document.querySelector('input[name="maskMode"][value="full"]').checked));
  const clipBefore=(await clip(page)).length;
  await page.keyboard.press('Control+Enter');
  await page.waitForTimeout(200);
  eq('J16 Ctrl+Enter copies',(await clip(page)).length,clipBefore+1);
  await page.keyboard.press('Alt+1');

  /* export downloads exactly the preview */
  s=await state(page);
  const [download]=await Promise.all([
    page.waitForEvent('download'), page.click('#exportBtn')]);
  eq('J17 export filename',download.suggestedFilename(),'pasteark-masked.txt');
  const dlPath=await download.path();
  eq('J18 export content == preview',fs.readFileSync(dlPath,'utf8'),s.cleanText);

  /* import .txt via file chooser (empty input: no arm needed) */
  await page.click('#clearBtn');
  const [chooser]=await Promise.all([
    page.waitForEvent('filechooser'), page.click('#importBtn')]);
  await chooser.setFiles({name:'note.txt',mimeType:'text/plain',
    buffer:Buffer.from('imported phone 13712345678')});
  s=await waitState(page,'complete');
  ok('J19 import fills + masks',s.cleanText.includes('137****5678'),s.cleanText);

  /* drag-drop plain text appends */
  await page.evaluate(()=>{
    const dt=new DataTransfer();
    dt.setData('text/plain','dropped 13612345678');
    document.getElementById('dropWrap').dispatchEvent(
      new DragEvent('drop',{bubbles:true,cancelable:true,dataTransfer:dt}));
  });
  s=await waitState(page,'complete');
  ok('J20 drop appends + masks',
    s.cleanText.includes('137****5678')&&s.cleanText.includes('136****5678'),
    s.cleanText);

  /* char count, aria labels, touch targets */
  ok('J21 char count shown',
    /\d+ characters/.test(await page.evaluate(()=>
      document.getElementById('charCount').textContent)));
  ok('J22 icon buttons labelled',
    await page.evaluate(()=>['exportBtn','themeBtn','importBtn','undoBtn']
      .every(id=>!!document.getElementById(id).getAttribute('aria-label'))));
  ok('J23 touch targets >= 40px',
    await page.evaluate(()=>['copy','clearBtn','pasteBtn','modelPill']
      .every(id=>document.getElementById(id).getBoundingClientRect().height>=40)
      &&document.querySelector('.chip')
        .getBoundingClientRect().height>=40));
  await ctx.close();
}
{
  /* anon restore round-trip + wipe on clear */
  const {ctx,page}=await newPage({locale:'zh-CN'});
  await waitModel(page,'ready');
  await page.click('label:has(input[name="maskMode"][value="anon"])');
  await setInput(page,'张三把李四的电话发给王五，李四说明天再联系张三。');
  await waitState(page,'complete');
  ok('J24 restore box appears in anon mode',
    await page.evaluate(()=>!document.getElementById('restoreBox').hidden));
  await page.fill('#restoreIn','[人物A]把[人物B]的电话发给[人物C]，[人物B]已确认。');
  await page.click('#restoreBtn');
  eq('J25 restore maps codes back to originals',
    await page.evaluate(()=>document.getElementById('restoreOut').textContent),
    '张三把李四的电话发给王五，李四已确认。');
  await page.click('#clearBtn');
  ok('J26 clear wipes restore box + mapping UI',
    await page.evaluate(()=>document.getElementById('restoreBox').hidden
      &&document.getElementById('restoreIn').value===''));
  await ctx.close();
}
{
  /* system dark + reduced motion honored; mobile layout sane */
  const {ctx,page}=await newPage({colorScheme:'dark',reducedMotion:'reduce',
    viewport:{width:390,height:844}});
  ok('J27 prefers-color-scheme dark applies without data-theme',
    await page.evaluate(()=>!document.documentElement.dataset.theme
      &&matchMedia('(prefers-color-scheme: dark)').matches
      &&getComputedStyle(document.body).backgroundColor==='rgb(15, 20, 17)'));
  ok('J28 prefers-reduced-motion matches',
    await page.evaluate(()=>
      matchMedia('(prefers-reduced-motion: reduce)').matches));
  await waitModel(page,'ready');
  await setInput(page,'电话 13812345678 地址北京市朝阳区建国路88号');
  await waitState(page,'complete');
  ok('J29 mobile: no horizontal overflow, sticky toolbar, copy visible',
    await page.evaluate(()=>
      document.scrollingElement.scrollWidth<=390
      &&getComputedStyle(document.getElementById('toolbar')).position==='sticky'
      &&document.getElementById('copy').getBoundingClientRect().height>=44));
  await ctx.close();
}

/* ===== H: shared battery through the real page (model ready) ===== */
if(!process.argv.includes('--no-battery')){
  const {ctx,page}=await newPage({locale:'zh-CN'});
  await waitModel(page,'ready');
  const cases=JSON.parse(fs.readFileSync(
    path.join(ROOT,'tests','battery_cases.json'),'utf8'));
  let misses=0,fps=0;
  for(const c of cases){
    await setInput(page,c.text);
    const s=await waitState(page,'complete');
    if(c.expect==='HIT'){
      const hit=s.cleanText!==c.text&&(!c.kind||s.hits.some(h=>h.kind===c.kind));
      if(!hit) misses++;
      ok('battery HIT '+c.id,hit,'kinds='+s.hits.map(h=>h.kind)+' out='+s.cleanText);
    }else{
      if(s.cleanText!==c.text) fps++;
      eq('battery FP-clean '+c.id,s.cleanText,c.text);
    }
  }
  console.log(`battery page: misses=${misses} fp=${fps} of ${cases.length}`);
  await ctx.close();
}


await browser.close(); server.close();
console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail?1:0);
