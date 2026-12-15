const $=id=>document.getElementById(id);
const root=document.documentElement;
if(!root.dataset.theme&&matchMedia("(prefers-color-scheme: dark)").matches)root.dataset.theme="dark";
const en=root.lang==="en", t=(zh,eng)=>en?eng:zh;
if(en){
  document.title="Get PasteArk · Quick start";
  document.querySelectorAll("[data-en]").forEach(el=>el.textContent=el.dataset.en);
}
const repo="https://github.com/ahimawari/pasteark";
const winZip=repo+"/actions/runs/49493540493/artifacts/16856636818";
const expired=Date.now()>=Date.parse("2027-01-14T08:04:43Z");
const keys=k=>"<kbd>Ctrl</kbd> <kbd>Shift</kbd> <kbd>"+k+"</kbd>";
const sample=t("电话 13812345678","Phone 13812345678");
const command='echo "'+sample+'" | python -m apps.cli --mode anon'+(en?" --lang en":"");
const windows=[
  [t("解压并启动","Unzip and run"),t("解压整个 ZIP，双击 PasteArk.exe。看到任务栏托盘里的绿色小船就准备好了。","Extract the whole ZIP and open PasteArk.exe. Look for the green boat in the system tray.")],
  [t("脱敏复制","Copy privately"),keys("C")+"<br>"+t("先选中文字。复制的是脱敏结果，可以反复粘贴。","Select text first. The masked copy is ready to paste as often as you like.")],
  [t("脱敏粘贴","Paste privately"),keys("V")+"<br>"+t("先正常复制，再到输入框按快捷键。只处理这一次，剪贴板保留原文。","Copy normally, then use this shortcut in the destination. Your clipboard keeps the original.")]
];
const cliSteps=[
  [t("准备环境","Get ready"),t('安装 <a href="https://www.python.org/downloads/">Python 3.12</a> 和 <a href="https://rustup.rs/">Rust</a>，按提示装好编译工具。','Install <a href="https://www.python.org/downloads/">Python 3.12</a> and <a href="https://rustup.rs/">Rust</a>, including the build tools when prompted.')],
  [t("首次安装","Set up once"),t("解压源码，在有 Cargo.toml 的目录打开终端，运行下方第一组命令。","Unzip the source. Open a terminal in the folder with Cargo.toml and run the first block below.")],
  [t("试一条消息","Try a message"),t("运行第二条命令。看到「[电话1]」就成功了。","Run the second example. The number should become [Phone 1].")]
];
let cli=false,masked=false;
function example(){
  const plain=cli?"$ "+command:t("请联系张三确认时间。\n电话 13812345678","Please call Jane Smith.\nPhone 13812345678");
  const answer=cli?t("电话 [电话1]","Phone [Phone 1]"):t("请联系[人物A]确认时间。\n电话 [电话1]","Please call [Person A].\nPhone [Phone 1]");
  $("example").innerHTML=masked?answer.replace(/\[[^\]]+\]/g,"<mark>$&</mark>"):plain;
  $("try").innerHTML=masked?t("↺  再试一次","↺  Reset example"):cli?t("▶  查看输出","▶  Show output"):t("点击预览脱敏效果","Click to preview masking");
}
$("try").onclick=()=>{masked=!masked;example()};
function render(){
  cli=location.hash.startsWith("#cli");
  $("guideLink").href=cli?"#cli-guide":"#windows-guide";
  for(const el of document.querySelectorAll("nav a")){
    if(el.hash===(cli?"#cli":"#windows"))el.setAttribute("aria-current","page");
    else el.removeAttribute("aria-current");
  }
  $("platform").textContent=cli?t("命令行工具  /  CLI","COMMAND LINE  /  CLI"):t("WINDOWS 10 / 11  ·  64 位预览版","WINDOWS 10 / 11  ·  X64 PREVIEW");
  $("headline").textContent=cli?t("发日志前，\n先把隐私藏好。","Clean your logs\nbefore sharing."):t("复制粘贴，\n顺手隐去隐私。","Copy and paste\nwith privacy.");
  $("lead").textContent=cli?t("一条命令处理文本，也能接入脚本。姓名、电话和密钥都在本机识别。","Mask text in your terminal or in a script. Names, phone numbers and keys are detected locally."):t("平时照常复制粘贴。要发给 AI 或同事时，多按一个 Shift，就能把姓名、电话换成代号。","Copy and paste as usual. Hold Shift when sharing with AI or coworkers to replace names and numbers with aliases.");
  $("download").href=cli?repo+"/archive/refs/heads/main.zip":expired?repo+"/actions/workflows/windows.yml":winZip;
  $("download").querySelector("span").textContent=cli?t("下载源码 ZIP","Get source ZIP"):expired?t("查看最新构建","View builds"):t("下载 Windows 版","Get Windows app");
  $("note").textContent=cli?t("需要 Python 和 Rust · 首次运行需联网安装","Requires Python and Rust · Internet needed for setup"):expired?t("此预览包已过期，请查看最新构建。","Preview expired. Check the latest builds."):t("82 MB · 免安装 · 下载需登录 GitHub","82 MB ZIP · Portable · GitHub sign-in required");
  $("steps").innerHTML=(cli?cliSteps:windows).map(([heading,body],i)=>'<li><b data-n="'+(i+1)+'">'+heading+'</b><p>'+body+'</p></li>').join("");
  $("commands").hidden=!cli;
  $("mock").classList.toggle("cli",cli);
  masked=false;example();
}
for(const code of ["cargo build --release --locked\npython -m pip install -r requirements.txt\npython -m apps.cli --download",command]){
  const box=document.createElement("div"),pre=document.createElement("pre"),btn=document.createElement("button");
  box.className="code";pre.textContent=code;btn.textContent=t("复制","Copy");
  btn.onclick=async()=>{
    try{await navigator.clipboard.writeText(code);btn.textContent=t("已复制","Copied")}
    catch{const range=document.createRange();range.selectNodeContents(pre);const sel=getSelection();sel.removeAllRanges();sel.addRange(range);btn.textContent=t("请手动复制","Copy manually")}
    setTimeout(()=>btn.textContent=t("复制","Copy"),2000);
  };
  box.append(pre,btn);$("commands").append(box);
}
function navigate(){
  if(location.hash.startsWith("#cli")!==cli)render();
  if(location.hash.endsWith("-guide"))$("guide").scrollIntoView();
}
$("guideLink").onclick=e=>{
  e.preventDefault();
  if(location.hash!==e.currentTarget.hash)history.pushState(null,"",e.currentTarget.hash);
  $("guide").scrollIntoView();
};
addEventListener("hashchange",navigate);
render();navigate();
