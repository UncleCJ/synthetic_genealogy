const nm=s=>esc(s).replace(/(\S+)\*/g,'<u>$1</u>');
const pname=(s,unk='')=>!s?'<i class="unk">'+tx('name unknown')+'</i>':(unk.includes('g')?'<i class="unk">…</i> ':'')+nm(s);
const plainName=s=>s?String(s).replace(/\*/g,''):tx('name unknown');
// what a person was called: a starred name in brackets (a nickname, "(Betty*)"),
// else the starred given names, else all given names; other brackets are spellings.
// gl: the given names' length where the page knows it (a double surname); else
// the last word is taken for the surname
const callName=(s,gl)=>{const nick=/\(([^)]*\*)\)/.exec(s||'');if(nick)return nick[1].replace(/\*/g,'');
 const src=gl&&gl<String(s||'').length?String(s).slice(0,gl):String(s||''),w=src.replace(/\s*\([^)]*\)/g,'').trim().split(' '),g=gl?w:w.length>1?w.slice(0,-1):w,st=g.filter(x=>x.endsWith('*'));
 return (st.length?st:g).join(' ').replace(/\*/g,'')};
// the same from a full name and its surname; the whole name when it is only a
// surname, or doesn't end in the one given (a pseudonym)
const givenOf=(s,surname)=>{const gl=(s||'').length-(surname||'').length;
 return !s||!gl||!s.endsWith(surname||'')?plainName(s):callName(s,gl)};