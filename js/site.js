import {pintar} from './arte.js';

const $=i=>document.getElementById(i);

/* Tudo que vem dos JSON é texto: textContent, nunca innerHTML. */
const el=(tag,texto,classe)=>{
 const e=document.createElement(tag);
 if(texto)e.textContent=texto;
 if(classe)e.className=classe;
 return e;
};
const seguro=url=>typeof url==='string'&&url.startsWith('https://');
const link=(url,texto,classe)=>{
 const a=el('a',texto,classe);
 if(seguro(url)){a.href=url;a.target='_blank';a.rel='noopener'}
 return a;
};
const capa=arte=>{
 const c=el('canvas');
 c.width=48;c.height=32;c.setAttribute('aria-hidden','true');
 pintar(c,arte);
 return c;
};

/* "2023-12" ou "2023-12-05" vira "dez 2023" */
const MESES=['jan','fev','mar','abr','mai','jun','jul','ago','set','out','nov','dez'];
const mesAno=data=>{const [a,m]=data.split('-');return `${MESES[m-1]} ${a}`};

function cartucho(p){
 const art=el('article','','cart'),lab=el('div','','lab'),txt=el('div','','txt'),lk=el('div','','lk');
 lk.append(link(p.codigo,'Código'));
 if(seguro(p.dashboard))lk.append(link(p.dashboard,'Dashboard'));
 txt.append(el('h3',p.nome),el('p',p.texto),el('small',p.tec),lk);
 lab.append(capa(p.arte),txt);
 art.append(lab);
 return art;
}
function linha(p){
 const a=link(p.codigo);
 a.append(el('b',p.nome),el('span',p.tec));
 return a;
}
function post(p){
 const a=link(p.url,'','post'),d=el('div'),t=el('time',mesAno(p.data));
 t.dateTime=p.data;
 d.append(el('h3',p.titulo),el('p',p.texto));
 a.append(capa(p.arte),d,t);
 return a;
}

async function ler(nome){
 const r=await fetch(`data/${nome}.json`);
 if(!r.ok)throw new Error(`data/${nome}.json: HTTP ${r.status}`);
 return r.json();
}
async function projetos(){
 const lista=await ler('projetos');
 $('carts').append(...lista.filter(p=>p.destaque).map(cartucho));
 $('outros').append(...lista.filter(p=>!p.destaque).map(linha));
}
async function posts(){
 $('lista').append(...(await ler('posts')).map(post));
}
projetos().catch(console.error);
posts().catch(console.error);

$('mail').addEventListener('click',async()=>{const t=$('mailtxt'),m='lucasmarchesoni620@gmail.com';try{await navigator.clipboard.writeText(m);t.textContent='Copiado!';setTimeout(()=>t.textContent=m,1800)}catch{t.textContent=m}});
