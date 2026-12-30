import {K,W,Y,C,P} from './arte.js';

/* Estádio da abertura */
const cv=document.getElementById('estadio'),g=cv.getContext('2d'),H=200,fundo=document.createElement('canvas');
const calmo=matchMedia('(prefers-reduced-motion:reduce)').matches;
const pal={h:'#3a1a2a',s:'#e8a877',y:Y,o:'#d99a1c',w:W,k:K,c:C,r:'#c2452f',g:'#4a9aa8',v:'#33707c'};
const sprite=l=>{const c=document.createElement('canvas');c.width=l[0].length;c.height=l.length;const x=c.getContext('2d');l.forEach((r,j)=>[...r].forEach((p,i)=>{if(pal[p]){x.fillStyle=pal[p];x.fillRect(i,j,1,1)}}));return c};
const batedor=sprite(['.....hhhhhh.....','....hhhhhhhh....','....hhhhhhhh....','....hhhhhhhh....','.....hhhhhh.....','......ssss......','...cccccccccr...','..ccccccccccrr..','..cccwwwwwwcrr..','..cccccccwccrr..','..ssccccwcccss..','..sscccwccccss..','..ssccccccrrss..','....wwwwwwww....','....wwwwwwww....','....wwww.www....','....sss..sss....','....sss..sss....','....ccc..ccc....','....ccc..ccc....','...kkkk..kkkk...']);
const BARRAS=[8,13,11,18,22,27,34],LINHA=[1,4,3,6,5,9,10];
let L0=0,gx=0,bob=0; // largura da cena, centro do telão e pisca do gráfico
const R=(c,k,x,y,w,h)=>{c.fillStyle=k;c.fillRect(Math.round(x),Math.round(y),Math.round(w),Math.round(h))};
function cenario(){
 fundo.width=L0;fundo.height=H;const f=fundo.getContext('2d');let s=7;const rnd=()=>(s=s*16807%2147483647)/2147483647;
 const ceu=['#5b2348','#8f3a5c','#c44f5b','#ea7453','#f7a95c','#fdd27a'],a=15;
 ceu.forEach((k,i)=>{R(f,k,0,i*a,L0,a+8);if(i)for(let y=0;y<4;y++)for(let x=(y%2)*2;x<L0;x+=4)R(f,ceu[i-1],x,i*a+y,y<2?2:1,1)});
 const sx=gx+(L0>260?-58:34);for(let y=-17;y<=17;y++){const w=Math.sqrt(290-y*y);if(y<5||y%3)R(f,'#fff0b0',sx-w,56+y,w*2,1)}
 [[.12,20,34],[.42,30,26],[.82,16,40],[.97,38,24]].forEach(([p,y,w])=>{R(f,'#f39a78',L0*p-w/2,y,w,3);R(f,'#f39a78',L0*p-w/4,y-3,w/2,3)});
 /* arquibancada */
 R(f,'#7a2f52',0,62,L0,5);R(f,K,0,60,L0,2);R(f,'#4a1d47',0,67,L0,32);
 const t=[Y,C,P,'#4a9aa8','#f7a95c','#8f3a5c','#8f3a5c'];
 for(let y=69;y<97;y+=4)for(let x=(y%8?0:2);x<L0;x+=4)if(rnd()>.12){R(f,'#e8a877',x,y,2,1);R(f,t[rnd()*7|0],x,y+1,2,2)}
 for(let x=20;x<L0;x+=64)R(f,K,x,62,2,37);
 /* refletores */
 [gx-84,gx+84].forEach(x=>{R(f,K,x-1,26,3,36);R(f,K,x-10,14,21,13);for(let i=0;i<4;i++)for(let j=0;j<2;j++)R(f,'#fffbe0',x-8+i*5,16+j*5,3,3)});
 /* placas */
 for(let x=0,i=0;x<L0;x+=44,i++){R(f,[C,P,'#4a9aa8',Y][i%4],x,99,44,9);R(f,K,x,99,1,9);for(let q=0;q<5;q++)R(f,K,x+8+q*6,102,rnd()>.4?4:2,3)}
 R(f,K,0,108,L0,1);
 /* gramado */
 let y=109,h=7,i=0;while(y<H){R(f,i++%2?'#237a50':'#1c6b45',0,y,L0,h+1);y+=h;h+=3}
 R(f,P,0,126,L0,1);
 const lin=(x1,y1,x2,y2)=>{const n=Math.max(Math.abs(x2-x1),Math.abs(y2-y1));for(let i=0;i<=n;i++)R(f,P,x1+(x2-x1)*i/n,y1+(y2-y1)*i/n,2,1)};
 lin(gx-72,126,gx-84,141);lin(gx+72,126,gx+84,141);lin(gx-84,141,gx+85,141);R(f,P,gx-3,154,7,2);
 /* telão com dashboard */
 const x0=gx-58,y0=64;
 R(f,'rgba(42,18,48,.35)',x0+4,126,108,2);
 [x0+14,x0+98].forEach(x=>{R(f,K,x-1,118,6,9);R(f,'#c9bfc9',x,118,3,8)});
 R(f,K,x0-1,y0-1,118,56);R(f,W,x0,y0,116,54);R(f,'#c9bfc9',x0,y0+51,116,3);R(f,K,x0+3,y0+3,110,48);
 /* indicadores */
 [C,'#4a9aa8',Y].forEach((k,i)=>{const y=y0+6+i*15;R(f,'#4a1d47',x0+6,y,24,12);R(f,k,x0+8,y+3,5,6);R(f,W,x0+16,y+3,11,3);R(f,'#c9bfc9',x0+16,y+8,7,1)});
 /* barras */
 R(f,'#4a1d47',x0+33,y0+6,44,42);[14,22,30].forEach(y=>R(f,'#6b3a66',x0+35,y0+y,40,1));
 BARRAS.forEach((h,i)=>R(f,i===BARRAS.length-1?Y:C,x0+35+i*6,y0+45-h,4,h));R(f,P,x0+35,y0+45,40,1);
 /* rosca */
 R(f,'#4a1d47',x0+80,y0+6,30,24);
 for(let y=-9;y<=9;y++)for(let x=-9;x<=9;x++){const d=Math.hypot(x,y);if(d<9.4&&d>4.4){const a=(Math.atan2(x,-y)/Math.PI/2+1)%1;R(f,a<.55?Y:a<.8?C:'#4a9aa8',x0+95+x,y0+18+y,1,1)}}
 /* linha */
 R(f,'#4a1d47',x0+80,y0+33,30,15);
 LINHA.slice(1).forEach((b,i)=>{const a=LINHA[i];for(let q=0;q<4;q++)R(f,'#8cc3a0',x0+83+i*4+q,y0+45-Math.round(a+(b-a)*q/4),1,2)});
}
function desenha(){
 g.imageSmoothingEnabled=false;g.drawImage(fundo,0,0);
 /* o último ponto da linha pisca, como num painel ao vivo */
 if(!bob)R(g,W,gx+48,107-LINHA.at(-1),3,4);
 const bx=gx,by=151,r=4;
 for(let y=-r;y<=r;y++){const w=Math.round(Math.sqrt((r+.3)**2-y*y));R(g,K,bx-w-1,by+y,w*2+3,1)}
 for(let y=1-r;y<r;y++){const w=Math.round(Math.sqrt((r-.4)**2-y*y));R(g,W,bx-w,by+y,w*2+1,1)}
 R(g,K,bx-1,by-1,2,2);
 R(g,'rgba(42,18,48,.35)',gx-37,168,18,3);g.drawImage(batedor,gx-36,148);
}
function tamanho(){const r=cv.getBoundingClientRect();if(!r.width)return;L0=cv.width=Math.ceil(r.width*H/r.height);cv.height=H;gx=Math.round(L0*(innerWidth>820?.74:.5));cenario();desenha()}
const ro=new ResizeObserver(tamanho);ro.observe(cv);tamanho();
if(!calmo)setInterval(()=>{if(!document.hidden&&scrollY<innerHeight){bob^=1;desenha()}},450);
