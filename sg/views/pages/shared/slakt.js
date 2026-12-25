// A blood relation in Swedish, which names the way there (farfar, morbror,
// brorson) where English counts steps; family.js's term is the English one.
// ups: the way up as a lineage code ('FM' farmor); downs: the sex of each
// one on the way down ('M', 'F' or ''); half: half-siblings at the top.
function slakt(ups,downs,half){
 const a=ups.length,b=downs.length,of=s=>/[sxz]$/.test(s)?s:s+'s';
 // two and two: farmors far, sonsons dotter; an unknown sex stands apart
 const chain=ws=>{const out=[];for(let i=0;i<ws.length;i+=2){const [x,y]=[ws[i],ws[i+1]];
   out.push(!y?x:(x==='barn')!==(y==='barn')?`${of(x)} ${y}`:x+y)}
  return out.map((w,i)=>i<out.length-1?of(w):w).join(' ')};
 const up=c=>chain([...c].map(x=>x==='F'?'far':'mor'));
 const by=(s,m,f,x)=>s==='M'?m:s==='F'?f:x;
 const down=ss=>chain(ss.map(s=>by(s,'son','dotter','barn')));
 if(!b)return up(ups);
 if(!a)return down(downs);
 const sib=by(downs[0],'bror','syster','syskon');
 if(a===1)return b===1?(half?'halv':'')+sib:b===2?(sib==='bror'&&downs[1]!=='M'?'brors':sib)+down(downs.slice(1)):`${of(sib)} ${down(downs.slice(1))}`;
 if(b===1){const f=ups[0]==='F';
  if(a===2&&downs[0])return by(downs[0],f?'farbror':'morbror',f?'faster':'moster');
  return `${of(up(ups.slice(0,-1)))} ${sib}`}
 const k=Math.min(a,b),name={2:'kusin',3:'syssling',4:'brylling',5:'femmänning',6:'sexmänning',7:'sjumänning',8:'åttamänning'}[k]||`${k}-männing`;
 return a>b?`${of(up(ups.slice(0,a-b)))} ${name}`:a<b?`${of(name)} ${down(downs.slice(a))}`:name}
