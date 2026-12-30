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
const mesAno=data=>{const m=/^(\d{4})-(\d\d)/.exec(data);return m&&MESES[m[2]-1]?`${MESES[m[2]-1]} ${m[1]}`:''};

/* Janela com o print do dashboard */
const temPrint=p=>typeof p.imagem==='string'&&p.imagem.startsWith('assets/dashboards/');
function capaClicavel(p){
 const b=el('button','','capa');
 b.type='button';b.setAttribute('aria-label',`Ver print do dashboard: ${p.nome}`);
 b.append(capa(p.arte),el('span','Ver print'));
 b.addEventListener('click',()=>abrir(p));
 return b;
}
function abrir(p){
 const img=$('jimg');
 $('jnome').textContent=p.nome;$('jtexto').textContent=p.texto;
 img.hidden=false;img.alt=`Print do dashboard ${p.nome}`;img.src=p.imagem;
 $('jacts').replaceChildren(link(p.codigo,'Código','btn alt'));
 if(seguro(p.dashboard))$('jacts').prepend(link(p.dashboard,'Dashboard','btn'));
 $('janela').showModal();$('janela').scrollTop=0;
}
$('jimg').addEventListener('error',e=>{e.target.hidden=true});
$('jfechar').addEventListener('click',()=>$('janela').close());
$('janela').addEventListener('click',e=>{ // clique fora da caixa
 const r=e.currentTarget.getBoundingClientRect();
 if(e.target===e.currentTarget&&(e.clientX<r.left||e.clientX>r.right||e.clientY<r.top||e.clientY>r.bottom))e.currentTarget.close();
});

function cartucho(p){
 const art=el('article','','cart'),lab=el('div','','lab'),txt=el('div','','txt'),lk=el('div','','lk');
 lk.append(link(p.codigo,'Código'));
 if(seguro(p.dashboard))lk.append(link(p.dashboard,'Dashboard'));
 txt.append(el('h3',p.nome),el('p',p.texto),el('small',p.tec),lk);
 lab.append(temPrint(p)?capaClicavel(p):capa(p.arte),txt);
 art.append(lab);
 return art;
}
function linha(p){
 const a=link(p.codigo);
 a.append(el('b',p.nome),el('span',p.tec));
 return a;
}
function post(p){
 const a=link(p.url,'',p.arte?'post':'post sem'),d=el('div'),t=el('time',mesAno(p.data));
 t.dateTime=p.data;
 d.append(el('h3',p.titulo),el('p',p.texto));
 if(p.arte)a.append(capa(p.arte));
 a.append(d,t);
 return a;
}

async function ler(nome){
 const r=await fetch(`data/${nome}.json`);
 if(!r.ok)throw new Error(`data/${nome}.json: HTTP ${r.status}`);
 return r.json();
}
/* Lista vazia conta como falha: a seção nunca fica em branco. */
async function lerLista(nome){
 const lista=await ler(nome);
 if(!Array.isArray(lista)||!lista.length)throw new Error(`data/${nome}.json: lista vazia`);
 return lista;
}
const falha=(texto,url,rotulo)=>{
 const p=el('p',texto+' ','falha');
 p.append(link(url,rotulo));
 return p;
};

const LIMITE=12; // análises visíveis antes do botão "Ver todas"
async function projetos(){
 const lista=await lerLista('projetos');
 const carts=lista.filter(p=>p.destaque).map(cartucho),linhas=lista.filter(p=>!p.destaque).map(linha);
 $('carts').append(...carts);
 $('outros').append(...linhas.slice(0,LIMITE));
 $('mais').hidden=!linhas.length;
 const resto=linhas.slice(LIMITE);
 if(resto.length){
  const b=el('button',`Ver todas as ${linhas.length} análises`,'btn');
  b.type='button';
  b.addEventListener('click',()=>{$('outros').append(...resto);b.remove();resto[0].focus()});
  $('outros').after(b);
 }
}
async function posts(){
 $('lista').append(...(await lerLista('posts')).map(post));
}
async function linkedin(){
 const lista=(await ler('linkedin')).filter(p=>seguro(p.url));
 lista.sort((a,b)=>String(b.data).localeCompare(String(a.data)));
 $('listalk').append(...lista.slice(0,3).map(p=>post({...p,arte:null})));
 $('linkedin').hidden=!lista.length;
}
async function rodape(){
 const dia=new Date((await ler('meta')).atualizado);
 if(!isNaN(dia))$('dados').textContent=`Dados atualizados em ${dia.toLocaleDateString('pt-BR',{timeZone:'America/Sao_Paulo',day:'2-digit',month:'2-digit',year:'numeric'})}.`;
}
projetos().catch(e=>{
 console.error(e);
 $('carts').replaceWith(falha('Não foi possível carregar os projetos agora.','https://github.com/LucasMarchesoni','Veja todos no GitHub'));
 $('mais').remove();$('outros').remove();
});
posts().catch(e=>{
 console.error(e);
 $('lista').replaceWith(falha('Não foi possível carregar os posts agora.','https://medium.com/@lucasmarchesoni620','Leia no Medium'));
});
linkedin().catch(console.error);
rodape().catch(console.error);

$('mail').addEventListener('click',async()=>{const t=$('mailtxt'),m='lucasmarchesoni620@gmail.com';try{await navigator.clipboard.writeText(m);t.textContent='Copiado!';setTimeout(()=>t.textContent=m,1800)}catch{t.textContent=m}});
