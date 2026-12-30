(() => {
const lang=document.documentElement.lang||"es";
const en=lang==="en";
const fold=s=>String(s||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
const make=(tag,cls,text)=>{const n=document.createElement(tag);if(cls)n.className=cls;if(text)n.textContent=text;return n;};
// Reader tools are progressive enhancement: every page works without them.
if(document.querySelector){
 const root=document.documentElement,meta=document.querySelector(".header-meta");
 if(meta){
  const b=make("button","theme-toggle");b.type="button";
  const paint=()=>{const dark=root.dataset.theme==="dark";b.textContent=dark?(en?"Light":"Claro"):(en?"Dark":"Oscuro");b.setAttribute("aria-label",dark?(en?"Switch to light theme":"Cambiar a tema claro"):(en?"Switch to dark theme":"Cambiar a tema oscuro"));};
  b.addEventListener("click",()=>{root.dataset.theme=root.dataset.theme==="dark"?"light":"dark";try{localStorage.setItem("ca-theme",root.dataset.theme);}catch{}paint();});
  paint();meta.appendChild(b);
 }
 const nav=document.querySelector(".primary-nav"),main=document.querySelector("main");
 if(nav&&main&&!document.querySelector("[data-search-form]")){
  let tools=nav.querySelector(".nav-tools");if(!tools){tools=make("div","nav-tools");nav.appendChild(tools);}
  const f=make("form","search-form"),i=make("input"),b=make("button","",en?"Search ↗":"Buscar ↗"),label=en?"Search the publication":"Buscar en la publicación";
  f.dataset.searchForm="";i.dataset.searchInput="";i.type="search";i.placeholder=en?"Search":"Buscar";i.setAttribute("aria-label",label);f.append(i,b);tools.appendChild(f);
 }
 if(main&&!document.querySelector("[data-search-results]")){const r=make("div","search-results");r.dataset.searchResults="";r.setAttribute("aria-live","polite");main.prepend(r);}
 const copy=async(text,button,done)=>{const old=button.textContent;try{await navigator.clipboard.writeText(text);button.textContent=done;}catch{button.textContent=en?"Copy failed":"No se pudo copiar";}setTimeout(()=>{button.textContent=old;},1800);};
 const info=document.querySelector(".article-header .article-meta");
 if(info){
  const url=location.origin+location.pathname,box=make("div","article-share"),b=make("button","",en?"Copy link":"Copiar enlace"),l=make("a","",en?"Share on LinkedIn ↗":"Compartir en LinkedIn ↗");
  b.type="button";b.addEventListener("click",()=>copy(url,b,en?"Link copied":"Enlace copiado"));
  l.href="https://www.linkedin.com/sharing/share-offsite/?url="+encodeURIComponent(url);l.target="_blank";l.rel="noopener";box.append(b,l);info.after(box);
 }
 const LANG=[["SQL",/\bSELECT\b|\bCHECKPOINT;|\bBEGIN TRANSACTION\b/,/\b(?:USE|GO|SELECT|FROM|WHERE|JOIN|ON|AS|AND|OR|CASE|WHEN|THEN|ELSE|END|CREATE|TABLE|INSERT|INTO|DROP|BEGIN|TRANSACTION|ROLLBACK|DECLARE|SET|IF|IS|NOT|NULL|ORDER|GROUP|BY|TOP|OVER|WITH|CROSS|WAITFOR|DELAY|CHECKPOINT|IN|PRIMARY|KEY)\b/,/--[^\n]*/],
  ["PowerShell",/\$\w+ =|\b(?:Get|New|Import|Select|Invoke|Expand)-[A-Z]\w+|^logman |^pktmon |^wpr |^\.\\run\.ps1/m,/\b(?:[A-Z][a-z]+-[A-Z]\w+|foreach|if|else|param|logman|pktmon|wpr)\b/,/#[^\n]*/],
  ["Python",/^(?:import|def|from) |torch\.|optimizer\.|F\.cross_entropy|masked_fill|client\.chat/m,/\b(?:import|from|def|return|if|else|for|in|while|with|as|and|or|not|True|False|None)\b/,/#[^\n]*/],
  ["JSON",/^\s*\{\s*"/,/\b(?:true|false|null)\b/,/(?!)/],
  ["Shell",/^(?:python|vllm|mpirun|nvidia-smi|export) /m,/\b(?:python|vllm|mpirun|export|serve|bench)\b/,/#[^\n]*/]];
 document.querySelectorAll(".article-body pre").forEach(pre=>{
  const text=pre.textContent,hit=LANG.find(x=>x[1].test(text)),wrap=make("div","code-block"),b=make("button","code-copy",en?"Copy":"Copiar");
  pre.replaceWith(wrap);wrap.append(pre,b);b.type="button";b.setAttribute("aria-label",en?"Copy code":"Copiar código");b.addEventListener("click",()=>copy(text,b,en?"Copied":"Copiado"));
  if(!hit)return;
  wrap.append(make("span","code-lang",hit[0]));
  const rx=new RegExp("("+hit[3].source+")|(\"(?:[^\"\\\\\\n]|\\\\.)*\"|'[^'\\n]*')|([$@]{1,2}[A-Za-z_][\\w:]*)|("+hit[2].source+")|(\\b\\d+(?:\\.\\d+)?\\b)","g"),out=document.createDocumentFragment();
  let last=0;for(const m of text.matchAll(rx)){if(!m[0])continue;out.append(text.slice(last,m.index),make("span",["tk-c","tk-s","tk-v","tk-k","tk-n"][m.slice(1).findIndex(Boolean)],m[0]));last=m.index+m[0].length;}
  out.append(text.slice(last));(pre.querySelector("code")||pre).replaceChildren(out);
 });
 document.querySelectorAll("[data-support-end]").forEach(row=>{
  const cell=row.querySelector("[data-support-state]"),end=row.dataset.supportEnd;if(!cell||!end)return;
  const days=Math.ceil((Date.parse(end+"T23:59:59Z")-Date.now())/864e5);
  cell.className="support-state "+(days<0?"out":days<=365?"soon":"ok");
  cell.textContent=days<0?(en?"Out of support":"Fuera de soporte"):days<=365?(en?`Ends in ${days} days`:`Termina en ${days} días`):(en?"Supported":"Con soporte");
 });
 document.querySelectorAll("[data-print]").forEach(b=>b.addEventListener("click",()=>window.print()));
}
// Full-text search. Accents and word order do not matter; title matches come first.
const forms=[...document.querySelectorAll("[data-search-form]")];
const cache={};
const load=l=>cache[l]||(cache[l]=fetch(`/assets/search-${l}.json`).then(r=>{if(!r.ok)throw new Error();return r.json();}));
for(const form of forms){
 const input=form.querySelector("[data-search-input]"),results=document.querySelector("[data-search-results]");
 if(!input||!results)continue;
 form.addEventListener("submit",async e=>{
  e.preventDefault();const locale=en?"en":"es",words=fold(input.value).split(/[^a-z0-9_.-]+/).filter(Boolean);
  results.replaceChildren();if(!words.length){results.classList.remove("is-visible");return;}
  // A KB, a CVE, a build or an error code goes straight to the tool that explains it.
  const raw=input.value.trim().replace(/\s+/g,""),to=(t,u)=>{const p=make("p"),a=make("a","",t);a.href=u;p.append(a);results.appendChild(p);};
  if(/^(kb)?\d{7}$/i.test(raw)||/^cve-\d{4}-\d{4,7}$/i.test(raw))to(en?`What is ${raw.toUpperCase()}? See what it fixes`:`¿Qué es ${raw.toUpperCase()}? Mira qué corrige`,(en?"/en/kb-cve-lookup/#":"/es/buscador-kb-cve/#")+(/^\d/.test(raw)?"KB":"")+raw.toUpperCase());
  else if(/^(10\.0\.)?\d{5}(\.\d+)?$/.test(raw))to(en?`Build ${raw}: version, date and missing fixes`:`Compilación ${raw}: versión, fecha y qué le falta`,(en?"/en/windows-build-numbers/#":"/es/numeros-compilacion-windows/#")+raw);
  else if(/^0x[0-9a-f]{8}$/i.test(raw))to(en?`Error ${raw}: what it means`:`Error ${raw}: qué significa`,(en?"/en/windows-update-errors/#":"/es/errores-windows-update/#")+raw.toLowerCase());
  try{
   const hits=(await load(locale)).map(x=>{const title=fold(x.title),lead=title+" "+fold(x.summary);if(!words.every(w=>lead.includes(w)||x.words.includes(w)))return null;return {...x,score:words.reduce((n,w)=>n+(title.includes(w)?4:lead.includes(w)?2:1),0)};}).filter(Boolean).sort((a,b)=>b.score-a.score);
   results.appendChild(make("strong","",hits.length?(en?`${hits.length} result${hits.length===1?"":"s"}`:`${hits.length} resultado${hits.length===1?"":"s"}`):(en?"No results found":"No se han encontrado resultados")));
   if(hits.length){const ul=make("ul");hits.forEach(x=>{const li=make("li"),a=make("a","",x.title);a.href=x.url;li.append(a,make("p","",x.summary));ul.appendChild(li);});results.appendChild(ul);}
  }catch{results.appendChild(make("p","",en?"Search unavailable.":"Búsqueda no disponible."));}
  results.classList.add("is-visible");results.scrollIntoView({block:"nearest"});
 });
}
const cards=[...document.querySelectorAll("[data-archive-card]")];
if(cards.length){const topic=new URLSearchParams(location.search).get("topic");let count=0;cards.forEach(c=>{const show=!topic||(c.dataset.topic||"").split(/\s+/).includes(topic);c.hidden=!show;if(show)count++;});const empty=document.querySelector("#archive-empty");if(empty)empty.hidden=count>0;}
// Horizontally scrollable code and tables must be reachable with the keyboard.
const markScrollable=()=>document.querySelectorAll(".article-body pre,.article-body table,.table-wrap").forEach(n=>{if(n.scrollWidth>n.clientWidth)n.tabIndex=0;else n.removeAttribute("tabindex");});
markScrollable();if(window.addEventListener)window.addEventListener("resize",markScrollable);
document.querySelectorAll("[data-year]").forEach(n=>n.textContent=String(new Date().getFullYear()));
// CONSOLA_ABIERTA_CONSENT_MANAGER: centralised, persistent consent-preference access.
const consentLink=document.getElementById("privacy-settings-link");
if(consentLink){
 const googlefc=window.googlefc=window.googlefc||{};
 googlefc.callbackQueue=googlefc.callbackQueue||[];
 consentLink.addEventListener("click",event=>{
  event.preventDefault();
  if(typeof googlefc.showRevocationMessage==="function")googlefc.callbackQueue.push(googlefc.showRevocationMessage);
 });
 googlefc.callbackQueue.push({
  "CONSENT_API_READY":()=>{
   if(typeof window.__tcfapi!=="function")return;
   window.__tcfapi("addEventListener",2,(tcData,success)=>{
    consentLink.hidden=!(success&&tcData&&tcData.gdprApplies);
   });
  }
 });
}
})();
// Daily totals only: no cookies, identifiers or page history. Skipped when the browser asks not to be tracked.
(()=>{
 const pages={"/es/analisis/sustituir-wsus/":"wsus-guia","/en/analysis/replace-wsus/":"wsus-guia","/es/analisis/wsus-windows-server-2016/":"wsus-2016","/en/analysis/wsus-on-windows-server-2016/":"wsus-2016","/es/recursos/calculadora-coste-wsus/":"wsus-calculadora","/en/resources/wsus-replacement-cost-calculator/":"wsus-calculadora","/es/recursos/inventario-wsus-powershell/":"wsus-inventario","/en/resources/wsus-inventory-powershell/":"wsus-inventario","/es/comprobador-wsus/":"wsus-comprobador","/en/wsus-migration-checker/":"wsus-comprobador","/es/kit-dr-verificable/":"kit-dr","/en/verifiable-dr-kit/":"kit-dr","/es/comprobador-versiones/":"comprobador","/en/version-checker/":"comprobador","/es/conector-ia/":"conector","/en/ai-connector/":"conector","/es/vigilancia/":"vigilancia","/en/watch/":"vigilancia","/es/vulnerabilidades-explotadas-windows-server/":"comprobador","/en/exploited-vulnerabilities-windows-server/":"comprobador","/es/informe-exposicion/":"informe-exposicion","/en/exposure-report/":"informe-exposicion","/es/parches-windows-server/":"parches","/en/windows-server-patches/":"parches","/es/parches-sql-server/":"parches","/en/sql-server-patches/":"parches","/es/parches-exchange-server/":"parches","/en/exchange-server-patches/":"parches","/es/parches-windows-11/":"parches","/en/windows-11-patches/":"parches","/es/buscador-kb-cve/":"comprobador","/en/kb-cve-lookup/":"comprobador","/es/versiones/windows-server-2025/":"parches","/en/lifecycle/windows-server-2025/":"parches","/es/versiones/windows-server-2022/":"parches","/en/lifecycle/windows-server-2022/":"parches","/es/versiones/windows-server-2019/":"parches","/en/lifecycle/windows-server-2019/":"parches","/es/versiones/windows-server-2016/":"parches","/en/lifecycle/windows-server-2016/":"parches","/es/recursos/calculadora-esu-windows-server-2016/":"ws2016-guia","/en/resources/windows-server-2016-esu-calculator/":"ws2016-guia","/es/para-consultores/":"consultores","/en/for-consultants/":"consultores","/es/vigilancia-pro/":"vigilancia-pro","/en/watch-pro/":"vigilancia-pro","/es/tienda/":"tienda","/en/shop/":"tienda","/es/kit-salida-windows-server-2016/":"salida-2016","/en/windows-server-2016-exit-kit/":"salida-2016","/es/kit-clientes-antiguos/":"clientes-antiguos","/en/old-clients-kit/":"clientes-antiguos","/es/revision-2027/":"revision-2027","/en/2027-review/":"revision-2027","/es/analisis/fin-soporte-windows-server-2016/":"ws2016-guia","/en/analysis/windows-server-2016-end-of-support/":"ws2016-guia"};
 const where=typeof location==="undefined"?"":location.pathname,page=pages[where]||(/^\/(es|en)\/(kb|cve)\//.test(where)?"kb-cve":/systeminfo|revisar-script|review-powershell|comparar-|compare-|calendario-de|patching-cal|parada|downtime|windows-update/.test(where)?"herramientas":/compilacion|build-numbers|kb-cve|buscador-kb/.test(where)?"compilaciones":/datos-ab|open-data|estado-par|state-of|hallazgos|findings/.test(where)?"datos":/pruebas-par|patch-tests/.test(where)?"pruebas":undefined),n=typeof navigator==="undefined"?{}:navigator;
 if(!page||location.hostname!=="consolaabierta.com"||n.globalPrivacyControl||n.doNotTrack==="1"||!n.sendBeacon)return;
 window.caCount=action=>{try{n.sendBeacon("https://qulqexysemiutguedwny.supabase.co/functions/v1/avisos/contar",`${action}:${page}:${where.startsWith("/en/")?"en":"es"}`);}catch{}};
 window.caCount("vista");
 document.querySelectorAll("[data-count]").forEach(x=>x.addEventListener("click",()=>window.caCount(x.dataset.count),{once:true}));
})();
