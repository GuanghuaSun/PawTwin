// These checks run offline with Node.js 24. No browser profile or package install.
import assert from "node:assert/strict";
import {bookmark, resolveBookmark} from "../src/pals47/bookmark.js";
import {framing} from "../src/studio/framing.js";
const catalog = {cat04:{name:"Maple",id:"cat04"},dog30:{name:"Toffee",id:"dog30"}};
for (const {name,id} of Object.values(catalog)) {
  for (let chapter=1;chapter<=12;chapter++) {
    for (const owner of [true,false]) {
      const label=bookmark(name,owner,chapter);
      assert.deepEqual(resolveBookmark(catalog,"  "+label.toLowerCase()+"  "),{id,owner,chapter});
    }
  }
}
assert.equal(bookmark("Maple",true,null),"");
assert.equal(bookmark("Milo!",false,2),"");
assert.equal(bookmark("Milo",false,13),"");
for (const bad of ["maple-pet","maple-pet-00","maple-pet-13","maple-me-4","MAPLE-ME-12-PET","other-me-01",null,42,"A".repeat(90)]){
  assert.equal(resolveBookmark(catalog,bad),null);
}
assert.equal(resolveBookmark({...catalog,cat05:{name:"maple",id:"cat05"}},"MAPLE-PET-01"),null);
assert.deepEqual(framing(960,480,0,[250,500]),{print:[0,0,480,480],model:[30,30,450,450]});
assert.deepEqual(framing(960,480,0,[750,500]).print,[480,0,960,480]);
assert.deepEqual(framing(321,217,10,[1000,0]).print,[146,0,321,175]);
assert.deepEqual(framing(321,217,10,null).print,[32,21,289,196]);
let count=0;
for(const [w,h] of [[64,377],[301,153],[111,472],[641,641],[1920,320]]){
  for(let crop=0;crop<=30;crop++){
    for(const focus of [null,[0,0],[1,999],[502,489],[1000,1000]]){
      const {print:[x,y,r,b],model:[l,t,m,n]}=framing(w,h,crop,focus);
      assert.ok(0<=x&&x<=l&&l<m&&m<=r&&r<=w);
      assert.ok(0<=y&&y<=t&&t<n&&n<=b&&b<=h);
      if(focus) assert.equal(r-x,b-y);
      assert.ok(Math.abs((m-l)-(n-t))<1);
      count++;
    }
  }
}
console.log("Chapter round trips and "+count+" framing cases passed.");
