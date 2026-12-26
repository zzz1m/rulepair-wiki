'use strict';
const $=s=>document.querySelector(s),book=JSON.parse($('#book').textContent);
const articles=new Map(book.articles.map(a=>[a.id,a])),notes=new Map(book.notes.map(n=>[n.id,n]));
const find=$('#finder'),drawer=$('#source'),query=$('#query'),content=$('#content');
const words=s=>String(s??'').replace(/\s+/gu,' ').trim();
const E=s=>String(s??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
const brief=(s,n=115)=>{const a=Array.from(words(s));return a.length>n?a.slice(0,n).join('')+'…':a.join('')};
const day=t=>new Date(t).toISOString().slice(0,10).replaceAll('-','.');
const dt=t=>new Date(t).toISOString().slice(0,16).replace('T',' ')+' UTC';
const current=book.notes.filter(n=>!n.withdrawn);
const recent=book.articles.slice().sort((a,b)=>b.updated-a.updated);
const groups=book.sections;
const folder=name=>'folder-'+groups.findIndex(g=>g.name===name);
const art=id=>articles.get(id);
const note=id=>notes.get(id);
const glyphs={home:'M3 10 12 3l9 7v10H3Z M9 20v-7h6v7',choices:'M5 4h14v17l-7-4-7 4z M9 10l2 2 4-5',practice:'M3 6h18M3 12h18M3 18h18M8 4v4M16 10v4M10 16v4',changes:'M3 11a9 9 0 1 1 3 7M3 4v7h7M12 7v6l4 2',cite:'M4 5h6v7l-4 6H3l3-6H4zM14 5h6v7l-4 6h-3l3-6h-2z',file:'M5 3h9l5 5v13H5z M14 3v6h5 M8 13h8M8 17h6',down:'M6 9l6 6 6-6'};
const icon=k=>`<svg width="16" height="16" aria-hidden="true" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-linecap="round" stroke-linejoin="round" stroke-width="1.65"><path d="${glyphs[k]}"/></svg>`;
const tags={home:'项目首页',choices:'项目决定',practice:'工作习惯',changes:'修订记录',cite:'用户纠正'};
const activeLink=(key,label,html='')=>`<a href="#${key}"${key===route?' class="on" aria-current="page"':''}>${html}<span>${E(label)}</span></a>`;
const chip=n=>`<span class="tag ${n.kind}">${E(book.role[n.kind])}</span>`;
const source=(id,text='查看原话',css='sourcebtn')=>`<button class="${css}" data-ref="${id}" title="打开原话与时间" aria-label="查看来源 ${id}">${E(text)}</button>`;
const alink=(id,t)=>`<a href="#${id}">${E(t??art(id).title)}</a>`;
const detail=id=>`<a class="rowlink" href="#${id}"><span>${E(art(id).title)}</span><span>${day(art(id).updated).slice(5)}　↗</span></a>`;
const pointText=p=>(p.mode==='quote'?'“':'')+E(p.text)+(p.mode==='quote'?'”':'');
const proofLabel=n=>`<span class="tiny">${day(n.time)} · ${n.from==='claude'?'Claude Code':'Codex'}</span>`;
function sectionLinks(){
 return `<div class="chapters">${groups.map((g,k)=>`<a class="section-link" href="#folder-${k}"><i>${String(k+1).padStart(2,'0')}</i><span>${E(g.name)}</span><small>${g.items.length} 篇</small></a>`).join('')}</div>`;
}
function head(mark,title,desc,more=''){
 return `<div class="heading"><div class="mark">${E(mark)}</div><h1>${E(title)}</h1>${desc?'<p class="lede">'+E(desc)+'</p>':''}${more}</div>`;
}
function aside(label,links){return `<div class="marg-block"><h3>${E(label)}</h3><div class="list">${links.join('')}</div></div>`;}
function navContents(ids){return aside('本页内容',ids.map(([id,title])=>`<button data-to="${id}">${E(title)}</button>`));}
const listLinks=(title,ids)=>aside(title,ids.map(id=>`<a class="sublink" href="#${id}">${E(art(id).title)}</a>`));
function meta(){
 return `<div class="asidecopy"><p>本机私有 · ${day(book.from)} 至 ${day(book.until)}</p><p>根据 ${book.tally.sourceTurns} 轮历史交流整理。点击正文中的引用，核对谁说过什么、何时说的。</p><p>摘要可能有误。助手汇报仅代表当时的记录。</p></div>`;
}
function card(a,p=a.points[0]){
 const n=note(p.id);
 return `<article class="brief"><div class="between"><h3>${alink(a.id)}</h3><small>${E(a.folder)}</small></div>
 <p>${pointText(p)}</p><div class="line">${chip(n)}${proofLabel(n)}${source(n.id)}</div></article>`;
}
function introPoint(a,p){
 const n=note(p.id);return `<div class="homelead"><div class="line">${chip(n)}<small>${E(a.folder)}</small></div>
 <h3>${alink(a.id)}　<span class="fine">↗</span></h3><p>${pointText(p)} ${source(n.id,'1','ref')}</p></div>`;
}
function home(){
 const start=book.starters.map(z=>{const item=art(z.article);return {item,p:item.points.find(s=>s.id===z.note)};});
 const pick=start[0];
 const first=pick?introPoint(pick.item,pick.p):'';
 const shelf=`<section class="sec" id="shelf"><div class="between"><h2>按主题阅读</h2><span class="fine">共 ${book.articles.length} 篇</span></div>${sectionLinks()}</section>`;
 const other=`<section class="sec" id="first"><h2>项目要点</h2>${start.slice(1).map(v=>card(v.item,v.p)).join('')}</section>`;
 const list=`<section class="sec" id="recent"><h2>最近有记录的主题</h2>${recent.slice(0,7).map(a=>detail(a.id)).join('')}</section>`;
 const changes=book.revisions.length?`<section class="sec" id="edits"><div class="between"><h2>最近修订</h2>${alink('changes','全部修订 →')}</div>${revision(note(book.revisions[0]))}</section>`:'';
 return {title:tags.home,md:'wiki/index.md',side:aside('常用入口',[alink('choices','查看项目决定'),alink('practice','查看工作习惯'),alink('changes','对照修订前后'),alink('cite','查看用户纠正')])+listLinks('近期条目',recent.slice(0,5).map(a=>a.id))+meta(),
  html:`<div class="mark">项目手册　/　${day(book.until)}</div><h1>${E(book.project)}</h1>${first}${shelf}${other}${changes}${list}`};
}
function revision(n){
 const old=note(n.prior),a=n.article&&art(n.article);
 return `<article class="diff"><div class="line">${chip(n)}${proofLabel(n)}</div><h3>${a?alink(a.id):E(n.label)}</h3>
 <div class="before">前一版　${day(old.time)}</div><p class="old">${E(old.quote)}</p>${source(old.id,'核对旧版原话')}
 <div class="after"><div class="change">${n.withdrawn&&!n.successor?'撤回':'后来更新'}　${day(n.time)}</div><p>${E(n.quote)}</p>${source(n.id,'核对这次更新')}</div></article>`;
}
function grouped(g){
 return {title:g.name,side:aside('其他栏目',groups.filter(z=>z!==g).map(k=>alink(folder(k.name),k.name)))+meta(),
  html:head('知识目录',g.name,'收录 '+g.items.length+' 个主题。点击标题阅读完整说明。')+g.items.map(id=>card(art(id))).join('')};
}
function timeline(k){
 const revisions=book.revisions.map(note);
 const kind={choices:'decision',practice:'preference',cite:'correction'}[k];
 const desc={choices:'这里集中列出从用户原话中识别的决定。判断是否仍然适用时，请核对范围和日期。',practice:'用户提到的偏好与工作方式。一次性要求也可能被归入这里。',changes:'对照同一方的新旧引文。修订关系由模型推断，点击两边可以回到上下文。',cite:'用户指出过的问题和调整要求。有对应旧版时，可以对照两次原话。'};
 const list=k==='changes'?revisions:current.filter(n=>n.kind===kind).sort((a,b)=>b.time-a.time);
 const header=head(k==='changes'?'历次修改':'来自用户的原话',tags[k],desc[k]);
 const browse=`<div class="tags">${Object.entries(tags).filter(([key])=>key!=='home').map(([key,t])=>`<a href="#${key}" class="${key===k?'on':''}">${t}</a>`).join('')}</div>`;
 const stream=list.map(n=>k==='changes'?revision(n):`<article class="brief"><div class="between"><h3>${n.article?alink(n.article):E(n.label)}</h3>${proofLabel(n)}</div><p>${E(n.quote)}</p><div class="line">${source(n.id,'回到上下文')}${n.prior?source(n.prior,'查看上一版'):''}</div></article>`).join('');
 return {title:tags[k],md:k==='changes'?'wiki/changes.md':null,html:header+browse+'<div class="chap">'+(stream||'<p class="empty">还没有对应引文。</p>')+'</div>',
   side:listLinks('涉及的主题',[...new Set(list.map(v=>v.article).filter(Boolean))].slice(0,8))+meta()};
}
function point(p,i){
 const n=note(p.id);
 return `<div class="paper ${n.who==='q'?n.kind:'report'}"><div class="line">${chip(n)}${proofLabel(n)}${p.mode==='quote'?'<span class="tiny">原话</span>':''}</div>
 <p>${pointText(p)} ${source(n.id,String(i+1),'ref')}</p></div>`;
}
function article(a){
 const first=a.points[0],n=note(first.id),points=a.points.slice(1);
 const user=points.filter(v=>note(v.id).who==='q'),reported=points.filter(v=>note(v.id).who==='a');
 const refs=a.notes.map(note).sort((m,n)=>n.time-m.time);
 const changes=refs.filter(n=>n.prior),pos=book.articles.findIndex(v=>v===a);
 const next=book.articles[pos+1];
 const h=head(a.folder,a.title,'',`<div class="intro-row"><span>${day(a.start)} — ${day(a.updated)}</span><span>来自 ${a.sourceCount} 轮交流</span>${a.corrected?'<span class="change">有修订记录</span>':''}</div>`);
 const lead=`<div class="article-summary">${pointText(first)} ${source(n.id,'1','ref')}<div class="line">${chip(n)}${proofLabel(n)}${source(n.id,'查看原话')}</div></div>`;
 const toc=[],parts=[];
 const push=(id,title,body)=>{
    if(!body)return;toc.push([id,title]);parts.push(`<section class="sec" id="${id}"><h2>${E(title)}</h2>${body}</section>`);
 };
 push('author','用户的要求与取舍',user.map(p=>point(p,a.points.indexOf(p))).join(''));
 push('record','当时的助手记录',reported.map(p=>point(p,a.points.indexOf(p))).join(''));
 push('revised','修订前后',changes.map(revision).join(''));
 push('more','关联阅读','<div>'+a.related.map(detail).join('')+'</div>');
 const all=refs.map(v=>`<div class="evidence"><div class="line">${chip(v)}${proofLabel(v)}</div><p>${E(v.quote)}</p>${source(v.id,'来源与上下文')}</div>`).join('');
 push('quotes','原始依据',`<details><summary>展开本条目的 ${refs.length} 段原话</summary>${all}</details>`);
 const end=`<div class="pagination">${alink(folder(a.folder),'← '+a.folder)}${next?alink(next.id,brief(next.title,24)+' →'):alink('home','项目首页 →')}</div>`;
 return {title:a.title,category:a.folder,md:'wiki/'+a.id+'.md',html:h+lead+parts.join('')+end,side:navContents(toc)+listLinks('关联主题',a.related)+meta()};
}
function evidence(id){
 const n=note(id);if(!n)return;
 const before=n.prior?source(n.prior,'← 上一版原话','sibling'):'';
 const after=n.successor?source(n.successor,'更新后的原话 →','sibling'):'';
 const here=n.article?alink(n.article):'';
 $('#proof').innerHTML=`<div class="line">${chip(n)}<span class="fine">${E(n.id)} · ${E(n.from)} · 会话 ${n.thread} · 第 ${n.seq} 轮</span></div>
 <div class="about">${dt(n.time)} · ${n.editor==="claude"?"Claude Code":"Codex"} 整理　${n.withdrawn?'已退出当前 Wiki':'当前版本'} · v${n.rev}</div>
 <div class="sourceQuote">${E(n.around[0])}<mark>${E(n.quote)}</mark>${E(n.around[1])}</div>
 <small>高亮部分是整理时使用的原句，周边仅展示有限上下文。</small>
 ${n.question?'<div class="sub"><h3>当时的用户请求</h3><p>'+E(n.question)+'</p></div>':''}
 ${n.earlier?'<div class="sub"><h3>前一轮助手回复节选</h3><p>'+E(n.earlier)+'</p></div>':''}
 ${before}${after}<div class="sub"><h3>关联主题</h3><p>${here}</p><p class="fine">整理时推断的范围　${E(n.scope||'未指定')}</p></div>`;
 if(!drawer.open)drawer.showModal();
 drawer.scrollTop=0;
}
const clean=s=>words(s).normalize('NFKC').toLowerCase().replace(/[^\p{L}\p{N}]/gu,'');
const tokens=s=>{
 const out=new Set();
 for(const v of words(s).normalize('NFKC').toLowerCase().match(/\p{Script=Han}+|[a-z0-9]+/gu)||[]){
   const a=Array.from(v);
   if(a.length<=2||!/^\p{Script=Han}/u.test(v))out.add(v);
   else for(let i=1;i<a.length;i++)out.add(a[i-1]+a[i]);
 }
 return out;
};
const searchIndex=book.articles.flatMap(a=>a.notes.map(id=>{
 const n=note(id),p=a.points.find(p=>p.id===id);
 const title=clean(a.title),text=clean(n.quote+' '+(p?.text??'')),heading=clean(n.label+' '+n.scope);
 return {article:a,n,p,title,text,heading,words:tokens([a.title,n.quote,n.label,n.scope,p?.text].join(' '))};
}));
const df=new Map();
for(const x of searchIndex)for(const t of x.words)df.set(t,(df.get(t)||0)+1);
function showHits(){
 const v=query.value.trim(),q=clean(v),ts=tokens(v);
 if(!q){$('#hits').innerHTML='<h3>知识目录</h3>'+groups.map(g=>alink(folder(g.name),g.name+'　·　'+g.items.length+' 篇')).join('')+'<h3>最近有记录</h3>'+recent.slice(0,4).map(a=>alink(a.id)).join('');return;}
 const hit=note(q.toUpperCase());
 if(hit){$('#hits').innerHTML='<h3>引用来源</h3>'+alink(hit.id,hit.id+' · '+hit.label+(hit.withdrawn?' · 已被替换':''));return;}
 const best=new Map();
 for(const x of searchIndex){
   let score=14*x.title.includes(q)+10*x.text.includes(q)+5*x.heading.includes(q);
   for(const token of ts){
     if(!x.words.has(token)&&!x.title.includes(token)&&!x.text.includes(token))continue;
     score+=Math.log(1+searchIndex.length/(df.get(token)||1))*(1+.6*x.title.includes(token)+.4*x.text.includes(token));
   }
   const old=best.get(x.article.id);
   if(score>0&&(!old||old.score<score))best.set(x.article.id,{score,...x});
 }
 const results=Array.from(best.values()).sort((a,b)=>b.score-a.score).slice(0,14);
 $('#hits').innerHTML=results.length?'<h3>相关条目和依据</h3>'+results.map(({article:a,n,p})=>`<a href="#${a.id}"><p>${E(a.title)}</p><span>${E(brief(p?.text||n.quote,95))}</span><small>${E(a.folder)}　·　${E(book.role[n.kind])}　·　${day(n.time)}</small></a>`).join(''):'<p class="empty">没有找到相符的依据。可换一个词，或沿目录阅读。</p>';
}
let route='';
function navigate(){
 const hash=location.hash.slice(1),ref=note(hash),key=ref?.article||hash,ix=key.startsWith('folder-')?Number(key.slice(7)):-1;
 route=articles.has(key)||Object.hasOwn(tags,key)||groups[ix]?key:'home';
 const a=art(route),g=groups[ix];
 const view=a?article(a):g?grouped(g):route==='home'?home():timeline(route);
 const openTopics=new Set(Array.from(document.querySelectorAll('nav details[open]')).map(d=>d.dataset.section));
 const left=Object.entries(tags).map(([k,s])=>activeLink(k,s,icon(k))).join('')+'<div class="sect">知识目录</div>'+
  groups.map((z,i)=>`<details data-section="${i}" ${a?.folder===z.name||z===g||openTopics.has(String(i))||!openTopics.size&&!a&&!g&&i===0?'open':''}><summary>${E(z.name)}<span>${z.items.length}</span></summary>${z.items.map(id=>activeLink(id,art(id).title)).join('')}</details>`).join('');
 $('#chapters').innerHTML=left;const selected=$('#chapters .on');
 if(selected){const nav=$('#chapters');const bounds=selected.getBoundingClientRect(),box=nav.getBoundingClientRect();if(bounds.bottom>box.bottom||bounds.top<box.top)nav.scrollTop+=bounds.top-box.top-box.height/3;}
 $('#path').innerHTML=alink('home',book.project)+'<i>/</i>'+(view.category?alink(folder(view.category),view.category)+'<i>/</i>':'')+'<span>'+E(view.title)+'</span>';
 document.title=view.title+' · '+book.project+' Wiki';
 $('#markdown').href=view.md||'wiki/index.md';
 content.innerHTML=view.html+'<div class="site-end">私有项目手册 · 摘要由你选择的客户端模型整理。标注为助手记录的内容未经外部验证。点击引文可查看出处。</div>';
 $('#margin').innerHTML=view.side;
 for(const modal of [drawer,find])if(modal.open)modal.close();
 $('.layout').classList.remove('open');
 window.scrollTo(0,0);
 if(ref)evidence(ref.id);
}
function openSearch(){if(drawer.open)drawer.close();query.value='';showHits();if(!find.open)find.showModal();query.focus();}
$('#openSearch').onclick=openSearch;$('#mobileFind').onclick=openSearch;$('#menu').onclick=()=>$('.layout').classList.add('open');
$('#backdrop').onclick=()=>$('.layout').classList.remove('open');
$('#print').onclick=()=>window.print();
query.oninput=showHits;
query.addEventListener('keydown',ev=>{if(ev.key==='Enter')$('#hits a')?.click();if(ev.key==='ArrowDown'){ev.preventDefault();$('#hits a')?.focus();}});
document.addEventListener('click',ev=>{
 const target=ev.target.closest('button,a');
 if(target?.dataset.ref){evidence(target.dataset.ref);return;}
 if(target?.dataset.to){document.getElementById(target.dataset.to)?.scrollIntoView({block:'start'});return;}
 if(target?.hasAttribute('data-close'))target.closest('dialog').close();
 if(target?.tagName==='A'&&target.getAttribute('href').startsWith('#')){
    if(drawer.open)drawer.close();if(find.open)find.close();$('.layout').classList.remove('open');
    if(target.hash===location.hash){if(note(target.hash.slice(1)))evidence(target.hash.slice(1));else window.scrollTo(0,0);}
 }
 if(ev.target instanceof HTMLDialogElement){const r=ev.target.getBoundingClientRect();if(ev.clientX<r.left||ev.clientX>r.right||ev.clientY<r.top||ev.clientY>r.bottom)ev.target.close();}
});
document.addEventListener('keydown',ev=>{
 if((ev.ctrlKey||ev.metaKey)&&ev.key.toLowerCase()==='k'){ev.preventDefault();openSearch();}
 if(ev.key==='Escape')$('.layout').classList.remove('open');
});
window.addEventListener('hashchange',navigate);navigate();
