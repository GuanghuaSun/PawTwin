// Independent scenarios. Neither calculator accepts donation or animal records.
(function (scope) {
  "use strict";

  const keys = ["operator", "sponsor", "grant"];
  const maxMonthly = 99999;
  const maxReserve = 999999;
  const cash = n => (n < 0 ? "−" : "") + "RM" + Math.abs(n).toLocaleString("en-US");
  // Preserve the original worksheet's numeric plan IDs. They no longer denote prices.
  const planGB = new Map([[48,2],[96,4]]);
  const monthlyVisitors = 1000;
  const maxMinutes = 1440;
  const scenarios = new WeakMap();
  const initial = Object.freeze({gifts:10, gift:20, minutes:5, gb:2, tax:true});

  function hostingSen(gb,tax) {
    // USD cents including the snapshot, BNM 2026-12-24 rate scaled by 10,000.
    // Apply the optional cloud tax before rounding to whole sen.
    const usdCents = (gb===2 ? 1200 : 2400) + 50;
    return Math.round(usdCents * 41515 * (tax ? 108 : 100) / 1000000);
  }

  const roundedHost = gb => Math.round(hostingSen(gb,false)/100);

  function defaults() {
    return {
      hosting:48, volunteerHours:0, reserve:0,
      sources:Object.fromEntries(keys.map(key => [key, {amount:0, months:12, status:"planned"}]))
    };
  }

  function shape(object, expected) {
    if (!object || typeof object !== "object" || Array.isArray(object) ||
        Reflect.ownKeys(object).length !== expected.length ||
        expected.some(k => !Object.getOwnPropertyDescriptor(object, k)?.enumerable ||
                           !Object.hasOwn(Object.getOwnPropertyDescriptor(object, k), "value"))) {
      throw new TypeError("Unexpected operating budget fields");
    }
    const proto = Object.getPrototypeOf(object);
    if (proto !== null && Object.getPrototypeOf(proto) !== null) throw new TypeError("Plain records only");
  }

  function integer(value, lo, hi) {
    if (!Number.isSafeInteger(value) || value < lo || value > hi) throw new RangeError("Invalid budget value");
    return value;
  }

  function compare(scenario) {
    shape(scenario,["gifts","gift","minutes","gb","tax"]);
    const {gifts,gift,minutes,gb,tax} = scenario;
    integer(gifts,0,monthlyVisitors);
    integer(minutes,0,maxMinutes);
    if (![5,10,20].includes(gift) || ![2,4].includes(gb) || typeof tax !== "boolean")
      throw new RangeError("Unknown scenario option");
    // All monetary results are integer sen. Each full gift is for one pet only.
    const hosting = hostingSen(gb,tax), operations = hosting + 6000;
    const gross = gift * 100, fee = 100 + Math.floor((3*gross + 50)/100);
    const net = gross - fee, review = minutes * 50;
    const care = gifts * net, staff = review * gifts, costs = operations + staff;
    const perCase = Math.floor(5000/net);
    const target = net > review ? Math.ceil(operations/(net-review)) : null;
    return {hosting,operations,fee,net,review,care,staff,costs,difference:care-costs,
            perCase,cases:Math.ceil(gifts/perCase),target:target>monthlyVisitors ? null : target};
  }

  // Counts of cases with one, two, ... appearances in the 20 non-demo queries.
  // "three" weights all 60 shortlist slots equally. The single-pet and uniform rows are boundary scenarios.
  const exposure = Object.freeze({
    single:[1], first:[14,3], three:[25,9,3,2], color:[13,2,1], uniform:[60]
  });

  function capacity(s) {
    const quote=compare(s);
    const n=s.gifts, cap=Math.min(quote.perCase,n);
    const answer={};
    for (const [name,counts] of Object.entries(exposure)) {
      const total=counts.reduce((sum,count,j)=>sum+count*(j+1),0);
      const den=BigInt(total)**BigInt(n);
      // E[min(X, cap)] = cap - sum_{j<cap} (cap-j) P(X=j).
      // A case has binomial X. Linearity works even though cases are dependent.
      let accepted=0n;
      for(let i=0;i<counts.length;i++){
        const weight=BigInt(i+1), rest=BigInt(total)-weight;
        let choose=1n, value=BigInt(cap)*den;
        for(let j=0;j<cap;j++){
          value-=BigInt(cap-j)*choose*(weight**BigInt(j))*(rest**BigInt(n-j));
          choose=choose*BigInt(n-j)/BigInt(j+1);
        }
        accepted+=BigInt(counts[i])*value;
      }
      if(accepted<0n||accepted>BigInt(n)*den)throw new RangeError("Invalid case capacity");
      // Expected amounts stay rational until presentation. No simulated ledger is changed.
      const round=value=>Number((2n*value+den)/(2n*den));
      answer[name]={
        featured:counts.reduce((sum,v)=>sum+v,0),
        accepted100:round(100n*accepted),
        missed100:round(100n*(BigInt(n)*den-accepted)),
        care:round(accepted*BigInt(quote.net)),
        separate:quote.operations+round(accepted*BigInt(quote.review))
      };
    }
    return answer;
  }


  function normalize(state) {
    shape(state, ["hosting", "volunteerHours", "reserve", "sources"]);
    if (!planGB.has(state.hosting)) throw new RangeError("Unknown host plan");
    shape(state.sources, keys);
    const sources = {};
    for (const key of keys) {
      const item = state.sources[key];
      shape(item, ["amount","months","status"]);
      if (!["secured","planned"].includes(item.status)) throw new TypeError("Invalid funding status");
      sources[key] = {
        amount:integer(item.amount,0,maxMonthly), months:integer(item.months,1,12), status:item.status
      };
    }
    return {hosting:state.hosting, volunteerHours:integer(state.volunteerHours,0,2),
            reserve:integer(state.reserve,0,maxReserve), sources};
  }

  function calc(state) {
    const b = normalize(state);
    const monthlyCost = roundedHost(planGB.get(b.hosting)) + 2 * 30;
    const monthlyCash = monthlyCost - b.volunteerHours * 30;
    const annualCost = monthlyCost * 12, annualCash = monthlyCash * 12;
    let balance = b.reserve, firstGap = null, gap = 0, secured = 0, planned = 0;
    const months = [];
    const renewals = [];
    for (let month = 1; month <= 12; month++) {
      const row = {month, opening:balance, secured:0, planned:0, expense:monthlyCash};
      for (const key of keys) {
        const source = b.sources[key];
        if (month <= source.months) row[source.status] += source.amount;
        if (month === source.months && source.status === "secured" && source.amount) {
          renewals.push({key, month, amount:source.amount});
        }
      }
      // An unresolved shortfall carries forward. Do not invent a rescue transfer.
      balance += row.secured - monthlyCash;
      secured += row.secured;
      planned += row.planned;
      if (balance < 0 && firstGap === null) firstGap = month;
      gap = Math.max(gap, -balance);
      months.push({...row, balance});
    }
    return {monthlyCost,monthlyCash,annualCost,annualCash,secured,planned,firstGap,gap,
            closing:balance,months,renewals};
  }

  function example() {
    return {
      hosting:48, volunteerHours:2, reserve:64,
      sources:{
        operator:{amount:20,months:12,status:"secured"},
        sponsor:{amount:32,months:6,status:"secured"},
        grant:{amount:16,months:12,status:"planned"}
      }
    };
  }

  function mount(root,state,onChange,english=false) {
    const t=(zh,en)=>english?en:zh;
    const names={
      operator:t("运营方自筹","Operator"),
      sponsor:t("企业赞助","Sponsor"),
      grant:t("小额运营补助","Grant")
    };
    const monthName=n=>t("第 "+n+" 月","Month "+n);
    const options = (choices,current) => choices.map(([v,label]) =>
      '<option value="'+v+'"'+(v===current?" selected":"")+'>'+label+'</option>').join("");
    const select = (id,label,choices,current) =>
      '<label>'+label+'<select id="b35-'+id+'">'+options(choices,current)+'</select></label>';
    const numberField = (id, label, value, max) =>
      '<label>'+label+'<input type="number" id="b35-'+id+'" inputmode="numeric" required min="0" max="'+max+'" step="1" value="'+value+'"></label>';
    function inputs(b) {
      const rows = keys.map(key => {
        const source = b.sources[key];
        const title = names[key];
        return '<div class="b35-line"><strong>'+title+'</strong>'+
          numberField(key+"-amount",title+t("每月金额（RM）"," monthly (RM)"),source.amount,maxMonthly)+
          select(key+"-months",title+t("期限"," duration"),Array.from({length:12},(_,i)=>[i+1,(i+1)+t(" 个月",i?" months":" month")]),source.months)+
          select(key+"-status",title+t("状态"," status"),[["planned",t("意向","Planned")],["secured",t("已落实","Secured")]],source.status)+
          '</div>';
      }).join("");
      return '<div class="b35-costs">'+
        select("hosting",t("每月托管含快照","Hosting + snapshot"),[...planGB].map(([id,gb])=>[id,gb+" GB ≈ RM"+roundedHost(gb)]),b.hosting)+
        select("volunteerHours",t("每月志愿维护","Volunteer time / month"),[[0,t("0 小时","0 hours")],[1,t("1 小时","1 hour")],[2,t("2 小时","2 hours")]],b.volunteerHours)+
        numberField("reserve",t("初始运营储备（RM）","Initial reserve (RM)"),b.reserve,maxReserve)+'</div>'+
        '<p class="b35-note">' + t("年度预算按每月 1,000 名活跃用户估算。含 CPU 推理与快照，税前按整令吉取近似值。每月维护 2 小时，每小时 RM30，志愿工时也计入总成本。","For 1,000 monthly visitors. Hosting includes CPU inference and a snapshot, rounded to whole ringgit before tax. Maintenance costs two hours at RM30 per hour, including donated time.") + '</p>'+
        '<h3>' + t("谁承担运营费？","Who covers operations?") + '</h3>'+
        '<p class="b35-note">' + t("只把能自由用于运营的经费填在这里。每笔从第 1 月起按月计算，单次补助选 1 个月。初始储备勿重复计入。","Enter only funds available for operations. Funding starts in month 1. Select one month for a one-time grant. Count initial reserves only once.") + '</p>'+
        '<div class="b35-line b35-head" aria-hidden="true"><span>' + t("来源","Source") + '</span><span>' + t("每月金额（RM）","Monthly (RM)") + '</span><span>' + t("持续时间","Duration") + '</span><span>' + t("状态","Status") + '</span></div>'+rows+
        '<p class="b35-note">' + t("选择“已落实”表示假设每月如期可用，仅供测算。意向单列，未计入余额。所有金额填整数。","Secured amounts are assumed to arrive on time. Planned contributions stay outside the balance. Use whole numbers.") + '</p>';
    }

    function dashboard(b) {
      const c = calc(b);
      const alert = c.firstGap !== null;
      const peak = Math.max(b.reserve, ...c.months.map(m=>Math.abs(m.balance)),1);
      const bars = c.months.map(row=>{
        const y = Math.abs(row.balance)*50/peak;
        return '<div title="'+monthName(row.month)+' · '+cash(row.balance)+'"><i class="'+
          (row.balance<0?"b35-down":"b35-up")+'" style="height:'+y.toFixed(3)+'%"></i><span>'+row.month+'</span></div>';
      }).join("");
      const when = c.renewals.map(r=>{
        const reminder = r.month===1?t("本月","this month"):monthName(r.month-1);
        return '<li>'+names[r.key] + t(
          '每月 '+cash(r.amount)+'，'+monthName(r.month)+'到期。建议'+reminder+'确认续期或替代来源。',
          ' funding of '+cash(r.amount)+' per month ends in month '+r.month+'. Check renewal '+(r.month===1?reminder:"in month "+(r.month-1))+'.'
        )+'</li>';
      });
      const rows = c.months.map(r=>
        '<tr><th scope="row">'+r.month+'</th><td>'+cash(r.opening)+'</td><td>'+cash(r.secured)+'</td><td>'+
          cash(r.planned)+'</td><td>'+cash(r.expense)+'</td><td class="'+(r.balance<0?"b35-deficit":"")+'">'+cash(r.balance)+'</td></tr>'
      ).join("");
      const info = (term,value) => '<div><dt>'+term+'</dt><dd>'+cash(value)+'</dd></div>';
      return '<div class="b35-total"><p>' + t("未来 12 个月 · 假设测算","12-month forecast · simulation") + '</p><h3>'+
        (alert?t(monthName(c.firstGap)+'起出现缺口','Shortfall from month '+c.firstGap):t('12 个月内资金充足','All 12 months covered'))+
        '</h3><p>'+(alert?t('全年仍需补足 <b>'+cash(c.gap)+'</b>，请在出现缺口前落实经费。','Secure another <b>'+cash(c.gap)+'</b> before the shortfall begins.'):
          t('第 12 月末预计结余 <b>'+cash(c.closing)+'</b>。下一年度仍须确认来源。','Expected year-end balance <b>'+cash(c.closing)+'</b>. Confirm funding for next year separately.'))+
        '</p></div><dl class="b35-stats">'+
        info(t("月现金开支","Monthly cash cost"),c.monthlyCash)+info(t("月总成本","Monthly total cost"),c.monthlyCost)+
        info(t("全年现金开支","Yearly cash cost"),c.annualCash)+info(t("全年总成本","Yearly total cost"),c.annualCost)+
        info(t("全年已落实假设","Secured for the year"),c.secured)+info(t("全年意向","Planned for the year"),c.planned)+
        '</dl><h3>' + t("每月末运营余额","Operating balance at month end") + '</h3><p class="b35-note">'+t("期初 ","Opening ")+cash(b.reserve)+t("　·　年末 "," · Closing ")+cash(c.closing)+'</p>'+
        '<div class="b35-graph" aria-hidden="true">'+bars+'</div>'+
        '<p class="b35-note">' + t("上方为结余，下方为累计缺口。负值表示尚缺的资金，未假设可以透支或挪用粮食基金。","Bars below the line show an unfunded shortfall. This scenario allows no overdraft or diversion of care funds.") + '</p>'+
        '<h3>' + t("到期提醒","Renewals") + '</h3>'+(when.length?'<ul>'+when.join("")+'</ul>':'<p class="b35-note">' + t("尚未假设任何经费已落实。可先核对运营方预算，再讨论企业赞助或专项补助。","No secured income yet. Check the operating budget before seeking sponsorship or grants.") + '</p>')+
        '<details><summary>' + t("查看 12 个月现金流","Show 12 months of cash flow") + '</summary><div class="b35-scroll" tabindex="0" role="region" aria-label="'+t("运营现金流，窄屏可横向滚动","Operating cash flow. Scroll sideways on small screens.")+'">'+
        '<table><thead><tr><th>' + t("月次","Month") + '</th><th>' + t("期初","Opening") + '</th><th>' + t("已落实","Secured") + '</th><th>' + t("意向","Planned") + '</th><th>' + t("开支","Costs") + '</th><th>' + t("期末","Closing") + '</th></tr></thead><tbody>'+rows+
        '</tbody></table></div><p class="b35-note">' + t("期末余额等于期初余额加上已落实的月经费，再减现金开支。意向不参与计算。","The closing balance equals opening funds plus secured income minus cash costs. Planned income is excluded.") + '</p></details>';
    }

    function scenarioInputs(s) {
      return numberField("gifts",t("意向人数（0–1,000）","Offers (0–1,000)"),s.gifts,monthlyVisitors)+
        select("gift",t("每人一笔","One gift each"),[5,10,20].map(rm=>[rm,"RM "+rm]),s.gift)+
        numberField("minutes",t("每笔合计工时（分钟）","Staff minutes per gift"),s.minutes,maxMinutes)+
        select("gb",t("主机内存","Server memory"),[[2,"2 GB"],[4,"4 GB"]],s.gb)+
        '<label class="b50-tax"><input type="checkbox" id="b35-tax"'+(s.tax?" checked":"")+'>'+
        t("假设云服务适用 8% 税费","Assume 8% tax on hosting")+'</label>';
    }

    function caseResults(s){
      const data=capacity(s);
      const names={
        single:t("都选同一只","One pet only"),
        first:t("DINOv2 首位","DINOv2 first"),
        three:t("DINOv2 三选一","DINOv2 any of three"),
        color:t("颜色首位","Color first"),
        uniform:t("60 只等概率","All 60 equally")
      };
      const amount=v=>"RM "+Math.floor(v/100).toLocaleString("en-US")+"."+String(v%100).padStart(2,"0");
      const count=v=>(v/100).toFixed(2).replace(/\.00$/,"");
      const offered=Math.max(1,compare(s).care);
      const pct=v=>Math.min(100,Math.round(v*100/offered));
      const {three,first}=data;
      const label=t("各行的意向笔数相同。条形表示可接收净额占比。装不下的整笔资助留给资助人。","Same offers in each row. Bars show the share of potential net accepted. Unfilled gifts stay with the giver.");
      const head=t("当大家都选同一只","When everyone picks the same pet");
      const rows=Object.entries(data).map(([k,d])=>
        '<tr data-plan="'+k+'"><th scope="row">'+names[k]+'</th><td>'+d.featured+'</td>'+
        '<td>'+count(d.accepted100)+'</td><td>'+count(d.missed100)+'</td>'+
        '<td><div class="case64-net"><meter aria-hidden="true" min="0" max="100" value="'+pct(d.care)+'"></meter>'+
        '<b>'+amount(d.care)+'</b></div></td><td>'+amount(d.separate)+'</td></tr>').join("");
      const lead=t("假如 "+s.gifts+" 人各想资助 RM "+s.gift+"，集中在一只宠物时，预计留给照护的净额为 "+amount(data.single.care)+"。",
                   "With "+s.gifts+" offers of RM "+s.gift+" for one pet, "+amount(data.single.care)+" would reach care.");
      const note=t("三位候选等概率被选中时，模拟照护净额为 "+amount(three.care)+"。只选第一位时为 "+amount(first.care)+"。",
                   "If all three suggestions have equal chances, expected care is "+amount(three.care)+". Choosing only the first gives "+amount(first.care)+".");
      return '<div class="case64-intro"><h3>'+head+'</h3><p>'+lead+" "+note+'</p></div>'+
        '<div class="case64-table" tabindex="0" role="region" aria-label="'+head+'"><table><caption>'+label+'</caption>'+
        '<thead><tr>'+[t("选择假设","Choice rule"),t("候选数","Possible pets"),t("接收笔数","Accepted"),t("未接收笔数","Unfilled"),t("照护净额","Net for care"),t("另筹成本","Separate cost")].map(x=>'<th scope="col">'+x+'</th>').join("")+
        '</tr></thead><tbody>'+rows+'</tbody></table></div>'+
        '<p class="b35-note">'+t("依据 Shortlist Lab 中 20 张非示例照片，按每个位置出现的次数重复独立抽取，每只个案起始额度为净额 RM50。表中是均值，仅整笔接收。未计主动改选小额、补足尾款和无宠入口。只计接收后的工时，拒收也可能产生费用。选择概率是假设。",
         "Shortlist Lab measured 20 non-demo queries. The model rows draw independently from their listed positions, with replacement. Each pet starts with RM 50 of net capacity. Only whole gifts count. Averages exclude resizing, top-ups and the no-pet route. Staff time covers accepted gifts only. Declines may add work. Choice probabilities are assumptions.")+'</p>';
    }


    function scenarioResults(s) {
      const c=compare(s);
      const amount=n=>"RM "+Math.floor(n/100).toLocaleString("en-US")+"."+String(n%100).padStart(2,"0");
      const signed=(c.difference<0?"−":c.difference>0?"+":"")+amount(Math.abs(c.difference));
      const stat=(label,value,id)=>'<div><dt>'+label+'</dt><dd data-budget="'+id+'">'+value+'</dd></div>';
      const share=(s.gifts/10).toFixed(1)+"%";
      const target=c.target===null?t("无法达到","Unreachable"):c.target;
      return '<dl class="b50-totals">'+
        stat(t("机构照护净额","Shelter net"),amount(c.care),"care")+
        stat(t("另筹成本","Separate costs"),amount(c.costs),"costs")+
        stat(t("净额减成本","Net less costs"),signed,"difference")+'</dl>'+
        '<p>'+t("若 "+share+" 的访客各资助一次，且全部接收。每笔费用 "+amount(c.fee)+"，留给机构 "+amount(c.net)+"。",
                "Assume "+share+" give once and every gift fits. Each gift leaves "+amount(c.net)+" for care after a "+amount(c.fee)+" fee.")+'</p>'+
        '<p>'+t("另筹网站运营费 "+amount(c.operations)+"，机构复核人力 "+amount(c.staff)+"。",
                "Fund operations ("+amount(c.operations)+") and staff time ("+amount(c.staff)+") separately.")+'</p>'+
        '<dl class="b50-needed">'+
        stat(t("净额达到成本所需笔数","Gifts to match costs"),target,"target")+
        stat(t("当前笔数至少需空白个案","Empty cases needed now"),c.cases,"cases")+'</dl>'+
        (c.target===null?'<p class="b35-deficit">'+t("每笔人力已达到或超过净额，增加同类资助也无法抵消固定成本。",
          "Staff time alone costs at least the net per gift. More gifts at this amount cannot close the gap.")+'</p>':"")+
        '<p class="b35-note">'+t("每个案净额上限 RM50，最多接收 "+c.perCase+" 笔同额完整资助。支出不恢复额度。",
          "Each empty pet case fits "+c.perCase+" full gifts at this amount under its RM50 net cap. Spending never restores capacity.")+'</p>';
    }

    // Keep controls local to this instance, including when the language changes.
    const pilot=scenarios.get(root)??{values:initial,open:true,notes:false};
    scenarios.set(root,pilot);
    let current = normalize(state);
    const emit = (value) => { if (typeof onChange==="function") onChange(normalize(value)); };
    root.innerHTML = '<div class="b35">'+
      '<details class="b50"'+(pilot.open?" open":"")+'><summary>'+t("模拟定向资助 · 每月 1,000 名访客","One-time gifts for pets · 1,000 monthly visitors")+'</summary>'+
      '<p class="b35-note">'+t("假设测算，无实测转化率。净额只用于指定宠物，平台抽成 RM0。差额仅供对照，不能用于运营。",
        "Hypothetical participation. All net funds stay with the chosen pets. PawTwin takes RM0. The difference is for comparison only.")+'</p>'+
      '<div class="b50-grid"><div><div class="b50-inputs">'+scenarioInputs(pilot.values)+'</div>'+
      '<p class="b50-error" role="alert" hidden></p><button id="b35-sample" type="button">'+t("恢复示例","Restore example")+'</button></div>'+
      '<div class="b50-results" role="status" aria-atomic="true">'+scenarioResults(pilot.values)+'</div></div>'+
      '<section class="case64">'+caseResults(pilot.values)+'</section>'+
      '<details class="b50-notes"'+(pilot.notes?" open":"")+'><summary>'+t("怎么算的？","How the estimates work")+'</summary>'+
      '<p class="b35-note">'+t("每笔假设费用为 RM1 加 3%。核实、填报、复核的总时间按每小时 RM30 估算。所需笔数向上取整，每增加一笔都另计工时。个案必须有足够额度，不拆单。",
        "Allow RM1 plus 3% per gift and RM30 per hour for verification, entry and review combined. Round the target up, adding staff time for every gift. A full gift stays in one eligible case.")+'</p>'+
      '<p class="b35-note">'+t("按每月主机 US$12 或 US$24 加干净系统快照 US$0.50，汇率 4.1515（2026-12-24），计入可选税费后取整到分。另计每月维护 RM60，未计退款、域名和客服。下方年度预算独立采用税前约数。",
        "Add US$0.50 for a clean snapshot to US$12 or US$24 in monthly hosting. Convert at RM4.1515 per US dollar (24 Dec 2026) and round to sen after optional tax. Add RM60 for maintenance. Refunds, domains and support are excluded. The independent annual budget below uses rounded pre-tax estimates.")+'</p></details></details>'+
      '<div class="b35-bar"><div><h2>' + t("运营经费沙盘","Operating budget") + '</h2><p>' + t("独立估算网站开支。机构粮食基金全部留给机构，平台抽成 RM0。","Estimate operating costs separately. Care funds stay with the shelter. Platform fee RM0.") + '</p></div>'+
      '<div class="b35-actions"><button id="b35-demo" type="button">' + t("试算半年赞助","Try a six-month sponsor") + '</button><button id="b35-reset" type="button">' + t("重置预算","Reset budget") + '</button></div></div>'+
      '<div class="b35-grid"><div class="b35-form"><h3>' + t("运行一年需要什么？","What does a year cost?") + '</h3><div class="b35-inputs"></div>'+
      '<p class="b35-error" role="alert" hidden></p>'+
      '<details><summary>' + t("经费来源如何核对？","How to check funding") + '</summary><ul><li>' + t("运营方先核定支出上限和应急储备，避免把未承诺的收入提前花掉。","Set spending caps and a reserve before making commitments.") + '</li>'+
      '<li>' + t("企业可承担数月主机费用，约定起止、付款周期与退出方式。拒绝以捐助者信息换赞助。","Sponsors can cover hosting for an agreed period. Confirm dates, payment terms and exit options. Keep supporter data private.") + '</li>'+
      '<li>' + t("小额补助先核对是否允许支付运营费用。只许用于动物照护的资金留在机构账上。","Check that each grant permits operating costs. Restricted care funds stay with the shelter.") + '</li>'+
      '<li>'+t("税费、域名、扩容与额外审核暂未计入。缺口无法填补时优先缩减服务并安排交接。","This excludes taxes, domain registration, scaling and extra review time. If unfunded, reduce services and plan a handover.")+'</li></ul></details></div>'+
      '<div class="b35-summary"></div></div></div>';
    const get = selector => root.querySelector(selector);
    const form = get(".b35-inputs"), summary = get(".b35-summary"), warning = get(".b35-error");
    const field = id => get("#b35-"+id);
    const controls=get(".b50-inputs"), result=get(".b50-results"), error=get(".b50-error");
    get(".b50").ontoggle=e=>{pilot.open=e.target.open};
    get(".b50-notes").ontoggle=e=>{pilot.notes=e.target.open};
    function refreshScenario() {
      const bad=[field("gifts"),field("minutes")].find(el=>!el.validity.valid);
      error.hidden=!bad;
      result.hidden=!!bad;
      get(".case64").hidden=!!bad;
      if(bad){
        error.textContent=t("请填写 0 至 "+bad.max+" 的整数。","Enter a whole number from 0 to "+bad.max+".");
        return;
      }
      const values={gifts:Number(field("gifts").value),gift:Number(field("gift").value),
                    minutes:Number(field("minutes").value),gb:Number(field("gb").value),tax:field("tax").checked};
      result.innerHTML=scenarioResults(values);
      get(".case64").innerHTML=caseResults(values);
      pilot.values=values;
    }
    controls.oninput=refreshScenario;
    field("sample").onclick=()=>{
      controls.innerHTML=scenarioInputs(initial);
      refreshScenario();
    };
    function update(b, fresh) {
      const showTable = summary.querySelector("details")?.open;
      if (fresh) form.innerHTML=inputs(b);
      summary.innerHTML=dashboard(b);
      if (showTable) summary.querySelector("details").open=true;
      warning.hidden=true;
      current = b;
    }
    function refresh() {
      const bad = Array.from(form.querySelectorAll("input")).find(control=>!control.validity.valid);
      if (bad) {
        warning.textContent=t("请填写 0 至 "+bad.max+" 的整数。图表与保存内容沿用上次有效输入。","Enter a whole number from 0 to "+bad.max+". The chart keeps the last valid values.");
        warning.hidden=false;
        return;
      }
      const b = normalize(current);
      for (const k of ["hosting","volunteerHours","reserve"]) b[k]=Number(field(k).value);
      for (const k of keys) {
        for (const f of ["amount","months"]) b.sources[k][f]=Number(field(k+"-"+f).value);
        b.sources[k].status=field(k+"-status").value;
      }
      const next = normalize(b);
      update(next,false);
      emit(next);
    }
    form.oninput = event => { if (event.target.tagName==="INPUT") refresh(); };
    form.onchange = event => { if (event.target.tagName==="SELECT") refresh(); };
    field("demo").onclick = () => { update(example(),true); emit(current); };
    field("reset").onclick = () => { update(defaults(),true); emit(current); };
    update(current,true);
  }

  scope.PawBudget = Object.freeze({defaults,normalize,calc,compare,capacity,mount});
})(globalThis);
