// Case accounting is scoped to a room and kept separate from the monthly food fund.
const byId=id=>document.getElementById(id);
const amt=sen=>(sen/100).toFixed(2);
const rm=sen=>"RM "+amt(sen);
const escape=value=>String(value).replace(/[<>&"']/g,c=>({"<":"&lt;",">":"&gt;","&":"&amp;",'"':"&quot;","'":"&#39;"})[c]);
const terminal=kind=>["closed","adopted"].includes(kind);

// No floating point rounding or partial parsing. A valid amount has at most
// five characters. The field allows a sixth so pasting 18.401 cannot pass.
function netInSen(raw){
  const parts=/^(\d{1,2})(?:\.(\d{1,2}))?$/.exec(raw);
  return parts?Number(parts[1])*100+Number((parts[2]||"").padEnd(2,"0")):null;
}

async function send(data){
  const res=await fetch("/pals",{method:"POST",headers:{"Content-Type":"application/json"},body:JSON.stringify(data)});
  if(!res.ok)throw Object.assign(Error("Case action failed"),{status:res.status});
  return res.json();
}

export function mountCases(t){
  const audit=document.documentElement.dataset.role39==="audit";
  const panel=byId("caseDetail"), notice=byId("caseNotice"), modal=byId("caseReview");
  const netField=byId("caseNet"), reconciliation=byId("caseReconcile");
  let expectedNet=null, netProblem="";
  let state, catalog, selected="", queued, busy=false, last="", failed=false;
  const expenses=new Map();
  const current=()=>state?.pals.find(p=>p.id===selected);
  const title=id=>catalog[id].name+" · "+id;
  const day=n=>t("第 "+n+" 天","Day "+n);
  const label=key=>({
    open:t("照护中","In care"), expired:t("募集到期","Fundraising ended"),
    adopted:t("已领养","Adopted"), closed:t("已结案","Closed"),
    pending:t("待核实","Pending"),verified:t("已核实","Verified"),void:t("已撤销","Voided"),
    food:t("补充口粮","Food"), care:t("日常护理","Routine care")
  })[key];
  const caption=op=>({
    verify:t("核实净额","Verify net amount"),void:t("撤销订单","Void order"),
    food:t("登记口粮","Log food"),care:t("登记护理","Log care"),
    adopted:t("标为已领养","Mark as adopted"),closed:t("个案结案","Close case"),
    publish:t("批准并展示","Approve and share"),reject:t("驳回草稿","Reject draft")
  })[op];
  const button=(op,style="outline",id="")=>`<button class="${style}" data-case-op="${op}" data-order="${escape(id)}">${caption(op)}</button>`;
  const text=code=>({
    wait:t("读取定向账目…","Loading case records…"),
    stale:t("记录可能已变更。请刷新个案后重新核对。","Records may have changed. Refresh cases and check the figures again."),
    fail:t("未能确认操作。请先刷新个案，避免重复提交。","Unable to confirm the action. Refresh cases before trying again."),
    invalid:t("请填写大于零且不超过可用余额的金额，最多两位小数。","Enter a positive amount up to the available balance, with at most two decimal places."),
    saved:t("草稿已保存。请从体验入口打开复核员页面，进入「定向个案」审核。","Draft saved. From the first tab, choose 03 → Review pet cases."),
    publish:t("进展已在本空间展示。请回到笔友端刷新查看。","Update shared. Switch to 01 → Progress → Refresh."),
    reject:t("已驳回。余额未变，机构可以重新提交。","Draft rejected. The balance is unchanged. Staff can submit a new draft."),
    verify:t("模拟净额已核实，现可登记支出。","Simulated net amount verified. Staff can now log spending."),
    void:t("已撤销待核订单，释放占用额度。","Pending order voided. Its reserved amount has been released.")
  })[code];
  function alert(code="",isError=false){
    last=code;
    failed=isError;
    notice.className=isError?"alert35":"notice35";
    notice.textContent=text(code)||"";
    notice.hidden=!code;
  }

  function totals(p){
    const f=p.fund;
    const paused=terminal(p.draft?.kind);
    const amounts=[
      [t("待核净额","Pending net"),f.held],
      [t("可再筹净额","Net cap left"),f.status==="open"&&!paused?f.remaining:0],
      [t("已批准支出","Approved spending"),f.spent],
      [t("可用余额","Available balance"),f.available]
    ];
    const chooser=state.pals.map(x=>{
      const pending=x.fund.orders.filter(o=>o.status==="pending").length;
      const tags=[];
      if(x.draft)tags.push(t("待复核","Draft"));
      if(pending)tags.push(t(pending+" 笔待核",pending+" pending"));
      return `<option value="${escape(x.id)}"${selected===x.id?" selected":""}>${escape(title(x.id))}${tags.length?" · "+tags.join(" · "):""}</option>`;
    }).join("");
    return `<section class="caseTop card35">
      <div class="row">
        <label for="casePet">${t("个案","Case")}　<select id="casePet">${chooser}</select></label>
        <span class="badge">${day(p.day)} · ${paused?t("等待结案复核，暂停募集","Gifts paused for review"):label(f.status)}</span>
      </div>
      <div class="row"><b>${t("已核实净额","Verified net")}　${rm(f.net)}</b><span>${t("净目标","Net goal")}　${rm(f.goal)}</span></div>
      <progress value="${f.net}" max="${f.goal}" aria-label="${t("已核实净额进度","Verified net toward goal")}"></progress>
      <div class="grid4">${amounts.map(([k,v])=>`<div><small>${k}</small><strong>${rm(v)}</strong></div>`).join("")}</div>
      <p class="muted">${t(`第 ${f.deadline} 天停止新增。待核金额占用额度，核实后才能用于该宠物。`,
        `Gifts close on day ${f.deadline}. Pending gifts reserve space under the cap. Only verified funds can be used for this pet.`)}</p>
    </section>`;
  }

  function orders(f){
    const rows=f.orders.map(o=>`<div class="caseRow">
      <div class="row"><b>${rm(o.gross)}</b><span class="badge ${o.status==="pending"?"warn":""}">${label(o.status)}</span></div>
      <div>${t("假设费用","Estimated fee")} ${rm(o.fee)} · ${t("净额","Net")} ${rm(o.net)}</div>
      <small>${day(o.day)} · ${escape(o.id)}</small>
      ${!audit&&o.status==="pending"?`<div class="actions">${button("verify","primary",o.id)}${button("void","outline",o.id)}</div>`:""}
    </div>`).join("");
    return `<section class="card35"><h2>${t("模拟订单","Simulated orders")} · ${f.orders.length}</h2>
      ${rows||`<p class="muted">${t("暂无定向订单。可在笔友端自愿模拟资助。","There are no gifts for this pet yet. Support is optional in the pen pal view.")}</p>`}
    </section>`;
  }

  function review(p){
    const f=p.fund, d=p.draft;
    if(d){
      const ending=terminal(d.kind);
      return `<section class="card35 caseDraft"><div class="row"><h2>${t("待复核草稿","Draft for review")}</h2><span class="badge warn">${t("未展示","Private")}</span></div>
        <p>${escape(title(p.id))} · <b>${label(d.kind)} ${ending?"":rm(d.amount)}</b></p>
        <p class="muted">${ending?t("批准后关闭募集，并停止定期回信。", "Approval ends fundraising and scheduled letters."):
          t("批准后可用余额为 ","Available after approval · ")+rm(f.available-d.amount)}</p>
        ${audit?`<div class="actions">${button("publish","primary")}${button("reject")}</div>`:
          `<p class="muted">${t("请由复核员在「定向个案」审核。同一宠物每次只保留一份草稿。","Ask the reviewer to open Pet cases. Only one draft per pet can await review.")}</p>`}
      </section>`;
    }
    if(terminal(f.status))return "";
    if(audit)return `<section class="card35"><h2>${t("复核队列","Review queue")}</h2>
      <p class="muted">${t("此个案暂无草稿。请在机构端保存后刷新个案。","No draft for this pet. Refresh cases once staff save a draft.")}</p></section>`;
    const spending=`<label class="field35" for="caseAmount">${t("模拟支出（RM）","Simulated expense (RM)")}
        <input id="caseAmount" inputmode="decimal" autocomplete="off" maxlength="6" aria-describedby="caseLimit" placeholder="${amt(Math.min(1000,f.available))}" value="${escape(expenses.get(p.id)||"")}"></label>
      <p id="caseLimit" class="muted">${t("本次最多可登记 ","Enter an amount up to ")}${rm(f.available)}${f.available===1840?t("。试填 10.00，批准后余 RM 8.40。",". Try 10.00 to leave RM 8.40 after approval."):""}</p>
      <div class="actions">${button("food","primary")}${button("care")}</div>`;
    const ending=`<div class="actions">${button("adopted")}${button("closed")}</div>`;
    return `<section class="card35"><h2>${t("提交进展草稿","Submit a draft")}</h2>
      <p class="muted">${t("复核通过后才会更新支出和进展。待核占额和可用余额都为零时可以办理结案。",
        "Spending and progress update only after review. To close a case, first resolve pending orders and account for the full balance.")}</p>
      ${f.available?spending:f.held?`<p class="notice35">${t("请先核实或撤销待核订单。","Verify or void pending orders first.")}</p>`:ending}</section>`;
  }

  function timeline(f){
    const rows=f.updates.map(u=>`<div class="caseRow"><small>${day(u.day)}</small>
      <div class="row"><b>${label(u.kind)}</b>${u.amount?`<span>${rm(u.amount)}</span>`:""}</div></div>`);
    return `<section class="card35"><h2>${t("已展示进展","Shared updates")}</h2>
      ${rows.join("")||`<p class="muted">${t("暂无通过复核的进展。","No approved updates yet.")}</p>`}</section>`;
  }

  function render(){
    if(!state)return;
    const p=current();
    panel.innerHTML=p?`${totals(p)}
      <div class="grid2 gap"><div>${audit?review(p):orders(p.fund)}</div>
      <div>${audit?orders(p.fund):review(p)}${timeline(p.fund)}</div></div>`:
      `<p class="notice35">${t("目前没有个案。请先在个人端结识一位宠物笔友，再刷新个案。",
        "No cases yet. Choose a pen pal in the owner view, then refresh cases.")}</p>`;
  }

  async function load(body={op:"read"}){
    if(busy)return;
    const keyboard=byId("cases").contains(document.activeElement)&&document.activeElement.matches(":focus-visible");
    busy=true;
    panel.inert=true;
    byId("caseReload").disabled=true;
    alert("wait");
    try{
      if(!catalog)catalog=(await send({op:"catalog"})).catalog;
      state=await send(body);
      if(["food","care","adopted","closed"].includes(body.op))expenses.delete(body.pet);
      if(!panel.isConnected)return;
      if(!current()){
        const needsWork=p=>audit?p.draft:p.fund.orders.some(o=>o.status==="pending");
        selected=(state.pals.find(needsWork)||state.pals[0])?.id??"";
      }
      render();
      alert(body.op==="read"?"":(["food","care","adopted","closed"].includes(body.op)?"saved":body.op));
      if(body.op!=="read"&&!byId("cases").hidden)notice.scrollIntoView({block:"nearest"});
    }catch(e){
      state=null;
      panel.replaceChildren();
      alert(e.status===409?"stale":"fail",true);
    }finally{
      busy=false;
      panel.inert=false;
      if(panel.isConnected){
        byId("caseReload").disabled=false;
        if(keyboard&&!byId("cases").hidden){
          (notice.hidden?byId("caseReload"):notice).focus({preventScroll:true});
        }
      }
    }
  }

  function netError(code=""){
    netProblem=code;
    if(code)netField.setAttribute("aria-invalid","true");
    else netField.removeAttribute("aria-invalid");
    byId("caseNetError").textContent=code==="mismatch"?
      t("净额不符，尚未提交。请核对这笔订单扣费后的净额。","Net amount mismatch. Check this order’s net after fees. Nothing was submitted."):
      code==="format"?t("请输入大于零的模拟净额，最多两位小数。","Enter a positive simulated net with at most two decimal places."):"";
  }
  function describeVerification(){
    byId("caseQuestion").textContent=caption("verify")+" · "+title(queued.pet);
    byId("caseText").textContent=queued.data.id+" · "+t("预计模拟净额 ","Expected simulated net ")+
      rm(expectedNet)+t("。实际到账 RM 0.00。",". Actual funds received RM 0.00.");
    netError(netProblem);
  }
  function clearReview(){
    queued=null;
    expectedNet=null;
    netField.value="";
    netField.disabled=true;
    netError();
    reconciliation.hidden=true;
  }
  function confirm(button){
    if(modal.open)return;
    clearReview();
    const op=button.dataset.caseOp, p=current(), f=p.fund;
    let summary="", data={};
    if(["verify","void"].includes(op)){
      const o=f.orders.find(x=>x.id===button.dataset.order);
      data={id:o.id};
      if(op==="verify")expectedNet=o.net;
      summary=`${o.id} · ${t("净额","Net")} ${rm(o.net)}`;
    }else if(["food","care"].includes(op)){
      const raw=byId("caseAmount").value.trim();
      const amount=netInSen(raw);
      if(amount===null||amount<=0||amount>f.available){
        alert("invalid",true);
        byId("caseAmount").focus();
        notice.scrollIntoView({block:"nearest"});
        return;
      }
      data={amount};
      summary=rm(amount)+" · "+t("批准后可用余额 ","Available after approval ")+rm(f.available-amount);
    }else if(terminal(op)){
      summary=t("等待审核时将暂停募集，批准后停止定期信和募集。","Gifts pause during review. Approval ends scheduled letters and fundraising.");
    }else{
      summary=label(p.draft.kind)+(p.draft.amount?" · "+rm(p.draft.amount):"")+" · "+
        (op==="reject"?t("需重新提交，余额不变。","Staff can resubmit. The balance stays unchanged."):
          t("将立即生效，无法撤销。","This takes effect immediately and cannot be undone."));
    }
    queued={op,pet:p.id,data,version:state.version};
    if(op==="verify"){
      reconciliation.hidden=false;
      netField.disabled=false;
      describeVerification();
    }else{
      byId("caseQuestion").textContent=caption(op)+" · "+title(p.id);
      byId("caseText").textContent=summary+" "+t("实际到账 RM 0.00。","Actual funds received RM 0.00.");
    }
    modal.showModal();
    if(op==="verify")netField.focus();
  }

  panel.addEventListener("click",event=>{
    const button=event.target.closest("[data-case-op]");
    if(button&&!busy)confirm(button);
  });
  panel.addEventListener("input",event=>{
    if(event.target.id==="caseAmount")expenses.set(selected,event.target.value);
  });
  panel.addEventListener("change",event=>{
    if(event.target.id==="casePet"){selected=event.target.value;alert();render();byId("casePet").focus()}
  });
  netField.oninput=()=>netError();
  netField.onkeydown=event=>{
    if(event.key==="Enter"&&!event.isComposing){
      event.preventDefault();
      if(!event.repeat)byId("caseConfirm").click();
    }
  };
  byId("caseConfirm").onclick=()=>{
    const request=queued;
    if(!modal.open||!request)return;
    if(request.op==="verify"){
      const net=netInSen(netField.value);
      if(net===null||net<=0||net!==expectedNet){
        netError(net===null||net<=0?"format":"mismatch");
        netField.focus();
        netField.select();
        return;
      }
      request.data.net=net;
    }
    modal.close();
    clearReview();
    load(request);
  };
  byId("caseCancel").onclick=()=>{modal.close();clearReview()};
  modal.onclose=()=>{if(!modal.open)clearReview()};
  byId("caseReload").onclick=()=>load();
  return {refresh:()=>load(),translate(){
    const amount=byId("caseAmount")?.value;
    alert(last,failed);
    render();
    if(modal.open&&queued?.op==="verify")describeVerification();
    if(amount!==undefined&&byId("caseAmount"))byId("caseAmount").value=amount;
  }};
}
