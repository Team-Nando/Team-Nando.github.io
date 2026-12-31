{
const $=i=>document.getElementById(i),menu=$('menu'),open=$('open');
const show=on=>{menu.classList.toggle('open',on);open.setAttribute('aria-expanded',on);open.textContent=on?'Close':'Menu'};
open.onclick=()=>show(!menu.classList.contains('open'));
menu.querySelectorAll('.tog').forEach(b=>b.onclick=()=>{const ul=b.nextElementSibling;ul.hidden=!ul.hidden;b.setAttribute('aria-expanded',!ul.hidden)});
menu.addEventListener('click',e=>{if(e.target.closest('a'))show(false)});

// Search: the box on Home and "Search this site" in the menu
const plain=s=>s.toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g,'');
const ready=()=>new Promise((ok,no)=>{if(window.SITE_INDEX)return ok();const s=document.createElement('script');s.src='search-index.js';s.onload=ok;s.onerror=no;document.head.append(s)});
const el=(tag,text)=>{const x=document.createElement(tag);x.textContent=text;return x};
const search=async(q,hits,note,max)=>{const w=plain(q.value).split(/\s+/).filter(x=>x.length>1);hits.textContent='';note.textContent='';if(!w.length)return false;
  try{await ready()}catch{note.textContent='Search could not load. Please reload the page.';return true}
  if(w.join()!==plain(q.value).split(/\s+/).filter(x=>x.length>1).join())return true;
  hits.textContent='';const r=SITE_INDEX.filter(x=>{x.n??=plain(x.t);return w.every(k=>x.n.includes(k))});
  note.textContent=r.length>max?`Showing the first ${max} results. Add a word to narrow them down.`:r.length?'':'No results. Try fewer words.';
  r.slice(0,max).forEach(x=>{const li=document.createElement('li'),i=Math.max(0,x.n.indexOf(w[0])-60),a=el('a',x.h||(i?'…':'')+x.t.slice(i,i+150)+(x.t.length>i+150?'…':''));
    a.href=x.l||x.u;if(x.l){a.target='_blank';a.rel='noopener'}a.onclick=()=>{$('search').close();if(q.id==='finder')q.parentElement.querySelector('.drop').hidden=true};li.append(a,el('small',x.p));hits.append(li)});return true};
const dlg=$('search'),q=$('q');
$('find').onclick=()=>{show(false);dlg.showModal();q.focus()};
q.addEventListener('input',()=>search(q,$('hits'),$('note'),40));
dlg.querySelector('form').onsubmit=e=>e.preventDefault();$('close').onclick=()=>dlg.close();
const f=document.querySelector('.finder input');
if(f){f.id='finder';const box=f.parentElement,drop=box.querySelector('.drop');
f.oninput=async()=>{drop.hidden=!(await search(f,drop.querySelector('.hits'),drop.querySelector('p'),8))};
document.addEventListener('click',e=>{if(!box.contains(e.target))drop.hidden=true})}
document.addEventListener('keydown',e=>{if(e.key!=='Escape')return;if(menu.classList.contains('open')){show(false);open.focus()}const d=document.querySelector('.drop');if(d)d.hidden=true});

// Long lists: search box and filters
document.querySelectorAll('.lister').forEach(box=>{const g=c=>box.querySelector(c),rs=[...box.querySelectorAll('.r')],gs=[...box.querySelectorAll('.g')];
const run=()=>{const w=plain(g('.f-s').value).split(/\s+/).filter(Boolean),p=g('.f-g')?.value,y=g('.f-y').value,m=g('.f-m')?.value;let c=0;
  rs.forEach(r=>{r.n??=plain(r.textContent+' '+r.dataset.g);const on=w.every(k=>r.n.includes(k))&&(!p||r.dataset.g===p)&&(!y||r.dataset.y===y)&&(!m||r.dataset.m.split(' ').includes(m));r.hidden=!on;c+=on});
  gs.forEach(s=>s.hidden=!s.querySelector('.r:not([hidden])'));
  g('.found').textContent=c?'':'Nothing matches. Try fewer words or another filter.'};
const form=g('.filter');form.oninput=run;form.onsubmit=e=>{e.preventDefault();run()}});
}
