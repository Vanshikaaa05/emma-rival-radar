"""Turn the plain site/ folder into public/ where everything is encrypted behind the team password.
public/index.html is only a login box; app.enc and data.enc are unreadable without the password."""
import os, shutil, base64
from crypt_tool import encrypt, password, R, ITER

pw = password()
S, P = os.path.join(R, "site"), os.path.join(R, "public")
shutil.rmtree(P, ignore_errors=True); os.makedirs(P)
import os as _o
salt = _o.urandom(16)
open(os.path.join(P, "app.enc"), "wb").write(encrypt(pw, open(os.path.join(S, "index.html"), "rb").read(), salt))
open(os.path.join(P, "data.enc"), "wb").write(encrypt(pw, open(os.path.join(S, "data.json"), "rb").read(), salt))
logo = open(os.path.join(R, "assets", "Logo Orange.svg"), "rb").read()
logo_uri = "data:image/svg+xml;base64," + base64.b64encode(logo).decode()

SHELL = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><meta name="robots" content="noindex,nofollow">
<title>Emma Rival Radar</title>
<style>
body{margin:0;min-height:100vh;display:flex;align-items:center;justify-content:center;background:#fafafa;font-family:Inter,system-ui,Segoe UI,Arial,sans-serif;color:#1a1a1a}
form{background:#fff;border:1px solid #e6e6e6;border-radius:14px;padding:36px 32px;width:min(360px,86vw);box-shadow:0 2px 14px rgba(0,0,0,.05)}
img{height:30px;display:block;margin:0 0 22px}h1{font-size:20px;margin:0 0 6px}p{margin:0 0 20px;color:#666;font-size:14px}
input[type=password]{width:100%;box-sizing:border-box;padding:11px 12px;border:1px solid #d5d5d5;border-radius:8px;font-size:15px}
button{width:100%;margin-top:12px;padding:11px;border:0;border-radius:8px;background:#FF8900;color:#fff;font-size:15px;font-weight:600;cursor:pointer}
button:disabled{opacity:.6;cursor:wait}label{display:block;margin-top:12px;font-size:13px;color:#666}#err{color:#b3261e;font-size:13px;margin-top:10px;min-height:16px}
</style></head><body>
<form id="f"><img src="%%LOGO%%" alt="Emma"><h1>Rival Radar</h1><p>Internal. Enter the team password.</p>
<input type="password" id="pw" autocomplete="current-password" autofocus placeholder="Password">
<label><input type="checkbox" id="rm"> Remember on this device</label>
<button id="go">Open</button><div id="err"></div></form>
<script>
var ITER=%%ITER%%,cache={salt:null,key:null},ofetch=window.fetch.bind(window);
function sget(k){try{return sessionStorage.getItem(k)||localStorage.getItem(k)}catch(e){return null}}
async function getKey(pw,salt){
  var s=btoa(String.fromCharCode.apply(null,salt))+"|"+pw;if(cache.salt===s)return cache.key;
  var base=await crypto.subtle.importKey("raw",new TextEncoder().encode(pw),"PBKDF2",false,["deriveKey"]);
  cache.key=await crypto.subtle.deriveKey({name:"PBKDF2",salt:salt,iterations:ITER,hash:"SHA-256"},base,{name:"AES-GCM",length:256},false,["decrypt"]);
  cache.salt=s;return cache.key}
async function load(url,pw){
  var r=await ofetch(url,{cache:"no-store"});if(!r.ok)throw new Error("load");
  var b=new Uint8Array(await r.arrayBuffer());
  return crypto.subtle.decrypt({name:"AES-GCM",iv:b.slice(16,28)},await getKey(pw,b.slice(0,16)),b.slice(28))}
async function open(pw,remember){
  var html=new TextDecoder().decode(await load("app.enc?t="+Date.now(),pw));
  try{(remember?localStorage:sessionStorage).setItem("rr",pw)}catch(e){}
  window.fetch=function(u,o){
    if(String(u).indexOf("data.json")===0)return load("data.enc?t="+Date.now(),pw).then(function(buf){return new Response(buf,{status:200,headers:{"Content-Type":"application/json"}})});
    return ofetch(u,o)};
  document.open();document.write(html);document.close()}
document.getElementById("f").addEventListener("submit",async function(e){
  e.preventDefault();var b=document.getElementById("go"),er=document.getElementById("err");b.disabled=true;er.textContent="";
  try{await open(document.getElementById("pw").value,document.getElementById("rm").checked)}
  catch(x){er.textContent="Wrong password, or the data is not available yet.";b.disabled=false}});
var saved=sget("rr");if(saved)open(saved,false).catch(function(){try{sessionStorage.removeItem("rr");localStorage.removeItem("rr")}catch(e){}});
</script></body></html>"""
open(os.path.join(P, "index.html"), "w", encoding="utf-8").write(SHELL.replace("%%LOGO%%", logo_uri).replace("%%ITER%%", str(ITER)))
print("protected site ready:", P)
