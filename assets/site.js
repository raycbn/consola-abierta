(() => {
const lang=document.documentElement.lang||"es";
const forms=[...document.querySelectorAll("[data-search-form]")];
let promise;
// Accent-insensitive search: every word must match, in any order.
const fold=s=>String(s||"").normalize("NFD").replace(/[\u0300-\u036f]/g,"").toLowerCase();
const load=()=>promise||(promise=fetch("/search-index.json").then(r=>{if(!r.ok)throw new Error();return r.json();}).then(x=>x.articles||[]));
for(const form of forms){
 const input=form.querySelector("[data-search-input]");
 const results=document.querySelector("[data-search-results]");
 if(!input||!results)continue;
 form.addEventListener("submit",async e=>{
  e.preventDefault();const locale=form.dataset.searchLang||lang,term=fold(input.value.trim()),words=term.split(/\s+/);
  results.replaceChildren();if(!term){results.classList.remove("is-visible");return;}
  try{
   const all=await load(),hits=all.filter(x=>{if(x.lang!==locale)return false;const text=fold(x.title+" "+x.summary+" "+x.labels);return words.every(w=>text.includes(w));});
   const h=document.createElement("strong");h.textContent=hits.length?(locale==="en"?"Search results":"Resultados de búsqueda"):(locale==="en"?"No results found":"No se han encontrado resultados");results.appendChild(h);
   if(hits.length){const ul=document.createElement("ul");hits.forEach(x=>{const li=document.createElement("li"),a=document.createElement("a"),p=document.createElement("p");a.href=x.url;a.textContent=x.title;p.textContent=x.summary;li.append(a,p);ul.appendChild(li);});results.appendChild(ul);}
   results.classList.add("is-visible");
  }catch{const p=document.createElement("p");p.textContent=locale==="en"?"Search unavailable.":"Búsqueda no disponible.";results.appendChild(p);results.classList.add("is-visible");}
 });
}
const cards=[...document.querySelectorAll("[data-archive-card]")];
if(cards.length){const topic=new URLSearchParams(location.search).get("topic");let count=0;cards.forEach(c=>{const show=!topic||(c.dataset.topic||"").split(/\s+/).includes(topic);c.hidden=!show;if(show)count++;});const empty=document.querySelector("#archive-empty");if(empty)empty.hidden=count>0;}
// Horizontally scrollable code and tables must be reachable with the keyboard.
const markScrollable=()=>document.querySelectorAll(".article-body pre,.article-body .data-table,.table-wrap").forEach(n=>{if(n.scrollWidth>n.clientWidth)n.tabIndex=0;else n.removeAttribute("tabindex");});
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