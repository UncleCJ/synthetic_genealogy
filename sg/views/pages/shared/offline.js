let HELD=null;const OFF=(v,n)=>v?` <a class="tag offl" hidden data-v="${v}" data-n="${n||''}" href="archive/view.html#v=${v}${n?'&n='+n:''}" title="${tx('offline copy (data/archive)')}">⌂</a>`:'';
// ⌂ where the shelf holds the image (or its volume); with SHELF_MARKS (a page
// that wants it) a muted mark where it does not: kept out of a snapshot (within
// 110 years), behind Riksarkivet's login,
// the volume on the shelf without this image, or the volume not on the shelf
function offShow(){if(!HELD)return;const marks=typeof SHELF_MARKS!=='undefined';
 for(const a of document.querySelectorAll('a.offl[hidden]')){const h=HELD[a.dataset.v];
  if(h&&(!a.dataset.n||h.f[a.dataset.n]||h.t[a.dataset.n])){a.hidden=false;continue}
  if(!marks||a.dataset.m)continue;a.dataset.m=1;
  const [txt,why]=h&&h.p?['🔒','within 110 years: kept out of this copy (private, people may be living); Riksarkivet shows it after logging in']:h&&h.l?['🔒','behind Riksarkivet\'s login: not fetched (shelf(1), cookie.txt)']:h?['not fetched','the volume is on the shelf, this image is not: sg shelf fetch']:['not on shelf','the volume is not on the archive shelf: sg shelf fetch'];
  a.removeAttribute('href');a.textContent=tx(txt);a.title=tx(why);a.classList.add('nolink');a.hidden=false}}
fetch('archive/held.json').then(r=>r.ok?r.json():null).then(j=>{if(!j)return;HELD=j;offShow();new MutationObserver(()=>{clearTimeout(offShow.t);offShow.t=setTimeout(offShow,50)}).observe(document.body,{childList:true,subtree:true})}).catch(()=>{});