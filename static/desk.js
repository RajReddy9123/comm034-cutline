'use strict';
const $=id=>document.getElementById(id);
function el(type,text,cls){
  const n=document.createElement(type);
  if(text!==undefined)n.textContent=text;
  if(cls)n.className=cls;
  return n;
}
async function api(path,options={}){
  const reply=await fetch(path,options);
  const data=await reply.json();
  if(!reply.ok)throw Error(data.error||'Service unavailable. Please retry.');
  return data;
}
function table(columns,rows){
  const t=el('table'),head=t.createTHead().insertRow(),body=t.createTBody();
  columns.forEach(c=>head.append(el('th',c)));
  for(const values of rows){
    const tr=body.insertRow();
    for(const v of values)tr.append(el('td',v));
  }
  return rows.length?t:el('p','No records yet.');
}
function show(doc,button){
  document.querySelectorAll('#cards button').forEach(b=>b.setAttribute('aria-pressed',b===button?'true':'false'));
  $('detail').replaceChildren();
  const names={words:'Word frequency',starts:'Sentence openings',lengths:'Sentence lengths'};
  for(const k of Object.keys(names)){
    const data=doc.results[k];
    if(!data)continue;
    const section=el('article');
    section.append(el('h3',names[k]));
    if(k==='lengths'){
      section.append(table(['Measure','Words'],[['Mean',+data.mean.toFixed(2)],['Median',data.median],['Population SD',+data.sd.toFixed(2)]]),
        table(['Words','Sentences'],data.bins));
    }else{
      section.append(table(['Ranked terms','Uses'],data));
    }
    $('detail').append(section);
  }
}
// Text stays in the tab for the column preview. Analysis comes from Flask.
function wrap(input){
  const lines=[];
  let line='';
  for(let word of input.normalize('NFC').trim().split(/\s+/u)){
    const letters=Array.from(word);
    if(letters.length>34){
      if(line){
        const room=34-Array.from(line).length-1;
        if(room>0)line+=' '+letters.splice(0,room).join('');
        lines.push(line);line='';
      }
      let off=0;
      while(letters.length-off>34){lines.push(letters.slice(off,off+34).join(''));off+=34;}
      letters.splice(0,off);
    }
    word=letters.join('');
    if(Array.from(line+' '+word).length>34 && line){lines.push(line);line='';}
    line+= (line?' ':'')+word;
  }
  if(line)lines.push(line);
  return lines;
}
function proof(data,raw){
  const card=el('button'),proof=el('pre');
  card.type='button';
  const rows=wrap(raw);
  rows.slice(0,6).forEach((line,j)=>{
    proof.append(el(j>2?'span':'code',line+'\n'));
  });
  if(rows.length>6)proof.append('…');
  const fits=data.lines<=3;
  card.append(el('strong',data.name),
    el('span',(fits?'FITS':'OVER')+' · '+data.lines+' LINES · '+(data.cached?'CACHED':'NEW'),fits?'badge':'badge over'),
    proof,el('small',data.words+' words  /  '+data.sentences+' sentences  /  '+data.ms+' ms'));
  card.onclick=()=>show(data,card);
  return card;
}
if($('files')){
  let drafts=[];
  function set(files){
    drafts=Array.from(files);
    $('list').textContent=drafts.map(f=>f.name).join('  ·  ')||'Choose up to six .txt files';
    $('notice').textContent='';
    $('proofs').hidden=true;
  }
  $('files').onchange=e=>set(e.target.files);
  $('drop').ondragover=e=>{e.preventDefault();$('drop').classList.add('drag');};
  $('drop').ondragleave=()=>$('drop').classList.remove('drag');
  $('drop').ondrop=e=>{e.preventDefault();$('drop').classList.remove('drag');if(!$('compare').disabled)set(e.dataTransfer.files);};
  $('race').onclick=async()=>{
    try{
      const data=await api('/examples');
      set(Object.entries(data).map(([name,text])=>new File([text],name,{type:'text/plain'})));
    }catch(e){$('notice').textContent=e.message;}
  };
  $('top').onclick=()=>window.scrollTo(0,0);
  $('compare').onclick=async()=>{
    const picks=Array.from(document.querySelectorAll('input:checked'),n=>n.value);
    if(!picks.length || !drafts.length || drafts.length>6){
      $('notice').textContent='Choose one to six files and at least one check.';return;
    }
    const files=[...drafts],t0=performance.now();
    $('notice').textContent='';
    const controls=document.querySelectorAll('.brief input, .brief button');
    controls.forEach(c=>c.disabled=true);
    $('detail').replaceChildren();
    const slots=files.map(f=>el('div','Checking '+f.name+'…','invalid'));
    $('cards').replaceChildren(...slots);
    $('time').textContent='CHECKING';
    $('proofs').hidden=false;
    $('proofs').scrollIntoView();
    let next=0,chosen=false;
    async function worker(){
      while(next<files.length){
        const j=next++,file=files[j],fd=new FormData();
        fd.append('caption',file);
        picks.forEach(value=>fd.append('check',value));
        try{
          if(file.size>262144)throw Error('File exceeds 256 KiB.');
          const result=await api('/api/proof',{method:'POST',body:fd});
          const card=proof(result,await file.text());
          slots[j].replaceWith(card);
          card.setAttribute('aria-pressed','false');
          card.addEventListener('click',()=>{chosen=true;});
          if(!chosen && $('cards').querySelector('button')===card)show(result,card);
        }catch(e){slots[j].textContent=file.name+' — '+e.message;}
      }
    }
    await Promise.all(Array.from({length:Math.min(3,files.length)},worker));
    $('time').textContent='BATCH / '+Math.round(performance.now()-t0)+' MS';
    controls.forEach(c=>c.disabled=false);
  };
}else{
  async function refresh(add){
    $('publish').disabled=$('refresh').disabled=true;
    try{
      $('notice').textContent=add?'Publishing…':'Reading the latest edition…';
      const result=add?await api('/api/edition',{method:'POST',headers:{'Content-Type':'application/json'},body:JSON.stringify({issue:true})}):null;
      const {totals:t,space,terms,runs}=await api('/api/edition');
      $('summary').replaceChildren();
      for(const [key,label] of Object.entries({drafts:'Unique drafts',fit:'Fit three lines',excess:'Lines over',words:'Total words',mean:'Words per sentence'})){
        const box=el('div');box.append(el('b',t[key]),label);$('summary').append(box);
      }
      $('log').replaceChildren(table(['UTC','Trigger','Added','Total'],runs.map(v=>[v.stamp,v.mode,v.added,v.total])));
      $('space').replaceChildren(table(['Lines','Drafts','Min words','Max words'],space.map(v=>[v.lines,v.drafts,v.fewest,v.most])));
      for(const k of ['starts','words'])$(k).replaceChildren(table(['Term','Uses','Drafts'],terms.filter(x=>x.kind===k).map(x=>[x.token,x.hits,x.drafts])));
      $('notice').textContent=add?'Published '+result.added+' new draft'+(result.added===1?'':'s')+'.':'';
    }catch(e){$('notice').textContent=e.message;}
    finally{$('publish').disabled=$('refresh').disabled=false;}
  }
  $('publish').onclick=()=>refresh(true);
  $('refresh').onclick=()=>refresh(false);
  refresh(false);
}
