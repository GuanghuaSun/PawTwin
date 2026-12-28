// Run with Node 22+. No browser, network or uploaded image is needed.
import assert from "node:assert/strict";
import {readFileSync} from "node:fs";
import {createHash} from "node:crypto";
import "../src/shelter35/budget.js";
const file=rel=>readFileSync(new URL(rel,import.meta.url));
const moduleURL=code=>"data:text/javascript;base64,"+Buffer.from(code).toString("base64");
const frame=moduleURL(file("../src/studio/framing.js"));
const studio=file("../src/studio/studio.js").toString().replace('"/framing.js"',JSON.stringify(frame));
const {shortlistLead,needsUpscale}=await import(moduleURL(studio));
const {framing}=await import(frame);
const frameTests=[
  [160,120,0,null,true],[255,400,0,null,true],[256,400,0,null,false],
  [400,256,0,[500,500],false],[300,310,10,[0,1000],true],[512,512,20,null,false]
];
for(const [w,h,crop,focus,result] of frameTests)
  assert.equal(needsUpscale(framing(w,h,crop,focus).print),result);
const art=moduleURL(file("../src/pals47/card.js"));
const marks=moduleURL(file("../src/pals47/bookmark.js"));
const mail=file("../src/pals47/mail.js").toString().replace('"/card48.js"',JSON.stringify(art)).replace('"/bookmark.js"',JSON.stringify(marks));
const {stampFor}=await import(moduleURL(mail));
const order=(kind,amount)=>Object.freeze({kind,amount});
const food=order("food",1000),care=order("care",840),end=order("adopted",0);
let stampChecks=0;
for(const [net,spent,updates,stamp] of [
  [0,0,[],""],[1840,0,[],""],[1840,0,[end],""],[1840,1000,[food],"food"],
  [1840,840,[care],"care"],[1840,1840,[end,care,food],"both"],[1840,1840,[food],""],
  [1840,1000,[order("draft",1000)],""],[999,1000,[food],""],
  [1840,1000,[order("food","1000")],""],[2000,2000,[food,food],"food"]
]){
  assert.equal(stampFor(Object.freeze({net,spent,updates:Object.freeze(updates)})),stamp);
  stampChecks++;
}
const raw=file("../tests/reference41.json");
assert.equal(createHash("sha256").update(raw).digest("hex"),"b3c24417e79ce21dd04715ce4fa0ad36177f1a7f54497ca99cb21ebb5c1a03d1");
const table=JSON.parse(raw);
const rows=Object.keys(table).filter(k=>k.startsWith("test/")).map(k=>table[k]);
assert.equal(rows.length,20);
const counts=(model,k)=>{
  const exposure=new Map();
  for(const row of rows)for(const [pet] of row[model].slice(0,k))
    exposure.set(pet,(exposure.get(pet)||0)+1);
  return [...exposure.values()];
};
const weights={first:counts("dinov2",1),three:counts("dinov2",3),color:counts("hsv",1),
  single:[1],uniform:Array(60).fill(1)};
const {compare,capacity}=globalThis.PawBudget;
const sample={gifts:10,gift:20,minutes:5,gb:2,tax:true};
const data=capacity(sample);
assert.deepEqual(Object.fromEntries(Object.entries(data).map(([k,v])=>[k,v.care])),
  {single:3680,first:17607,three:18137,color:17343,uniform:18342});
assert.equal(data.single.separate,12105);
assert.equal(compare(sample).care,18400);
assert.equal(compare(sample).costs,14105);
assert.throws(()=>capacity({...sample,gifts:1001}),RangeError);
assert.throws(()=>capacity({...sample,gifts:-1}),RangeError);
assert.throws(()=>capacity({...sample,gifts:1.2}),RangeError);
assert.throws(()=>capacity({...sample,minutes:1441}),RangeError);
assert.throws(()=>capacity({...sample,gift:14.64}),RangeError);
assert.throws(()=>capacity({...sample,pet:"real record"}),TypeError);

// Independent calculation. Propagate a per-pet count distribution, saturating at the cap.
function exact(items,n,net,review,base){
  const total=BigInt(items.reduce((s,v)=>s+v,0)),cap=Math.floor(5000/net);
  const denom=total**BigInt(n);
  const cache=new Map();
  let all=0n;
  for(const count of items){
    if(!cache.has(count)){
      const w=BigInt(count),bins=Array(cap+1).fill(0n);
      bins[0]=1n;
      for(let j=0;j<n;j++){
        bins[cap]=bins[cap]*total+bins[cap-1]*w;
        for(let i=cap-1;i>0;i--)bins[i]=bins[i]*(total-w)+bins[i-1]*w;
        bins[0]*=total-w;
      }
      assert.equal(bins.reduce((a,b)=>a+b),denom);
      cache.set(count,bins.reduce((z,v,i)=>z+v*BigInt(i),0n));
    }
    all+=cache.get(count);
  }
  const nearest=v=>Number(v/denom+((v%denom)*2n>=denom?1n:0n));
  return {featured:items.length,accepted100:nearest(100n*all),missed100:nearest(100n*(denom*BigInt(n)-all)),
          care:nearest(all*BigInt(net)),separate:base+nearest(all*BigInt(review))};
}
let checked=0;
for(const gift of [5,10,20])for(const gifts of [0,1,2,3,5,6,10,12,13,59,100,999,1000]){
  const s={gifts,gift,minutes:[0,5,1440][gifts%3],gb:gifts%2?2:4,tax:gifts%4<2};
  const ledger=JSON.stringify(s), results=capacity(Object.freeze(s));
  const net=gift*97-100, review=s.minutes*50;
  const base=Math.round(((s.gb===2?12:24)+.5)*4.1515*(s.tax?1.08:1)*100)+6000;
  for(const [name,items] of Object.entries(weights)){
    assert.deepEqual(results[name],exact(items,gifts,net,review,base));
    checked++;
  }
  assert.equal(JSON.stringify(s),ledger);
}
const probe=table["queries/cat.jpg"].dinov2.map(([,score])=>({score,drops:[0,0,0,0]}));
assert.deepEqual(shortlistLead(probe),{index:0,gap:0.06761});
probe[0].drops=[.06761,.2,.2,-.2];
probe[2].drops=[0,0,-.1,0];
const saved=JSON.stringify(probe);
assert.deepEqual(shortlistLead(probe,0),{index:null,gap:0});
assert.deepEqual(shortlistLead(probe,1),{index:null,gap:.000379});
assert.deepEqual(shortlistLead(probe,2),{index:2,gap:.099621});
assert.deepEqual(shortlistLead(probe,3),{index:0,gap:.26761});
assert.equal(shortlistLead(probe,4),null);
assert.equal(shortlistLead(probe.slice(0,2),0),null);
assert.equal(JSON.stringify(probe),saved);
assert.deepEqual(shortlistLead([.001,0,-1].map(score=>({score}))),{index:0,gap:.001});
console.log(JSON.stringify({verified_cases:checked,frame_checks:frameTests.length,stamp_checks:stampChecks,shortlist_checks:8,sample:data}));
