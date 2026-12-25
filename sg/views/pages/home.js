const D=DATA;
__FOLDJS__
const esc=s=>String(s??'').replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
if(location.protocol==='file:')document.getElementById('asfile').hidden=false;
else fetch('report.txt',{method:'HEAD'}).then(r=>{document.getElementById('wrong').hidden=!r.ok}).catch(()=>{});  // written after this page
const have=Object.fromEntries(D.views.map(v=>[v[0],v[3]]));
const years=p=>(p[2]||p[3])?`${p[2]??''}–${p[3]??''}`:'';
// the views that can show a focus, each through linkTo (links.js)
function go(f,pages){return pages.filter(([page])=>have[page]).map(([page,t])=>`<a href="${esc(linkTo(page,f))}">${tx(t)}</a>`).join('')}
function personRow(p){const f={person:p[0]};if(p[4])f.code=p[4];
 const pages=[['family.html','Family'],['geography.html','Geography'],['archives.html','Archives'],['worklist.html','Work list']];
 if(p[4])pages.splice(3,0,['genome.html','Genome']);
 return `<tr><td>${esc(p[1]||tx('(no name)'))}</td><td class="n">${esc(years(p))}</td><td class="n">${esc(p[4])}</td><td class="go">${go(f,pages)}</td></tr>`}
function parishRow(r){return `<tr><td>${esc(r[0])} <span class="meta">${tx('parish')}</span></td><td class="n">${txn(r[1],'{n} citations','{n} citations')}</td><td></td>`+
 `<td class="go">${go({parish:r[0]},[['geography.html','Geography'],['archives.html','Archives']])}</td></tr>`}
const P=D.people.map(p=>[fold(p[1]+' '+(p[2]??'')),p]),Q=D.parishes.map(r=>[fold(r[0]),r]);
function show(){const q=fold(document.getElementById('q').value.trim());
 const words=q.split(/\s+/).filter(Boolean);const hit=k=>words.every(w=>k.includes(w));
 const ps=words.length?P.filter(([k])=>hit(k)).map(x=>x[1]):[];const rs=words.length?Q.filter(([k])=>hit(k)).map(x=>x[1]):[];
 const rows=ps.slice(0,40).map(personRow).concat(rs.slice(0,15).map(parishRow));
 const more=ps.length>40?`<tr><td colspan="4" class="meta">${tx('and {n} more people: narrow the search',{n:ps.length-40})}</td></tr>`:'';
 document.getElementById('hits').innerHTML=rows.join('')+more||(words.length?`<tr><td class="meta">${tx('No one found.')}</td></tr>`:'');
 history.replaceState(null,'',q?'#q='+encodeURIComponent(document.getElementById('q').value):location.pathname)}
const root=D.people.find(p=>p[0]===D.root);
if(root)document.getElementById('start').innerHTML=tx('Start at {name}:',{name:esc(root[1])})+' '+
 go({person:root[0],code:root[4]},[['family.html','Family'],['geography.html','Geography'],['archives.html','Archives'],['worklist.html','Work list']]);
document.getElementById('views').innerHTML=D.views.map(v=>`<tr><td>${v[3]?`<a href="${v[0]}">${tx(v[1])}</a>`:esc(tx(v[1]))}</td><td class="n">${esc(tx(v[2]))}${v[3]?'':' '+tx('(not built)')}</td></tr>`).join('');
const q0=new URLSearchParams(location.hash.slice(1)).get('q');if(q0)document.getElementById('q').value=q0;
document.getElementById('q').addEventListener('input',show);show();
