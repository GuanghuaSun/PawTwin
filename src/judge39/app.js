const byId = id => document.getElementById(id);
const labels = [...document.querySelectorAll("[data-zh]")].map(node => [node, node.textContent]);
const controls = [...document.querySelectorAll("main button")];
const roles = ["owner", "desk", "audit"];
let en = true, room = null, busy = false, message = "", timer;
const copy = {
  unavailable:["Could not start a room. Check the service or try again after another room closes.", "未能创建空间。请检查服务，或等其他体验空间释放后再试。"],
  failure:["The request was not confirmed. Check the service, then retry here.", "操作未获确认。请检查服务，再在此页重试。"],
  renewed:["Access renewed. Reopen each role below. The original expiry still applies.", "入口已换发。请在下方重新打开各角色，原到期时间不变。"],
  closed:["Demo deleted. Close the role tabs and manage downloaded designs on this device.", "演练空间已清除。请关闭各角色标签页，自行管理已下载的作品。"],
  expired:["This room has expired or is unavailable. Start a new demo to continue.", "空间已到期或不可用。可创建新空间继续。"],
  opened:["Check the new tab. If it did not open, allow pop-ups for this site and try again.", "请切换至新标签页。如未打开，请允许本站弹出窗口后重试。"]
};
function notify(kind) {
  message = kind;
  const box = byId("message");
  box.hidden = !kind;
  box.classList.toggle("ok", ["closed", "opened", "renewed"].includes(kind));
  box.textContent = kind ? copy[kind][en ? 0 : 1] : "";
}
function updateHints(){
  for(const hint of document.querySelectorAll(".openNote"))hint.textContent=copy.opened[en?0:1];
}
byId("language").onclick = () => {
  en = !en;
  document.documentElement.lang = en ? "en" : "zh-CN";
  for (const [node, english] of labels) node.textContent = en ? english : node.dataset.zh;
  byId("language").textContent = en ? "中文" : "English";
  byId("language").lang = en ? "zh-CN" : "en";
  updateHints();
  notify(message);
};
function clearRoom(kind) {
  clearInterval(timer);
  room = null;
  document.querySelectorAll(".openNote").forEach(note=>note.remove());
  byId("room").hidden = true;
  byId("intro").hidden = false;
  byId("timer").textContent = "";
  notify(kind);
}
function tick() {
  if (!room) return;
  const seconds = Math.ceil((room.deadline - performance.now()) / 1000);
  if (seconds <= 0) return clearRoom("expired");
  byId("timer").textContent = [Math.floor(seconds/60), seconds%60].map(n => String(n).padStart(2, "0")).join(":");
  byId("timer").parentElement.classList.toggle("soon", seconds < 120);
}
async function act(action) {
  if (busy || (action === "room") !== !room) return;
  busy = true;
  controls.forEach(button => {button.disabled = true});
  const before = room;
  try {
    const headers = {"Content-Type":"application/json"};
    if (before) headers["X-Room"] = before.manage;
    const reply = await fetch("/" + action, {
      method:"POST", headers, body:"{}", credentials:"omit", cache:"no-store", redirect:"error"
    });
    if (before !== room) return;
    if (before && [403,410].includes(reply.status)) return clearRoom("expired");
    if (!reply.ok) throw Error();
    if (action === "close") return clearRoom("closed");
    const next = await reply.json();
    if (before !== room) return;
    if (!Number.isFinite(next.expires) || ![...roles, "manage"].every(k => /^[A-Za-z0-9_-]{20,}$/.test(next[k]))) throw Error();
    if (!Number.isFinite(next.ttl)) throw Error();
    room = {...next, deadline: performance.now() + next.ttl * 1000};
    clearInterval(timer);
    timer = setInterval(tick, 1000);
    byId("intro").hidden = true;
    byId("room").hidden = false;
    notify(before ? "renewed" : "");
    tick();
    byId("roomTitle").focus({preventScroll:true});
  } catch {
    if (before === room) notify(before ? "failure" : "unavailable");
  } finally {
    busy = false;
    controls.forEach(button => {button.disabled = false});
    window.scrollTo(0, 0);
  }
}
byId("start").onclick = () => act("room");
byId("close").onclick = () => {
  if (confirm(en ? "Delete this room and its simulated ledger now? This cannot be undone." : "立即清除本次演练空间和模拟账本？清除后无法恢复。")) act("close");
};
byId("renew").onclick = () => {
  if (confirm(en ? "Renew all three role links? First wait for recovery in the original tab and save your artwork. Old links and tabs will lose access. Unsaved edits and unclaimed print jobs will be deleted. The ledger keeps its original expiry." : "换发三个入口？请先在原标签页等待恢复并保存作品。换发将撤销原访问权限，删除未保存的修改和未签收的制图任务。账本保留至原到期时间。")) act("renew");
};
for (const button of document.querySelectorAll("[data-role],[data-case-role]")) {
  button.onclick = () => {
    const key = button.dataset.role || button.dataset.caseRole;
    tick();
    if (!room || busy) return;
    // The destination removes the fragment synchronously before startup.
    const suffix=(en?"~en":"~zh")+(button.dataset.caseRole?"~cases":"");
    window.open("/" + key + "#" + room[key] + suffix, "_blank", "noopener,noreferrer");
    const card=button.closest("article");
    let hint=card.querySelector(".openNote");
    if(!hint){
      hint=document.createElement("p");
      hint.className="openNote";
      hint.setAttribute("role","status");
      card.append(hint);
    }
    updateHints();
    hint.scrollIntoView({block:"nearest"});
  };
}
window.addEventListener("focus", tick);
window.addEventListener("pagehide", () => clearRoom(""));
window.addEventListener("pageshow", event => { if (event.persisted) location.reload() });

const formats = [...document.querySelectorAll("#editions button")];
const examples = [...document.querySelectorAll("#showcase img")];
formats.forEach((button, i) => {
  button.onclick=()=>{
    formats.forEach((tab, j)=>tab.setAttribute("aria-pressed",String(i===j)));
    examples.forEach((image, j)=>{image.hidden=i!==j});
  };
});
