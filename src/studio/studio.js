// This module exchanges short-lived studio actions with the active owner session.
import {framing} from "/framing.js";
const icons = {
  lens:'<circle cx="10" cy="10" r="7"/><path d="m16 16 6 6M7 10h6m-3-3v6"/>',
  globe:'<circle cx="12" cy="12" r="9"/><ellipse cx="12" cy="12" rx="4" ry="9"/><path d="M3 12h18"/>',
  help:'<circle cx="12" cy="12" r="9"/><path d="M9 9a3 3 0 1 1 5 2.2c-1 .8-2 1.1-2 2.5m0 3h.01"/>',
  paw:'<g fill="currentColor" stroke="none"><ellipse cx="4" cy="9" rx="2.4" ry="3.5" transform="rotate(-18 4 9)"/><ellipse cx="9.3" cy="5.5" rx="2.45" ry="3.5"/><ellipse cx="15.2" cy="5.5" rx="2.45" ry="3.5"/><ellipse cx="20" cy="9" rx="2.4" ry="3.5" transform="rotate(18 20 9)"/><path d="M12 10c-3 0-8 6-8 8.4C4 21 6 22.7 9 21.6c2-.8 4-.8 6 0 3 1.1 5-.6 5-3.2C20 16 15 10 12 10z"/></g>',
  heart:'<path d="M20 5.4c-2.4-2.4-6.1-2-8 1-1.9-3-5.6-3.4-8-1C.5 9 3.3 13.3 6.1 16L12 21l5.9-5C20.7 13.3 23.5 9 20 5.4z"/>',
  upload:'<path d="M12 16V3M6.5 8.5 12 3l5.5 5.5M4 15v4a2 2 0 0 0 2 2h12a2 2 0 0 0 2-2v-4"/>',
  next:'<path d="M4 12h16m-7-7 7 7-7 7"/>',
  back:'<path d="M20 12H4m7-7-7 7 7 7"/>',
  clear:'<path d="m6 6 12 12M6 18 18 6"/>',
  crop:'<path d="M6 3v13q0 2 2 2h13M3 6h13q2 0 2 2v13"/>',
  cat:'<path d="M3 11 4 3l5 3h6l5-3 1 8c2 13-20 13-18 0z"/><path d="M8 12h.1M16 12h.1M11 15h2l-1 1z"/>',
  dog:'<path d="M6 5c4-1 8-1 12 0l4 5c1 3-2 4-4 3v3c0 6-12 6-12 0v-3c-2 1-5 0-4-3l4-5zM7 5l-1 8m11-8 1 8M10 11h.1m4 0h.1M11 15h2l-1 1z"/>',
  download:'<path d="M12 3v13m-5-5 5 5 5-5M4 16v3q0 2 2 2h12q2 0 2-2v-3"/>',
  shield:'<path d="m12 2 8 3v6c0 4-3 8-8 11-5-3-8-7-8-11V5zM9 12l2 2 4-4"/>',
  done:'<path d="m4 12 5 5L20 6"/>',
  refresh:'<path d="M20 6v6h-6M4 17a9 9 0 1 0-.5-8"/>',
  mail:'<rect x="2" y="5" width="20" height="14" rx="2"/><path d="m3 6 9 7 9-7"/>'
};
const icon = (key, size=19) => `<svg aria-hidden="true" width="${size}" height="${size}" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${icons[key]}</svg>`;
const esc = value => String(value).replace(/[&<>"']/g, c => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[c]));
const btn = (action, label, cls="primary", attrs="") => `<button type="button" class="${cls}" data-act="${action}" ${attrs}>${label}</button>`;
const sparkle = `<svg viewBox="0 0 28 28" aria-hidden="true"><path d="M14 0C15 10 18 13 28 14C18 15 15 18 14 28C13 18 10 15 0 14C10 13 13 10 14 0Z" fill="currentColor"/></svg>`;
const photoArt = (s) => `<div class="flatlay" aria-hidden="true">
  <svg class="trail" viewBox="0 0 490 260" fill="none"><path d="M8 171C-5 101 33 90 58 89C107 87 76 136 49 131C11 124 14 69 63 42C133 4 254 205 383 124C448 83 435 18 395 38C348 62 410 91 470 14" stroke="#91ac94" stroke-width="2.3" stroke-linecap="round" stroke-dasharray="6 8"/><path d="M434 14 483 4 464 46 458 26Z" fill="#e36b44" stroke-linejoin="round"/><path d="M458 26 483 4l-29 17" fill="#ffe0bd"/></svg>
  <div class="print ginger"><i></i><img src="${s.cat}" alt=""><span>Milo</span></div>
  <div class="print tabby"><i></i><img src="${s.cat_2}" alt=""><span>Mochi</span></div>
  <b class="star s1">${sparkle}</b><b class="star s2">${sparkle}</b><b class="star s3">${sparkle}</b>
  <div class="love">${icon("heart",34)}</div></div>`;

// The source stays in the browser. Inspect dimensions before decoding a large image.
const wireEdge = 1920, wireBytes = 15*1024*1024;
function sourceType(buffer) {
  const v = new DataView(buffer);
  const checkSize = (w,h) => {
    if (w*h > 32000000 || Math.min(w,h) < 64 || Math.max(w,h) > 6*Math.min(w,h))
      throw new Error("dimensions");
  };
  if (v.getUint32(0)===0x89504e47 && v.getUint32(4)===0x0d0a1a0a &&
      v.getUint32(8)===13 && v.getUint32(12)===0x49484452) {
    checkSize(v.getUint32(16),v.getUint32(20));
    // An animated PNG has an acTL chunk before the first IDAT.
    for (let i=33; i+12<=v.byteLength; i+=12+v.getUint32(i)) {
      const tag = v.getUint32(i+4);
      if (tag===0x6163544c) throw new Error("animated");
      if (tag===0x49444154) return "image/png";
    }
  } else if (v.getUint16(0)===0xffd8) {
    // Read JPEG segment lengths until the frame header, skipping EXIF and comments.
    let i=2;
    while (i<v.byteLength && v.getUint8(i)===0xff) {
      while (v.getUint8(i)===0xff) ++i;
      const tag=v.getUint8(i++), length=v.getUint16(i);
      if (length<2 || i+length>v.byteLength || tag===0xda || tag===0xd9) break;
      if (tag>=0xc0 && tag<=0xcf && ![0xc4,0xc8,0xcc].includes(tag) && length>=8) {
        checkSize(v.getUint16(i+5),v.getUint16(i+3));
        return "image/jpeg";
      }
      i+=length;
    }
  }
  throw new Error("format");
}

// Decode and redraw on this device. The worker avoids main-thread idle scheduling.
async function drawPhoto(input, detached, signal) {
  const image=await createImageBitmap(input,{imageOrientation:"from-image"});
  let canvas;
  try {
    if(signal?.aborted) throw new Error("closed");
    const scale=Math.min(1,wireEdge/Math.max(image.width,image.height));
    const width=Math.round(image.width*scale), height=Math.round(image.height*scale);
    canvas=detached?new OffscreenCanvas(width,height):document.createElement("canvas");
    if(!detached){canvas.width=width;canvas.height=height}
    const ctx=canvas.getContext("2d",{alpha:false});
    if(!ctx) throw new Error("context");
    ctx.fillStyle="#ffffff";
    ctx.fillRect(0,0,width,height);
    ctx.imageSmoothingQuality="high";
    ctx.drawImage(image,0,0,width,height);
    // Both routes encode freshly drawn pixels. Never send the input file.
    if(!detached) return canvas.toDataURL("image/png");
    const png=await canvas.convertToBlob({type:"image/png"});
    if(!png || png.type!=="image/png" || !png.size || png.size>wireBytes) throw new Error("encode");
    return new FileReaderSync().readAsDataURL(png);
  } finally {
    image.close();
    if(canvas){canvas.width=0;canvas.height=0}
  }
}

// The owner view and its single-use worker load the same static module.
if(typeof DedicatedWorkerGlobalScope!=="undefined" && self instanceof DedicatedWorkerGlobalScope){
  self.onmessage=async event=>{
    try { self.postMessage(await drawPhoto(event.data,true)) }
    catch { self.postMessage(null) }
  };
}

function backgroundPhoto(input,signal) {
  if(signal.aborted || typeof Worker!=="function" || typeof OffscreenCanvas!=="function" ||
     typeof OffscreenCanvas.prototype.convertToBlob!=="function") return null;
  return new Promise(resolve=>{
    let worker,timeout,done=false;
    function finish(data){
      if(done) return;
      done=true;
      clearTimeout(timeout);
      signal.removeEventListener("abort",abort);
      worker?.terminate();
      resolve(data);
    }
    const abort=()=>finish(null);
    try {
      worker=new Worker("/studio.js",{type:"module",credentials:"omit",name:"pawtwin-photo"});
      signal.addEventListener("abort",abort,{once:true});
      worker.onmessage=e=>finish(e.data);
      worker.onmessageerror=abort;
      worker.onerror=e=>{e.preventDefault();abort()};
      // A blocked or stalled worker falls back to one bounded main-thread redraw.
      timeout=setTimeout(abort,1800);
      worker.postMessage(input);
    } catch {abort()}
  });
}

async function preparePhoto(file,signal) {
  if (!file.size) throw new Error("empty");
  if (file.size>20*1024*1024) throw new Error("bytes");
  if (!/\.(jpe?g|png)$/i.test(file.name)) throw new Error("format");
  const buffer=await file.arrayBuffer(), type=sourceType(buffer);
  if(signal.aborted) throw new Error("closed");
  const input=new Blob([buffer],{type});
  let result=await backgroundPhoto(input,signal);
  if(signal.aborted) throw new Error("closed");
  if(!result) result=await drawPhoto(input,false,signal);
  const prefix="data:image/png;base64,";
  if(typeof result!=="string" || !result.startsWith(prefix)) throw new Error("encode");
  const photo=result.slice(prefix.length);
  if(!photo.startsWith("iVBORw0KGgo") || photo.length%4!==0 || photo.length>4*Math.ceil(wireBytes/3))
    throw new Error("encode");
  return photo;
}

// Only the three original candidates were probed. Compare their scores in micro-units.
export function needsUpscale([x,y,r,b]){
  return Math.min(r-x,b-y)<256;
}

// A difference below 0.001 is shown as close, the same guard as the largest tile drop.
export function shortlistLead(items, tile=null) {
  if(items.length!==3||!(tile===null||Number.isInteger(tile)&&tile>=0&&tile<4))return null;
  const scores=items.map(({score,drops},i)=>({
    i, value:Math.round(score*1e6)-(tile===null?0:Math.round(drops[tile]*1e6))
  }));
  if(!scores.every(s=>Number.isSafeInteger(s.value)))return null;
  scores.sort((a,b)=>b.value-a.value);
  const gap=scores[0].value-scores[1].value;
  return {index:gap<1000?null:scores[0].i, gap:gap/1e6};
}

export default function mount({data:d, parentElement, setTriggerValue}) {
  const root = parentElement.querySelector("#pawtwin");
  if (!root || !d) return;
  if (root._clean) root._clean();
  const $ = s => root.querySelector(s);
  let en=d.lang==="en", busy=false, timer, preparation, species=d.species, crop=d.crop, amount=0, draft=d.name||"";
  let focus=d.focus || null, guide=Boolean(focus);
  // Reconciliation may return the previous card when the write never arrived.
  if(d.stage==="card" && !d.error && root._pending45 && d.printRevision===root._pending45.previous) {
    d={...d,error:"not_applied"};
  }
  const retryDraft=d.stage==="card" && d.error && root._pending45;
  if(retryDraft) draft=retryDraft.name;
  let noteDraft=retryDraft?retryDraft.message:(d.message||""), areaIndex;
  delete root._pending45;
  if(!d.evidence?.items) delete root.dataset.twin;
  let participate=d.participate, countdown, coolingTimer, disposed=false;
  if(root.dataset.revision===String(d.revision)){
    amount=Number(root.dataset.amount||0);
    en=root.lang==="en";
  } else {
    if(d.stage==="support" && d.status==="ready" && (d.retry>0 || d.surveyed || d.error.startsWith("survey"))){
      amount=Number(root.dataset.amount||0);
    } else delete root.dataset.amount;
    root.dataset.coolUntil=String(Date.now()+1000*(d.cooldown||0));
    root.dataset.waitUntil=String(Date.now()+1000*d.retry);
    root.dataset.revision=String(d.revision);
  }
  const t = (zh, english) => en ? english : zh;
  const steps = {home:1,edit:1,waiting:2,matches:2,card:3,support:4};
  const step = steps[d.stage];
  const method = () => d.method==="hsv" ? t("HSV 颜色模式","HSV · Colors") : "DINOv2";
  // Revoke the full-resolution JPEG as soon as the card view is replaced.
  const downloadUrl = d.card ? URL.createObjectURL(new Blob([
    Uint8Array.from(atob(d.card.split(",")[1]),c=>c.charCodeAt(0))
  ],{type:"image/jpeg"})) : "";
  const back = (a,text) => btn(a,icon("back",17)+text,"quiet");
  const next = (a,text,style="primary",attrs="") => btn(a,text+icon("next",19),style,attrs);
  const file = '<input type="file" id="photo" hidden accept=".jpg,.jpeg,.png,image/png,image/jpeg">';
  const reset = () => btn("reset",icon("refresh",16)+t("重新开始","Start over"),"quiet");
  const note = () => `<p class="micro">${icon("shield",16)}${t("浏览器先移除原图元数据，再将副本发送给应用处理。照片不用于训练。","Your browser removes source metadata and sends a copy to the app. Photos are never used for training.")}</p>`;
  function send(type, fields={}) {
    if (busy) return;
    busy = true;
    clearTimeout(timer);
    root.dataset.busy="1";
    if(type!=="poll")root._keyboard=root.getRootNode().activeElement?.matches(":focus-visible");
    root.setAttribute("aria-busy","true");
    if(type==="explain") {
      root.dataset.lens="1";
      $(".busy").lastChild.textContent=t("正在比较相似线索…","Comparing visual clues…");
    }
    if(type==="style"||type==="pick"){
      $(".busy").lastChild.textContent=t("正在制作高清作品…","Preparing your artwork…");
      if(type==="style"){
        root._pending45={...fields,previous:d.printRevision};
        $("#download").removeAttribute("href");
        for(const el of root.querySelectorAll(".atelier input")) el.disabled=true;
      }
    }
    if(type==="receive") fields.participate=participate;
    setTriggerValue("action",{type, revision:d.revision, lang:en?"en":"zh", ...fields});
  }
  function header() {
    const labels=en?["Photo","Twins","Studio","Support"]:["选照片","找伙伴","做纪念","模拟资助"];
    return `<header><div class="brand">${icon("paw",34)}PawTwin</div>
      <ol aria-label="${t("体验步骤","Progress")}">${labels.map((label,i)=>`<li class="${step===i+1?'active':step>i+1?'passed':''}" ${step===i+1?'aria-current="step"':''}><b>${step>i+1?icon("done",16):i+1}</b>${label}</li>`).join("")}</ol>
      <nav>${btn("lang",icon("globe",17)+(en?"中文":"EN"),"quiet")}${btn("help",icon("help",19)+t("帮助","Help"),"quiet")}</nav></header>`;
  }
  function photoCredits() {
    if (!d.credits?.length) return "";
    const link = (url, label) => `<a href="${esc(url)}" target="_blank" rel="noopener noreferrer" referrerpolicy="no-referrer">${esc(label)}</a>`;
    return `<details class="photoCredits"><summary>${t("照片来源与许可","Photo credits and licenses")} · ${d.credits.length}</summary>
      <small>${t("真实照片来自 Wikimedia Commons，名字是演示昵称。照片已调整方向与尺寸，可能经过裁剪与拼版。作者未为本项目背书。分享请保留署名。","Real photos from Wikimedia Commons with illustrative names. Images are reoriented, resized and may be cropped or composed. No endorsement implied. Keep credits when sharing.")}</small>
      <ol>${d.credits.map(c=>`<li>${link(c.url,c.title)} · ${esc(c.attribution)} · ${link(c.license_url,c.license)}</li>`).join("")}</ol></details>`;
  }
  function home() {
    const tags = {cat:"Milo",dog:"Sunny",cat_2:"Mochi",dog_2:"Pip"};
    const keys = Object.keys(tags).filter(k=>d.samples[k]);
    return `<section class="intro">
      <div class="story">
        <div class="postline"><span></span> PAWTWIN STUDIO ${sparkle}</div>
        <h1>${t("给它找个<br><em>双胞胎</em>朋友。","Find your pet’s<br> <em>look-alike.</em>")}</h1>
        <p>${t("用示例猫 Milo 找分身，或上传照片。","Try Milo the cat or use your own photo.")}</p>
        ${btn("write48",icon("mail",19)+t("没有宠物？直接选笔友","No pet? Choose a pen pal"),"outline invite48")}
        ${d.samples.cat&&d.samples.cat_2 ? photoArt(d.samples) : ""}
      </div>
      <div class="sheet entry">
        <h2>${t("从一张照片开始","Start with a photo")}</h2>
        ${keys.length ? `<div class="samples">${keys.map(k=>btn("sample",`<img src="${d.samples[k]}" alt="">${tags[k]}`,"sample",`data-key="${k}" aria-label="${t("使用示例","Try")} ${tags[k]}"`)).join("")}</div>
        <div class="sampleTitle">${t("或上传自己的照片","Or use your photo")}</div>` : ""}
        <p>${t("请使用已授权的单宠照，避开人脸、地址和身份牌。高清制图的恢复副本由服务器临时加密保存，详见帮助。","Use a photo you have rights to. Avoid faces, addresses and ID tags. The server temporarily saves an encrypted copy for HD recovery. See Help.")}</p>
        ${note()}
        ${file}<button class="drop" type="button" data-act="browse">
          <span class="uploadmark">${icon("upload",30)}</span>
          <strong>${t("拖放照片到这里","Drop a photo here")}</strong>
          <span class="size">JPG / PNG · ${t("最大 20 MiB · 3200 万像素","Up to 20 MiB · 32 MP")}</span>
          <span class="primary">${t("选择照片","Choose photo")} ${icon("next")}</span>
        </button>

        ${photoCredits()}
        ${d.study?`<div class="studyInfo">${d.study_done?t("本次试用已结束，继续体验不再计入试用统计。","The study round is over. Additional rounds are excluded."):t("独立试用 · 随机展示一种资助说明，仅首轮计入试用。","Pilot · One support message is assigned at random. Only your first round is eligible.")}</div>`:""}
        ${d.study_done?"":`<label class="opt"><input id="participate" type="checkbox" ${participate?"checked":""}>${t("自愿匿名统计步骤、耗时区间、冷却和异常信号","Opt in to step, timing, cooldown and safety counts")}</label>`}
      </div></section>`;
  }
  function frame(kind="frame") {
    const image=`<img src="${d.photo}" draggable="false" alt="${t("本次照片","Your photo")}">`;
    if(kind==="avatar") return `<div class="avatar">${image}</div>`;
    return btn("aim",image+'<span class="cut"></span><span class="modelField" hidden></span>',
        "frame",`aria-describedby="framingHint sizeTip" aria-label="${t("点选宠物位置，也可用方向键移动方框，按 Escape 恢复","Place a square around your pet. Arrow keys move it. Escape resets.")}"`);
  }
  function drawFrame() {
    const [w,h]=d.frameSize;
    $(".frame").style.setProperty("--ratio",w/h);
    const boxes=framing(w,h,crop,focus);
    function place(selector,[x,y,r,b]){
      $(selector).style.inset=`${100*y/h}% ${100*(1-r/w)}% ${100*(1-b/h)}% ${100*x/w}%`;
    }
    place(".cut",boxes.print);
    place(".modelField",boxes.model);
    $(".modelField").hidden=!guide;
    $("#guide").setAttribute("aria-pressed",String(guide));
    $("#guide").textContent=guide?t("隐藏模型视野","Hide model view"):t("查看模型视野","Show model view");
    $("#unframe").hidden=!focus&&!crop;
    $("#crop").value=String(crop);
    $("#cutvalue").textContent=crop+"%";
    $("#cropLabel").textContent=focus?t("放大选区","Zoom into square"):t("居中裁剪","Center crop");
    $("#framingHint").textContent=guide
      ? t("虚线内是作品取景。金框标出 DINOv2 比较区域，HSV 另取中心 80%。",
          "The outer frame goes on your print. Gold marks the DINOv2 view. HSV uses the middle 80% of each side.")
      : t("点照片选中宠物，或保留原构图。","Tap your pet to frame a square, or keep the original composition.");
    const [l,top,r,b]=boxes.print;
    const tip=$("#sizeTip");
    tip.hidden=!needsUpscale(boxes.print);
    tip.textContent=tip.hidden?"":t(
      `当前取景为 ${r-l} × ${b-top} 像素。DINOv2 需要放大画面。可减少裁剪、换用原图，或继续查找。`,
      `This frame is ${r-l} × ${b-top} px. DINOv2 will enlarge it. Try a wider crop or the original photo, or continue.`);
    const pos=Math.round((l+r)*50/w)+"%, "+Math.round((top+b)*50/h)+"%";
    $("#framePosition").textContent=focus?t("取景中心 "+pos,"Frame center "+pos):"";
  }
  function aim(position) {
    focus=position;
    guide=Boolean(position);
    if(!focus)crop=0;
    drawFrame();
  }
  function searchControls() {
    if(d.model==="gallery_error" || d.error==="gallery"){
      return `<div class="notice" role="alert">${t("图库或授权记录未通过校验。DINOv2 和 HSV 使用同一图库，两种检索都已暂停。请稍后手动重试。","The gallery or its license records failed verification. DINOv2 and HSV use the same gallery, so both searches are paused. Please try again later.")}</div>
        <div class="stack">${next("retry",t("重新校验图库并检索","Recheck gallery and search"),"primary find",species?"":"disabled")}</div>`;
    }
    const unavailable = d.model==="model_error" || d.error==="model";
    return `${unavailable?`<div class="notice">${t("视觉模型暂不可用。可以改用 HSV，仅按画面里的颜色查找，背景也可能影响结果。","The visual model is unavailable. HSV compares colors only, including background colors.")}</div>`:""}
        <div class="stack">${next(unavailable?"hsv":"search",unavailable?t("改用 HSV 颜色检索","Use HSV colors"):t("寻找相似伙伴","Find my twins"),"primary find",species?"":"disabled")}
        ${unavailable?btn("retry",t("重试 DINOv2","Retry DINOv2"),"quiet find",species?"":"disabled"):
           `<details><summary>${t("检索方式","Search options")} · DINOv2</summary><p>${t("默认比较整体外观。想只比较颜色？可选择 HSV，背景色也会影响结果。","DINOv2 compares visual appearance. HSV compares colors only and may pick up the background.")}</p>${btn("hsv",t("仅按颜色找 · HSV","Compare colors only · HSV"),"outline find",species?"":"disabled")}</details>`}</div>`;
  }
  function edit() {
    const option = k=>btn("species",icon(k,23)+(k==="cat"?t("猫咪","Cat"):t("狗狗","Dog")),"toggle",`data-id="${k}" aria-pressed="${species===k}"`);
    return `<div class="toolbar">${back("reset",t("重选照片","Start over"))}</div>
      <section class="duo">
      <div class="photoBox">${frame()}${file}
        <div class="frameTools">
          ${btn("guide","","quiet",'id="guide" aria-pressed="false"')}
          ${btn("unframe",t("恢复原图","Reset framing"),"quiet",'id="unframe" hidden')}
        </div>
        <small id="framingHint"></small>
        <small id="sizeTip" role="status" hidden></small>
        <span id="framePosition" class="srFrame" role="status"></span>
        <div class="spaced"><span>${d.source==="upload"?t("已上传","Your upload"):t("图库示例","Sample photo")}</span>${btn("browse",icon("refresh",16)+t("换张照片","Replace photo"),"quiet")}</div>
        ${photoCredits()}
      </div>
      <div class="editor">
        <h1>${t("让主角入镜","Frame your pet")}</h1>
        <p>${t("确认物种。如果脸偏在一旁，点照片里的脸，用滑块调整大小。","Choose the species. If the face is off center, tap it in the photo and adjust the slider.")}</p>
        <h3>${t("照片里是哪一位？","Who’s in the photo?")}</h3>
        <div class="buttons">${option("cat")}${option("dog")}</div>
        <div class="spaced"><label for="crop">${icon("crop",17)} <span id="cropLabel"></span></label><output id="cutvalue" for="crop">${crop}%</output></div>
        <input id="crop" type="range" min="0" max="30" value="${crop}" step="1">
        <small>${t("滑块设定每边裁去的比例。只在你选的物种中检索。","The slider trims each edge. You choose the species.")}</small>
        ${searchControls()}
      </div></section>`;
  }
  function waiting() {
    return `<div class="waiting sheet"><div class="spin">${icon("paw",37)}</div>
      <h2>${t("正在准备相似伙伴","Getting your twins ready")}</h2>
      <p>${t("正在加载 DINOv2 并核对应用图库，准备好后会自动继续。也可以先用 HSV 比较毛色。","Loading DINOv2 and checking the gallery. We’ll continue automatically. HSV color matching is also available.")}</p>
      <div class="stack">${btn("hsv",t("先用 HSV 仅比较毛色","Use HSV colors instead"),"outline")}${back("edit",t("返回调整","Adjust photo"))}</div></div>`;
  }

  function leadComparison(items,tile) {
    const row=(title,leader)=>{
      const name=leader.index===null?t("很接近","Too close"):esc(d.choices[leader.index].name);
      const margin=leader.index===null?"&lt;0.001":leader.gap.toFixed(3);
      return `<div><span>${title}</span><b>${name}</b><span>${t("差","Gap")} ${margin}</span></div>`;
    };
    const before=shortlistLead(items), after=shortlistLead(items,tile);
    if(!before||!after)return "";
    return `<div class="shortlist64">
      <b>${t("只看原三位，谁领先？","Who leads among these three?")}</b>
      ${row(t("原图","Original"),before)}${row(t("遮挡后","Masked"),after)}
      <small>${t("差值取前两名的分数之差。未重排完整图库。","Gap between the top two scores. Other pets were not rescored.")}</small>
    </div>`;
  }

  function lens() {
    const e=d.evidence;
    const ai=d.method==="dinov2";
    const title=ai?t("AI 从哪里看出相似？","What made them a match?"):t("它们有哪些相似的颜色？","Which colors do they share?");
    if(!e?.items) return `<div class="discover">${btn("explain",icon("lens",21)+title+icon("next",17),"outline")}</div>`;
    const index=Number(root.dataset.twin||0), match=d.choices[index], item=e.items[index];
    const locations=en?["top left","top right","bottom left","bottom right"]:["左上","右上","左下","右下"];
    const peak=item.strongest;
    const label=match.name;
    const insight=peak===null?t("没有单一区域明显领先。","No single area clearly stood out."):
      t(`遮住${locations[peak]}区域后，和 ${label} 的相似度下降最多。`,`Covering the ${locations[peak]} lowered the match with ${label} the most.`);
    const area=areaIndex??peak;
    const delta=area===null?0:item.drops[area];
    const palette=item.colors.map(c=>`<span><i style="background:${esc(c.hex)}"></i>${(c.share*100).toFixed(1)}%</span>`).join("");
    return `<div class="lens" tabindex="-1">
      <div class="lensHead"><h2>${title}</h2><div class="tabs">${d.choices.map((c,i)=>btn("inspect",esc(c.name),"toggle",`data-id="${i}" aria-pressed="${i===index}"`)).join("")}</div></div>
      <div class="lensBody"><div class="visual">
        <div class="gridPhoto ${ai?'':'whole'}"><img src="${e.preview}" alt="${t('模型输入区域','Area used for comparison')}">
        ${ai?item.drops.map((v,i)=>btn("zone",`<span>${v>0?'−':v<0?'+':''}${Math.abs(v).toFixed(3)}</span>`,"region",`data-id="${i}" aria-pressed="${area===i}" aria-label="${locations[i]} ${(-v).toFixed(4)}"`)).join(""):""}</div>
        <img class="partner" src="${match.url}" alt="${esc(label)}">
        <span>${t("参与计算的区域","Compared area")}</span><span>${esc(label)}</span>
      </div><div class="reading" aria-live="polite">
        <div class="kicker">${method()}　·　${t("余弦相似度","Cosine similarity")} ${item.score.toFixed(3)}</div>
        ${ai?`<p class="insight">${esc(insight)}</p>
        <small>${t("点一个方格，查看用模型输入区的均色遮住它时的分数变化。","Choose a tile to see the effect of masking it with the mean color of the model’s input.")}</small>
        ${area===null?"":`<p class="delta">${locations[area]}　${item.score.toFixed(3)} → ${(item.score-delta).toFixed(3)}　${t("变化","Change")} ${delta>0?"−":delta<0?"+":""}${Math.abs(delta).toFixed(3)}</p>${leadComparison(e.items,area)}`}`:""}
        <h3>${ai?t("另看相似颜色 · HSV","Also in common · HSV"):t("相似颜色 · HSV","Colors in common · HSV")}</h3>
        <div class="palette">${palette||t("两张照片未落入相同色组。","No shared color bins.")}</div>
        <small>${t("色块近似表示主要色组，百分比是它们对 HSV 相似度的贡献。","Swatches approximate the leading color groups. Percentages show each group’s share of HSV similarity.")} ${ai?t("颜色分析不参与 DINOv2 排序。","This separate color check does not affect DINOv2 ranking."):""}</small>
        <small>${t("背景也可能影响分数。这里无法辨认具体五官或判断亲缘。","Backgrounds can matter too. These clues cannot identify body parts or kinship.")}</small>
        ${next("pick",t("和 "+esc(label)+" 一起创作","Create with "+esc(label)),"primary",`data-id="${index}"`)}
      </div></div></div>`;
  }
  function matches() {
    const count=d.choices.length;
    return `<div class="toolbar">${back("edit",t("调整照片","Edit photo"))}${reset()}</div>
      <div class="matchTitle"><div><h1>${t("哪一位最像它？","Who looks most alike?")}</h1>
      <p>${t("选一位伙伴一起创作，或比较下方的相似线索。","Choose a twin to create with, or explore the clues below.")} <span class="tag">${method()}</span></p></div>
      <div class="original">${frame("avatar")}${t("原照","Your pet")}</div></div>
      <small>${t("选定伙伴后，服务器会加密保存制图素材和成图，最多可恢复 10 分钟。请保留原标签页。","After you choose a twin, the server encrypts the design inputs and artwork for recovery for up to 10 minutes. Keep this tab open.")}</small>
      <div class="trio" style="--count:${count}">${d.choices.map((c,i)=>btn("pick",`<span class="portrait"><img src="${c.url}" alt=""><b>0${i+1}</b></span>
        <strong>${esc(c.name)}</strong><span class="choose">${t("一起创作","Choose")} ${icon("next",17)}</span>`,"candidate",`data-id="${i}"`)).join("")}</div>
      <div id="clues">${lens()}</div>
      <div class="spaced decision">${btn("reset",icon("refresh",17)+t("都不像，换张照片","None of these · Try another photo"),"quiet")}
      <details><summary>${t("为什么选这几位？","Why these matches?")}</summary>
        <p>${d.method==="hsv"?t("HSV 按颜色相似度排序，背景颜色也会影响结果。","HSV ranks by color. Background colors can affect the results."):t("DINOv2 把照片转换成 384 维向量，在同物种图库中按余弦相似度排序。","DINOv2 turns photos into 384-dimensional vectors, then ranks same-species matches by cosine similarity.")}</p>
        <p>${d.choices.map(c=>esc(c.name)+" "+c.score.toFixed(3)).join(" · ")}</p>
        <small>${t("分数只用于排序，不能表示匹配概率。","These scores rank images. They aren’t probabilities.")}</small>
      </details></div>${photoCredits()}`;
  }
  const formats=()=>[["postcard",t("明信片","Postcard")],["poster",t("纪念海报","Poster")],["wallpaper",t("手机壁纸","Wallpaper")]];
  const lines=()=>en?["Home is wherever you are.","The day we found each other.","Always a part of me."]:["有你在的地方，就是家。","纪念我们相遇的那一天。","想念你的时候，就看看这张照片。"];
  function postcard() {
    const themes=[["forest",t("常青森林","Evergreen")],["peach",t("蜜桃花开","Peach bloom")],["night",t("月下星光","Moonlight")]];
    const supported=d.status==="confirmed", pending=d.status==="pending";
    const select=(values,act,current)=>values.map(([key,label])=>btn(act,`<i class="${key}"></i>${label}`,"toggle",`data-id="${key}" aria-pressed="${current===key}"`)).join("");
    return `<div class="personal atelier">
      <div class="kicker">${icon("mail",18)} ${t("双宠纪念工坊","The keepsake studio")}</div>
      <h1>${esc(d.name||t("你","You"))} &amp; <em>${esc(d.twin)}</em></h1>
      <div class="themes formats" role="group" aria-label="${t('选择作品','Format')}">${select(formats(),"kind",d.kind)}</div>
      <div class="themes inks" role="group" aria-label="${t('色彩主题','Palette')}">${select(themes,"theme",d.theme)}</div>
      <label for="pet">${t("宠物昵称","Pet name")} <small>${t("选填 · 最多 16 字","Optional · 16 max")}</small></label>
      <input id="pet" autocomplete="off" value="${esc(draft)}" placeholder="${t("你","You")}" maxlength="${d.limit}" spellcheck="false">
      <label for="dedication">${t("写给它的一句话","A note for your pet")} <small id="letters"></small></label>
      <input type="text" id="dedication" autocomplete="off" spellcheck="false" value="${esc(noteDraft)}" maxlength="${d.messageLimit}" placeholder="${esc(d.defaultMessage)}">
      <div class="greetings">${[t("陪伴","Home"),t("相遇","First hello"),t("想念","In memory")].map((x,i)=>btn("line",x,"chip",`data-id="${i}" title="${esc(lines()[i])}"`)).join("")}</div>
      <div class="apply"><small id="hint"></small>${btn("style",t("更新作品","Apply edits"),"outline","disabled")}</div>
      <div class="invitation">
        <h3>${icon("heart",20)}${t("为救助站一起添粮","Food for the whole shelter")}</h3>
        <p>${t("作品免费下载。可自愿模拟为救助站的猫狗添粮，RM 10 起，实际扣款 RM 0。","All designs are free. Try a simulated gift from RM 10 to a shared shelter food fund. RM 0 charged.")}</p>
        ${cooling()}
        ${next("support",supported?t("查看模拟记录","View simulation"):pending?t("查看待确认订单","Review order"):t("体验共用粮食基金","Try shared food fund"),"outline")}
        ${d.status==="ready"?btn("skip",t("跳过资助","Skip support"),"quiet"):""}
      </div></div>`;
  }
  function feedbackLink(){
    if(!d.survey_allowed) return "";
    if(d.surveyed) return `<div class="surveyThanks feedbackLink">
      <span role="status">${t("匿名反馈已提交","Feedback submitted")}</span>
      ${btn("answers",t("查看答案解释","Review answers"),"quiet")}</div>`;
    return `<div class="feedbackLink">${btn("feedback",icon("mail",17)+t("体验问卷 · 选填","Optional feedback"),"quiet")}</div>`;
  }
  function explanations(){
    const grade={
      correct:t("答对了","Correct"), wrong:t("再看一下","Let's review"), unsure:t("你选了不确定","You were unsure")
    };
    const row=(key,title,detail)=>`<section class="answerRow">
      <h3>${title}<span class="${d.feedback[key]==="correct"?"right":"review"}">${grade[d.feedback[key]]}</span></h3>
      <p>${detail}</p></section>`;
    const sample=d.funds["20"];
    const fee=rm(sample.fee_sen), net=rm(sample.net_sen);
    return `<dialog class="survey reviewSheet" aria-labelledby="reviewTitle">
      ${btn("later",icon("clear"),"quiet close",'aria-label="'+t("关闭解释","Close explanations")+'"')}
      <div class="kicker">${icon("done",17)}${t("匿名反馈已提交","Feedback submitted")}</div>
      <h2 id="reviewTitle" tabindex="-1">${t("谢谢你，来看看答案","Thank you for your feedback")}</h2>
      ${row("charge",t("实际扣款","Actual charge")+" · "+rm(sample.actual_sen),
        t(`你的账户不会扣钱，机构也不会收到钱。确认后应用服务端只记录模拟订单。题目中的 RM 20 是模拟资助金额，${net} 是模拟净额。`,
          `No money leaves your account or reaches the shelter. Confirming only saves a demo order on the app server. In this example, RM 20 is the simulated contribution and ${net} is the simulated net amount.`))}
      ${row("purpose",t("资助用途","Purpose"),
        t("暖爪之家是虚构机构。模拟资助计入猫狗共用粮食基金，卡片上的宠物仅作展示。","Warm Paws is fictional. Support goes to a shared food fund for cats and dogs. The pictured pet is illustrative."))}
      ${row("net",t("模拟净额","Simulated net")+" · "+net,
        t(`以题目中的 RM 20 为例，假设手续费为 RM 20 × 3% + RM 1 = ${fee}。扣除后，模拟净额为 RM 20 − ${fee} = ${net}。`,
          `For the RM 20 example, the assumed fee is RM 20 × 3% + RM 1 = ${fee}. The simulated net is RM 20 − ${fee} = ${net}.`))}
      <p>${t("信任度和满意度由你评定，没有标准答案。","Trust and satisfaction are personal ratings. There is no right answer.")}</p>
      ${btn("later",t("我知道了","Got it"))}
    </dialog>`;
  }
  function survey(){
    if(!d.survey_allowed) return "";
    if(d.surveyed) return explanations();
    const option=(key,value,title)=>`<label><input type="radio" name="${key}" value="${value}"><span>${title}</span></label>`;
    const rating=(key,question,low,high)=>`<fieldset>
      <legend>${question}</legend>
      <div class="answers stars">${[1,2,3,4,5].map(n=>option(key,n,n)).join("")}</div>
      <div class="endpoints"><span>1 · ${low}</span><span>5 · ${high}</span></div></fieldset>`;
    const quiz=(key,question,choices)=>`<fieldset>
      <legend>${question}</legend><div class="answers">${choices.map(([k,v])=>option(key,k,v)).join("")}
      ${option(key,"unsure",t("不确定","Not sure"))}</div></fieldset>`;
    return `<dialog class="survey" aria-labelledby="feedbackTitle">
      ${btn("later",icon("clear"),"quiet close",'aria-label="'+t("关闭问卷","Close survey")+'"')}
      <div class="kicker">${icon("mail",17)}${t("匿名问卷","Anonymous feedback")} <b id="surveyProgress">1 / 2</b></div>
      <h2 id="feedbackTitle" tabindex="-1">${t("这次体验怎么样？","How did it go?")}</h2>
      <div id="feel">
        <p>${t("自愿填写 5 题。仅在提交后由应用服务端汇总评分和理解题结果。不关联照片或订单。","Five optional questions. Only aggregate ratings and quiz outcomes are saved on the app server on submission. No links to photos or orders.")}</p>
        ${rating("trust",t("你有多信任页面上的资助说明？","How much do you trust the support information?"),t("完全不信任","Not at all"),t("非常信任","Fully"))}
        ${rating("satisfaction",t("你对本次整体体验满意吗？","How satisfied are you overall?"),t("非常不满意","Very dissatisfied"),t("非常满意","Very satisfied"))}
        <div class="surveyActions">${btn("later",t("暂不填写","Not now"),"quiet")}${next("quiz",t("下一步","Next"),"primary","disabled")}</div>
      </div>
      <div id="know" hidden>
        <p>${t("凭印象作答，没看到可选「不确定」。提交后可查看解释。","Choose “Not sure” if you missed something. See explanations after submitting.")}</p>
        ${quiz("purpose",t("这笔模拟资助用于什么？","What would the support fund?"),[
            ["pet",t("只给卡片上的宠物","Only the pet pictured")],["food",t("猫狗共用粮食基金","A shared food fund")],["site",t("网站运营","Website costs")]])}
        ${quiz("net",t("模拟资助 RM 20，扣除假设的手续费后，<strong>模拟净额</strong>是多少？",
          "For a simulated RM 20 contribution, what is the <strong>simulated net amount</strong> after the assumed fee?"),[
            ["1.60","RM 1.60"],["20","RM 20.00"],["18.40","RM 18.40"]])}
        ${quiz("charge",t("确认一笔 RM 20 的模拟资助后，<strong>你的账户实际会扣多少钱</strong>？",
          "If you confirm a simulated RM 20 contribution, how much money <strong>actually leaves your account</strong>?"),[
            ["0","RM 0.00"],["20","RM 20.00"],["18.40","RM 18.40"]])}
        <div class="surveyActions">${btn("feel",icon("back",16)+t("上一步","Back"),"quiet")}${btn("submitFeedback",t("提交匿名反馈","Submit anonymously"),"primary","disabled")}</div>
      </div>
    </dialog>`;
  }
  function updateQuestions(second){
    $("#feel").hidden=second;
    $("#know").hidden=!second;
    $("#surveyProgress").textContent=second?"2 / 2":"1 / 2";
    $("#feedbackTitle").textContent=second?t("资助说明清楚吗？","Was the support information clear?"):t("这次体验怎么样？","How did it go?");
    $(".survey").scrollTop=0;
    $("#feedbackTitle").focus({preventScroll:true});
  }
  function getAnswers(){
    const answers={};
    for(const el of root.querySelectorAll(".survey input:checked")){
      answers[el.name]=["trust","satisfaction"].includes(el.name)?Number(el.value):el.value;
    }
    return answers;
  }
  function cooling(){
    if(d.cooldown===null) return `<small class="pause">${t("暂时无法核对冷却状态，下载不受影响。","Could not check the waiting period. You can still download.")}</small>`;
    if(!d.cooldown || d.error==="cooldown") return "";
    const notice=t("本空间刚确认过共用基金资助，10 分钟内暂停共用基金建单与确认。定向资助和作品不受影响。",
      "After a shared food fund gift, this room pauses new orders and confirmations for that fund for 10 minutes. Pet gifts and downloads remain available.");
    return `<div class="pause">${icon("shield",18)}<div>${notice}
      <strong>${t("共用基金等待时间","Shared fund available in")} <span role="timer"></span></strong></div></div>`;
  }
  function refreshCooling(){
    clearTimeout(coolingTimer);
    const pause=$(".pause [role=timer]");
    if(!pause) return;
    const remaining=Math.max(0,Math.ceil((Number(root.dataset.coolUntil)-Date.now())/1000));
    const start=$('[data-act="support"]'),review=$('[data-act="open"]');
    if(start && d.status==="ready") start.disabled=remaining>0 || draft.trim()!==d.name || noteDraft.trim()!==d.message;
    const confirm=$('[data-act="confirmed"]');
    if(confirm) confirm.disabled=remaining>0||Number(root.dataset.waitUntil)>Date.now();
    if(review) review.disabled=remaining>0 || !amount || Number(root.dataset.waitUntil)>Date.now();
    $(".pause").hidden=!remaining;
    if(!remaining) return;
    pause.textContent=Math.floor(remaining/60)+":"+String(remaining%60).padStart(2,"0");
    coolingTimer=setTimeout(refreshCooling,1000);
  }
  function rm(sen) { return "RM "+(sen/100).toFixed(2) }
  function split(rmAmount) {
    const item=d.funds[rmAmount];
    if(!item) return "";
    return `<div class="moneySplit">
      <div><span>${t("模拟资助","Simulated support")}</span><b>${rm(item.gross_sen)}</b></div>
      <div><span>${t("假设支付手续费","Illustrative fee")}</span><b>− ${rm(item.fee_sen)}</b></div>
      <div class="net"><strong>${t("粮食基金模拟净额","Simulated food fund net")}</strong><strong>${rm(item.net_sen)}</strong></div>
      <div class="ratio" aria-hidden="true"><i style="width:${item.net_sen*100/item.gross_sen}%"></i></div>
      <small>${t("假设每笔 3% 加 RM 1，平台不抽成。","Assumes 3% + RM 1 per order. PawTwin takes no cut.")}</small>
    </div>`;
  }
  function explanation(){
    return `<details class="account"><summary>${t("资金用途与核验方式","Where would the money go?")}</summary>
      <p>${t("暖爪之家是虚构救助机构。猫狗共用一般粮食基金，图片只用于制作纪念作品，资助不指定给某只动物。","Warm Paws is a fictional shelter. Its general food fund is shared by cats and dogs. The portrait does not designate a beneficiary.")}</p>
      <p>${t("本次无真实支付。若将来与机构合作，计划由机构直接收款、核对到账和退款，并公布汇总用途。运营方另付网站费用。","This is a simulation. A future partner would collect directly, reconcile transfers and refunds, and report spending. Hosting would be funded separately.")}</p>
      <p>${t("不填写付款信息。应用服务端为模拟订单保留单号、金额、状态、时间及用于限流的随机会话摘要。","No payment details needed. The app server keeps order ID, amount, status, times and a random session digest for rate limits.")}</p></details>`;
  }
  function fund() {
    const actual=rm(d.funds[d.amount||20].actual_sen);
    const intro=`<div class="charge">
      <div>${icon("shield",20)}${t("实际扣款","Actual charge")} <strong>${actual}</strong></div>
      <small>${t("仅供模拟 · 机构实际到账 ","Demo only · Shelter receives ")}${actual}</small>
    </div>`;
    const cause=`<p class="cause">${t("暖爪之家（虚构）· 猫狗共用粮食基金","Warm Paws (fictional shelter) · Shared food fund")}</p>`;
    const id=`<small class="ref">${t("模拟单号","Demo ID")} · ${esc(d.order)}</small>`;
    let body;
    if(d.status==="ready"){
      body=`<h1>${t("体验模拟资助","Try simulated support")}</h1>${cause}
        ${cooling()}<h3>${t("选择模拟金额","Choose a demo amount")}</h3>
        <div class="buttons">${[10,20,50].map(n=>btn("amount","RM "+n,"toggle",'aria-pressed="'+(amount===n)+'" data-id="'+n+'"')).join("")}</div>
        <div id="split" aria-live="polite">${amount?split(amount):`<small>${t("选择后可预览费用和模拟净额，无需支付资料。","Choose an amount to preview fees and net support. No payment details.")}</small>`}</div>
        ${message()}<div class="stack">${next("open",t("查看模拟订单","Review demo order"),"primary",amount?"":"disabled")}
        ${btn("skip",t("跳过，保留作品","Skip and keep my design"),"quiet")}</div>${explanation()}`;
    } else if(d.status==="pending") {
      body=`<h1>${t("核对模拟订单","Review demo order")}</h1>${cause}${id}${split(d.amount)}
        <small>${t("创建后 "+d.expiry_minutes+" 分钟失效。可取消，无需付款。","Expires "+d.expiry_minutes+" minutes after creation. No payment needed.")}</small>
        ${cooling()}${message()}<div class="stack">${btn("confirmed",t("确认模拟资助 · 不扣款","Confirm demo · No charge"))}${btn("cancelled",t("取消订单","Cancel order"),"outline")}</div>
        ${explanation()}<details class="account"><summary>${t("演示工具","Demo tools")}</summary>${btn("failed",t("演示失败与重试","Simulate a failed payment"),"outline")}</details>`;
    } else if (d.status==="confirmed"){
      body=`<h1>${t("谢谢你的心意！","Thank you!")}</h1>${cause}
        <p class="ticket">${icon("done",17)}${t("模拟已确认 · 仅供演示","Simulation confirmed · Demo only")}</p>
        ${id}${split(d.amount)}${cooling()}
        <small>${t("此记录不作为捐赠或付款凭证。","This is not a donation or payment receipt.")}</small>
        <div class="stack">${btn("reset",t("再做一份作品","Make another design"),"outline")}</div>${explanation()}`;
    } else {
      const title=({failed:t("模拟资助失败","Simulation failed"),skipped:t("作品是你的了","Your design is ready"),
                    expired:t("模拟订单已过期","Demo order expired"),cancelled:t("已取消模拟订单","Demo order cancelled")})[d.status];
      body=`<h1>${title}</h1><p>${t("本次操作没有扣款或新增模拟资助。你仍可免费下载作品。","This action added no charge or support. Your design is still free to download.")}</p>
        ${cooling()}<div class="stack">${btn("reset",t("再做一份作品","Make another design"),"outline")}${btn("again",t("重新选择金额","Choose another amount"),"quiet")}</div>${explanation()}`;
    }
    const final=!(d.status==="ready" || d.status==="pending");
    return `<div class="personal fundPanel">${intro}${body}${final?message():""}</div>`;
  }
  function keepsake() {
    const personalize=d.stage==="card";
    const kind=formats().find(([key])=>key===d.kind)[1];
    const fileName="PawTwin-"+esc(d.twin)+(d.kind==="postcard"?"":"-"+d.kind)+".jpg";
    return `<div class="toolbar">${personalize?back("choose",t("更换伙伴","Change twin")):back("card",d.status==="pending"?t("取消订单并返回","Cancel and return"):t("返回作品","Back to studio"))}${reset()}</div>
      <div class="duo keepsake">
        <div class="final">
          ${personalize?btn("customize",icon("mail",17)+t("更换版式 · 写寄语","Formats & personal note")+" ↓","outline editJump"):""}
          <button class="paper ${d.kind} ${d.theme}" type="button" data-act="zoom" aria-label="${t("放大预览","Enlarge preview")}">
            <img src="${downloadUrl}" alt="${kind}"><span>${icon("lens",17)} ${t("放大","Enlarge")}</span>
          </button>
          <div class="saveSet">
            <a class="primary" id="download" download="${fileName}" href="${downloadUrl}">${icon("download")}${t("免费下载"+kind,"Download free "+kind.toLowerCase())}</a>
            ${personalize?btn("write48",icon("mail",19)+t("给 "+esc(d.twin)+" 写信","Write to "+esc(d.twin)),"outline invite48"):""}
          </div>
          <small>JPG · ${d.dimensions.join(" × ")} · ${t("离开前请先保存","Save before leaving")}</small>
          ${personalize?`<small class="caseLink">${t("写信免费。可在信箱里单独支持 "+esc(d.twin)+"。","Free letters. You can support "+esc(d.twin)+" individually in Pen Pals.")}</small>`:""}
          ${photoCredits()}
          <dialog id="artwork" aria-label="${kind}"><form method="dialog"><button type="submit" aria-label="${t("关闭","Close")}">${icon("clear",22)}</button></form><img alt="${kind}" src="${downloadUrl}"></dialog>
        </div>
        <div>${personalize?postcard():fund()}${feedbackLink()}</div>
      </div>`;
  }
  function message() {
    const messages={
      upload:t("无法读取照片。请选择清晰、短边至少 64 像素的静态 JPG 或 PNG，最大 20 MiB、3200 万像素，长短边之比不超过 6。","Choose a clear, still JPG or PNG. Max 20 MiB, 32 MP, at least 64 px per side and at most 6:1."),
      input:t("这张照片无法检索，请换一张清晰的单宠照。","Try a different, clear photo of one pet."),
      species:t("请先确认是猫咪还是狗狗。","Choose cat or dog to continue."),
      color:t("毛色检索暂不可用。请重试或换张照片。","Color matching is unavailable. Try again or replace the photo."),
      gallery:d.stage==="edit"?"":t("图库或授权记录校验失败，已停止展示。请检查图库并重启应用。","The demo gallery failed verification. Check the gallery and restart."),
      empty:t("没有可用的同类伙伴，请换一张照片。","No matches found. Try another photo."),
      busy:t("工作室繁忙，照片仍在，请稍后重试。","The studio is busy. Your photo is still here. Please try again shortly."),
      print_timeout:t("这次制作超时了。照片仍在，请重新选择作品。","Rendering timed out. Your photo is here. Please choose the artwork again."),
      print_failed:t("作品暂时无法生成。照片仍在，请稍后再试。","Could not render the artwork. Your photo is here. Please try again shortly."),
      print_storage:t("未能保存制作任务，请稍后再试。","Could not save the artwork request. Please try again shortly."),
      not_applied:t("尚未应用更改。已保留昵称和寄语，请检查预览后再试。","Edits have not been applied. We kept your name and note. Check the preview and try again."),
      explanation:t("暂时无法复核相似线索，仍可选择伙伴。","Clues unavailable. You can still choose a twin."),
      details:t("请检查昵称和寄语，去掉表情或生僻字。昵称请用文字、数字或短横线。","Check your name and note. Remove emoji or unsupported characters. Use letters, numbers or hyphens for names."),
      amount:t("请选择模拟资助金额。","Select a demo amount."),
      limit:t("操作较频繁，请稍后重试。已完成的作品仍可下载。","Too many requests. You can still save an existing card."),
      cooldown:t("本空间的共用基金刚有一笔确认，暂停重复建单和确认。定向资助和下载不受影响。","This room recently confirmed a shared fund gift. New orders and confirmations for this fund are paused. Pet gifts and downloads remain available."),
      survey_invalid:t("匿名反馈未提交，请确认已回答五题。","Feedback not submitted. Please answer all five questions."),
      survey_storage:t("暂时无法保存匿名反馈，可稍后再试。明信片和订单不受影响。","Unable to save feedback. Your card and order are unaffected."),
      ledger:t("模拟账本暂不可用。请稍后重试，仍可下载作品。","The demo ledger is unavailable. Retry later or save your card."),
      cancel:t("暂时无法核实取消状态。未确认的订单不计入模拟总额。","Cancellation could not be verified. Pending orders do not count.")
    };
    return `<div id="error" ${messages[d.error]?"":"hidden"}><span role="alert">${messages[d.error]||""}</span> ${d.retry?`<b role="timer"></b>`:""}</div>${d.metrics_error?`<div class="notice" role="status">${t("匿名统计暂不可用，你可继续体验。","Anonymous counts are unavailable. You can continue.")}</div>`:""}`;
  }
  // This timer is a convenience. The server always checks its own clock.
  function refreshWait(){
    clearTimeout(countdown);
    if(!d.retry) return;
    const seconds=Math.max(0,Math.ceil((Number(root.dataset.waitUntil)-Date.now())/1000));
    const clock=$("#error [role=timer]"), review=$('[data-act="open"]');
    const confirm=$('[data-act="confirmed"]');
    const paused=seconds>0 || Number(root.dataset.coolUntil)>Date.now();
    if(review) review.disabled=paused || !amount;
    if(confirm) confirm.disabled=paused;
    if(!seconds){
      $("#error").hidden=true;
      return;
    }
    clock.textContent=t(seconds+" 秒后可重试","Retry in "+seconds+" s");
    countdown=setTimeout(refreshWait,1000);
  }
  function help() {
    return `<dialog aria-labelledby="helpTitle">${btn("close",icon("clear"),"quiet close",'aria-label="'+t("关闭","Close")+'"')}
      <h2 id="helpTitle">${t("关于 PawTwin","About PawTwin")}</h2>
      <h3>${t("怎么找伙伴？","How does matching work?")}</h3><p>${t("上传有权使用的单宠照，确认猫或狗。默认使用 DINOv2 比较外观，HSV 备用模式只比较颜色。系统无法验证照片中是否有宠物。","Use a single-pet photo you have rights to. Choose cat or dog. DINOv2 compares appearance. HSV compares colors only. Neither checks for pets.")}</p>
      <h3>${t("照片会保存在哪里？","Where do photos go?")}</h3><p>${t("浏览器发送重绘的照片副本，长边不超过 1920 像素，不含原文件名或 EXIF。照片不用于训练。制作高清作品时，服务器会加密保存所选画面、制图设置、昵称、寄语和成图，供中断后恢复。请保留原标签页，不要刷新或换设备。","Your browser sends a redrawn copy up to 1,920 px on its longest side, without the original filename or EXIF. Photos are never used for training. For HD recovery, the server encrypts the selected image area, settings, nickname, message and artwork before storage. Keep this tab open. Reloading or switching devices loses access.")}</p>
      <p>${t("恢复副本最多有效 10 分钟。浏览器确认收到、重新开始、换发入口或删除空间都会清除相应副本。停机时过期的记录在下次启动时清理。已下载的文件由你保管。","The recovery copy expires within 10 minutes. Acknowledging the image, starting over, renewing access or deleting the room clears that copy. If it expires during downtime, the service clears it on restart. You manage your downloads.")}</p>
      <h3>${t("模拟资助会扣款吗？","Does this charge me?")}</h3><p>${t("不会。暖爪之家是虚构的机构，所有作品免费。服务器加密保存共用基金月报草稿和报告。个案支出草稿在批准前对资助人隐藏。个案编号、类别、模拟单号、金额、状态、时间和会话摘要以明文保存。请勿填写真实付款资料。","No. Warm Paws is fictional. All designs are free. The server encrypts shared fund monthly drafts and reports. Supporters cannot see case expenses before approval. Case IDs, categories, order IDs, amounts, statuses, times and session digests are stored in plain text. Do not enter real payment details.")}</p>
      <h3>${t("服务会记录什么？","What does the service track?")}</h3><p>${t("本机运行监控汇总请求次数、耗时、错误和队列状态，不收集照片、私信或访问凭证。防重复下单始终生效。","Local monitoring summarizes request counts, timing, errors and queue status. It excludes photos, private letters and access credentials. Duplicate order protection stays on.")}</p>
      ${d.study_done?"":`<h3>${t("匿名统计包含什么？","What are anonymous counts?")}</h3><p>${t("默认关闭。勾选后，应用服务端汇总步骤、下载点击、跳过、首次制卡冷却状态、异常信号及操作与检索耗时区间。检索按模型区分，操作间隔可能包含停留或离开页面的时间。问卷独立自愿提交。统计不关联照片、名字或订单。重新开始会关闭统计，已汇总的数字保留。防重复下单始终生效。","Off by default. Opting in counts steps, clicks, skips, first-card cooldown, safety signals and time ranges on the app server. Timings include idle time and search by model. Surveys are voluntary and separate. Analytics have no photos, names or order IDs. Restarting switches counting off and keeps past totals. Duplicate order protection always applies.")}</p>`}</dialog>`;
  }

  function render() {
    root.lang=en?"en":"zh";
    const page={home,edit,waiting,matches,card:keepsake,support:keepsake}[d.stage];
    root.innerHTML=`<div class="shell">${header()}<main>${d.stage==="support"?"":message()}${page()}</main>
      <footer><b>${icon("paw",18)} PawTwin</b> ${d.participate?`<small>${t("已参与本轮匿名统计","Counting this round")}</small>`:""}<span>${t("开放许可照片　·　自愿模拟资助，无真实扣款","Openly licensed photos  ·  Simulated support only, no real charges")}</span></footer></div>
      ${help()}${survey()}<div class="busy" role="status">${icon("paw",20)}${t("正在准备…","One moment…")}</div>`;
    if(d.stage==="edit") drawFrame();
    if(d.stage==="card") dirty();
    if(d.stage==="home" || d.surveyed===false) delete root.dataset.explained;
    if(d.feedback && !root.dataset.explained){
      showAnswers();
      root.dataset.explained="1";
    }
    refreshWait();
    refreshCooling();
  }
  function showAnswers(){
    const panel=$(".reviewSheet");
    panel.showModal();
    panel.scrollTop=0;
    $("#reviewTitle").focus({preventScroll:true});
    panel.onclose=()=>$('[data-act="answers"]')?.focus({preventScroll:true});
  }
  function dirty() {
    const changed=draft.trim()!==d.name||noteDraft.trim()!==d.message;
    $("#letters").textContent=noteDraft.length+" / "+d.messageLimit;
    const translate=(!draft.trim() || !noteDraft.trim()) && (en?"en":"zh")!==d.printLanguage;
    $('[data-act="style"]').disabled=!changed&&!translate;
    const a=$("#download");
    if(changed) a.removeAttribute("href"); else a.setAttribute("href",downloadUrl);
    a.setAttribute("aria-disabled", String(changed));
    $("#hint").textContent=changed?t("请先更新预览，再下载。","Apply edits before saving."):t("寄语将印在作品上，请避开隐私信息。","Your note will be visible. Avoid private details.");
    if(!changed&&translate) $("#hint").textContent=t("点「更新作品」可把默认文字换成中文。","Apply edits to switch the default text to English.");
    for(const button of root.querySelectorAll('[data-act="support"],[data-act="skip"],[data-act="feedback"],[data-act="write48"]')) button.disabled=changed;
    refreshCooling();
  }
  async function receive(file) {
    if(!file || busy || disposed) return;
    $("#photo").value="";
    const alert=$("#error");
    alert.hidden=true;
    busy=true;
    root.dataset.busy="1";
    root.setAttribute("aria-busy","true");
    try {
      preparation=new AbortController();
      const photo=await preparePhoto(file,preparation.signal);
      if(disposed) return;
      busy=false;
      send("receive",{photo});
    } catch(error) {
      if(disposed) return;
      busy=false;
      root.dataset.busy="0";
      root.setAttribute("aria-busy","false");
      const reason={
        empty:t("这是空文件，请选择另一张照片。","The file is empty. Choose another photo."),
        bytes:t("请选择不超过 20 MiB 的照片。","Choose a photo no larger than 20 MiB."),
        dimensions:t("请选择不超过 3200 万像素、短边至少 64 像素、比例不超过 6:1 的照片。","Use up to 32 MP, at least 64 px per side and at most 6:1."),
        animated:t("请改用静态图片。","Choose a still image.")
      };
      const text=reason[error.message] || t("无法处理这张照片，请重试或更换静态 JPG / PNG。","Try a different still JPG or PNG.");
      alert.querySelector("[role=alert]").textContent=t("未发送这张照片。","Photo not sent. ")+text;
      alert.hidden=false;
      alert.scrollIntoView({block:"nearest"});
    } finally {
      preparation=null;
    }
  }
  root.dataset.busy="0";
  root.setAttribute("aria-busy","false");
  render();
  root.onclick=e=>{
    if(e.target.closest("#download[href]") && d.participate && !busy){
      // Let the browser start the download before reporting the click.
      setTimeout(()=>setTriggerValue("saved",d.revision),120);
      return;
    }
    const button=e.target.closest("[data-act]");
    if(!button || busy) return;
    const a=button.dataset.act, id=button.dataset.id;
    if(a==="aim"){
      const r=button.getBoundingClientRect();
      const frac=(v,start,width)=>Math.max(0,Math.min(1000,Math.round(1000*(v-start)/width)));
      aim(e.detail?[frac(e.clientX,r.left,r.width),frac(e.clientY,r.top,r.height)]:focus||[500,500]);
      return;
    }
    if(a==="guide"){guide=!guide;drawFrame();return}
    if(a==="unframe"){aim(null);$(".frame").focus({preventScroll:true});return}
    if(a==="write48"){
      root.dispatchEvent(new CustomEvent("open-mail48",{detail:{id:d.pet||"",nick:d.name||"",lang:en?"en":"zh",keyboard:e.detail===0}}));
      return;
    }
    if(a==="feedback"){$(".survey").showModal();updateQuestions(false);return}
    if(a==="answers"){showAnswers();return}
    if(a==="later"){$(".survey").close();return}
    if(a==="quiz"||a==="feel"){updateQuestions(a==="quiz");return}
    if(a==="submitFeedback"){
      const answers=getAnswers();
      if(Object.keys(answers).length!==5) return;
      $(".survey").close();
      send("survey",{consent:true,answers});return;
    }
    if(a==="lang"){
      const focused=button.matches(":focus-visible");
      en=!en;render();
      if(focused)$('[data-act="lang"]').focus({preventScroll:true});
      return;
    }
    if(a==="help"){$("dialog[aria-labelledby=helpTitle]").showModal();return}
    if(a==="close"){$("dialog[aria-labelledby=helpTitle]").close();return}
    if(a==="browse"){$("#photo").click();return}
    if(a==="sample"){send("receive",{sample:button.dataset.key});return}
    if(a==="species"||a==="amount"){
      for(const b of root.querySelectorAll(`[data-act="${a}"]`))b.setAttribute("aria-pressed",String(b===button));
      if(a==="species"){species=id;for(const b of root.querySelectorAll(".find")) b.disabled=false}
      else {
        amount=Number(id);
        root.dataset.amount=id;
        $("#split").innerHTML=split(amount);
        $('[data-act="open"]').disabled=false;
        refreshWait();
        refreshCooling();
      }
      return;
    }
    if(["search","hsv","retry"].includes(a)){send(a,{species,crop,focus});return}
    if(a==="pick"){send("pick",{index:Number(id)});return}
    if(a==="zoom"){$("#artwork").showModal();return}
    if(a==="customize"){
      $(".atelier").scrollIntoView({block:"start"});
      $(".formats [aria-pressed=true]").focus({preventScroll:true});
      return;
    }
    if(a==="inspect"||a==="zone"){
      if(a==="inspect"){root.dataset.twin=id;areaIndex=undefined}
      else areaIndex=Number(id);
      $("#clues").innerHTML=lens();
      $(`[data-act="${a}"][data-id="${id}"]`).focus({preventScroll:true});
      return;
    }
    if(a==="line"){
      noteDraft=lines()[Number(id)];
      $("#dedication").value=noteDraft;
      dirty();return;
    }
    if(a==="theme"||a==="style"||a==="kind"){
      send("style",{name:draft.trim(),theme:a==="theme"?id:d.theme,kind:a==="kind"?id:d.kind,message:noteDraft.trim()});
      return;
    }
    if(a==="open"){send("open",{amount});return}
    send(a);
  };
  root.onchange=e=>{
    if(e.target.matches(".survey input")){
      const answers=getAnswers();
      $('[data-act="quiz"]').disabled=!(answers.trust && answers.satisfaction);
      $('[data-act="submitFeedback"]').disabled=Object.keys(answers).length!==5;
    }
    if(e.target.id==="photo") receive(e.target.files[0]);
    if(e.target.id==="participate") participate=e.target.checked;
  };
  root.oninput=e=>{
    if(disposed||busy) return;
    if(e.target.id==="crop"){
      crop=Number(e.target.value);
      drawFrame();
    }
    if(e.target.id==="pet"){draft=e.target.value;dirty()}
    if(e.target.id==="dedication"){noteDraft=e.target.value;dirty()}
  };
  root.onkeydown=e=>{
    if(disposed || busy || e.isComposing)return;
    if(e.target.matches(".frame")){
      if(e.key==="Escape"){e.preventDefault();aim(null);return}
      const shift={ArrowLeft:[-1,0],ArrowUp:[0,-1],ArrowRight:[1,0],ArrowDown:[0,1]}[e.key];
      if(shift){
        e.preventDefault();
        const [w,h]=d.frameSize, [l,top,r,b]=framing(w,h,crop,focus).print;
        const delta=e.shiftKey?100:25;
        aim([(l+r)*500/w,(top+b)*500/h].map((x,i)=>Math.max(0,Math.min(1000,Math.round(x+shift[i]*delta)))));
      }
    }
    if(["pet","dedication"].includes(e.target.id)&&e.key==="Enter"){
      e.preventDefault();$('[data-act="style"]').click();
    }
  };
  root.ondragover=e=>{e.preventDefault();$(".drop")?.classList.add("over")};
  root.ondragleave=e=>{if(!root.contains(e.relatedTarget))$(".drop")?.classList.remove("over")};
  root.ondrop=e=>{
    e.preventDefault();
    $(".drop")?.classList.remove("over");
    if($("#photo")) receive(e.dataTransfer.files[0]);
  };
  if(d.stage==="waiting")timer=setTimeout(()=>send("poll"),800);
  const screen=root.dataset.screen;
  if(screen&&screen!==d.stage) root.scrollIntoView({block:"start",behavior:"instant"});
  if(root.dataset.lens){
    delete root.dataset.lens;
    $(".lens")?.focus({preventScroll:true});
    $(".lens")?.scrollIntoView({block:window.innerWidth<780?"start":"center"});
  }
  if(screen==="card"&&d.stage==="card"&&!d.error&&window.innerWidth<=900){
    $(".final").scrollIntoView({block:"start"});
  }
  if(d.error && $("#error") && !$("#error").hidden) $("#error").scrollIntoView({block:"nearest"});
  if(root._keyboard&&!$("dialog[open]")&&!$(".lens")){
    const dest=d.error?$("#error"):screen===d.stage&&d.stage==="card"?$("#download"):$("main");
    if(dest){
      if(dest.tabIndex<0)dest.tabIndex=-1;
      dest.focus({preventScroll:true});
    }
  }
  if(d.stage!=="waiting")delete root._keyboard;
  root.dataset.screen=d.stage;
  root._clean=()=>{
    disposed=true;
    clearTimeout(timer);
    clearTimeout(countdown);
    clearTimeout(coolingTimer);
    preparation?.abort();
    if(downloadUrl)URL.revokeObjectURL(downloadUrl);
  };
  return root._clean;
}
