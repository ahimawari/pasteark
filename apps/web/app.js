document.querySelector(".workspace").inert=true;
async function startPasteArk(){
const core=await loadPasteArk();
/* ===== PasteArk detection engine adapter ===== */
const KINDS=core({op:"kinds"});
const KIND_ORDER=Object.keys(KINDS);
const kindLabel=(kind,lang)=>(KINDS[kind]||KINDS.custom)[lang==="zh"?"zh":"en"];

function redactText(text,opts={}){
  return core({text,opts});
}
function restoreReply(text,aliases){
  return core({op:"restore",text,aliases:Object.fromEntries(aliases)});
}

/* ===== end detection engine ===== */


/* Clipboard writes require explicit user action. */
const STR={
  en:{
    title:"PasteArk — Copy anything, paste it masked",
    windowsApp:"Windows app",cliApp:"Command line",
    tagline:"Copy anything, paste it masked.",
    sub:"Detection runs on your device and your text is never uploaded. The local model downloads on first load.",
    placeholder:"Paste text here…",
    inputLabel:"Text to mask",
    sample:"Try a sample",
    modePartial:"Partial", modeFull:"Full", modeAnon:"Anonymous codes",
    redetect:"Re-detect", clear:"Clear", settings:"Settings",
    copy:"Copy masked result",
    copyPlain:"Copy plain text",
    copyDetecting:"Detecting… don't copy yet",
    copied:"Copied ✓",
    copyConfirmText:"Rules only. Names and addresses may remain visible. Copy anyway?",
    copyConfirmYes:"Copy anyway", copyConfirmNo:"Cancel",
    masked:n=>n+" masked",
    noneReady:"No known sensitive info detected — please review before sharing.",
    nonePending:"Nothing found yet — the local model is still re-checking names & addresses.",
    nonePartial:"No known sensitive info detected by rules, but detection is limited — please review before sharing.",
    statusDetecting:"Detecting… don't paste yet",
    statusDetectingScan:"Instant rules are shown; the local model is re-checking names & addresses.",
    statusDetectingDownload:p=>"Waiting for the local model to download"+(p!=null?" ("+p+"%)":"")+"…",
    statusDetectingInit:"Waiting for the local model to initialize…",
    statusDoneCopied:"Done — masked result copied",
    statusReady:"Ready — tap to copy",
    statusPreviewUpdated:"Preview updated — tap to copy the new version",
    statusPartial:"Limited detection — review before copying",
    statusPartialSub:"The local model is unavailable, so names and addresses may be missed. Check the result, then copy manually.",
    statusPartialScanSub:"The local model scan failed, so names and addresses may be missed. Check the result, then copy manually.",
    statusFailed:"Detection failed — review before copying",
    statusFailedSub:"Something went wrong while detecting. The preview may be incomplete.",
    toastCopied:"Copied ✓",
    toastCopiedPartial:"Copied — detection was limited, please review",
    toastCopiedDetecting:"Copied before detection finished — please review",
    toastBlocked:"Copy blocked — select the result manually",
    toastSelectFirst:"Select some text in the original view first",
    modelDownloading:p=>"Downloading local model…"+(p!=null?" "+p+"%":""),
    modelInitializing:"Initializing local model…",
    modelReady:"Local model ready ✓",
    modelFailed:"Local model unavailable — rules only",
    modelRetry:"Retry model",
    viewResult:"Result", viewOriginal:"Original",
    maskSelection:"Mask selection",
    undo:"Undo", redo:"Redo",
    popUnmask:"Unmask this", popKind:"Kind", popMode:"Mask mode",
    popModeFollow:"Follow global", popClose:"Close",
    popTitle:k=>"Masked as: "+k,
    settingsNote:"Changes apply to the preview immediately and never re-copy automatically.",
    categories:"Detect these kinds",
    customWords:"Custom sensitive words",
    customWordsHint:"(one per line, exact match — these words may themselves be sensitive)",
    ignoreList:"Session ignore list",
    ignoreListHint:"(one per line, exact strings that are never masked; cleared by Clear)",
    customReplacement:"Custom replacement for Full mode",
    customReplacementHint:"(optional; {kind} inserts the kind name, e.g. [{kind}])",
    rememberSettings:"Remember settings on this device",
    rememberWarning:"Off by default: settings live only for this session. If you turn this on, custom words and the ignore list are stored in this browser's local storage.",
    restoreDefaults:"Restore defaults",
    modelInfoTitle:"About the local model",
    modelInfoWhat:"This browser runs AstrLink Guard INT8 (~39 MB) alongside local rules. The larger Privacy Filter is available on native clients.",
    modelInfoCap1:"Finds names and addresses that rules cannot see",
    modelInfoCap2:"Also helps with accounts, secrets and IPs in context",
    modelInfoCap3:"Works together with the instant rules (phones, ID numbers, codes, tokens…)",
    modelInfoData:"Data flow: your text never leaves this device. On first load the page downloads the runtime from jsdelivr and the model files from Hugging Face; those servers see your IP address and browser, not your text.",
    modelInfoOffline:"The browser may cache model files. Reopening the app can still require internet access. If the model cannot load, PasteArk falls back to rules only and says so.",
    footer:"Text stays on your device · Model downloads on first load · Open Build @ Merry Shipmas",
    sampleText:"Hi, I'm Jane Miller at 428 Maple Street, Springfield. Call me at +1 415-555-0132, SSN 123-45-6789, card 4111 1111 1111 1111, email jane@example.com, passport No. C12345678. Your verification code is 483926. Order 123456789012345678 is not an ID — leave it alone.",
  },
  zh:{
    title:"PasteArk 粘贴方舟 — 复制任何文字，粘贴出去已脱敏",
    windowsApp:"Windows 桌面版",cliApp:"命令行 CLI",
    tagline:"分享前，先隐去私密信息",
    sub:"检测在本机进行，文字不上传。本地模型首次加载时需要联网下载。",
    placeholder:"把文字粘贴到这里…",
    inputLabel:"要脱敏的文字",
    sample:"填入示例",
    modePartial:"部分遮盖", modeFull:"完全遮盖", modeAnon:"匿名代号",
    redetect:"重新检测", clear:"清空", settings:"设置",
    copy:"复制脱敏结果",
    copyPlain:"复制纯文本",
    copyDetecting:"检测中…暂勿复制",
    copied:"已复制 ✓",
    copyConfirmText:"仅完成规则检测，姓名和地址可能仍可见。仍要复制？",
    copyConfirmYes:"仍要复制", copyConfirmNo:"取消",
    masked:n=>"已脱敏 "+n+" 处",
    noneReady:"未检测到已知敏感信息，请检查后分享。",
    nonePending:"暂未发现，本地模型正在复查人名/地址。",
    nonePartial:"规则未检测到已知敏感信息，但检测不完整，请检查后分享。",
    statusDetecting:"检测中…暂勿粘贴",
    statusDetectingScan:"已显示即时规则结果，本地模型正在复查人名/地址。",
    statusDetectingDownload:p=>"等待本地模型下载"+(p!=null?"（"+p+"%）":"")+"…",
    statusDetectingInit:"等待本地模型初始化…",
    statusDoneCopied:"脱敏完成，已复制",
    statusReady:"已完成，点复制",
    statusPreviewUpdated:"预览已更新，点复制新版",
    statusPartial:"检测不完整，复制前请检查",
    statusPartialSub:"本地模型不可用，人名/地址可能漏检。请检查结果后手动复制。",
    statusPartialScanSub:"本地模型扫描失败，人名/地址可能漏检。请检查结果后手动复制。",
    statusFailed:"检测失败，复制前请检查",
    statusFailedSub:"检测时出了问题，预览可能不完整。",
    toastCopied:"已复制 ✓",
    toastCopiedPartial:"已复制（检测不完整，请检查）",
    toastCopiedDetecting:"已在检测完成前复制，请检查",
    toastBlocked:"复制被浏览器拦了，请手动选中结果复制",
    toastSelectFirst:"先在原文视图里选中一段文字",
    modelDownloading:p=>"下载本地模型…"+(p!=null?" "+p+"%":""),
    modelInitializing:"初始化本地模型…",
    modelReady:"本地模型就绪 ✓",
    modelFailed:"本地模型不可用，仅规则",
    modelRetry:"重试模型",
    viewResult:"结果", viewOriginal:"原文",
    maskSelection:"脱敏所选",
    undo:"撤销", redo:"重做",
    popUnmask:"取消脱敏", popKind:"类型", popMode:"遮盖方式",
    popModeFollow:"跟随全局", popClose:"关闭",
    popTitle:k=>"已按「"+k+"」脱敏",
    settingsNote:"修改立即反映到预览，但不会自动重新复制。",
    categories:"检测这些类型",
    customWords:"自定义敏感词",
    customWordsHint:"（一行一个，精确匹配；这些词本身可能就是敏感信息）",
    ignoreList:"本次忽略列表",
    ignoreListHint:"（一行一个，精确匹配的字符串永不脱敏；点「清空」会一并清掉）",
    customReplacement:"完全遮盖的自定义替换文字",
    customReplacementHint:"（可选；{kind} 会替换成类型名，如 [{kind}]）",
    rememberSettings:"记住设置（保存在本机浏览器）",
    rememberWarning:"默认关闭：设置只在本次会话有效。开启后，自定义词和忽略列表会存进本浏览器的本地存储。",
    restoreDefaults:"恢复默认",
    modelInfoTitle:"关于本地模型",
    modelInfoWhat:"网页版使用 AstrLink Guard INT8（约 39 MB），配合本地规则检测。体积较大的 Privacy Filter 仅在原生端提供。",
    modelInfoCap1:"识别规则看不见的人名和地址",
    modelInfoCap2:"辅助识别上下文里的账号、密钥、IP",
    modelInfoCap3:"与即时规则配合（手机号、身份证、验证码、令牌等）",
    modelInfoData:"数据流向：你的文字不离开这台设备。首次加载时页面会从 jsdelivr 下载运行时、从 Hugging Face 下载模型文件；这些服务器能看到你的 IP 和浏览器信息，看不到你的文字。",
    modelInfoOffline:"浏览器会尝试缓存模型。重新打开网页时可能仍需联网。模型加载失败时，PasteArk 会退回仅规则模式并明确提示。",
    footer:"文字不离开设备 · 模型首次加载需联网下载 · Open Build @ Merry Shipmas",
    sampleText:"收件人李小明，身份证 110101199003078881，电话 13812345678，银行卡 6222021234567890128，车牌京A12345，邮箱 test@example.com，地址北京市海淀区中关村大街27号院3号楼502室。您的验证码为 483926，取件码：8-5-1234。订单号 123456789012345678 不是身份证，不该被误杀。",
  },
};
const $=id=>document.getElementById(id);
const t=()=>STR[lang];
const esc=s=>s.replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));

/* ---- persisted UI prefs + session settings ---- */
let lang=(navigator.language||"").toLowerCase().startsWith("zh")?"zh":"en";
let maskMode="anon";
try{
  const ui=JSON.parse(localStorage.getItem("pasteark-ui-v1")||"null");
  if(ui){
    if(ui.lang==="en"||ui.lang==="zh") lang=ui.lang;
    if(["partial","full","anon"].includes(ui.mode)) maskMode=ui.mode;
  }else{
    const legacy=localStorage.getItem("pasteark-lang");
    if(legacy==="en"||legacy==="zh") lang=legacy;
  }
}catch(e){}
function persistUI(){
  try{
    localStorage.setItem("pasteark-ui-v1",JSON.stringify({lang,mode:maskMode,theme:(document.documentElement.dataset.theme||"system")}));
    localStorage.setItem("pasteark-lang",lang);
  }catch(e){}
}
const defaultSettings=()=>({disabledKinds:[],customWords:[],ignoreList:[],
  customReplacement:"",remember:false});
let settings=defaultSettings();
try{
  const saved=JSON.parse(localStorage.getItem("pasteark-settings-v1")||"null");
  if(saved){ settings={...defaultSettings(),...saved,remember:true}; }
}catch(e){}
function persistSettings(){
  try{
    if(settings.remember){
      const {remember,...rest}=settings;
      localStorage.setItem("pasteark-settings-v1",JSON.stringify(rest));
    }else{
      localStorage.removeItem("pasteark-settings-v1");
    }
  }catch(e){}
}

/* ---- task state ---- */
let taskSeq=0;
let task={id:0,input:"",startedAt:0,state:"idle",modelHits:[],copied:false,
  scanFailed:false};
let currentTable=new Map();
let cleanText="", currentHits=[], previewUpdated=false;
let manualState={unmasked:[],unmaskedSpans:[],kindOverride:{},modeOverride:{},manualSpans:[]};
let undoStack=[], redoStack=[], manualSeq=0;
let scanTimer=null, toastTimer=null, popHit=null;
function showToast(msg,ms=2600){
  const el=$("toast");
  el.textContent=msg;
  el.classList.add("show");
  clearTimeout(toastTimer);
  toastTimer=setTimeout(()=>el.classList.remove("show"),ms);
}

function paintStatus(){
  const box=$("taskStatus");
  box.dataset.state=task.state;
  if(task.state!=="detecting"||modelPhase==="ready")$("skipModel").hidden=true;
  let icon="",text="",sub="";
  if(task.state==="detecting"){
    icon="loader"; text=t().statusDetecting;
    sub=modelPhase==="downloading"?t().statusDetectingDownload(modelPct)
      :modelPhase==="initializing"?t().statusDetectingInit
      :t().statusDetectingScan;
  }else if(task.state==="complete"){
    icon="check-circle";
    if(previewUpdated){
      text=t().statusPreviewUpdated;
    }else if(task.copied){
      text=t().statusDoneCopied;
    }else{
      text=t().statusReady;
    }
  }else if(task.state==="partial"){
    icon="alert"; text=t().statusPartial;
    sub=task.skipped?say("本次已跳过模型。可稍后重新检测。","Skipped model for this draft. Recheck when ready."):task.scanFailed?t().statusPartialScanSub:t().statusPartialSub;
    if(previewUpdated) sub+=" "+t().statusPreviewUpdated;
  }else if(task.state==="failed"){
    icon="x-circle"; text=t().statusFailed; sub=t().statusFailedSub;
  }
  $("taskStatusIcon").innerHTML=icon?iconUse(icon,icon==="loader"?"spin":""):"";
  $("taskStatusText").textContent=text;
  $("taskStatusSub").textContent=sub;
  $("copyLabel").textContent=task.state==="detecting"?t().copyDetecting:t().copy;
  $("toolbar").dataset.state=task.state;
  $("barStatusText").textContent={detecting:t().barDetecting,complete:t().barComplete,partial:t().barPartial,failed:t().barFailed}[task.state]||"";
}

function render(){
  const text=$("in").value;
  if(task.state==="idle"||!text.trim()){
    $("resultCard").hidden=true;
    cleanText=""; currentHits=[]; currentTable.clear();
    syncUI();
    return;
  }
  $("resultCard").hidden=pane!=="result";
  let result;
  try{
    result=redactText(text,{lang,mode:maskMode,modelHits:task.modelHits,
      customWords:settings.customWords,ignoreList:settings.ignoreList,
      disabledKinds:settings.disabledKinds.filter(k=>!["manual","custom"].includes(k)),manual:manualState,
      customReplacement:settings.customReplacement||null});
  }catch(e){
    task.state="failed";
    result={clean:"",hits:[]};
  }
  currentTable=new Map(Object.entries(result.aliases||{}));
  cleanText=result.clean; currentHits=result.hits;
  let html="",pos=0;
  result.hits.forEach((h,i)=>{
    html+=esc(text.slice(pos,h.start))
      +'<mark tabindex="0" role="button" data-idx="'+i+'" data-kind="'+h.kind
      +'" data-group="'+groupOf(h.kind)+'" aria-label="'
      +esc(kindLabel(h.kind,lang))+'">'+esc(h.masked)+"</mark>";
    pos=h.end;
  });
  $("out").innerHTML=task.state==="failed"?"":html+esc(text.slice(pos));
  if(result.hits.length){
    const by={};
    result.hits.forEach(h=>{by[h.kind]=(by[h.kind]||0)+1;});
    $("stats").innerHTML="<b>"+esc(t().masked(result.hits.length))+"</b>"
      +Object.entries(by).map(([k,v])=>'<button type="button" class="chip" data-kind="'+k
        +'" title="'+esc(t().chipTitle)+'"><span class="cdot" data-group="'+groupOf(k)
        +'"></span>'+esc(kindLabel(k,lang))+" ×"+v+"</button>").join("");
  }else{
    $("stats").textContent=task.state==="complete"?t().noneReady
      :task.state==="partial"||task.state==="failed"?t().nonePartial
      :t().nonePending;
  }
  $("undoBtn").disabled=!undoStack.length;
  $("redoBtn").disabled=!redoStack.length;
  paintStatus();
  syncUI();
}

function resetManual(){
  manualState={unmasked:[],unmaskedSpans:[],kindOverride:{},modeOverride:{},manualSpans:[]};
  undoStack=[]; redoStack=[]; popHit=null;
  $("spanPopover").hidden=true;
}

let skipTimer;
$("skipModel").onclick=()=>{
  if(task.state!=="detecting"||modelPhase==="ready")return;
  task={...task,id:++taskSeq,state:"partial",modelHits:[],skipped:true};
  render();
};
function startTask(opts={}){
  const input=$("in").value;
  if(task.input!==input){resetDraft();pane="edit";disarm();}
  clearTimeout(scanTimer);
  $("copyConfirm").hidden=true;
  if(!opts.preserveManual) resetManual();
  clearTimeout(skipTimer);
  $("skipModel").hidden=true;
  task={id:++taskSeq,input,startedAt:Date.now(),
    state:!input.trim()?"idle":(modelPhase==="failed"?"partial":"detecting"),
    modelHits:[],copied:false,scanFailed:false};
  if(task.state==="detecting"&&modelPhase!=="ready"){
    const original=task;
    skipTimer=setTimeout(()=>{
      if(task===original&&task.state==="detecting"&&modelPhase!=="ready")$("skipModel").hidden=false;
    },3000);
  }
  previewUpdated=false;
  render();
  if(task.state==="detecting"&&modelPhase==="ready") scheduleScan(task);
  /* downloading/initializing: loadModel completion scans the current task;
     failure flips it to partial. */
}

function scheduleScan(forTask){
  clearTimeout(scanTimer);
  scanTimer=setTimeout(()=>runScan(forTask),250);
}
async function runScan(forTask){
  if(forTask.id!==task.id||task.state!=="detecting") return;
  let hits;
  try{
    hits=await guardScan(forTask.input);
  }catch(e){
    if(forTask.id!==task.id||$("in").value!==forTask.input) return;
    task.state="partial"; task.scanFailed=true;
    render();
    return;
  }
  /* Stale protection: a newer task or edited input discards this result. */
  if(forTask.id!==task.id||$("in").value!==forTask.input) return;
  task.modelHits=hits;
  task.state="complete";
  render();
}

async function writeClipboard(textToCopy){
  await navigator.clipboard.writeText(textToCopy);
}
let pendingPlainCopy=false;
async function doManualCopy(warning,plain=false){
  render(); /* preview and clipboard must be identical */
  if(!["partial","complete"].includes(task.state)) return;
  /* Plain-text copy writes exactly the masked preview text: no markdown
     fences or formatting are added on either copy path. */
  const snapshot=cleanText, forTask=task, frozen=new Map(currentTable);
  try{
    await writeClipboard(snapshot);
  }catch(e){
    showToast(t().toastBlocked,4000);
    return;
  }
  if(forTask.id!==task.id||snapshot!==cleanText) return;
  if(forTask.id===task.id){
    if(JSON.stringify([...aliasTable])!==JSON.stringify([...frozen])) wipeReply();
    saved=frozen.size?frozen:null;
    task.copied=true; previewUpdated=false;
    render();
  }
  if(plain){
    $("copyPlainLabel").textContent=t().copied;
    setTimeout(()=>{ $("copyPlainLabel").textContent=t().copyPlain; },1500);
  }else{
    $("copyLabel").textContent=t().copied;
    setTimeout(()=>paintStatus(),1500);
  }
  showToast(warning==="partial"||warning==="failed"?t().toastCopiedPartial
    :warning==="detecting"?t().toastCopiedDetecting:t().toastCopied);
}
function requestCopy(plain){
  if(pane!=="result"||!["partial","complete"].includes(task.state)) return;
  pendingPlainCopy=plain;
  if(task.state==="partial"){
    $("copyConfirm").hidden=false;
    $("copyConfirmYes").focus();
    return;
  }
  doManualCopy(null,plain);
}
$("copy").addEventListener("click",()=>requestCopy(false));
$("copyPlain").addEventListener("click",()=>requestCopy(true));
$("copyConfirmYes").addEventListener("click",()=>{
  $("copyConfirm").hidden=true;
  if(task.state==="partial"&&pane==="result") doManualCopy("partial",pendingPlainCopy);
});
$("copyConfirmNo").addEventListener("click",()=>{ $("copyConfirm").hidden=true; });

function showResult(){
  if(task.state!=="idle"&&pane!=="reply") switchPane("result",true);
}
$("in").addEventListener("paste",e=>{
  const text=e.clipboardData?.getData("text/plain");
  if(!text) return;
  e.preventDefault();
  const editor=$("in");
  editor.setRangeText(text,editor.selectionStart,editor.selectionEnd,"end");
  startTask();
  showResult();
});
$("in").addEventListener("input",()=>startTask());
$("in").addEventListener("input",e=>{
  if(e.inputType==="insertFromPaste") showResult();
});
function clearAll(){
  clearTimeout(scanTimer);
  resetDraft();
  $("in").value="";
  settings.ignoreList=[];
  $("ignoreList").value="";
  persistSettings();
  startTask(); /* new task id also wipes anon map + restore box via syncUI */
  $("in").focus();
}
$("clearBtn").addEventListener("click",clearAll);
$("clearBtn2").addEventListener("click",clearAll);
$("redetectBtn").addEventListener("click",()=>{
  if($("in").value.trim()) startTask({preserveManual:true});
});
document.querySelectorAll('input[name="maskMode"]').forEach(r=>{
  r.addEventListener("change",()=>{
    if(!r.checked) return;
    maskMode=r.value;
    persistUI();
    if(task.state==="complete"||task.state==="partial") previewUpdated=true;
    render(); /* mode switch never re-copies */
  });
});
/* ---- manual correction ---- */
function snapshotManual(){ return JSON.stringify(manualState); }
function pushUndo(){
  undoStack.push(snapshotManual());
  if(undoStack.length>50) undoStack.shift();
  redoStack=[];
}
function manualChanged(){
  if(task.state==="complete"||task.state==="partial") previewUpdated=true;
  render();
}
function undo(){
  if(!undoStack.length) return;
  redoStack.push(snapshotManual());
  manualState=JSON.parse(undoStack.pop());
  $("out").querySelector("mark.active")?.classList.remove("active");
  $("spanPopover").hidden=true; popHit=null;
  manualChanged();
}
function redo(){
  if(!redoStack.length) return;
  undoStack.push(snapshotManual());
  manualState=JSON.parse(redoStack.pop());
  $("out").querySelector("mark.active")?.classList.remove("active");
  $("spanPopover").hidden=true; popHit=null;
  manualChanged();
}
$("undoBtn").addEventListener("click",undo);
$("redoBtn").addEventListener("click",redo);
document.addEventListener("keydown",e=>{
  if(document.querySelector("dialog[open]"))return;
  const tag=(e.target.tagName||"").toLowerCase();
  if(tag==="textarea"||tag==="input"||tag==="select"||e.target.isContentEditable) return;
  if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==="z"){
    e.preventDefault();
    if(e.shiftKey) redo(); else undo();
  }
});
const popKeyOf=h=>h.src==="manual"?h.manualId
  :h.start+":"+h.end+":"+h.origKind+":"+h.src;
function openPopover(hit){
  popHit=hit; popIdx=currentHits.indexOf(hit);
  $("popTitle").textContent=t().popTitle(kindLabel(hit.kind,lang));
  const kindSel=$("popKind");
  kindSel.innerHTML=KIND_ORDER.map(k=>
    '<option value="'+k+'"'+(k===hit.kind?" selected":"")+">"+esc(kindLabel(k,lang))+"</option>").join("");
  $("popMode").value=hit.modeOverride||"";
  $("out").querySelectorAll("mark").forEach(m=>m.classList.toggle("active",+m.dataset.idx===popIdx));
  $("spanPopover").hidden=false;
  $("spanPopover").scrollIntoView({block:"nearest",
    behavior:matchMedia("(prefers-reduced-motion: reduce)").matches?"auto":"smooth"});
}
$("out").addEventListener("click",e=>{
  const mark=e.target.closest("mark[data-idx]");
  if(!mark) return;
  const hit=currentHits[+mark.dataset.idx];
  if(hit) openPopover(hit);
});
$("out").addEventListener("keydown",e=>{
  if(e.key!=="Enter"&&e.key!==" ") return;
  const mark=e.target.closest("mark[data-idx]");
  if(!mark) return;
  e.preventDefault();
  const hit=currentHits[+mark.dataset.idx];
  if(hit) openPopover(hit);
});
$("popClose").addEventListener("click",()=>{
  $("out").querySelector("mark.active")?.classList.remove("active");
  $("spanPopover").hidden=true; popHit=null;
  const mark=$("out").querySelector('mark[data-idx="'+popIdx+'"]');
  if(mark) mark.focus();
});
$("popUnmask").addEventListener("click",()=>{
  if(!popHit) return;
  pushUndo();
  if(popHit.src==="manual"){
    manualState.manualSpans=manualState.manualSpans.filter(sp=>sp.id!==popHit.manualId);
  }else{
    manualState.unmasked.push(popKeyOf(popHit));
    manualState.unmaskedSpans.push({start:popHit.start,end:popHit.end});
  }
  $("out").querySelector("mark.active")?.classList.remove("active");
  $("spanPopover").hidden=true; popHit=null;
  manualChanged();
});
$("popKind").addEventListener("change",e=>{
  if(!popHit) return;
  pushUndo();
  manualState.kindOverride[popKeyOf(popHit)]=e.target.value;
  manualChanged();
  const again=currentHits.find(h=>h.start===popHit.start&&h.end===popHit.end);
  if(again) openPopover(again);
});
$("popMode").addEventListener("change",e=>{
  if(!popHit) return;
  pushUndo();
  if(e.target.value) manualState.modeOverride[popKeyOf(popHit)]=e.target.value;
  else delete manualState.modeOverride[popKeyOf(popHit)];
  manualChanged();
  const again=currentHits.find(h=>h.start===popHit.start&&h.end===popHit.end);
  if(again) openPopover(again);
});
$("maskSelectionBtn").addEventListener("click",()=>{
  const text=$("in").value;
  let start=-1,end=-1;
  if(start<0&&$("in").selectionStart!==$("in").selectionEnd){
    start=$("in").selectionStart; end=$("in").selectionEnd;
  }
  if(start<0||end<=start||end>text.length){ showToast(t().toastSelectFirst); return; }
  pushUndo();
  manualState.manualSpans.push({id:"m"+(++manualSeq),start,end,kind:"manual"});
  pane="result";
  manualChanged();
});

/* ---- settings panel ---- */
function buildCategoryToggles(){
  $("categoryToggles").innerHTML=KIND_ORDER.filter(k=>!["manual","custom"].includes(k)).map(k=>
    '<label><input type="checkbox" data-kind="'+k+'"'
    +(settings.disabledKinds.includes(k)?"":" checked")+"> "+esc(kindLabel(k,lang))+"</label>").join("");
  $("categoryToggles").querySelectorAll("input[data-kind]").forEach(cb=>{
    cb.addEventListener("change",()=>{
      const k=cb.dataset.kind;
      settings.disabledKinds=cb.checked
        ?settings.disabledKinds.filter(x=>x!==k)
        :[...new Set([...settings.disabledKinds,k])];
      settingsChanged();
    });
  });
}
function syncSettingsInputs(){
  buildCategoryToggles();
  $("customWords").value=settings.customWords.join("\n");
  $("ignoreList").value=settings.ignoreList.join("\n");
  $("customReplacement").value=settings.customReplacement;
  $("rememberSettings").checked=settings.remember;
}
function settingsChanged(){
  persistSettings();
  if(task.state==="complete"||task.state==="partial") previewUpdated=true;
  render(); /* settings changes never re-copy */
}
const parseLines=v=>v.split("\n").map(s=>s.trim()).filter(Boolean);
$("customWords").addEventListener("input",e=>{
  settings.customWords=parseLines(e.target.value); settingsChanged();
});
$("ignoreList").addEventListener("input",e=>{
  settings.ignoreList=parseLines(e.target.value); settingsChanged();
});
$("customReplacement").addEventListener("input",e=>{
  settings.customReplacement=e.target.value; settingsChanged();
});
$("rememberSettings").addEventListener("change",e=>{
  settings.remember=e.target.checked;
  persistSettings();
});
$("restoreDefaults").addEventListener("click",()=>{
  settings=defaultSettings();
  persistSettings();
  syncSettingsInputs();
  settingsChanged();
});
$("settingsBtn").addEventListener("click",()=>{
  const panel=$("settingsPanel");
  panel.showModal();
  $("settingsBtn").setAttribute("aria-expanded","true");
});
$("closeSettings").onclick=()=>$("settingsPanel").close();
$("settingsPanel").addEventListener("close",()=>{
  $("settingsBtn").setAttribute("aria-expanded","false");
  $("settingsBtn").focus();
});

// The larger Q4 graph currently exceeds the tested WASM memory budget.
const selected=core({op:"models"}).find(m=>m.id==="astrlink-guard");
let guard=null;
let modelPhase="downloading", modelPct=null, loadPromise=null;

function paintModelPill(){
  $("modelStatus").textContent=
    modelPhase==="ready"?selected.name+" · "+t().modelReady:
    modelPhase==="failed"?t().modelFailed:
    modelPhase==="initializing"?t().modelInitializing:
    t().modelDownloading(modelPct);
  $("modelPill").className="pill"+(modelPhase==="ready"?" ready"
    :modelPhase==="failed"?" failed":"");
  $("modelRetry").hidden=modelPhase!=="failed";
  if(task.state==="detecting") paintStatus();
}
function setModelPhase(phase,pct=null){
  modelPhase=phase; modelPct=pct;
  if(phase==="ready")$("skipModel").hidden=true;
  paintModelPill();
}
async function guardScan(text){return scanLocal(core,guard,text)}
function loadModel(){
  if(loadPromise)return loadPromise;
  setModelPhase("downloading");
  loadPromise=(async()=>{
    try{
      if(guard)await guard.session.release();
      guard=null;
      guard=await openLocalModel(selected,p=>setModelPhase("downloading",p),()=>setModelPhase("initializing"));
      setModelPhase("ready");
      if(task.state==="detecting"&&task.input.trim())runScan(task);
    }catch{
      guard=null; setModelPhase("failed");
      if(task.state==="detecting"){task.state="partial";render()}
    }finally{
      loadPromise=null;
    }
  })();
  return loadPromise;
}
$("modelRetry").addEventListener("click",()=>{
  if(modelPhase!=="failed") return;
  setModelPhase("downloading",null);
  if($("in").value.trim()) startTask({preserveManual:true});
  loadModel();
});
$("modelPill").addEventListener("click",()=>{
  const dlg=$("modelInfo");
  if(typeof dlg.showModal==="function"){ if(!dlg.open) dlg.showModal(); }
  else dlg.setAttribute("open","");
});
$("modelInfoClose").addEventListener("click",()=>{
  const dlg=$("modelInfo");
  if(typeof dlg.close==="function") dlg.close();
  else dlg.removeAttribute("open");
});

/* ---- language ---- */
function applyLang(){
  document.documentElement.lang=lang==="zh"?"zh-CN":"en";
  document.title=t().title;
  document.querySelectorAll("[data-i18n]").forEach(el=>{
    el.textContent=t()[el.dataset.i18n];
  });
  $("in").setAttribute("spellcheck","false");
  $("in").placeholder=t().placeholder+"  ("+(IS_MAC?"⌘V":"Ctrl+V")+")";
  document.querySelectorAll("[data-i18n-aria]").forEach(el=>{
    el.setAttribute("aria-label",t()[el.dataset.i18nAria]);
    el.title=t()[el.dataset.i18nAria];
  });
  $("shortcutHint").textContent=say("也可以拖入 TXT 或 Markdown 文件","You can also drop a TXT or Markdown file.");
  paintThemeBtn();
  $("langEn").classList.toggle("active",lang==="en");
  $("langZh").classList.toggle("active",lang==="zh");
  $("langEn").setAttribute("aria-pressed",String(lang==="en"));
  $("langZh").setAttribute("aria-pressed",String(lang==="zh"));
  document.querySelectorAll('input[name="maskMode"]').forEach(r=>{
    r.checked=r.value===maskMode;
  });
  $("modeGroup").setAttribute("aria-label",t().modePartial+"/"+t().modeFull+"/"+t().modeAnon);
  syncSettingsInputs();
  paintModelPill();
  render();
}
function setLang(next){
  if(next===lang) return;
  lang=next;
  persistUI();
  if(task.state==="complete"||task.state==="partial") previewUpdated=true;
  applyLang(); /* language switch never re-copies */
}
$("langEn").addEventListener("click",()=>setLang("en"));
$("langZh").addEventListener("click",()=>setLang("zh"));

/* ===== UI redesign layer (Phase 4): theme, samples, editor affordances,
   category colors, import/export, anon restore, shortcuts.
   Behavior contract unchanged: this layer never writes the clipboard
   except through the existing copy paths above. ===== */
Object.assign(STR.en,{
  brandSub:"",
  footer:"Open Build @ Merry Shipmas",
  tagline:"Share without the private details",
  sub:"Names, numbers and secrets are masked on your device — your text is never uploaded.",
  inputLabel:"Original text",
  modeAnon:"Anonymous",
  copied:"Copied",
  modelReady:"Local model ready",
  pasteBtn:"Paste",
  importFile:"Import a .txt or .md file",
  trySample:"Try:",
  samplesLabel:"Sample texts",
  sampleChat:"Chat log", sampleExpress:"Delivery info", sampleDev:"Dev log",
  trustLine:"Runs locally — your text is never uploaded · The model downloads on first load",
  highlight:"Toggle highlighting",
  exportResult:"Download masked result (.txt)",
  origHint:"Select part of the original, then tap “Mask selection” to mask it manually.",
  dropHint:"Drop text or a .txt/.md file to add it",
  charCount:n=>n+(n===1?" character":" characters"),
  pasteFail:"The browser blocked clipboard reading — press Ctrl+V / ⌘V in the box instead.",
  pasteEmpty:"Clipboard is empty.",
  sampleArmed:"This replaces your current text — tap again to confirm.",
  importFail:"Could not read that file. Only .txt / .md plain text is supported.",
  exportWait:"Detection is not finished yet — wait before exporting.",
  exportDone:"Masked result downloaded",
  exportPartial:"Downloaded — detection was limited, please review",
  barDetecting:"Detecting…", barComplete:"Done", barPartial:"Limited detection",
  barFailed:"Detection failed",
  themeSystem:"Theme: system (tap for light)",
  themeLight:"Theme: light (tap for dark)",
  themeDark:"Theme: dark (tap for system)",
  chipTitle:"Tap to locate",
  samples:{
    chat:"Mum: Jane, are you home yet? Call me on +1 415-555-0132 when you land.\nJane Miller: Home! My verification code is 483926 — don't share it. Email me at jane@example.com.",
    express:"Deliver to Jane Miller, 428 Maple Street, Springfield. Phone +1 415-555-0132, pickup code 8-5-1234. Order 123456789012345678 is not an ID — leave it alone.",
    dev:"2026-12-15 09:41 ERROR db connect failed host=192.168.1.10 user=admin password=SyntheticPass123\nDATABASE_URL=postgres://dbuser:SyntheticPass123@db.example.com:5432/app\nAuthorization: Bearer synthetic-token-1234567890\napi_key=sk-synthetic1234567890abcd",
  },
});
Object.assign(STR.zh,{
  brandSub:"粘贴方舟",
  footer:"Open Build @ Merry Shipmas",
  tagline:"分享前，先隐去私密信息",
  sub:"粘贴原文，在本机检查。发给 AI 后，还能用代号还原回复。",
  inputLabel:"原文",
  copied:"已复制",
  modelReady:"本地模型就绪",
  pasteBtn:"粘贴",
  importFile:"导入 .txt / .md 文件",
  trySample:"试试：",
  samplesLabel:"示例文本",
  sampleChat:"聊天记录", sampleExpress:"快递信息", sampleDev:"开发日志",
  trustLine:"检测在本机运行，文字不上传 · 本地模型首次加载需联网下载",
  highlight:"开关高亮",
  exportResult:"下载脱敏结果（.txt）",
  origHint:"在原文里选中一段，点「脱敏所选」即可手动遮盖。",
  dropHint:"松开即可加入文字或 .txt/.md 文件",
  charCount:n=>n+" 字",
  pasteFail:"浏览器不允许读取剪贴板，请在框里按 Ctrl+V / ⌘V 粘贴。",
  pasteEmpty:"剪贴板是空的。",
  sampleArmed:"会替换当前内容，再点一次确认。",
  importFail:"读不了这个文件，只支持 .txt / .md 纯文本。",
  exportWait:"检测还没完成，先别导出。",
  exportDone:"脱敏结果已下载",
  exportPartial:"已下载（检测不完整，请检查）",
  barDetecting:"检测中…", barComplete:"已完成", barPartial:"检测不完整",
  barFailed:"检测失败",
  themeSystem:"外观：跟随系统（点按切浅色）",
  themeLight:"外观：浅色（点按切深色）",
  themeDark:"外观：深色（点按跟随系统）",
  chipTitle:"点按定位",
  samples:{
    chat:"妈妈：小明到家了吗？到了给我打电话 13812345678，微信号 xiaoming_2026。\n李小明：到了。验证码 483926 别告诉别人，邮箱 test@example.com。",
    express:"收件人李小明，电话 13812345678，地址北京市海淀区中关村大街27号院3号楼502室，取件码：8-5-1234。订单号 123456789012345678 不是身份证，不该被误杀。",
    dev:"2026-12-15 09:41 ERROR 数据库连接失败 host=192.168.1.10 user=admin password=SyntheticPass123\nDATABASE_URL=postgres://dbuser:SyntheticPass123@db.example.com:5432/app\nAuthorization: Bearer synthetic-token-1234567890\n身份证 110101199003078881，银行卡 6222021234567890128",
  },
});

/* Category color groups for marks + chips (5 hues, no rainbow). */
const KIND_GROUP={
  person:"identity",id:"identity",passport:"identity",ssn:"identity",
  date:"identity",manual:"identity",custom:"identity",
  mobile:"contact",landline:"contact",usphone:"contact",intlphone:"contact",
  email:"contact",wechat:"contact",qq:"contact",account:"contact",
  bank:"financial",order:"financial",
  secret:"secret",password:"secret",cookie:"secret",conn:"secret",
  urlparam:"secret",otp:"secret",pickup:"secret",
  address:"location",plate:"location",ip:"location",mac:"location",
};
const groupOf=kind=>KIND_GROUP[kind]||"identity";
const iconUse=(name,cls)=>'<svg class="ic'+(cls?" "+cls:"")+'" aria-hidden="true"><use href="#i-'+name+'"/></svg>';

/* ---- theme: system -> light -> dark, persisted with other UI prefs ---- */
let themePref=document.documentElement.dataset.theme||"system";
function paintThemeBtn(){
  const icon={system:"monitor",light:"sun",dark:"moon"}[themePref];
  $("themeIconUse").setAttribute("href","#i-"+icon);
  const label={system:t().themeSystem,light:t().themeLight,dark:t().themeDark}[themePref];
  $("themeBtn").setAttribute("aria-label",label);
  $("themeBtn").title=label;
}
$("themeBtn").addEventListener("click",()=>{
  themePref={system:"light",light:"dark",dark:"system"}[themePref];
  if(themePref==="system") delete document.documentElement.dataset.theme;
  else document.documentElement.dataset.theme=themePref;
  persistUI();
  paintThemeBtn();
});

/* ---- editor helpers ---- */
const IS_MAC=/Mac|iPhone|iPad/.test(navigator.platform||"");
function autogrow(){
  const el=$("in");
  el.style.height="auto";
  el.style.height=Math.min(el.scrollHeight,Math.round(innerHeight*.52))+"px";
}
function setInputValue(value){
  const el=$("in");
  el.value=value;
  el.dispatchEvent(new Event("input",{bubbles:true}));
}
function insertInputText(text){
  const el=$("in");
  const start=el.selectionStart??el.value.length;
  const end=el.selectionEnd??el.value.length;
  const sep=el.value&&start===el.value.length&&!el.value.endsWith("\n")?"\n":"";
  setInputValue(el.value.slice(0,start)+sep+text+el.value.slice(end));
  el.focus();
  const at=start+sep.length+text.length;
  el.setSelectionRange(at,at);
}

/* Samples replace the input, but never silently destroy user text:
   with existing content the first tap arms the button, the second fills. */
let armedBtn=null, armedTimer=null;
function disarm(){
  if(armedBtn) armedBtn.classList.remove("armed");
  armedBtn=null; clearTimeout(armedTimer);
}
function needsArm(btn){
  if(!$("in").value.trim()||armedBtn===btn){ disarm(); return false; }
  disarm();
  armedBtn=btn; btn.classList.add("armed");
  showToast(t().sampleArmed,3200);
  armedTimer=setTimeout(disarm,3500);
  return true;
}
document.querySelectorAll("[data-sample]").forEach(btn=>{
  btn.addEventListener("click",()=>{
    if(needsArm(btn)) return;
    setInputValue(t().samples[btn.dataset.sample]);
    showResult();
  });
});

/* Paste button: inserts at the cursor; permission failure explains itself. */
$("pasteBtn").addEventListener("click",async()=>{
  try{
    const text=await navigator.clipboard.readText();
    if(!text){ showToast(t().pasteEmpty); return; }
    insertInputText(text);
    showResult();
  }catch(e){
    showToast(t().pasteFail,4200);
    $("in").focus();
  }
});

/* Import .txt/.md (replace, arm-confirm like samples) + drag-drop (append). */
$("importBtn").addEventListener("click",()=>{
  if(needsArm($("importBtn"))) return;
  $("fileInput").click();
});
$("fileInput").addEventListener("change",async e=>{
  const file=e.target.files[0];
  e.target.value="";
  if(!file) return;
  try{
    const text=await file.text();
    setInputValue(text);
    showResult();
  }catch(err){ showToast(t().importFail,4200); }
});
const dropWrap=$("dropWrap");
["dragenter","dragover"].forEach(ev=>dropWrap.addEventListener(ev,e=>{
  e.preventDefault();
  $("dropOverlay").hidden=false;
}));
["dragleave","drop"].forEach(ev=>dropWrap.addEventListener(ev,e=>{
  e.preventDefault();
  if(ev==="dragleave"&&dropWrap.contains(e.relatedTarget)) return;
  $("dropOverlay").hidden=true;
}));
dropWrap.addEventListener("drop",async e=>{
  const file=e.dataTransfer.files&&e.dataTransfer.files[0];
  if(file){
    if(!/\.(txt|md)$/i.test(file.name)&&!file.type.startsWith("text/")){
      showToast(t().importFail,4200); return;
    }
    try{ insertInputText(await file.text()); showResult(); }
    catch(err){ showToast(t().importFail,4200); }
    return;
  }
  const text=e.dataTransfer.getData("text/plain");
  if(text){ insertInputText(text); showResult(); }
});

/* ---- result affordances: chip locate, highlight toggle, export ---- */
const chipCycle={};
$("stats").addEventListener("click",e=>{
  const chip=e.target.closest(".chip[data-kind]");
  if(!chip) return;
  const marks=[...$("out").querySelectorAll('mark[data-kind="'+chip.dataset.kind+'"]')];
  if(!marks.length) return;
  const i=(chipCycle[chip.dataset.kind]=((chipCycle[chip.dataset.kind]??-1)+1)%marks.length);
  const mark=marks[i];
  mark.scrollIntoView({behavior:matchMedia("(prefers-reduced-motion: reduce)").matches
    ?"auto":"smooth",block:"center"});
  mark.classList.remove("located");
  void mark.offsetWidth; /* restart the flash */
  mark.classList.add("located");
});
$("highlightBtn").addEventListener("click",()=>{
  const plain=document.body.classList.toggle("plain");
  $("highlightBtn").setAttribute("aria-pressed",String(!plain));
  $("highlightIconUse").setAttribute("href","#i-marker");
});
$("exportBtn").addEventListener("click",()=>{
  if(pane!=="result"||!["complete","partial"].includes(task.state)) return;
  if(task.state==="partial"&&!confirm(say("仅完成规则检测，姓名和地址可能仍可见。仍要导出吗？","Only rules ran. Names and addresses may be visible. Export anyway?")))return;
  render();
  if(!["complete","partial"].includes(task.state)||!cleanText)return;
  const blob=new Blob([cleanText],{type:"text/plain;charset=utf-8"});
  const url=URL.createObjectURL(blob);
  const a=document.createElement("a");
  a.href=url; a.download="pasteark-masked.txt";
  document.body.appendChild(a); a.click(); a.remove();
  setTimeout(()=>URL.revokeObjectURL(url),4000);
  showToast(task.state==="partial"?t().exportPartial:t().exportDone,3600);
});

/* One visible surface. A copied alias table stays tied to that exact draft. */
let popIdx=-1, pane="edit", saved=null, aliasTable=new Map(), replySource="", revealed=false;
const say=(zh,en)=>lang==="zh"?zh:en;
function wipeReply(){
  replySource=""; revealed=false;
  $("reply").value=""; $("reply").readOnly=false; $("replyNote").textContent="";
}
function resetDraft(){
  saved=null; aliasTable.clear(); wipeReply();
  $("out").replaceChildren(); $("stats").replaceChildren();
  $("copyConfirm").hidden=true;
}
function switchPane(next,focus=false){
  pane=next;
  const edit=pane==="edit", result=pane==="result", reply=pane==="reply";
  $("inputCard").hidden=!edit;
  if(edit)$("inputCard").querySelector(".input-foot").prepend(samples);
  if(result&&Object.values(t().samples).includes(task.input))$("taskStatus").before(samples);
  $("resultCard").hidden=!result;
  $("replyCard").hidden=!reply;
  $("toolbar").hidden=reply;
  $("copy").hidden=!result;
  $("copyPlain").hidden=!result;
  $("review").hidden=!edit;
  $("review").disabled=task.state==="idle";
  $("maskSelectionBtn").hidden=!edit||task.state==="idle";
  $("openReply").hidden=!result||!aliasTable.size||!["complete","partial"].includes(task.state);
  $("clearBtn").hidden=edit;
  $("review").textContent=say("查看脱敏结果 →","Review →");
  $("editSource").textContent=say("← 编辑原文","← Edit source");
  $("openReply").textContent=say("还原 AI 回复","Restore AI reply");
  $("barStatusText").parentElement.hidden=!edit;
  $("backResult").textContent=say("← 返回结果","← Back to result");
  $("replyTitle").textContent=say("还原 AI 回复","Restore AI reply");
  $("reply").placeholder=say("粘贴含 [人物A] 等代号的回复，自动预览还原结果…","Paste a reply containing [Person A] or other aliases…");
  $("replyInfo").textContent=saved
    ?say("使用上次复制的代号表。还原后含真实信息，请勿转发。","Using aliases from your last copy. Keep restored details private.")
    :say("使用当前结果的代号表。还原后含真实信息，请勿转发。","Using current aliases. Keep restored details private.");
  $("clearReply").textContent=say("清空回复","Clear reply");
  $("skipModel").textContent=say("本次仅用规则检查","Use rules only this time");
  $("sampleReply").textContent=say("试用模拟回复","Try a sample reply");
  $("sampleReply").hidden=revealed||!!$("reply").value||!aliasTable.size;
  $("clearBtn2").hidden=task.state==="idle";
  $("finishReply").textContent=say("结束并清空","End and clear");
  $("replyAction").textContent=revealed?say("编辑回复","Edit reply"):say("还原","Restore");
  $("copyReply").textContent=say("复制还原内容","Copy restored text");
  $("copyReply").hidden=!revealed;
  $("replyAction").disabled=!$("reply").value.trim();
  if(edit) autogrow();
  if(focus) (edit?$("in"):reply?$("reply"):$("out")).focus();
}
function reveal(){
  const input=$("reply");
  if(revealed){
    input.value=replySource; input.readOnly=false; revealed=false;
    $("replyNote").textContent="";
  }else{
    replySource=input.value;
    const {text,count,unknown}=restoreReply(replySource,aliasTable);
    if(!count){
      $("replyNote").textContent=say("没找到匹配代号。请保留代号和方括号，并使用同一份原文。","No matching aliases. Keep the brackets and use the same draft.");
      return;
    }
    input.value=text; input.readOnly=true; revealed=true;
    $("replyNote").textContent=say("已还原 "+count+" 处","Restored "+count)
      +(unknown?say(" · "+unknown+" 处未匹配，已保留"," · "+unknown+" unmatched, kept as written"):"");
  }
  switchPane("reply",true);
}
$("review").onclick=()=>{if(task.state!=="idle") switchPane("result",true);};
$("editSource").onclick=()=>switchPane("edit",true);
$("openReply").onclick=()=>switchPane("reply",true);
$("backResult").onclick=()=>switchPane("result",true);
$("replyAction").onclick=reveal;
$("reply").oninput=()=>{ $("sampleReply").hidden=!!$("reply").value; $("replyNote").textContent=""; $("replyAction").disabled=!$("reply").value.trim(); };
$("reply").onpaste=e=>{
  const value=e.clipboardData?.getData("text/plain");
  if(!value) return;
  e.preventDefault();
  const input=$("reply");
  if(revealed) wipeReply();
  input.setRangeText(value,input.selectionStart,input.selectionEnd,"end");
  input.dispatchEvent(new Event("input"));
  reveal();
};
$("clearReply").onclick=()=>{wipeReply();switchPane("reply",true);};
$("finishReply").onclick=()=>{
  if(confirm(say("结束后将清空原文、回复和代号表，无法再还原。确定结束吗？","Clear the original, reply and aliases? You cannot restore later replies.")))clearAll();
};
$("sampleReply").onclick=()=>{
  if($("reply").value||!aliasTable.size)return;
  const names=[...aliasTable].filter(([,value])=>typeof value==="string").slice(0,3)
    .map(([key])=>"["+key+"]");
  if(!names.length)return;
  $("reply").value=say("已整理好以下信息，请核对："+names.join("、")+"。","Please check these details: "+names.join(", ")+".");
  $("reply").dispatchEvent(new Event("input"));
  $("replyAction").focus();
};
$("copyReply").onclick=async()=>{
  if(!revealed||pane!=="reply") return;
  try{await writeClipboard($("reply").value);showToast(t().toastCopied);}
  catch{showToast(t().toastBlocked);}
};
$("inputCard").querySelector(".input-foot").before($("maskSelectionBtn"));
$("out").tabIndex=-1;
const samples=document.querySelector(".samples"), versions=document.querySelector(".versions");
const navHome=versions.parentNode;
if(window.ResizeObserver)new ResizeObserver(()=>{
  document.documentElement.style.setProperty("--toolbar-height",$("toolbar").offsetHeight+"px");
}).observe($("toolbar"));
function syncUI(){
  const working=task.state!=="idle";
  $("copyConfirm").hidden=true;
  document.body.dataset.ui=working?"working":"empty";
  $("hero").setAttribute("aria-hidden",String(working));
  if(working)$("hero").after(versions);else navHome.append(versions);
  if(working&&Object.values(t().samples).includes(task.input))$("taskStatus").before(samples);
  else $("inputCard").querySelector(".input-foot").prepend(samples);
  $("charCount").textContent=working?t().charCount($("in").value.length):"";
  const nextTable=saved||new Map(currentTable);
  if(JSON.stringify([...aliasTable])!==JSON.stringify([...nextTable])) wipeReply();
  aliasTable=nextTable;
  if(pane==="reply"&&!aliasTable.size) pane="result";
  $("exportBtn").disabled=!working||!["complete","partial"].includes(task.state);
  $("copy").disabled=!["complete","partial"].includes(task.state);
  $("copyPlain").disabled=!["complete","partial"].includes(task.state);
  switchPane(working?pane:"edit");
}


/* ---- keyboard: copy, mode switch, popover Esc ---- */
document.addEventListener("keydown",e=>{
  if(document.querySelector("dialog[open]"))return;
  if(e.key==="Escape"&&!$("spanPopover").hidden){
    $("out").querySelector("mark.active")?.classList.remove("active");
  $("spanPopover").hidden=true; popHit=null;
    const mark=$("out").querySelector('mark[data-idx="'+popIdx+'"]');
    if(mark) mark.focus();
    return;
  }
  if(pane==="reply"){
    if(e.key==="Escape") switchPane("result",true);
    if((e.metaKey||e.ctrlKey)&&e.key==="Enter"&&!revealed){e.preventDefault();reveal();}
    return;
  }
  if((e.metaKey||e.ctrlKey)&&e.key==="Enter"){
    if(pane==="edit"){e.preventDefault();showResult();return;}
    if(task.state!=="idle"){ e.preventDefault(); $("copy").click(); }
    return;
  }
  if(e.altKey&&["1","2","3"].includes(e.key)){
    e.preventDefault();
    const mode=["partial","full","anon"][+e.key-1];
    const radio=document.querySelector('input[name="maskMode"][value="'+mode+'"]');
    if(radio&&!radio.checked){ radio.checked=true; radio.dispatchEvent(new Event("change",{bubbles:true})); }
  }
});

$("coreLoading").remove();
document.querySelector(".workspace").inert=false;
/* Desktop gets autofocus; mobile does not pop the keyboard uninvited. */
if(matchMedia("(hover: hover) and (pointer: fine)").matches) $("in").focus();

applyLang();
loadModel();
}
startPasteArk().catch(()=>{
  document.querySelector(".workspace").inert=true;
  const note=document.getElementById("coreLoading")||document.body.appendChild(document.createElement("p"));
  note.textContent="本地引擎启动失败，已停止处理。请刷新页面。 / Local engine unavailable. Reload to retry.";
});
