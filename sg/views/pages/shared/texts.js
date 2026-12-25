// The page's language: the one chosen on a page (kept in the browser), else
// the first of Swedish and English in the browser's list, else English; the
// same rule as start.language. The English texts stand in the pages and are
// the keys to the Swedish ones (texts.toml); a text without one stays English.
const TEXTS=__TEXTS__;
const LANG=(()=>{const two=l=>((/^(sv|en)\b/i.exec(l||'')||[])[1]||'').toLowerCase();let kept='';
 try{kept=localStorage.getItem('sg.lang')}catch(e){}
 return two(kept)||(navigator.languages||[navigator.language]).map(two).find(Boolean)||'en'})();
// a text in the page's language, its {blanks} filled in (as they are: escape first)
function tx(s,fill){const t=LANG==='sv'&&Object.hasOwn(TEXTS,s)?TEXTS[s]:s;
 return fill?String(t).replace(/\{(\w+)\}/g,(m,k)=>k in fill?fill[k]:m):t}
const txn=(n,one,many,fill)=>tx(n===1?one:many,{n,...fill});
// a name in the genitive: Anna's; Annas, Nils
const ofName=s=>LANG==='sv'?(/[sxz]$/i.test(s)?s:s+'s'):s+"'s";
// what stands in the page's own markup: its texts, tooltips and placeholders
function txPage(root){if(LANG==='en')return;
 const w=document.createTreeWalker(root,NodeFilter.SHOW_TEXT);
 while(w.nextNode()){const n=w.currentNode;if(/^(SCRIPT|STYLE)$/.test(n.parentNode.nodeName))continue;
  const s=n.data.trim().replace(/\s+/g,' ');if(s&&tx(s)!==s)n.data=n.data.replace(/\S[^]*\S|\S/,()=>tx(s))}
 for(const a of ['title','placeholder'])for(const e of root.querySelectorAll(`[${a}]`))e.setAttribute(a,tx(e.getAttribute(a)))}
// the nav row at once; the rest of a view when its data is unpacked (viewkit.LOAD_JS)
function langNav(){const nav=document.querySelector('nav.views'),b=nav.querySelector('button.lang');txPage(nav);
 b.textContent=LANG==='sv'?'English':'Svenska';b.lang=LANG==='sv'?'en':'sv';
 b.onclick=()=>{try{localStorage.setItem('sg.lang',b.lang)}catch(e){}location.reload()}}
langNav();
