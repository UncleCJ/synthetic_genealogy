"""Review queues: claims a tool made, checked by eye, one at a time
(serve.py's /review/ page; serve(1)).

A tool that makes claims worth checking writes a queue, a TSV in the
output folder's review/ (rebuilt, like any output), one claim a row:

    key     stable across reruns (what the claim is about, not its result)
    group   the stratum the claim's precision is counted in ('row found')
    score   the tool's own confidence, if any
    title   what the claim is about (a person in the tree)
    detail  what the tree or record says beside it
    claim   what the tool says, as a sentence to judge right or wrong
    image   a server path to an image (archive/<volume>/Bild 0012.jpg), or ''
    box     'x y w h' on the image, fractions from the top left, or ''
    link    where to look further (the shelf's page viewer), or ''

The judgements are kept by hand in the notes folder, reviews.tsv,
appended one a line: when, queue, key, judged (right, wrong, unsure),
note, and the group, score and claim as judged, so the file stays a
labelled set when the tool changes. The newest judgement on a key counts;
one given to another claim than the queue's current one is shown as
'changed since'. (Not a verdict: that is the copy model's call.)
"""
import csv
import json
from datetime import datetime
from pathlib import Path

FIELDS = ("key", "group", "score", "title", "detail", "claim", "image", "box", "link")
KEPT = ("when", "queue", "key", "judged", "note", "group", "score", "claim")
JUDGEMENTS = ("right", "wrong", "unsure")


def queues(out):
    """{queue name: its file} in output/review/."""
    return {p.stem: p for p in sorted((Path(out) / "review").glob("*.tsv"))}


def items(path):
    with open(path, encoding="utf-8", newline="") as f:
        return [{k: r.get(k) or "" for k in FIELDS} for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)]


def kept(notes):
    """{(queue, key): the newest judgement}."""
    p = Path(notes) / "reviews.tsv"
    if not p.exists():
        return {}
    with open(p, encoding="utf-8", newline="") as f:
        return {(r["queue"], r["key"]): r for r in csv.DictReader(f, delimiter="\t", quoting=csv.QUOTE_NONE)}


def save(notes, queue, item, judged, note=""):
    """Append one judgement to notes/reviews.tsv (a header first if new)."""
    if judged not in JUDGEMENTS:
        raise ValueError(f"judged must be one of {JUDGEMENTS}")
    p = Path(notes) / "reviews.tsv"
    row = dict(when=datetime.now().strftime("%Y-%m-%d %H:%M"), queue=queue, key=item["key"], judged=judged,
               note=note, group=item.get("group", ""), score=item.get("score", ""), claim=item.get("claim", ""))
    clean = lambda v: " ".join(str(v).split())       # one line, no tabs
    new = not p.exists()
    with open(p, "a", encoding="utf-8") as f:
        if new:
            f.write("\t".join(KEPT) + "\n")
        f.write("\t".join(clean(row[k]) for k in KEPT) + "\n")
    return row


def save_post(out, notes, body):
    """Save a judgement POSTed by the page ({queue, key, judged, note}),
    with the claim as the queue has it now."""
    q = json.loads(body)
    path = queues(out).get(q.get("queue", ""))
    item = next((i for i in items(path) if i["key"] == q.get("key")), None) if path else None
    if not item:
        raise ValueError("no such queue or key")
    return save(notes, q["queue"], item, q.get("judged", ""), q.get("note", ""))


def data(out, notes, name):
    """The page's JSON: the queue's items, each with its judgement if kept."""
    qs = queues(out)
    name = name or next(iter(qs), "")
    if name not in qs:
        return json.dumps(dict(queues=list(qs), items=[]))
    have = kept(notes)
    rows = items(qs[name])
    for r in rows:
        v = have.get((name, r["key"]))
        r["judged"] = v["judged"] if v else ""
        r["note"] = v["note"] if v else ""
        r["changed"] = bool(v) and " ".join(v["claim"].split()) != " ".join(r["claim"].split())
    return json.dumps(dict(queues=list(qs), queue=name, items=rows), ensure_ascii=False)


PAGE = r"""<!doctype html><html lang="en"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>Review</title>
<style>__STYLE__
main{max-width:1200px}.claim{font-size:17px;margin:6px 0}.det{color:var(--mut)}
canvas{width:100%;display:block;border:1px solid var(--line);border-radius:4px;background:#fff;margin:8px 0}
#line{max-width:640px}.btns{display:flex;gap:8px;flex-wrap:wrap;align-items:center;margin:10px 0}
button{font:inherit;padding:6px 14px;border-radius:6px;border:1px solid var(--line);background:var(--bg);color:var(--fg);cursor:pointer}
button.r{border-color:#2e8b57}button.w{border-color:#c0392b}button.u{border-color:#d49a2a}button.on{outline:3px solid var(--acc)}
#stats td,#stats th{padding:2px 8px}.was{color:var(--mut)}kbd{border:1px solid var(--line);border-radius:3px;padding:0 4px;font-size:12px}
</style></head><body>
<div class="top"><a href="/">← outputs</a><b>Review</b>
<select id="q"></select><select id="g"><option value="">every group</option></select>
<label class="m"><input type="checkbox" id="todo" checked> unreviewed only</label>
<span class="m" id="pos"></span><a class="m" href="/notes/reviews.tsv">judgements</a></div>
<main><div id="item"><p class="m">Loading…</p></div>
<details><summary class="m">Precision so far</summary><table id="stats"></table>
<p class="m">right / (right + wrong) per group, with a rough 95 % margin; unsure left out. Items come in a fixed shuffled
order, so the ones reviewed are a random sample of their group.</p></details></main>
<script>
const $=id=>document.getElementById(id),esc=s=>String(s).replace(/[&<>"]/g,c=>'&#'+c.charCodeAt(0)+';');
let D=null,list=[],at=0,img=null,wide=false;
const h=s=>{let x=2166136261;for(const c of s)x=Math.imul(x^c.charCodeAt(0),16777619);return x>>>0};
async function load(name){
  const r=await fetch('/review/data.json?q='+encodeURIComponent(name||''),{cache:'no-store'});D=await r.json();
  $('q').innerHTML=D.queues.map(q=>`<option ${q===D.queue?'selected':''}>${esc(q)}</option>`).join('');
  if(!D.queue){$('item').innerHTML='<p>No review queues yet: a tool writes them into output/review/ (rows.py writes citations.tsv).</p>';return}
  const gs=[...new Set(D.items.map(i=>i.group))].sort(),g=$('g').value;
  $('g').innerHTML='<option value="">every group</option>'+gs.map(x=>`<option ${x===g?'selected':''}>${esc(x)}</option>`).join('');
  D.items.sort((a,b)=>h(a.key)-h(b.key));pick();stats()}
function pick(){const g=$('g').value,todo=$('todo').checked;
  list=D.items.filter(i=>(!g||i.group===g)&&(!todo||!i.judged||i.changed));at=0;show()}
function stats(){const by={};for(const i of D.items){const s=by[i.group]||(by[i.group]={n:0,r:0,w:0,u:0});s.n++;
  if(i.judged&&!i.changed)s[i.judged[0]]++}
  $('stats').innerHTML='<tr><th>group</th><th>items</th><th>right</th><th>wrong</th><th>unsure</th><th>precision</th></tr>'+
  Object.entries(by).sort().map(([g,s])=>{const k=s.r+s.w,p=k?s.r/k:0,m=k?1.96*Math.sqrt(p*(1-p)/k):0;
   return `<tr><td>${esc(g)}</td><td class="num">${s.n}</td><td class="num">${s.r}</td><td class="num">${s.w}</td><td class="num">${s.u}</td>
   <td class="num">${k?(100*p).toFixed(0)+' % ± '+(100*m).toFixed(0):''}</td></tr>`}).join('')}
function show(){const i=list[at];
  $('pos').textContent=list.length?`${at+1} of ${list.length}`:'';
  if(!i){$('item').innerHTML='<p>Nothing left to review here.</p>';return}
  $('item').innerHTML=`<h2>${esc(i.title)}</h2><p class="det">${esc(i.detail)}</p>
   <p class="claim">${esc(i.claim)} <span class="m">${esc(i.group)}${i.score?' · score '+esc(i.score):''}</span></p>
   <div class="btns"><button class="r" data-v="right">Right <kbd>1</kbd></button><button class="w" data-v="wrong">Wrong <kbd>2</kbd></button>
   <button class="u" data-v="unsure">Unsure <kbd>3</kbd></button><input id="note" placeholder="note (optional)" size="30">
   <button id="prev">← <kbd>←</kbd></button><button id="next">skip <kbd>→</kbd></button>
   ${i.image?'<button id="wide">more context <kbd>m</kbd></button>':''}${i.link?`<a href="/${esc(i.link)}" target="_blank">whole page ↗</a>`:''}</div>
   ${i.image?'<p class="m" id="wait">Loading the image…</p><canvas id="line"></canvas><canvas id="row"></canvas>':''}
   ${i.judged?`<p class="was">Kept: <b>${esc(i.judged)}</b>${i.note?' · '+esc(i.note):''}${i.changed?' (to an earlier claim: changed since)':''}</p>`:''}`;
  $('note').value=i.note||'';
  document.querySelectorAll('[data-v]').forEach(b=>{b.classList.toggle('on',b.dataset.v===i.judged&&!i.changed);b.onclick=()=>judge(b.dataset.v)});
  $('prev').onclick=()=>{if(at>0){at--;show()}};$('next').onclick=()=>{if(at<list.length-1){at++;show()}};
  if(i.image){$('wide').onclick=()=>{wide=!wide;draw(i)};img=new Image();img.onload=()=>draw(i);img.src='/'+i.image.split('/').map(encodeURIComponent).join('/')}}
// two crops: the line itself, magnified, and the row across the page around it
function crop(c,b,x0,x1,y0,y1){const W=img.naturalWidth,H=img.naturalHeight,cw=c.clientWidth*devicePixelRatio;
  x0=Math.max(0,x0);x1=Math.min(1,x1);y0=Math.max(0,y0);y1=Math.min(1,y1);
  c.width=cw;c.height=Math.round(cw*(y1-y0)*H/((x1-x0)*W));const k=c.width/((x1-x0)*W),x=c.getContext('2d');
  x.drawImage(img,x0*W,y0*H,(x1-x0)*W,(y1-y0)*H,0,0,c.width,c.height);
  x.strokeStyle='rgba(200,40,40,.8)';x.lineWidth=2*devicePixelRatio;
  x.strokeRect((b[0]-x0)*W*k-3,(b[1]-y0)*H*k-3,b[2]*W*k+6,b[3]*H*k+6)}
function draw(i){if($('wait'))$('wait').remove();const b=i.box.split(' ').map(Number);if(b.length<4)return;const [x,y,w,hh]=b,f=wide?3:1;
  crop($('line'),b,x-0.3*w,x+w+0.3*w,y-1.2*hh*f,y+2.2*hh*f);
  crop($('row'),b,wide?0:x-0.05,wide?1:x+0.6,y-4*hh*f,y+5*hh*f)}
async function judge(v){const i=list[at];
  const r=await fetch('/review/save',{method:'POST',headers:{'Content-Type':'application/json'},
    body:JSON.stringify({queue:D.queue,key:i.key,judged:v,note:$('note').value})});
  if(!r.ok){alert('Not saved: '+await r.text());return}
  i.judged=v;i.note=$('note').value;i.changed=false;stats();
  if($('todo').checked){list.splice(at,1);if(at>=list.length)at=Math.max(0,list.length-1)}else if(at<list.length-1)at++;show()}
addEventListener('keydown',e=>{if(e.target.tagName==='INPUT'&&e.target.type!=='checkbox')return;
  const k={'1':'right','2':'wrong','3':'unsure'}[e.key];if(k)judge(k);
  if(e.key==='ArrowLeft')$('prev').click();if(e.key==='ArrowRight')$('next').click();if(e.key==='m'&&$('wide'))$('wide').click()});
$('q').onchange=()=>load($('q').value);$('g').onchange=pick;$('todo').onchange=pick;
load(new URLSearchParams(location.search).get('q')||'');
</script></body></html>"""
