import {K,W,Y,C,P} from './arte.js';

/* Cena da abertura: o caminho do dado, da nuvem ao banco e ao dashboard */
const cv=document.getElementById('cena'),g=cv.getContext('2d'),H=200,fundo=document.createElement('canvas');
const calmo=matchMedia('(prefers-reduced-motion:reduce)').matches;
const V='#4a1d47',CHAO='#3a1840',GRADE='#6b3a66',A='#4a9aa8',M='#8cc3a0',Z='#c9bfc9';
const BARRAS=[8,13,11,18,22,27,34],LINHA=[1,4,3,6,9,10];
let L0=0,gx=0,passo=0; // largura da cena, centro da composição e quadro da animação
const R=(c,k,x,y,w,h)=>{c.fillStyle=k;c.fillRect(Math.round(x),Math.round(y),Math.round(w),Math.round(h))};
const caixa=(f,k,x,y,w,h)=>{R(f,K,x-1,y-1,w+2,h+2);R(f,k,x,y,w,h)};

function ceu(f){
 const cores=['#5b2348','#8f3a5c','#c44f5b','#ea7453','#f7a95c','#fdd27a'],a=15;
 cores.forEach((k,i)=>{R(f,k,0,i*a,L0,a+8);if(i)for(let y=0;y<4;y++)for(let x=(y%2)*2;x<L0;x+=4)R(f,cores[i-1],x,i*a+y,y<2?2:1,1)});
 R(f,cores[5],0,90,L0,20);
 const sx=gx+(L0>260?-58:34);for(let y=-17;y<=17;y++){const w=Math.sqrt(290-y*y);if(y<5||y%3)R(f,'#fff0b0',sx-w,56+y,w*2,1)}
 [[.12,20,34],[.42,30,26],[.82,16,40],[.97,38,24]].forEach(([p,y,w])=>{R(f,'#f39a78',L0*p-w/2,y,w,3);R(f,'#f39a78',L0*p-w/4,y-3,w/2,3)});
}
/* Prédios em forma de gráfico de barras, com janelas acesas */
function cidade(f){
 let s=7;const rnd=()=>(s=s*16807%2147483647)/2147483647;
 for(let x=-4;x<L0;x+=13){const h=16+rnd()*30|0;R(f,'#8f3a5c',x,108-h,11,h)}
 for(let x=2;x<L0;x+=17){
  const h=12+rnd()*30|0,y=108-h;
  R(f,K,x-1,y-1,16,h+1);R(f,V,x,y,14,h);
  for(let j=y+3;j<105;j+=5)for(let i=0;i<3;i++)if(rnd()>.35)R(f,[Y,'#f7a95c',C,A][rnd()*4|0],x+2+i*4,j,2,2);
 }
}
/* Chão em grade, como uma planilha em perspectiva */
function chao(f){
 R(f,CHAO,0,108,L0,H-108);
 for(let y=108,h=4;y<H;y+=h,h+=3)R(f,GRADE,0,y,L0,1);
 for(let i=-16;i<=16;i++)for(let y=109;y<H;y++){const x=gx+i*(12+(y-108)*.42),w=Math.max(1,Math.ceil(Math.abs(i)*.42));R(f,GRADE,i<0?x-w+1:x,y,w,1)}
 R(f,K,0,107,L0,1);
}
function nuvem(f,x,y){
 [[4,6,26,9],[0,9,34,6],[8,2,10,8],[17,4,9,8]].forEach(([a,b,w,h])=>R(f,K,x+a-1,y+b-1,w+2,h+2));
 [[4,6,26,9],[0,9,34,6],[8,2,10,8],[17,4,9,8]].forEach(([a,b,w,h])=>R(f,W,x+a,y+b,w,h));
 R(f,Z,x+1,y+13,32,2);
 /* chaves { } de uma API */
 [[11,7,2,1],[10,8,1,1],[9,9,1,1],[10,10,1,1],[11,11,2,1],[21,7,2,1],[23,8,1,1],[24,9,1,1],[23,10,1,1],[21,11,2,1]].forEach(([a,b,w,h])=>R(f,V,x+a,y+b,w,h));
 [15,18].forEach(a=>R(f,C,x+a,y+9,1,1));
}
function banco(f,x,y){
 R(f,'rgba(42,18,48,.45)',x-3,y+41,32,3);
 for(let i=2;i>=0;i--){
  const t=y+i*13,k=[Y,C,A][i];
  R(f,K,x+2,t-1,22,16);R(f,K,x-1,t+2,28,10);R(f,K,x,t,26,14);
  R(f,k,x,t+3,26,8);R(f,k,x+2,t+10,22,3);
  R(f,P,x+2,t+1,22,1);R(f,P,x,t+2,26,2);R(f,P,x+2,t+4,22,1);
  R(f,W,x+3,t+7,2,3);R(f,K,x+17,t+8,2,2);R(f,K,x+21,t+8,2,2);
 }
}
function painel(f,x,y){
 R(f,'rgba(42,18,48,.45)',x+4,128,90,3);
 [x+12,x+80].forEach(a=>{R(f,K,a-1,y+54,7,130-y-54);R(f,Z,a,y+54,4,129-y-54)});
 caixa(f,W,x,y,98,54);R(f,Z,x,y+51,98,3);R(f,K,x+3,y+3,92,48);
 [C,A,Y].forEach((k,i)=>{const t=y+5+i*15;R(f,V,x+5,t,18,14);R(f,k,x+7,t+4,4,6);R(f,W,x+13,t+4,8,3);R(f,Z,x+13,t+9,5,1)});
 R(f,V,x+25,y+5,42,44);[14,22,30].forEach(b=>R(f,GRADE,x+26,y+b,40,1));
 BARRAS.forEach((h,i)=>R(f,i===BARRAS.length-1?Y:C,x+26+i*6,y+46-h,4,h));R(f,P,x+26,y+46,40,1);
 R(f,V,x+69,y+5,24,25);
 for(let b=-9;b<=9;b++)for(let a=-9;a<=9;a++){const d=Math.hypot(a,b);if(d<9.4&&d>4.4){const v=(Math.atan2(a,-b)/Math.PI/2+1)%1;R(f,v<.55?Y:v<.8?C:A,x+81+a,y+17+b,1,1)}}
 R(f,V,x+69,y+32,24,17);
 LINHA.slice(1).forEach((b,i)=>{const a=LINHA[i];for(let q=0;q<4;q++)R(f,M,x+71+i*4+q,y+46-Math.round(a+(b-a)*q/4),1,2)});
}
/* Analista de costas, na mesa com dois monitores */
function mesa(f,x){
 R(f,'rgba(42,18,48,.5)',x-36,183,72,3);
 [-33,29].forEach(a=>caixa(f,'#7a2f52',x+a,162,4,21));
 [-29,5].forEach((a,n)=>{
  R(f,K,x+a+10,156,4,5);caixa(f,Z,x+a,139,24,17);R(f,K,x+a+1,140,22,14);
  if(n)for(let j=0;j<4;j++)for(let i=0;i<4;i++)R(f,j?(i?Z:M):A,x+a+3+i*5,142+j*3,4,2);
  else [[0,8,Y],[2,12,P],[2,7,C],[0,10,M]].forEach(([e,w,k],j)=>R(f,k,x+a+3+e,142+j*3,w,1));
 });
 caixa(f,'#d99a1c',x-36,160,72,4);R(f,Y,x-36,160,72,1);
 caixa(f,W,x+28,154,5,5);R(f,W,x+34,155,1,3);
 /* pessoa e cadeira */
 R(f,K,x-6,143,12,11);R(f,'#9c4a2c',x-5,144,10,9);R(f,'#b9603a',x-3,145,5,2);R(f,A,x-7,147,2,5);R(f,A,x+5,147,2,5);R(f,A,x-5,142,10,1);
 R(f,'#e8a877',x-2,153,4,3);
 R(f,K,x-11,155,22,20);R(f,C,x-10,156,20,18);R(f,'#c2452f',x+7,157,3,17);
 caixa(f,V,x-7,162,14,15);R(f,GRADE,x-6,163,12,1);
 R(f,K,x-1,178,3,6);R(f,K,x-8,184,17,2);
}
const X=()=>({nuvem:gx-66,banco:gx-62,painel:gx-32});
function cenario(){
 fundo.width=L0;fundo.height=H;const f=fundo.getContext('2d'),x=X();
 ceu(f);cidade(f);chao(f);
 nuvem(f,x.nuvem,46);banco(f,x.banco,87);
 painel(f,x.painel,62);mesa(f,gx+4);
}
/* Pacotes de dados: descem da nuvem ao banco e seguem pelo cabo até o painel */
function desenha(){
 const x=X();
 g.imageSmoothingEnabled=false;g.drawImage(fundo,0,0);
 for(let y=64+passo*2;y<83;y+=8)R(g,K,x.banco+11,y-1,5,5),R(g,[Y,C,A][(y>>3)%3],x.banco+12,y,3,3);
 R(g,K,x.banco+27,119,x.painel+12-x.banco-27,5);R(g,Z,x.banco+27,120,x.painel+12-x.banco-27,3);
 for(let a=x.banco+28+passo*2;a<x.painel+10;a+=8)R(g,C,a,120,3,3);
 if(passo%2)R(g,W,x.painel+90,107-LINHA.at(-1),3,4);
}
function tamanho(){const r=cv.getBoundingClientRect();if(!r.width)return;L0=cv.width=Math.ceil(r.width*H/r.height);cv.height=H;gx=Math.round(L0*(innerWidth>820?.74:.5));cenario();desenha()}
const ro=new ResizeObserver(tamanho);ro.observe(cv);tamanho();
if(!calmo)setInterval(()=>{if(!document.hidden&&scrollY<innerHeight){passo=(passo+1)%4;desenha()}},450);
