import {mountCases} from "/office48.js";
const $ = id => document.getElementById(id);
const key=location.hash.slice(1);
history.replaceState(null,"","/");
const L=globalThis.PawLedger, editor=$("editor");
const field=k=>editor.elements.namedItem(k);
const money=n=>(n/100).toFixed(2), rm=n=>"RM "+money(n);
let english=false, state, dirty=false, busy=false, lastNotice="", connectionError=false;
const t=(zh,en)=>english?en:zh;
const cases=mountCases(t);
// Localize only labels, preserving the operator's current inputs, draft and language-neutral payload.
const labels=[...document.querySelectorAll("[data-en]")].map(el=>[el.firstChild,el.firstChild.data,el.dataset.en]);
const examples=[...document.querySelectorAll("[data-example]")].map(el=>[el,el.placeholder,el.dataset.example]);
const messages=new Map([
  ["本月还没有可对账的模拟确认。","There are no confirmed demo orders to reconcile this month."],
  ["核对字段不完整或含未授权字段。","The form has missing or unexpected fields."],
  ["请先核对模拟凭据并勾选确认。","Check the simulated records and tick the confirmation box."],
  ["模拟金额必须在允许范围内，最多两位小数。","Check the amount and use up to two decimal places."],
  ["模拟净额不符，请按当月确认笔数重新核对。","Net amount mismatch. Check the confirmed orders for this month."],
  ["模拟支出与余额之和必须等于模拟净额。","Spending plus the remaining balance must equal the net amount."],
  ["服务记录需填写有效整数。目标须为正数，缺粮天数为 0 至 28。","Use whole numbers. The target must be positive and shortage days must be between 0 and 28."],
  ["无服务记录时请留空日志代号。","Leave the log reference blank if there are no observations."],
  ["凭据及日志代号需以大写字母开头，共 3 至 24 位大写字母、数字或短横线。","Start each code with a letter. Use 3 to 24 uppercase letters, digits or hyphens."],
  ["核对凭据和服务日志需要不同的代号。","Use different codes for the fund and the feeding log."],
  ["请选择 1970 至 2099 年内的有效月份。","Select a valid month between 1970 and 2099."],
  ["请选择已开始的月份。","Enter a month from 1970-01 to the current month using YYYY-MM."],
  ["模拟确认或核对记录已更新，请刷新后重新核对。","Orders or records have changed. Refresh and check the totals again."],
  ["当前月报已包含相同记录，无需重复提交。","The report already includes these figures."],
  ["请先按当前确认清单核对并保存草稿。","Check the current orders and save a draft first."],
  ["本月暂无可撤下的月报。","There is no report to withdraw this month."],
  ["数量或金额超出允许范围","The amount or count is out of range."],
  ["请输入非负金额，最多两位小数","Enter a nonnegative amount with up to two decimal places."],
  ["请选择 1970–2099 年内的月份","Select a month between 1970 and 2099."],
  ["只接受与当月一致的 PawTwin 模拟汇总","Check the month on the simulated order summary."],
  ["字段不完整或含未授权字段","The record has missing or unexpected fields."],
  ["订单汇总校验失败，请暂停对账。","The order totals do not match. Pause reconciliation."],
  ["服务记录仅接受非负整数或留空。","Enter whole numbers of zero or more, or leave observations blank."],
  ["请从原体验页重新打开工作台。","Reopen the workspace from the original demo tab."],
  ["未能确认操作，请刷新订单后核实。","Could not confirm this action. Refresh orders to check."],
  ["草稿已保存，请检查下方主人可见的内容。","Draft saved. Review what pet owners will see."],
  ["月报已更新。返回原主人页面，刷新即可核实本单。","Report updated. Refresh the owner’s page to check the order."],
  ["已撤下空间月报。","Report withdrawn from the owner view."],
  ["有修改未保存。请先保存草稿，或刷新订单放弃修改。","Save your draft first or refresh orders to discard your edits."]
]);
function connection(){
  $("gate").textContent=connectionError?
    t("工作台未连接。请从原体验页打开工作台，或创建新空间。","Workspace disconnected. Return to the original demo tab or start a new room."):
    t("正在连接工作台…","Connecting to the workspace…");
}
const metric=(label,value,note)=>`<div class="metric"><span>${label}</span><strong>${value}</strong><small>${note}</small></div>`;
const line=(name,value)=>`<div class="paperline"><span>${name}</span><b>${value??t("未记录","Not recorded")}</b></div>`;
const changed=()=>!dirty||confirm(t("会放弃尚未保存的填写内容，是否继续？","Discard unsaved edits?"));
function notify(text="",ok=false) {
  lastNotice=text;
  $("message").textContent=text?t(text,messages.get(text)??"Could not confirm this action. Refresh orders to check."):"";
  $("message").hidden=!text;
  $("message").className=ok?"notice35":"alert35";
}
function tab(name) {
  $("context").hidden=name==="cases"||name==="cost";
  $("caseShortcut").hidden=name==="cases"||name==="cost";
  if(name==="cases")cases.refresh();
  $("audit").hidden=name!=="report";
  $("audit").open=false;
  for(const node of document.querySelectorAll("[data-tab]")) {
    const show=node.dataset.tab===name;
    $(node.dataset.tab).hidden=!show;
    if(show)node.setAttribute("aria-current","page");
    else node.removeAttribute("aria-current");
  }
}
function statement(r) {
  const progress=r.goal && r.days!=null ? Math.round(100*r.days/r.goal) : null;
  return `<div class="grid2">
    <section><h3>${t("模拟资金","Simulated fund")}</h3>
      ${line(t("核对笔数","Orders reviewed"),r.n)}${line(t("本月总额","Confirmed total"),rm(r.gross))}
      ${line(t("假设费用","Estimated fees"),rm(r.fee))}${line(t("净额","Net amount"),rm(r.net))}
      ${line(t("用款","Spending"),rm(r.paid))}${line(t("结余","Remaining balance"),rm(r.balance))}</section>
    <section><h3>${t("供餐服务 · 独立演练记录","Feeding log · Separate simulation")}</h3>
      ${line(t("供餐动物日","Animal-days fed"),r.days)}${line(t("目标动物日","Target in animal-days"),r.goal)}
      ${line(t("最近 28 天缺粮天数","Shortage days in the last 28 days"),r.short)}
      ${progress==null?"":`<div class="bar"><i style="width:${Math.min(100,progress)}%"></i></div><b>${t("供餐目标完成","Feeding target reached")} ${progress}%</b>`}
      <p class="muted gap">${t("无法由金额推算供餐量，也无法单凭这份记录证明缺粮得到改善。","The shelter enters these figures separately. The amounts cannot tell us how many animals were fed or whether shortages fell.")}</p>
    </section></div>`;
}
function reports() {
  const {report:r,draft:d,month}=state;
  $("report").innerHTML=`<p class="notice35">${month} · ${t("仅向本空间主人端展示核对后的汇总。凭据代号、日志代号及单号不会展示。实际到账 RM 0.00。","Owners see reviewed totals in this room. Internal references and order IDs stay private. Actual funds received RM 0.00.")}</p>
   ${d?`<section class="card35"><div class="row"><h2>${t("待复核草稿","Review the monthly report")}</h2><span class="badge warn">${t("尚未展示","Private draft")}</span></div>
      <p class="muted">${t("确认后将替换本月旧版。后续新增订单需另行核对。","This replaces the current month’s report. New orders need a separate review.")}</p>
      ${statement({...state,...d})}
      <div class="actions gap"><button id="approve" class="primary">${t("确认并在本空间展示月报","Show report to owners")}</button>
        <button class="outline" id="back">${t("返回修改","Edit draft")}</button></div></section>`:""}
   ${r?`<section class="card35"><div class="row"><h2>${t(`主人端正在展示 · 第 ${r.number} 版`,`Owner view · Version ${r.number}`)}</h2>
      <button class="link rust" id="withdraw">${t("撤下空间月报","Withdraw report")}</button></div>
      <p class="muted">${t(`${state.n-r.n} 笔新确认未计入。撤下后，主人刷新时只能看到待核对状态。`,`${state.n-r.n} new ${state.n-r.n===1?"order awaits":"orders await"} review. If withdrawn, owners will see pending status on refresh.`)}</p>${statement(r)}</section>`:
      `<p class="card35">${t("本月尚未展示月报。请由填报员在「共用基金」核对订单、保存草稿。",d?"Owners cannot see a report for this month yet.":"No report shared this month. Shelter staff can reconcile orders and save a draft under Food fund.")}</p>`}`;
  if(d){
    $("back").onclick=()=>tab("work");
    $("approve").onclick=()=>{if(changed())submit("approve")};
  }
  if(r)$("withdraw").onclick=()=>{
    if(confirm(t("撤下本月展示，并清除本月草稿？本月模拟确认将全部回到待核对。","Withdraw the report and clear the draft? All confirmed orders this month will return to pending review.")))submit("withdraw");
  };
}
function delta(){
  let text=t("仅填内部代号，请勿输入姓名或银行资料。","Use an internal code. Leave out names and bank details.");
  let mismatch=false;
  try {
    const [net,paid,balance]=["net","paid","balance"].map(k=>L.sen(field(k).value.trim()));
    const diff=state.net-net, left=net-paid-balance;
    mismatch=Boolean(diff||left);
    text=diff?t(`与订单净额相差 ${rm(Math.abs(diff))}，请复核。`,`Net amount differs from confirmed orders by ${rm(Math.abs(diff))}.`):
      left?t(`用款与结余合计相差 ${rm(Math.abs(left))}，请复核。`,`Spending and balance are off by ${rm(Math.abs(left))}.`):
      t("金额相符，仍需核对代号和服务记录。","Amounts match. Check the references and feeding records.");
  } catch {}
  $("delta").classList.toggle("error35",mismatch);
  $("delta").textContent=text;
}
function summary(s) {
  const awaiting=s.n-(s.report?.n??0);
  $("pending").textContent=t(`待核对 ${awaiting} 笔`,`${awaiting} awaiting review`);
  $("metrics").innerHTML=metric(t("已确认模拟订单","Confirmed demo orders"),t(s.n+" 笔",s.n),t("仅统计已确认且未过期的订单","Excludes expired orders"))+
   metric(t("模拟总额","Simulated total"),rm(s.gross),[10,20,50].map(n=>n+" × "+s.counts[n]).join("　"))+
   metric(t("模拟净额","Simulated net amount"),rm(s.net),t("假设费用 ","Estimated fees ")+rm(s.fee))+
   metric(t("实际到账","Actual funds received"),rm(s.actual),t("全程无扣款、无转账","No charges or transfers"));
  $("state").innerHTML=s.n?
    `<div class="row"><small>${s.draft?t("草稿已保存，尚未展示。","Draft saved. Owners cannot see it yet."):t("请按当前整月清单填写。新增确认会使旧草稿失效。","Check the full month. New confirmations invalidate the previous draft.")}</small>
    <button class="link" id="goto">${s.draft?t("继续复核","Review draft"):t("查看当前月报","View current report")} →</button></div>`:
    `<p class="notice35">${t("共用粮食基金还没有已确认的模拟资助。主人端完成制卡和共用基金资助后请刷新订单。单只宠物的资助请切换到「定向个案」。","No confirmed gifts to the shared food fund. Refresh orders after a gift from the keepsake studio. For a gift to one animal, open Pet cases.")}</p>`;
  if($("goto"))$("goto").onclick=()=>document.querySelector("[data-tab=report]").click();
}
function draw(s,page) {
  // Independently cross-check the old aggregate format before enabling reconciliation.
  const totals=L.sim({schema:"pawtwin.simulated.v1",month:s.month,counts:s.counts},s.month);
  if(Object.keys(totals).some(k=>totals[k]!==s[k]))throw Error("订单汇总校验失败，请暂停对账。");
  state=s;
  $("gate").hidden=true;
  $("workspace").hidden=false;
  $("when").value=s.month;
  summary(s);
  editor.reset();
  $("desk").disabled=!s.n;
  if(s.draft){
    for(const [k,v] of Object.entries(s.draft)){
      if(k==="checked") field(k).checked=v;
      else field(k).value=["paid","balance","net"].includes(k)?money(v):v??"";
    }
  }
  delta();
  dirty=false;
  reports();
  tab(page);
}
async function request(path, data) {
  const res=await fetch("/"+path,{method:"POST",headers:{"Content-Type":"application/json","X-Session":key},body:JSON.stringify(data)});
  const body=await res.json();
  if(!res.ok)throw Error(body.error||(res.status===403?"请从原体验页重新打开工作台。":"未能确认操作，请刷新订单后核实。"));
  return body;
}
async function submit(path,values) {
  if(busy)return;
  busy=true;
  notify();
  $("workspace").inert=true;
  try {
    const data=path==="desk"?($("when").value?{month:$("when").value}:{}):
      {month:state.month,version:state.version,...(values?{values}:{})};
    const result=await request(path,data);
    const openCases=path==="desk"&&document.documentElement.dataset.caseStart==="1";
    delete document.documentElement.dataset.caseStart;
    draw(result,openCases?"cases":path==="desk"?"work":"report");
    if(path!=="desk")notify(({save:"草稿已保存，请检查下方主人可见的内容。",approve:"月报已更新。返回原主人页面，刷新即可核实本单。",withdraw:"已撤下空间月报。"})[path],true);
    window.scrollTo(0,0);
  } catch(e){
    if(!state){connectionError=true;connection()}
    else $("when").value=state.month;
    notify(e.message);
  } finally {
    $("workspace").inert=false;
    busy=false;
  }
}
$("audit").ontoggle=async()=>{
  if(!$("audit").open)return;
  const month=state.month, trail=$("trail");
  trail.textContent=t("读取空间记录…","Loading room history…");
  try{
    const {events}=await request("trail",{month});
    if(month!==state.month||!$("audit").open)return;
    trail.replaceChildren();
    for(const {action,at,report:r} of events){
      const row=document.createElement("details");
      const title=document.createElement("summary");
      title.textContent=at+" UTC · "+t(
        (action==="approve"?"展示":"撤下")+"第 "+r.number+" 版 · "+r.n+" 笔 · 模拟净额 "+rm(r.net),
        `${action==="approve"?"Shared":"Withdrew"} version ${r.number} · ${r.n} ${r.n===1?"order":"orders"} · Simulated net ${rm(r.net)}`);
      row.className="notice35";
      row.append(title);
      row.insertAdjacentHTML("beforeend",statement(r));
      trail.append(row);
    }
    if(!events.length)trail.textContent=t("还没有展示或撤下记录。","No reports shared or withdrawn yet.");
  }catch{trail.textContent=t("记录读取失败，请重新打开。","Could not load history. Open this section again.")}
};
$("language").onclick=()=>{
  english=!english;
  document.documentElement.lang=t("zh-CN","en");
  document.querySelector("nav").ariaLabel=t("工作台","Shelter workspace");
  $("language").lang=t("en","zh-CN");
  $("language").textContent=t("English","中文");
  // Native month widgets can ignore the page language and use the OS locale.
  const period=$("when");
  period.type=t("month","text");
  period.placeholder="YYYY-MM";
  period.title=t("选择月份","Enter a UTC month as YYYY-MM");
  for(const [node,zh,en] of labels)node.data=t(zh,en);
  for(const [node,zh,en] of examples)node.placeholder=t(zh,en);
  cases.translate();
  showBudget();
  connection();
  notify(lastNotice,$("message").classList.contains("notice35"));
  if(state){
    summary(state);
    delta();
    reports();
    if($("audit").open)$("audit").ontoggle();
  }
};
$("when").max=new Date().toISOString().slice(0,7);
$("when").onchange=()=>{
  const m=$("when").value.trim();
  if(english&&(!/^\d{4}-(0[1-9]|1[0-2])$/.test(m)||m<"1970-01"||m>$("when").max)){
    $("when").value=state.month;
    notify("请选择已开始的月份。");
    return;
  }
  $("when").value=m;
  if(changed())submit("desk");else $("when").value=state.month;
};
$("sync").onclick=()=>{if(changed())submit("desk")};
$("caseShortcut").onclick=()=>{
  const tab=document.querySelector("[data-tab=cases]");
  tab.click();
  tab.focus();
};
for(const node of document.querySelectorAll("[data-tab]"))node.onclick=()=>{
  if(node.dataset.tab==="report"&&dirty){
    notify("有修改未保存。请先保存草稿，或刷新订单放弃修改。");
    tab("work");
    return;
  }
  notify();
  tab(node.dataset.tab);
};
editor.oninput=e=>{
  dirty=true;
  if(e.target.name!=="checked")field("checked").checked=false;
  notify();
  delta();
};
editor.onsubmit=e=>{
  e.preventDefault();
  const val=k=>field(k).value.trim();
  try {
    const values={checked:field("checked").checked,ref:val("ref"),service_ref:val("service_ref")};
    for(const k of ["net","paid","balance"])values[k]=L.sen(val(k));
    for(const k of ["days","short","goal"]){
      if(!/^\d{0,7}$/.test(val(k)))throw Error("服务记录仅接受非负整数或留空。");
      values[k]=val(k)===""?null:Number(val(k));
    }
    submit("save",values);
  } catch(err){notify(err.message)}
};
window.addEventListener("beforeunload",e=>{if(dirty){e.preventDefault();e.returnValue=true}});
window.addEventListener("pageshow",e=>{if(e.persisted)location.reload()});
let budget=PawBudget.defaults();
function showBudget(){
  PawBudget.mount($("planner"),budget,value=>{ budget=value },english);
}
showBudget();
submit("desk");
