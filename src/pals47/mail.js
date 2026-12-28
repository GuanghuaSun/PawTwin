import {drawCard} from "/card48.js";
import {bookmark,resolveBookmark} from "/bookmark.js";

const esc=x=>String(x).replace(/[&<>"']/g,c=>({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"})[c]);
const money=n=>"RM "+(n/100).toFixed(2);
const pressed=v=>'aria-pressed="'+!!v+'"';
const photo=id=>"/photo/"+id+".jpg";
const newCount=p=>p.letters.filter(l=>!l.seen).length;
const ended=f=>["closed","adopted"].includes(f.status);

// Only reviewed care actions from this pen pal can contribute to the optional artwork.
export function stampFor(f){
  if(!Number.isSafeInteger(f?.spent)||f.spent<=0||!Number.isSafeInteger(f.net)||
    f.net<f.spent||!Array.isArray(f.updates))return "";
  const approved=f.updates.filter(u=>u.kind==="food"||u.kind==="care");
  if(!approved.length||approved.some(u=>!Number.isSafeInteger(u.amount)||u.amount<1)||
    approved.reduce((sum,u)=>sum+u.amount,0)!==f.spent)return "";
  return new Set(approved.map(x=>x.kind)).size===2?"both":approved[0].kind;
}

export function bindMail(studio){
  const host=document.getElementById("letters48"), button=document.getElementById("mail48");
  const shell=host.attachShadow({mode:"open"});
  shell.innerHTML='<link rel="stylesheet" href="/mail48.css"><main></main><aside hidden role="status"></aside>';
  const q=s=>shell.querySelector(s), main=q("main"), flash=q("aside");
  let lang="zh",state={pals:[]},catalog=null,id="",nick="",owner=false,species="dog",batch=0;
  let screen="list",topic="seat",chosen=null,replyTo=null,body="",price=null,advance=false;
  let stamped=null;
  const stampedHere=(p,l)=>stamped?.pet===p.id&&l&&stamped.issue===l.id&&stampFor(p.fund);
  let busy=false,closed=false,timer,returnTop=0,suggested="",resume=null;
  const t=(cn,en)=>lang==="en"?en:cn;
  const day=d=>t("第 "+d+" 天","Day "+d);
  const pal=()=>state.pals.find(p=>p.id===id);
  const subject=()=>catalog[id];
  const prompts=()=>({
    sun:t("要不要分一小块阳光？","Shall we share a little sunshine?"),
    seat:t("给你留了个座位。","I saved you a seat."),
    dream:t("今晚想做什么梦？","What will you dream of tonight?"),
    note:t("自己写几句","Write my own note")
  });
  const chapterLabel=n=>t("第 "+n+" 章","Chapter "+n);
  const textOf=l=>l.topic==="note"?l.message:prompts()[l.topic]||chapterLabel(l.chapter);
  // The public bookmark describes a story. It never identifies a person or a room.
  const nextBookmark=p=>ended(p.fund)?"":bookmark(subject().name,p.owner,p.next_chapter);
  const lines=l=>lang==="en"?l.lines_en:l.lines;
  const current=p=>p.letters.find(l=>l.id===chosen)||p.letters.find(l=>l.seen);
  const portrait=(item,cl="")=>`<img class="${cl}" src="${photo(item.id)}" alt="${esc(item.name)}">`;
  const credits=items=>`<details><summary>${t("照片署名与许可","Photo credits and licenses")}</summary>
    <p>${t("开放许可照片已缩放、裁切。笔名、通信和救助记录均为演练。","Openly licensed photos, cropped and resized. Names, letters and rescue cases are fictional.")}</p>
    ${items.map(m=>`<p>${esc(m.name)} · <a target="_blank" rel="noreferrer" href="${esc(m.url)}">${esc(m.credit)}</a> · <a target="_blank" rel="noreferrer" href="${esc(m.license_url)}">${esc(m.license)}</a></p>`).join("")}</details>`;
  function notify(s){
    clearTimeout(timer);flash.textContent=s;flash.hidden=false;
    timer=setTimeout(()=>flash.hidden=true,5000);
  }
  async function post(data,signal){
    const r=await fetch("/pals",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data),signal});
    if(!r.ok||closed)throw Error();
    return r.json();
  }
  async function sync(){
    if(!catalog)catalog=(await post({op:"catalog"})).catalog;
    const next=await post({op:"read"});
    if(!closed)state=next;
  }
  async function change(op,data={}){
    const next=await post({op,pet:id,data,version:state.version});
    if(!closed)state=next;
  }
  // Save the intended keyboard destination before replacing the interactive tree.
  const landing=()=>q("h1")||q('nav [aria-pressed=true]');
  const focusAfter=control=>{
    const d=control?.dataset;
    if(!d)return landing();
    if("resume" in d)return q("#bookmarkCode")||q("h1");
    if("meet" in d&&q("#card"))return q("#card");
    if("reply" in d||d.topic==="note")return q("#note");
    if("send" in d||d.letter)return q("#card")||q(".paper");
    if("forward" in d)return q("[data-advance]");
    if("advance" in d)return q(".new")||q("[data-forward]")||q(".schedule h3");
    if("cancel" in d)return q(".offer[aria-pressed=true]")||q(".offer")||q("[data-forward]");
    if("pledge" in d)return q("#orders");
    if("sub" in d)return q("[data-sub]");
    if("lang" in d)return q("[data-lang]");
    if("stamp" in d)return q("[data-stamp]");
    if("stamped" in d)return q("#card");
    if("refresh" in d)return q("[data-refresh]");
    if("next" in d)return q(".pick");
    if("surprise" in d)return q("h1");
    if("unlink" in d)return q("#note")||q(".prompts button");
    if(d.nav)return q("nav [aria-pressed=true]");
    if(d.price)return q("[data-pledge]");
    for(const key of ["topic","to","species"]){
      if(d[key])return q("[data-"+key+"][aria-pressed=true]");
    }
    return control?.isConnected?control:landing();
  };
  let away=null, pendingRead=null;
  const onTrail=()=>!closed&&!busy&&!host.hidden&&screen==="trail"&&!advance&&!price&&pal();
  function abandonRead(){
    away=null;
    pendingRead?.abort();
    pendingRead=null;
  }
  // Reconcile the open progress panel once on return. Never repeat a gift or a calendar action.
  async function visibility(){
    if(document.hidden){
      abandonRead();
      if(onTrail())away=id;
      return;
    }
    if(away!==id||!onTrail())return;
    away=null;
    const before=state, box=q("#progress64"), read=new AbortController();
    if(!box)return;
    pendingRead=read;
    const valid=()=>pendingRead===read&&!document.hidden&&onTrail()&&state===before&&box.isConnected;
    const timeout=setTimeout(()=>read.abort(),8000);
    try{
      const next=await post({op:"read"},read.signal);
      if(!valid()||read.signal.aborted||!Number.isSafeInteger(next.version)||next.version<before.version)return;
      const updated=next.pals.find(p=>p.id===id);
      if(!updated)throw Error();
      const changed=JSON.stringify(pal().fund)!==JSON.stringify(updated.fund);
      // Preserve the other tabs, photo credit disclosure and their keyboard focus.
      state=next;
      const detail=q("[data-paltime]"), inbox=q("nav [data-nav=letters]");
      if(detail)detail.textContent=pairLabel(updated);
      if(inbox)inbox.textContent=inboxLabel(updated);
      if(!changed)return;
      const active=shell.activeElement;
      const restore=active&&box.contains(active)&&(active.matches("[data-refresh]")?"[data-refresh]":'[data-nav="letters"]');
      const y=scrollY;
      box.innerHTML=finance(updated);
      if(restore)box.querySelector(restore)?.focus({preventScroll:true});
      window.scrollTo(0,y);
      notify(t("救助进展已更新。","Care record updated."));
    }catch{
      if(valid())notify(t("暂时无法核对。请点刷新。","Could not check the case. Try Refresh."));
    }finally{
      clearTimeout(timeout);
      if(pendingRead===read)pendingRead=null;
    }
  }
  document.addEventListener("visibilitychange",visibility);
  async function run(fn,control,keyboard=false){
    if(busy||closed)return;
    abandonRead();
    busy=true;main.inert=true;
    try{await fn()}catch{
      if(!closed){
        // Do not resubmit an uncertain gift. Reconcile against the latest room snapshot.
        price=null;advance=false;
        try{await sync();if(pal()&&screen==="meet")screen="letters";paint()}catch{
          if(!closed)main.innerHTML=top()+`<p>${t("请检查体验空间后重试。","Check the demo room and try again.")}</p>`;
        }
        notify(t("操作未获确认。请先检查最新记录和额度，再重试。","Action not confirmed. Check the latest entries and limits before trying again."));
      }
    }finally{
      busy=false;main.inert=false;
      if(!closed&&!host.hidden&&(keyboard||control?.hasAttribute("data-reply"))){
        const target=focusAfter(control)||landing();
        if(target){
          if(target.tabIndex<0)target.tabIndex=-1;
          target.focus({preventScroll:true});
          const rect=target.getBoundingClientRect();
          if(rect.bottom<65||rect.top>innerHeight-15)target.scrollIntoView({block:"nearest"});
        }
      }
    }
  }
  function hide(){
    host.hidden=true;
    document.body.classList.remove("mailMode");
    main.replaceChildren();flash.hidden=true;stamped=null;
    button.textContent=t("宠物笔友","Pen Pals");
    body=nick=""; chosen=replyTo=price=resume=null;advance=false;
    window.scrollTo(0,returnTop);
  }
  function language(value){
    if(closed)return;
    const changed=lang!==value;
    lang=value;
    button.textContent=host.hidden?t("宠物笔友","Pen Pals"):t("回到工坊","Back to studio");
    if(changed&&!host.hidden&&catalog){abandonRead();paint()}
  }
  function navigate(where,top=true){
    clearTimeout(timer);
    flash.hidden=true;
    screen=where;price=null;advance=false;
    paint();
    if(top)window.scrollTo(0,0);
  }
  function select(pet,fromStudio=false){
    stamped=null;id=pet; chosen=replyTo=resume=null;body="";topic="seat";owner=fromStudio;
    if(!fromStudio)nick="";
    navigate(pal()?"letters":"meet");
  }
  async function show(detail={}){
    if(!host.hidden)return hide();
    if(studio.dataset.busy==="1")return;
    returnTop=scrollY;
    lang=detail.lang||studio.lang||"zh";
    host.hidden=false;
    document.body.classList.add("mailMode");
    button.textContent=t("回到工坊","Back to studio");
    main.innerHTML=`<p>${t("打开信箱中…","Opening your mailbox…")}</p>`;
    window.scrollTo(0,0);
    await sync();
    if(closed)return;
    suggested=detail.id||"";
    nick=detail.nick||"";
    if(suggested&&catalog[suggested])select(suggested,true);
    else {id="";navigate("list")}
  }
  button.onclick=e=>run(()=>show(),null,e.detail===0);
  studio.addEventListener("open-mail48",e=>run(()=>show(e.detail),null,e.detail.keyboard));
  function top(){
    return `<div class="row spread mast">
      <b>PawTwin <em>Pen Pals</em></b>
      <div class="row"><button class="link" data-lang lang="${t("en","zh-CN")}">${t("English","中文")}</button>
      <button data-list>${t("笔友册","My pen pals")} · ${state.pals.length}</button></div></div>`;
  }
  function storyEntry(){
    return `<details class="bookmarkEntry">
      <summary>${t("用书签续读","Have a story bookmark?")}</summary>
      <p class="minor" id="resumeInfo">${t("从信卡抄下书签，只续读故事。请勿输入姓名、联系方式或查单码。","Use the story code on your letter. Leave out names, contact details and order codes.")}</p>
      <div class="row"><label>${t("故事书签","Story bookmark")}<input id="bookmarkCode" maxlength="36" spellcheck="false" autocomplete="off" autocapitalize="characters" placeholder="MAPLE-PET-01" aria-describedby="resumeInfo resumeError"></label>
      <button data-resume>${t("查看章节","Check chapter")} →</button></div>
      <p role="alert" id="resumeError" hidden></p>
    </details>`;
  }
  function checkBookmark(){
    const field=q("#bookmarkCode");
    const story=resolveBookmark(catalog,field.value);
    const problem=!story?t("没有找到这枚书签。请核对笔名、ME 或 PET 和两位章节号。","Check the pen pal name, ME or PET and the two-digit chapter number."):
      state.pals.some(p=>p.id===story.id)?t("已有这位笔友。请从笔友册打开，或在新空间用书签续读。","This pen pal is already here. Open My pen pals or use your bookmark in a new room."):
      state.pals.length>=12?t("本空间的笔友册已满。请在新空间续读。","Your pen pal list is full. Continue in a new room."):"";
    if(problem){
      field.setAttribute("aria-invalid","true");
      const error=q("#resumeError");
      error.hidden=false;error.textContent=problem;
      error.scrollIntoView({block:"nearest"});
      return;
    }
    resume=story;id=story.id;owner=story.owner;nick=body="";chosen=replyTo=null;topic="seat";
    navigate("meet");
  }
  const availablePals=()=>Object.keys(catalog).filter(k=>catalog[k].species===species&&!state.pals.some(p=>p.id===k));
  function list(){
    const featured=species==="cat"?"cat04":"dog30";
    const ids=[featured,...Object.keys(catalog).sort().filter(k=>catalog[k].species===species&&k!==featured)];
    const items=ids.slice(batch*3,batch*3+3).map(k=>catalog[k]);
    const existing=state.pals.map(p=>catalog[p.id]);
    return `${state.pals.length?`<div class="grid shelf">${state.pals.map(p=>`<button class="friend" data-pick="${p.id}">${portrait(catalog[p.id],"avatar")}<span><b>${esc(catalog[p.id].name)}</b><br>${newCount(p)?t(newCount(p)+" 封新信",newCount(p)+" unread"):day(p.day)}</span> →</button>`).join("")}</div>`:""}
      <div class="eyebrow">01　/　${t("遇见","SAY HELLO")}</div>
      <h1>${t("想给谁写第一封信？","Who would you like to write to?")}</h1>
      <p>${t("不用养宠物，也能收到写给你的信。先挑一位笔友，或让我们从还没通信的伙伴中随机选一位。","Write as yourself or for a pet. Pick a friend, or let chance introduce you to someone new.")}</p>
      ${storyEntry()}
      <div class="row"><button data-species="dog" ${pressed(species==="dog")}>${t("狗狗","Dogs")}</button>
      <button data-species="cat" ${pressed(species==="cat")}>${t("猫咪","Cats")}</button>
      ${state.pals.length<12&&availablePals().length?`<button class="surprise64" data-surprise>${species==="cat"?t("随机认识一只猫","Surprise me with a cat"):t("随机认识一只狗","Surprise me with a dog")}</button>`:""}
      <button data-next class="link">${t("换三位","Next three")}　${batch+1}/10 ↻</button></div>
      <div class="grid">${items.map(m=>`<button class="pick" data-pick="${m.id}">${portrait(m)}<span><b>${esc(m.name)}</b>${t("选它","Choose")} →</span></button>`).join("")}</div>
      ${credits([...new Set([...existing,...items])])}`;
  }
  function meet(){
    const name=esc(subject().name);
    return `<section class="columns"><div class="panel">
      ${resume?`<div class="eyebrow">${chapterLabel(resume.chapter)} / 12</div>
      <h1>${t("接着读 "+name+" 的来信","Read a letter from "+name)}</h1>
      <p>${owner?t("这封信写给你的宠物。","This letter is for your pet."):t("这封信写给你。","This letter is for you.")} ${t("书签只打开本章，重新开始一段通信。不会恢复昵称、私信、资助或订阅。","The bookmark opens this chapter in a new conversation. No nickname, private letters, gifts or subscriptions carry over.")}</p>`:`<div class="eyebrow">${id===suggested?t("来自你的纪念作品","FROM YOUR KEEPSAKE"):t("初次见面","FIRST LETTER")}</div>
      <h1>${t("让 "+name+" 给谁回信？","Who should "+name+" write to?")}</h1>
      <div class="row"><button data-to="human" ${pressed(!owner)}>${t("写给我","Me")}</button><button data-to="pet" ${pressed(owner)}>${t("写给我的宠物","My pet")}</button></div>`}
      <label>${owner?t("宠物昵称","Pet nickname"):t("你的昵称","Your nickname")} · ${t("选填","Optional")}<input maxlength="16" id="nick" autocomplete="off" spellcheck="false" value="${esc(nick)}" placeholder="${owner?t("小伙伴","Little friend"):t("朋友","Friend")}"></label>
      <p>${t("请用化名，不留联系方式。服务器加密保存昵称和自写短笺，删除空间或到期后清理。持有本空间主人入口的人都能读信，填报端和复核端不显示私信。","Use a nickname and leave out contact details. The server encrypts nicknames and custom notes until room deletion or expiry. Anyone with this room’s owner access can read your letters. Staff and reviewer views exclude them.")}</p>
      <button class="primary" data-meet ${state.pals.length>=12?"disabled":""}>${state.pals.length>=12?t("笔友册已满","Pen pal limit reached"):resume?t("打开本章","Open chapter"):t("开始通信","Start writing")} →</button>
      <p class="minor">${t("通信免费。没有真实寄送、领养或自动扣款。","Free to write. No real delivery, adoption or automatic charges.")}</p></div>
      <div><div class="meet-photo"><figure>${portrait(subject())}<figcaption>${name} <span>PAW MAIL</span></figcaption></figure></div>${credits([subject()])}</div></section>`;
  }
  const pairLabel=p=>(p.owner?t("宠物之间的信","Pet to pet"):t("写给我的信","Letters to me"))+" · "+day(p.day)+" · "+t("模拟时间","Demo time");
  const inboxLabel=p=>t("通信","Letters")+(newCount(p)?" · "+newCount(p):"");
  function tabs(p){
    const m=subject();
    return `<div class="pair">${portrait(m,"avatar")}<div><h2>${esc(p.nick)} &amp; ${esc(m.name)}</h2>
    <small data-paltime>${pairLabel(p)}</small></div></div>
    <nav aria-label="${t("笔友与个案","Pen pal and care record")}">${[["letters",inboxLabel(p)],["gift",t("定向资助","Support")],["trail",t("救助进展","Progress")]].map(([key,v])=>`<button data-nav="${key}" ${pressed(screen===key)}>${v}</button>`).join("")}</nav>`;
  }
  function letters(p){
    const l=current(p), name=esc(subject().name);
    const parent=p.letters.find(x=>x.id===replyTo), previous=p.letters.find(x=>x.id===l?.parent);
    const done=ended(p.fund),book=nextBookmark(p);
    const finished=!p.can_schedule||p.offset>=360||p.next_chapter===null,due=p.due!==null&&!finished;
    const limit=p.letters.filter(x=>x.topic!=="month").length>=100;
    return `<section class="columns"><div>
    <div class="panel write"><div class="eyebrow">${p.owner?t("由你代笔","FROM YOUR PET"):t("见字如面","A NOTE FROM YOU")}</div>
    <h3>${t("今天想对 "+name+" 说什么？","A note for "+name)}</h3>
    ${parent?`<div class="quote">↖ ${esc(lines(parent)[0])} <button class="link" data-unlink>${t("取消引用","Unlink")}</button></div>`:""}
    <div class="prompts">${Object.entries(prompts()).map(([k,v])=>`<button data-topic="${k}" ${pressed(k===topic)}>${v}</button>`).join("")}</div>
    ${topic==="note"?`<label>${t("最多 80 字，请勿填写个人信息","Up to 80 characters, no personal details")}<textarea rows="2" maxlength="80" id="note" autocomplete="off" spellcheck="false">${esc(body)}</textarea></label>`:""}
    <button class="primary wide" data-send ${limit?"disabled":""}>${limit?t("已达通信上限","Letter limit reached"):t("寄出问候，收一封回信","Send & get a reply")} →</button>
    <p class="minor">${t("预写的想象故事，不代表真实近况。自写短笺使用通用回信，不分析私信内容。","Fictional, prewritten replies. Custom notes get a general reply without analyzing your message.")}</p></div>
    <section class="panel schedule"><div class="eyebrow">${t("30 天 · 定期回信","30 DAYS · MAIL PREVIEW")}</div>
    <h3>${done?t("个案已结束，定期信已停","Case ended. Scheduled mail stopped."):finished?(p.next_chapter===null?t("已读完全部 12 章","All 12 chapters read"):t("定期回信演示已结束","Scheduled letters have ended")):due?t("下一封在"+day(p.due),"Next letter on "+day(p.due)):t("每 30 天一封信","A letter every 30 days")}</h3>
    <p>${done||finished?t("仍可回看信件，继续写信。","You can still read and reply to letters."):due?t("快进后拆开新信，看看故事如何继续。第 90 天停止新增资助。","Skip ahead and open a new letter to see what happens next. Gifts stop on day 90."):t("先开启定期回信，再快进 30 天收信。定期回信关闭时快进只会改变日期。","Turn on letters, then skip 30 days for the next chapter. With letters off, skipping only changes the date.")}</p>
    ${done||finished?"":`<p class="minor">${t("仅在本空间预览，不寄出、不扣款、不延长空间有效期。","Room preview only. No delivery or charge. The room timer stays the same.")}</p>`}
    ${done||finished?"":`<div class="row"><button data-sub>${due?t("停寄","Turn off"):t("开启定期回信","Turn on letters")}</button>
      ${p.offset<360?`<button class="link" data-forward>${t("快进 30 天","Skip 30 days")} →</button>`:""}</div>`}
    ${advance?`<div class="confirm">${t("只推进这一位笔友的时间，不能撤销。","Only this pen pal’s clock will advance. This cannot be undone.")} ${due?"":t("未开启定期回信，本次不会收到新信。","Letters are off. No new letter will arrive.")}${p.day<90&&p.day+30>=90?" "+t("快进后将停止新增资助。","This skip will close new gifts."):""}<div class="row"><button data-advance>${t("确认快进","Confirm skip")}</button><button data-cancel>${t("取消","Cancel")}</button></div></div>`:""}</section></div>
    <div>${newCount(p)?`<button class="new wide" data-letter="${p.letters.filter(x=>!x.seen).at(-1).id}">${t("拆开一封新信","Open a new letter")} →</button>`:""}
    ${l?`<div class="paper">
      <div class="row spread"><b>${day(l.day)} · ${l.topic==="month"?chapterLabel(l.chapter):t("回信","Reply")}</b><button data-save disabled>${t("保存高清 PNG","Save PNG")} ↓</button></div>
      ${l.message?`<div class="quote">${esc(p.nick)} · ${esc(textOf(l))}${previous?`<button data-letter="${previous.id}" class="link">↖ ${t("上一封","In reply to")} · ${esc(lines(previous)[0])}</button>`:""}</div>`:""}
      ${book?`<div class="storyCode"><span>${t("新空间 → 宠物笔友 → 用书签续读","New room → Pen Pals → Have a story bookmark?")}</span><code data-bookmark>${esc(book)}</code></div>`:""}
      ${stampFor(p.fund)?`<div class="row spread"><button data-stamp ${pressed(stampedHere(p,l))}>${t("照护纪念邮戳","Care stamp")} · ${stampedHere(p,l)?t("已加盖","On"):t("未加盖","Off")}</button>
      <small>${t("含昵称和已复核的模拟照护类别，不含金额和编号。","Includes your nickname and reviewed care category. No amount or order ID.")}</small></div>`:""}
      <canvas id="card" role="img" aria-label="${esc(lines(l).join(" "))}"></canvas>
      <div class="row spread"><button class="primary" data-reply>${t("回这封信","Reply")}</button>
      ${p.fund.options.length?`<button data-nav="gift">${t("自愿支持 ","Support ")}${name} →</button>`:`<button data-nav="trail">${t("查看进展","See progress")}</button>`}</div>
      </div>`:`<div class="paper invite"><figure>${portrait(subject())}<figcaption>${name}<span>PAW MAIL</span></figcaption></figure><p>${t("在这里等一封回信。","Your letters will appear here.")}</p></div>`}
      ${p.letters.length?`<section class="archive"><h3>${t("往来信件","Letter history")} · ${p.letters.length}</h3><div>${p.letters.map(x=>`<button data-letter="${x.id}" ${pressed(l?.id===x.id)}><small>${day(x.day)} · ${x.seen?t("已读","Read"):t("新信","New")}</small>${esc(textOf(x))} →</button>`).join("")}</div></section>`:""}
    </div></section>`;
  }
  function finance(p){
    const f=p.fund, name=esc(subject().name);
    const detail=screen==="trail";
    const status={adopted:t("已领养","Adopted"),closed:t("已结案","Closed"),expired:t("到期","Expired"),open:t("机构照护中","In care")};
    const stage={pending:t("待核对","Pending"),verified:t("已核实","Verified"),void:t("撤销","Voided")};
    const kind={food:t("补充口粮","Food"),care:t("日常护理","Care"),...status};
    const amounts=[[t("待核净额","Pending net"),f.held],[t("可再筹净额","Net cap left"),f.options.length?f.remaining:0],[t("已批准支出","Approved spending"),f.spent],[t("可用余额","Available balance"),f.available]];
    return `<div class="panel totals">
    <div class="row spread"><div class="eyebrow">${t("暖爪之家 · 虚构个案","WARM PAWS · FICTIONAL CASE")}　/　${p.id}</div><span class="tag">${status[f.status]}</span></div>
    <h3>${t("仅用于 "+name+" 的口粮与护理","Food and care for "+name+" only")}</h3>
    <div class="row spread"><span>${t("已核净额","Verified net")} <b>${money(f.net)}</b></span><span>${t("目标","Goal")} ${money(f.goal)}</span></div>
    <progress value="${f.net}" max="${f.goal}" aria-label="${t("已核实净额进度","Verified net toward goal")}"></progress>
    <div class="figures">${amounts.map(([k,v])=>`<div><small>${k}</small><b>${money(v)}</b></div>`).join("")}</div>
    ${f.spent?`<p class="balance">${t("已核实净额减去已批准支出，得到可用余额。","Verified net minus approved spending gives the available balance.")}<b>${money(f.net)} − ${money(f.spent)} = ${money(f.available)}</b></p>`:""}
    <p class="minor">${t("与共用基金分开。待核与已核实的净额均占用额度，支出不会恢复额度。第 90 天停止新增。","Separate from the shared fund. Pending and verified gifts count toward the cap. Spending cannot raise it. Gifts stop on day 90.")}</p></div>
    <section class="columns"><div class="panel">
    ${detail?`<div class="row spread"><h3>${t("已复核的模拟进展","Reviewed updates")}</h3><button data-refresh>${t("刷新","Refresh")} ↻</button></div>
    <p>${t("仅展示本空间内经复核员批准的记录。创作信不代表真实近况。","Only updates approved by the reviewer in this demo appear here. Letters are fictional.")}</p>
    ${stampFor(f)&&current(p)?`<button data-stamped>${t("打开盖有照护邮戳的回信","Open stamped letter")} →</button>`:""}
    ${f.updates.map(u=>`<div class="entry"><small>${day(u.day)}</small><h4>${kind[u.kind]} ${u.amount?money(u.amount):""}</h4></div>`).join("")}
    <div class="entry">${day(0)} · ${t("建立模拟照护个案","Demo case opened")}</div>
    <button class="primary" data-nav="letters">${t("再写一封","Write another letter")} →</button>`:`
    <div class="eyebrow">${t("单次模拟　·　实际扣款 RM 0","ONE TIME　·　RM 0 CHARGED")}</div>
    <h3>${f.options.length?t("自愿支持 ","Support ")+name:t("暂不接受新增资助","Not taking new gifts")}</h3>
    <p>${f.options.length?t("费用假设为每笔 RM 1 加 3%，平台抽成 RM 0。无需支付资料。","Illustrative processing fee of RM 1 plus 3%. No platform share or payment details."):t("可能已满额、暂停或结案。稍后可刷新进展。","The case may be full, paused or closed. Refresh Progress to check.")}</p>
    ${f.options.map(o=>`<button class="offer" data-price="${o.gross}" ${pressed(price?.gross===o.gross)}><b>${money(o.gross)}</b><small>${t("费用","Fee")} ${money(o.fee)} · ${t("净额","Net")} ${money(o.net)}</small></button>`).join("")}
    ${price?`<div class="confirm"><b>${t("为 "+name+" 留下模拟净额 ","Simulated net for "+name+" · ")}${money(price.net)}</b>
    <p>${money(price.gross)} · ${t("内含费用","includes fee")} ${money(price.fee)} · ${t("实际扣款 RM 0，不会自动续捐。","RM 0 charged. No recurring payment.")}</p>
    <div class="row"><button class="primary" data-pledge>${t("确认模拟资助","Confirm simulated gift")}</button><button data-cancel>${t("取消","Cancel")}</button></div></div>`:""}
    <button class="link" data-nav="letters">${t("跳过，继续通信","Skip and keep writing")} →</button>`}
    </div><div><section class="panel" id="orders"><h3>${t("定向模拟订单","Individual gift records")}</h3>
    ${f.orders.length?f.orders.map(o=>`<div class="entry"><div class="row spread"><b>${money(o.gross)} · ${stage[o.status]}</b><small>${day(o.day)}</small></div>
    <p>${t("费用","Fee")} ${money(o.fee)} · ${t("净额","Net")} ${money(o.net)}</p><small>${t("订单","Order")} ${o.id}</small></div>`).join(""):`<p>${t("还没有订单。写信、收信均免费。","No orders yet. Writing and receiving letters is free.")}</p>`}
    ${f.held?`<p class="notice">${t("回到评委入口，依次打开机构填报端、复核端处理定向个案，再回到进展页。切回标签页时会自动核对一次，也可手动刷新。","Switch to the first tab. Choose 02 → Open pet cases, then 03 → Review pet cases. Progress checks once when you return to the tab. You can also press Refresh.")}</p>`:""}
    ${!detail?`<button data-nav="trail">${t("查看救助进展","See progress")} →</button>`:""}
    </section><p class="minor">${t("实际扣款与到账均为 RM 0。所有个案只在本体验空间有效。","RM 0 charged or received. All cases belong to this temporary room.")}</p></div></section>`;
  }
  function paint(){
    if(closed||host.hidden)return;
    const p=pal();
    if(!p&&screen!=="list")screen=id&&catalog[id]?"meet":"list";
    main.innerHTML=top()+(screen==="list"?list():screen==="meet"?meet():tabs(p)+(screen==="letters"?letters(p):screen==="trail"?`<div id="progress64">${finance(p)}</div>`:finance(p))+credits([subject()]));
    const canvas=q("#card");
    if(canvas){
      const l=current(p),save=q("[data-save]");
      drawCard(canvas,{...subject(),photo:photo(id),lang,stamp:stampedHere(p,l)||"",to:p.nick,lines:lines(l),issue:p.letters.length-p.letters.indexOf(l),bookmark:nextBookmark(p)})
        .then(ok=>{if(ok)save.disabled=false})
        .catch(()=>{if(canvas.isConnected){canvas.replaceWith(document.createTextNode(lines(l).join(" ")));notify(t("信卡生成失败，请刷新信箱。","Unable to draw this card. Refresh the mailbox."))}});
    }
  }
  async function click(d){
    const p=pal();
    if("lang" in d){studio.querySelector('[data-act="lang"]')?.click();return}
    if("list" in d){await sync();body=nick="";resume=null;id="";navigate("list");return}
    if("resume" in d){checkBookmark();return}
    if(d.species){species=d.species;batch=0;paint();return}
    if("surprise" in d&&screen==="list"&&state.pals.length<12){
      const candidates=availablePals();
      if(candidates.length)select(candidates[Math.floor(Math.random()*candidates.length)]);
      return;
    }
    if("next" in d){batch=(batch+1)%10;paint();return}
    if(d.pick){select(d.pick);return}
    if(d.to&&!resume){owner=d.to==="pet";nick="";paint();return}
    if("meet" in d){
      const data={owner,nick:nick.trim()||(owner?t("小伙伴","Little friend"):t("朋友","Friend"))};
      const returning=!!resume;
      if(returning)data.chapter=resume.chapter;
      await change(returning?"resume":"meet",data);
      resume=null;
      navigate("letters");
      if(returning)q(".paper")?.scrollIntoView({block:"center"});
      return;
    }
    if(d.nav||"refresh" in d){await sync();navigate(d.nav||screen,!!d.nav);return}
    if(d.topic){topic=d.topic;paint();return}
    if("unlink" in d){replyTo=null;paint();return}
    if("reply" in d){
      replyTo=current(p).id;topic="note";paint();
      q(".write").scrollIntoView({block:"center"});return;
    }
    if("send" in d){
      if(topic==="note"&&!body.trim())return notify(t("先写几句话。","Write a note first."));
      await change("send",{topic,message:topic==="note"?body.trim():"",parent:replyTo});
      chosen=replyTo=null;body="";topic="seat";paint();
      q(".paper")?.scrollIntoView({block:"center"});return;
    }
    if(d.letter){
      const seq=Number(d.letter);
      if(!p.letters.find(x=>x.id===seq).seen)await change("open",{id:seq});
      chosen=seq;paint();q(".paper").scrollIntoView({block:"center"});return;
    }
    if("stamp" in d||"stamped" in d){
      const l=current(p);
      if(!l||!stampFor(p.fund))return;
      stamped="stamp" in d&&stampedHere(p,l)?null:{pet:p.id,issue:l.id};
      if("stamped" in d)navigate("letters",false);
      else paint();
      q(".paper")?.scrollIntoView({block:"center"});return;
    }
    if("save" in d){
      const a=document.createElement("a");a.href=q("#card").toDataURL("image/png");
      a.download="PawTwin-"+subject().name+"-"+current(p).id+(stampedHere(p,current(p))?"-care":"")+".png";a.click();return;
    }
    if("sub" in d){
      advance=false;
      await change("schedule",{enabled:p.due===null});
      paint();
      notify(pal().due===null?t("定期回信已关闭。","Letters turned off."):t("已开启。快进 30 天试收下一封。","Letters on. Skip 30 days to read the next one."));
      return;
    }
    if("forward" in d){advance=true;paint();q(".confirm").scrollIntoView({block:"nearest"});return}
    if("advance" in d){
      await change("advance");advance=false;paint();
      q(".new")?.scrollIntoView({block:"center"});return;
    }
    if(d.price){
      price=p.fund.options.find(x=>x.gross===Number(d.price));paint();
      q(".confirm").scrollIntoView({block:"nearest"});return;
    }
    if("cancel" in d){price=null;advance=false;paint();return}
    if("pledge" in d){
      await change("pledge",{gross:price.gross});price=null;paint();
      q("#orders").scrollIntoView({block:"center"});
      notify(t("已提交定向模拟订单。实际扣款 RM 0。","Individual gift recorded. RM 0 charged."));return;
    }
  }
  main.addEventListener("click",e=>{
    const b=e.target.closest("button");
    if(b)run(()=>click(b.dataset),b,e.detail===0);
  });
  main.addEventListener("keydown",e=>{
    if(e.target.id==="bookmarkCode"&&e.key==="Enter"&&!e.isComposing){
      e.preventDefault();q("[data-resume]").click();
    }
  });
  main.addEventListener("input",e=>{
    if(e.target.id==="bookmarkCode"){
      e.target.removeAttribute("aria-invalid");q("#resumeError").hidden=true;
    }
    if(e.target.id==="nick")nick=e.target.value;
    if(e.target.id==="note")body=e.target.value;
  });
  return {language,close(){
    document.removeEventListener("visibilitychange",visibility);
    abandonRead();
    closed=true;stamped=null;clearTimeout(timer);main.replaceChildren();flash.replaceChildren();
    state={pals:[]};nick=body=id="";button.onclick=null;catalog=null;host.hidden=true;
  }};
}
