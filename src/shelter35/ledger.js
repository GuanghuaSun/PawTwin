// All cash fields in the institution ledger use integer sen. No payment APIs.
(function (scope) {
  "use strict";
  const VERSION="pawtwin.shelter.v1";
  const fail = reason => {throw new Error(reason)};
  const check = (value, text) => {if(!value)fail(text)};
  function shape(obj,keys) {
    check(obj && Object.getPrototypeOf(obj)===Object.prototype &&
          Object.keys(obj).sort().join("|")===keys.split(" ").sort().join("|") &&
          keys.split(" ").every(k=>Object.hasOwn(obj,k)), "字段不完整或含未授权字段");
  }
  const int=(value,max=100000000, min=0)=>{
    check(Number.isSafeInteger(value)&&value>=min&&value<=max,"数量或金额超出允许范围");
    return value;
  };
  function sen(text) {
    check(typeof text==="string"&&/^(?:0|[1-9]\d{0,6})(?:\.\d{1,2})?$/.test(text),"请输入非负金额，最多两位小数");
    const [a,b=""]=text.split(".");
    return int(Number(a)*100+Number(b.padEnd(2,"0")));
  }
  function month(m) {
    check(typeof m==="string"&&/^(?:19[7-9]\d|20\d\d)-(0[1-9]|1[012])$/.test(m),"请选择 1970–2099 年内的月份");
    return m;
  }
  function next(m) {
    const [year,id]=month(m).split("-").map(Number);
    return month((id===12?year+1:year)+"-"+String(id%12+1).padStart(2,"0"));
  }
  function sim(s,m){
    if(s===null)return null;
    shape(s,"schema month counts");
    check(s.schema==="pawtwin.simulated.v1"&&month(s.month)===m,"只接受与当月一致的 PawTwin 模拟汇总");
    shape(s.counts,"10 20 50");
    let n=0,gross=0;
    for(const k of ["10","20","50"]){
      const count=int(s.counts[k],1000000);
      n+=count;
      gross+=count*Number(k)*100;
    }
    const fee=gross/100*3+n*100;
    return {n,gross,fee,net:gross-fee,actual:0};
  }
  function period(m,goal=null){
    return {month:month(m),goal,entries:[],closing:null,service:null,simulation:null};
  }
  function blank(name,m,goal=null) {
    return {schema:VERSION,mode:"draft",name,periods:[period(m,goal)],budget:scope.PawBudget.defaults()};
  }
  function demo(packet) {
    const data=blank("暖爪之家","2026-11",240);
    data.mode="example";
    Object.assign(data.periods[0],{entries:[
      {kind:"settle",ref:"NOV-01",gross:10000,fee:500,refund:1000,received:8500,checked:true},
      {kind:"spend",ref:"NOV-02",paid:8500,checked:true}],
      closing:0,service:{ref:"NOV-03",days:155,short:5,checked:true}});
    data.periods.push({...period("2026-12",240),simulation:packet,entries:[
      {kind:"settle",ref:"DEC-01",gross:15000,fee:1000,refund:2000,received:12000,checked:true},
      {kind:"spend",ref:"DEC-02",paid:9600,checked:true}],
      closing:2400,service:{ref:"DEC-03",days:192,short:2,checked:true}});
    return data;
  }
  function proof(e,refs) {
    check(typeof e.ref==="string"&&/^[A-Z][A-Z0-9-]{2,23}$/.test(e.ref),"凭据代号请用 3–24 位大写字母、数字或短横线，以字母开头");
    check(!refs.has(e.ref),"凭据代号重复，请先核对现有记录");
    refs.add(e.ref);
    check(typeof e.checked==="boolean","核对标记无效");
  }
  function summarize(p,opening,refs) {
    shape(p,"month goal entries closing service simulation");
    month(p.month);
    if(p.goal!==null)int(p.goal,1000000,1);
    if(p.closing!==null)int(p.closing);
    check(Array.isArray(p.entries)&&p.entries.length<=200,"每月最多 200 笔汇总记录");
    const r={month:p.month,goal:p.goal,opening,gross:0,fee:0,refund:0,received:0,paid:0,
      notices:[],rows:[],days:null,short:null,simulation:sim(p.simulation,p.month)};
    for(const e of p.entries) {
      check(e && ["settle","spend"].includes(e.kind),"凭据类型无效");
      const inflow=e.kind==="settle";
      shape(e,inflow?"kind ref gross fee refund received checked":"kind ref paid checked");
      proof(e,refs);
      let delta=0;
      if(inflow){
        int(e.gross,100000000,1);
        int(e.fee);int(e.refund);int(e.received);
        check(e.fee+e.refund<=e.gross,"扣减超过本批毛额。跨月负结算须由机构单独复核");
        delta=e.received-(e.gross-e.fee-e.refund);
      }else int(e.paid,100000000,1);
      const valid=e.checked&&delta===0;
      r.rows.push({delta,valid});
      if(!valid){
        r.notices.push(delta?"有结算批次净额不符，已暂缓计入":"有凭据尚未勾选核对，已暂缓计入");
      }else if(inflow){
        for(const k of ["gross","fee","refund","received"])r[k]+=e[k];
      }else r.paid+=e.paid;
    }
    r.balance=opening+r.received-r.paid;
    if(r.balance<0)r.notices.push("支出超过期初余额和已核对入账之和");
    if(r.balance>100000000)r.notices.push("余额超出本工具的月末核对范围");
    r.diff=p.closing===null?null:p.closing-r.balance;
    if(r.diff===null)r.notices.push("请独立核对月末基金余额");
    else if(r.diff!==0)r.notices.push("月末对账数与计算余额不符");
    r.closed=!r.notices.length;
    if(p.service!==null){
      const v=p.service;
      shape(v,"days short ref checked");
      proof(v,refs);
      if(v.days!==null)int(v.days,1000000);
      if(v.short!==null)int(v.short,28);
      check(v.days!==null||v.short!==null,"请至少填写一项服务观察");
      if(v.checked){r.days=v.days;r.short=v.short}
      else r.notices.push("服务日志尚未勾选核对，月报暂不计入");
    }
    r.notices=[...new Set(r.notices)];
    return r;
  }
  function analyze(book){
    shape(book,"schema mode name periods budget");
    check(book.schema===VERSION&&["draft","example"].includes(book.mode),"此文件不是可用的 PawTwin 机构账本");
    check(typeof book.name==="string"&&/^[\p{L}\p{N} ·.'’&()（）-]{1,38}$/u.test(book.name)&&book.name.trim()===book.name,"请使用 1–38 个字符的机构简称，不含联系方式或特殊符号");
    scope.PawBudget.normalize(book.budget);
    check(Array.isArray(book.periods)&&book.periods.length>=1&&book.periods.length<=120,"账本需要 1 至 120 个月");
    const refs=new Set(), list=[];
    for(const p of book.periods){
      const last=list.at(-1);
      if(last)check(last.closed && !last.notices.length && next(last.month)===p.month,"跨月前请完成对账，月份必须连续");
      const row=summarize(p,last?.balance??0,refs);
      row.change=last?.short!=null && row.short!=null ? row.short-last.short : null;
      list.push(row);
    }
    check(JSON.stringify(book).length<=4900000,"账本过大，请分期保存");
    return list;
  }
  function advance(book){
    const s=analyze(book).at(-1);
    check(s.closed&&!s.notices.length,"请先处理对账差异与待核凭据");
    const updated=structuredClone(book);
    updated.periods.push(period(next(s.month),s.goal));
    analyze(updated);
    return updated;
  }
  function disclose(book,index) {
    const r=analyze(book)[index];
    check(r?.closed&&!r.notices.length,"核对完成前不可生成对外摘要");
    const {month,goal,opening,gross,fee,refund,received,paid,balance,days,short,change}=r;
    // A strict allowlist excludes the alias, evidence codes, scenarios and the private worksheet.
    return {example:book.mode==="example",month,goal,opening,gross,fee,refund,
            received,paid,balance,days,short,change,actual:0};
  }
  scope.PawLedger=Object.freeze({analyze,advance,blank,demo,sen,sim,disclose});
})(globalThis);
