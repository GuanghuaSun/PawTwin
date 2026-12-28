import mount from "/studio.js";
import {bindMail} from "/mail48.js";
import {showTransparency} from "/transparency.js";

const $ = id => document.getElementById(id);
const area = $("mount").attachShadow({mode:"open"});
area.innerHTML = '<link rel="stylesheet" href="/studio.css"><style>#pawtwin{scroll-margin-top:50px}#pawtwin .shell{min-height:84svh}</style><div id="pawtwin"></div>';
const app = area.querySelector("#pawtwin");
const mail = bindMail(app);
let token="", lang="zh", selected="", last, seq=0, closed=false, status="";
let code="", revision=0, uncertain=false, checking=false;
const t = (zh,en) => lang==="en" ? en : zh;

async function post(route, data={}, keepalive=false, deadline=0) {
  const controller=deadline ? new AbortController() : null;
  const abort=()=>controller.abort();
  let timer=controller ? setTimeout(abort,deadline) : null;
  try {
    const reply = await fetch("/"+route, {method:"POST", headers:{"Content-Type":"application/json",
      "X-Session":token}, body:JSON.stringify(data), keepalive, signal:controller?.signal});
    if(!reply.ok) throw Error("Request failed");
    if(controller) {
      // Allow a slow link to transfer a multi-megabyte JPEG after prompt headers.
      clearTimeout(timer);
      timer=setTimeout(abort,60000);
    }
    return await reply.json();
  } finally {
    if(controller) clearTimeout(timer);
  }
}

let printDue=0, recoveryTimer, connectAttempts=0;
const delay=ms=>new Promise(resolve=>setTimeout(resolve,ms));
function printNote(text) {
  const spinner=app.querySelector(".busy");
  if(spinner) {
    spinner.style.removeProperty("display");
    spinner.lastChild.textContent=text;
  }
}
async function settle(reply) {
  // A poll reads the owner's existing job. It never resubmits the render.
  const until=performance.now()+42000;
  // Each read waits for completion or the server's short heartbeat.
  while(reply.view.stage==="printing") {
    if(closed || performance.now()>=until) throw Error("Check artwork state");
    printNote(reply.view.printState==="queued"?
      t("作品已排队，请保留本页。","Artwork queued. Keep this tab open.") :
      t("正在绘制高清作品…","Rendering your artwork…"));
    reply=await post("view",{waitPrint:true},false,8000);
  }
  return reply;
}
async function perform(action) {
  if(action.type!=="pick" && action.type!=="style") return post("action",action);
  printDue=action.revision+1;
  connectAttempts=0;
  const request={...action,deferPrint:true};
  let reply=await post("action",request,false,10000);
  // Retry exactly once, only when the server explicitly declined admission.
  if(!closed && reply.view.error==="busy" && reply.view.revision===action.revision+1) {
    printNote(t("队列已满，稍后自动重试一次。","Queue full. Retrying once shortly."));
    await delay(1000+Math.random()*650);
    if(closed) throw Error("Room closed");
    printDue=reply.view.revision+1;
    reply=await post("action",{...request,revision:reply.view.revision},false,10000);
  }
  return settle(reply);
}
async function acknowledge(view) {
  const expected=printDue;
  printDue=0;
  if(!expected || closed || view.stage!=="card" || view.error || !view.card ||
      view.revision!==expected || view.printRevision!==expected) return;
  // The private recovery copy may be cleared once the browser decodes the new JPEG.
  const image=app.querySelector(".paper img");
  if(!image) return;
  try {
    await image.decode();
    if(closed || revision!==expected || !image.isConnected) return;
    await post("view",{ackPrint:expected},false,8000);
  } catch {
    // No new render on a lost acknowledgement. Unclaimed jobs have a short TTL.
  }
}
function error() {
  if(closed) return;
  if(uncertain) {
    const spinner=app.querySelector(".busy");
    if(spinner) spinner.style.display="none";
    app.setAttribute("aria-busy","false");
  }
  $("resync").hidden=!uncertain;
  $("resync").textContent=t("核对进度","Check progress");
  $("notice").querySelector("span").textContent=uncertain?
    t("网络中断。请先查看已保存的进度，避免重复提交。","Connection interrupted. Check saved progress before trying again.") :
    t("无法确认操作。请检查网络。闲置 15 分钟后，请从角色页重新打开。","Could not confirm this action. Check your connection. After 15 idle minutes, reopen from the role selector.");
  $("notice").hidden=false;
}
async function resync() {
  // Reconcile a lost reply using a read only. Never replay an upload or a gift.
  if(closed || !uncertain || checking) return;
  clearTimeout(recoveryTimer);
  checking=true;
  $("resync").disabled=true;
  try {
    const response=await settle(await post("view",{},false,8000));
    if(closed) return;
    render(response.view);
    uncertain=false;
    $("notice").hidden=true;
  } catch {
    if(closed) return;
    error();
    // A restart can break the connection without firing the browser's online event.
    if(printDue && connectAttempts<24){
      const wait=Math.min(5000,750*2**connectAttempts++);
      $("notice").querySelector("span").textContent=t(
        "正在重新连接。请保留本页，我们将自动核对原作品。",
        "Reconnecting. Keep this tab open while we check the existing artwork.");
      recoveryTimer=setTimeout(resync,wait);
    }
  } finally {
    checking=false;
    if(!closed) $("resync").disabled=false;
  }
}
$("resync").onclick=resync;
window.addEventListener("online",resync);
function paint() {
  $("find").textContent=status==="confirmed"?t("保存查询码","Save code"):t("凭码查单","Look up");
  $("lookup").hidden=!code;
  $("lookupnote").textContent=t("正在查看查询码对应的模拟记录。","Viewing the simulated order linked to your code.");
  $("exit").textContent=t("返回本次体验","Back to this session");
  $("label").textContent=t("模拟体验 · 无扣款","Simulation · No charge");
  $("jump").textContent=(code?t("查看查单结果","View lookup"):last?.receipt==="included"?t("本单已核对", "Included"):
    last?.receipt==="pending"?t("本单待核对","Pending"):t("共用基金月报","Food fund report"))+" ↓";
  $("period").previousElementSibling.textContent=t("查看月份 · UTC","View month · UTC");
  // A native month field follows the OS language, which may differ from the app.
  const period=$("period");
  const type=lang==="en"?"text":"month";
  if(period.type!==type){
    period.type=type;
    period.placeholder="YYYY-MM";
    period.size=9;
    period.maxLength=7;
    if(last)period.value=last.month;
  }
  $("latest").textContent=t("回到当前记录","Current record");
  $("notice").querySelector("a").textContent=t("重新进入","Restart");
  $("transparency").ariaLabel=t("资金与服务月报","Fund and care report");
  document.documentElement.lang=lang==="en"?"en":"zh-CN";
  mail.language(lang);
  if(last) showTransparency($("transparency"),last,lang,refresh);
  // Studio's optional cohort is disabled in this separate simulation.
  const help=app.querySelector("dialog[aria-labelledby=helpTitle] h3:last-of-type");
  if(help && /统计|anonymous counts/i.test(help.textContent)){
    help.nextElementSibling.textContent=t("本次演练不收集问卷。笔友昵称、信件、互动天数和模拟账目仅保留至空间关闭或到期。工作台看不到上传照片、个人昵称和私信。","Surveys are off. Pen pal nicknames, letters, interaction days and demo records last until this room closes or expires. The worksheet hides uploads, personal nicknames and letters.");
  }
}
async function refresh() {
  if(!token || closed) return;
  const ticket=++seq;
  try {
    const snapshot=code ? await post("check",{code}) : await post("report",selected?{month:selected}:{});
    if(ticket!==seq||closed) return;
    last=snapshot;
    $("period").value=last.month;
    if(!uncertain) $("notice").hidden=true;
    paint();
  } catch {
    if(ticket===seq){
      if(code){
        code="";
        last=null;
        $("transparency").replaceChildren();
        paint();
        $("find").click();
        $("keymsg").textContent=invalid();
      } else {
        if(last)$("period").value=last.month;
        error();
      }
    }
  }
}
function render(view) {
  if(closed) return;
  const changed=status!==view.status;
  status=view.status;
  revision=view.revision;
  app.dataset.state=status;
  mount({parentElement:area,data:view,setTriggerValue:async(key,action)=>{
    if(key!=="action") return;
    try {
      if(view.card && Number.isSafeInteger(view.printRevision)) action.knownPrint=view.printRevision;
      const reply=await perform(action);
      if(reply.view.card===null){
        if(!view.card || view.printRevision!==reply.view.printRevision) throw Error();
        reply.view.card=view.card;
      }
      render(reply.view);
    } catch {
      // A lost reply may have committed. Read the state before allowing another click.
      if(closed) return;
      uncertain=true;
      await resync();
    }
  }});
  void acknowledge(view);
  lang=app.lang;
  if(changed) {code="";selected="";last=null;$("transparency").replaceChildren();refresh()}
  paint();
}
new MutationObserver(()=>{if(lang!==app.lang){lang=app.lang;paint()}})
  .observe(app,{attributes:true,attributeFilter:["lang"]});
// Codes are opt-in. Do not persist them in URLs, cookies or browser storage.
const invalid=()=>t("无法查询，请检查服务和查询码是否有效。","Check the service and the validity of the code.");
$("find").onclick=()=>{
  const d=$("ticket");
  if(d.open)return;
  $("keymsg").textContent="";
  $("newkey").hidden=status!=="confirmed";
  $("ttitle").textContent=t("模拟资助查询码","Simulated order code");
  $("guide").textContent=t("可选查询码在本空间清除或到期后失效。凭码可在空间内查单或停用此码。请私下保管。重新生成会替换本单旧码。","Optional. Keep the code private. It expires when the room ends. The holder can check the order status here or disable the code. Generating a new one replaces the previous code.");
  $("issue").textContent=t("为本次确认生成查询码","Generate a code for this order");
  $("issued").ariaLabel=t("请自行复制查询码","Copy your code");
  $("hint").textContent=t("输入之前保存的查询码","Enter a saved code");
  $("check").textContent=t("查看核对状态","Check status");
  $("revoke").textContent=t("停用此码","Disable code");
  $("close").textContent=t("关闭并清空输入","Close and clear");
  $("code").value=code;
  d.showModal();
};
$("ticket").onclose=()=>{
  $("issued").hidden=true;
  $("code").value=$("issued").value="";
};
$("close").onclick=()=>$("ticket").close();
function ticketAction(id,fn){
  $(id).onclick=async()=>{
    const d=$("ticket");
    $("keymsg").textContent="";
    const buttons=d.querySelectorAll("button");
    buttons.forEach(b=>b.disabled=true);
    try{await fn()}catch{$("keymsg").textContent=invalid()}
    finally{buttons.forEach(b=>b.disabled=false)}
  };
}
ticketAction("issue",async()=>{
  if($("issued").value&&!confirm(t("确认替换旧查询码？","Replace the previous code?")))return;
  const result=await post("issue",{revision});
  if(!$("ticket").open)return;
  $("issued").hidden=false;
  $("code").value=$("issued").value=result.code;
  $("issued").select();
  $("keymsg").textContent=t("请复制并自行保存。关窗后不会再显示这串码。","Copy and keep this code now. It will be cleared when you close this dialog.");
});
ticketAction("check",async()=>{
  const entered=$("code").value;
  const snapshot=await post("check",{code:entered});
  if(!$("ticket").open)return;
  ++seq;
  code=entered;
  last=snapshot;
  $("period").value=snapshot.month;
  $("ticket").close();
  if(!uncertain) $("notice").hidden=true;
  paint();
  $("lookup").scrollIntoView({block:"start"});
});
ticketAction("revoke",async()=>{
  if(!confirm(t("停用后无法再凭此码查单，订单本身保持不变。继续吗？","Disable this code? The order will remain unchanged.")))return;
  const entered=$("code").value;
  await post("revoke",{code:entered});
  if(entered===code){code="";selected="";await refresh()}
  if($("issued").value===entered){$("issued").value="";$("issued").hidden=true}
  $("code").value="";
  $("keymsg").textContent=t("此码已停用。模拟订单与月报保持不变。","Code disabled. Order and report unchanged.");
});
$("jump").onclick=async()=>{
  selected="";
  await refresh();
  $("transparency").focus({preventScroll:true});
  $(code?"lookup":"transparency").scrollIntoView({block:"start"});
};
$("period").max=new Date().toISOString().slice(0,7);
$("period").onchange=()=>{code="";selected=$("period").value;refresh()};
$("latest").onclick=$("exit").onclick=()=>{code="";selected="";refresh()};
window.addEventListener("focus",()=>{if(!closed&&token&&!$("ticket").open)uncertain?resync():refresh()});
function clearOwner(){
  if(closed) return;
  closed=true;
  clearTimeout(recoveryTimer);
  printDue=0;
  mail.close();
  seq++;
  code=$("code").value=$("issued").value="";
  token=selected="";
  last=null;
  app._clean?.();
  for(const key of ["onclick","onchange","oninput","onkeydown","ondragover","ondragleave","ondrop","_clean","_pending45"]) app[key]=null;
  app.replaceChildren();
  $("transparency").replaceChildren();
}
window.addEventListener("pawtwin-room-ended",clearOwner);
window.addEventListener("pagehide",()=>{
  if(token && !closed) post("stop",{},true).catch(()=>{});
  clearOwner();
});
window.addEventListener("pageshow",e=>{if(e.persisted) location.reload()});
try {
  const first=await post("begin");
  if(!closed){
    token=first.token;
    render(first.view);
  }
} catch {if(!closed) error()}
