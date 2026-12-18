const assert = require("node:assert/strict");
const fs = require("node:fs"), path = require("node:path");
const base=fs.existsSync(path.join(__dirname,"../../data/addons21/sequoia_spelling/web_assets.py"))?"data/addons21":"src";
const py=fs.readFileSync(path.join(__dirname,"../..",base,"sequoia_spelling/web_assets.py"),"utf8");
const code=["spellingDiff","escHtml"].map(name=>{
  const i=py.indexOf("  function "+name+"(");
  assert(i>=0);
  return py.slice(i,py.indexOf("\n  }}",i)+5).replaceAll("{{","{").replaceAll("}}","}");
}).join("\n");
const diff=Function(code+"\nreturn spellingDiff")();
for (const [typed,word,bad,fix] of [
  ["aple","apple","","p"],["heello","hello","e",""],["teh","the","eh","he"],
  ["cafe","café","e","é"],["كاب","كتاب","","ت"],["か","が","か","が"],
  ["가나","가다","나","다"],["","","",""],["","word","","word"],
  ["a😀","a😃","😀","😃"],["x".repeat(300),"no","","no"]
]) {
  const html=diff(typed,word);
  const text=k=>Array.from(html.matchAll(/class="sq-diff-(\w+)">([^<]*)</g)).filter(m=>m[1]!==k).map(m=>m[2]).join("");
  assert.equal(text("bad"),word);
  for(const [key,v] of [["bad",bad],["fix",fix]]) {
    assert.equal(Array.from(html.matchAll(/class="sq-diff-(\w+)">([^<]*)</g)).filter(m=>m[1]===key).map(m=>m[2]).join(""),v);
  }
}
assert(!diff("<img>","a").includes("<img>"));
console.log("PASS spelling alignment, swap, Unicode, markup and length cap");
for(const [raw,key] of [["strtegy","drop"],["straategy","add"],["strtaegy","swap"],["strxtegy","sub"]]){
  const errors=[];
  diff(raw,"strategy",errors);
  assert.deepEqual(errors,[key]);
}
console.log("PASS error attribution");
