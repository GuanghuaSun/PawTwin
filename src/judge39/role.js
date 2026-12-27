// This script runs before the shared owner and shelter modules.
(() => {
  "use strict";
  const path = location.pathname;
  const [raw, preference, section] = location.hash.slice(1).split("~", 3);
  history.replaceState(null, "", path);
  const owner = path === "/owner", audit = path === "/audit";
  let access = /^[A-Za-z0-9_-]{20,}$/.test(raw) ? raw : "";
  const nativeFetch = window.fetch.bind(window);
  const id = name => document.getElementById(name);
  const english = () => document.documentElement.lang === "en";
  const t = (en, zh) => english() ? en : zh;
  let expires = 0, checking = false, ended = false, pulse, clock;
  let localized = preference !== "en";
  const sheet = document.createElement("style");
  sheet.textContent = `
    #role39{display:flex;gap:5px 15px;align-items:center;flex-wrap:wrap;justify-content:space-between;
      padding:9px max(4%,(100% - 1160px)/2);background:#e5efe3;color:#114a3e;font:14px/1.5 "Segoe UI","Microsoft YaHei",sans-serif}
    #role39 span{flex:1 1 290px}#role39 time{font-variant-numeric:tabular-nums}
    #end39{margin:15vh auto;width:min(480px,86%);color:#103e36;font:17px/1.6 "Segoe UI","Microsoft YaHei",sans-serif}
    #end39 b{font:bold 27px Georgia,serif}
    html[data-role39=desk] #approve,html[data-role39=desk] #withdraw,
    html[data-role39=audit] #back,html[data-role39=audit] #save,html[data-role39=audit] #work>details,
    html[data-role39=audit] #editor .check35,html[data-role39=audit] [data-tab=cost]{display:none!important}
    html[data-role39=audit] #editor :disabled{opacity:1;color:#284b42}
    html[data-role39=audit] nav{grid-template-columns:repeat(2,minmax(0,1fr))}
    html[data-role39] .paperline b{min-width:4ch}
    @media(max-width:480px){#role39{font-size:13px}#role39 span{order:3;flex-basis:100%}
      html[data-role39] .grid4{gap:9px}html[data-role39] .metric{padding:12px}
      html[data-role39] .metric strong{font-size:19px}html[data-role39] .fgrid{gap:12px}}
  `;
  document.documentElement.dataset.role39 = path.slice(1);
  if(!owner && section==="cases")document.documentElement.dataset.caseStart="1";
  document.head.append(sheet);

  function finish() {
    access = "";
    clearInterval(pulse);
    clearInterval(clock);
    if (ended || document.readyState === "loading") return;
    ended = true;
    if (owner) window.dispatchEvent(new Event("pawtwin-room-ended"));
    const main = document.createElement("main");
    main.id = "end39";
    main.setAttribute("role", "alert");
    const title = document.createElement("b");
    title.textContent = "PawTwin";
    const message = document.createElement("p");
    message.textContent = "Access ended. Close this tab and return to your judge preview.\n本标签页已失效。请关闭并返回评委体验页。";
    main.append(title, message);
    document.body.replaceChildren(main);
  }
  // Only same-origin application posts carry this tab's role credential.
  window.fetch = async (url, options = {}) => {
    const target = new URL(url instanceof Request ? url.url : url, location.href);
    if (target.origin !== location.origin || options.method !== "POST") return nativeFetch(url, options);
    if (!access) return new Response("{}", {status:403});
    const headers = new Headers(options.headers);
    headers.set("X-Room", access);
    if (!owner) headers.delete("X-Session");
    const reply = await nativeFetch(url, {...options, headers, credentials:"omit", cache:"no-store", redirect:"error"});
    if (reply.status === 403 || reply.status === 410) finish();
    return reply;
  };
  async function alive() {
    if (!access || checking || ended) return;
    checking = true;
    try {
      const reply = await fetch("/alive", {method:"POST", headers:{"Content-Type":"application/json"}, body:"{}"});
      if (reply.ok) {
        const data = await reply.json();
        if (Number.isFinite(data.ttl)) expires = performance.now() + data.ttl * 1000;
      }
    } catch {
      // The server may be restarting. Keep the original expiry.
    } finally {
      checking = false;
      countdown();
    }
  }
  function countdown() {
    if (ended || !expires) return;
    const seconds = Math.ceil((expires - performance.now()) / 1000);
    if (seconds <= 0) return finish();
    const timer = id("count39");
    if (timer) timer.textContent = t("Time left ", "剩余 ") +
      [Math.floor(seconds/60), seconds%60].map(n => String(n).padStart(2, "0")).join(":");
  }
  function language() {
    if (ended) return;
    const name = owner ? t("01 · Owner or friend", "01 · 主人与笔友") :
      audit ? t("03 · Reviewer", "03 · 复核员") : t("02 · Shelter staff", "02 · 机构填报员");
    document.title = "PawTwin · " + name;
    id("name39").textContent = name;
    id("help39").textContent = owner ?
      t("Keep this tab open. Switch tabs for roles 02 and 03.", "请保留此页，在浏览器的标签页中切换到 02 和 03。") :
      audit ? t("Approve a draft, then return to 01 to check the update.", "复核草稿后，切换到 01 刷新查看进展。") :
      t("Save a draft, then open 03 from the original demo tab.", "保存草稿后，回到最初的体验页打开 03。");
    if (!owner) {
      document.querySelector(".identity span").textContent = name.slice(5);
      if (audit) document.querySelector('[data-tab="work"]').textContent = t("View details", "查看明细");
      else {
        id("save").textContent = t("Save private draft →", "保存草稿 →");
        const hint = document.querySelector("#work>details p:last-of-type");
        if (hint) hint.textContent = t("The reviewer shares the report. Refresh and reconcile again if more orders arrive.", "请由复核员展示月报。如有新确认，请刷新并按整月重新核对。");
      }
    }
    countdown();
  }
  function limitActions() {
    if (ended) return;
    for (const key of (audit ? ["save","back"] : ["approve","withdraw"])) {
      if (id(key)) id(key).disabled = true;
    }
    if (audit) id("desk").disabled = true;
  }
  function setupDesk() {
    new MutationObserver(limitActions).observe(id("report"), {childList:true});
    new MutationObserver(() => {
      if (ended) return;
      limitActions();
      if (audit && !id("work").hidden) document.querySelector('[data-tab="report"]').click();
    }).observe(id("metrics"), {childList:true});
    if (audit && !id("workspace").hidden && !id("work").hidden) document.querySelector('[data-tab="report"]').click();
    if (!localized && !english()) id("language").click();
    limitActions();
  }
  function setupOwner() {
    const guide = id("guide");
    const replace = () => {
      if (!guide.textContent.includes("90")) return;
      guide.textContent = t("Optional. Keep the code private. It works only in this room until deletion or expiry. The holder can check or disable it. A new code replaces the old one.",
        "可选查询码仅在本空间有效，空间清除或到期后失效。持码人可以查单或停用此码。请私下保管，重新生成会替换旧码。");
    };
    new MutationObserver(replace).observe(guide, {childList:true});
    replace();
    if (localized) return;
    const area = id("mount").shadowRoot;
    const apply = () => {
      if (ended || localized) return;
      const button = area?.querySelector('[data-act="lang"]');
      if (!button) return;
      localized = true;
      watch.disconnect();
      if (!english()) button.click();
    };
    const watch = new MutationObserver(apply);
    if (area) watch.observe(area, {childList:true, subtree:true});
    apply();
  }
  document.addEventListener("DOMContentLoaded", () => {
    if (!access || ended) return finish();
    const bar = document.createElement("div");
    bar.id = "role39";
    bar.innerHTML = '<b id="name39"></b><span id="help39"></span><time id="count39"></time>';
    document.body.prepend(bar);
    if (owner) setupOwner(); else setupDesk();
    new MutationObserver(language).observe(document.documentElement, {attributes:true, attributeFilter:["lang"]});
    language();
    pulse = setInterval(alive, 6000);
    clock = setInterval(countdown, 1000);
    window.addEventListener("focus", alive);
    document.addEventListener("visibilitychange", () => { if (!document.hidden) alive() });
    alive();
  });
})();
