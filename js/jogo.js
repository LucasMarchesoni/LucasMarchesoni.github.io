import {K,W,Y,C,P} from './arte.js';

const $=i=>document.getElementById(i);

/* Minijogo de pênalti */
const cv=$('jogo'),g=cv.getContext('2d'),H=200,fundo=document.createElement('canvas');
const calmo=matchMedia('(prefers-reduced-motion:reduce)').matches;
const pal={h:'#3a1a2a',s:'#e8a877',y:Y,o:'#d99a1c',w:W,k:K,c:C,r:'#c2452f',g:'#4a9aa8',v:'#33707c'};
const sprite=l=>{const c=document.createElement('canvas');c.width=l[0].length;c.height=l.length;const x=c.getContext('2d');l.forEach((r,j)=>[...r].forEach((p,i)=>{if(pal[p]){x.fillStyle=pal[p];x.fillRect(i,j,1,1)}}));return c};
const goleiro=sprite(['......hhhh......','.....hhhhhh.....','.....hssssh.....','.....sksks......','.....ssssss.....','ww....ssss....ww','wwyyyyyyyyyyyyww','wwyyyyyyyyyyyoww','....yyykkyyo....','....yyykkyyo....','....yyyyyyyo....','....yyyyyyoo....','....kkkkkkkk....','....kkkkkkkk....','....kkk..kkk....','....sss..sss....','....yyy..yyy....','....yyy..yyo....','...kkk....kkk...']);
const batedor=sprite(['.....hhhhhh.....','....hhhhhhhh....','....hhhhhhhh....','....hhhhhhhh....','.....hhhhhh.....','......ssss......','...cccccccccr...','..ccccccccccrr..','..cccwwwwwwcrr..','..cccccccwccrr..','..ssccccwcccss..','..sscccwccccss..','..ssccccccrrss..','....wwwwwwww....','....wwwwwwww....','....wwww.www....','....sss..sss....','....sss..sss....','....ccc..ccc....','....ccc..ccc....','...kkkk..kkkk...']);
let L0=0,gx=0,bx=0,by=150,br=5,kx=0,kr=0,ky=0,px=-30,ocupado=false,gols=0,tent=0,bob=0;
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
 /* gol */
 for(let x=-52;x<=52;x+=5)R(f,'rgba(255,244,220,.5)',gx+x,84,1,42);for(let y=86;y<126;y+=5)R(f,'rgba(255,244,220,.5)',gx-54,y,108,1);
 R(f,'#c9bfc9',gx-56,82,112,1);R(f,W,gx-57,79,114,3);R(f,W,gx-57,79,3,48);R(f,W,gx+54,79,3,48);R(f,'#c9bfc9',gx-55,82,1,45);R(f,'#c9bfc9',gx+56,79,1,48);
}
function desenha(){
 g.imageSmoothingEnabled=false;g.drawImage(fundo,0,0);
 R(g,'rgba(42,18,48,.35)',kx-9,126,18,2);
 g.save();g.translate(Math.round(kx),Math.round(117-ky-(kr?0:bob)));if(kr)g.rotate(kr*Math.PI/2);g.drawImage(goleiro,-8,-10);g.restore();
 const bb=()=>{const r=Math.max(2,Math.round(br));for(let y=-r;y<=r;y++){const w=Math.round(Math.sqrt((r+.3)**2-y*y));R(g,K,bx-w-1,by+y,w*2+3,1)}for(let y=1-r;y<r;y++){const w=Math.round(Math.sqrt((r-.4)**2-y*y));R(g,W,bx-w,by+y,w*2+1,1)}R(g,K,bx-1,by-1,2,2)};
 bb();R(g,'rgba(42,18,48,.35)',gx+px-9,168,18,3);g.drawImage(batedor,Math.round(gx+px-8),148);
}
function volta(){bx=gx;by=151;br=4;kx=gx;kr=0;ky=0;px=-28;desenha()}
function tamanho(){const r=cv.getBoundingClientRect();if(!r.width)return;L0=cv.width=Math.ceil(r.width*H/r.height);cv.height=H;gx=Math.round(L0*(innerWidth>820?.74:.5));cenario();volta()}
function chuta(tx,ty){
 if(ocupado)return;ocupado=true;const lado=[-1,0,1][Math.random()*3|0],kf=gx+lado*33,t0=performance.now(),b0=bx,y0=by;
 const fora=Math.abs(tx-gx)>53||ty<83,fim=()=>{
  const pega=!fora&&(lado?Math.abs(tx-kf)<19&&ty>98:Math.abs(tx-gx)<10);
  tent++;if(!fora&&!pega)gols++;$('placar').textContent=(fora?'Pra fora! ':pega?'Defendeu! ':'Gol! ')+gols+' de '+tent;
  setTimeout(()=>{volta();ocupado=false},calmo?700:1100)};
 const q=agora=>{const t=calmo?1:Math.min(1,(agora-t0)/620),c=Math.min(1,t/.25),b=Math.max(0,(t-.25)/.75);
  px=-28+c*17;bx=b0+(tx-b0)*b;by=y0+(ty-y0)*b-Math.sin(b*Math.PI)*8;br=4-b*1.6;
  if(b>.25){const d=Math.min(1,(b-.25)/.6);kx=gx+(kf-gx)*d;kr=lado;ky=lado?Math.sin(d*Math.PI)*8+2:d*3}
  desenha();t<1?requestAnimationFrame(q):fim()};requestAnimationFrame(q)}
cv.addEventListener('click',e=>{const r=cv.getBoundingClientRect(),x=(e.clientX-r.left)*L0/r.width,y=(e.clientY-r.top)*H/r.height;chuta(Math.max(gx-68,Math.min(gx+68,x)),Math.max(74,Math.min(121,y)))});
[['esq',-40],['meio',0],['dir',40]].forEach(([i,d])=>$(i).addEventListener('click',()=>chuta(gx+d+Math.random()*10-5,92+Math.random()*26)));
const ro=new ResizeObserver(()=>{if(!ocupado)tamanho()});ro.observe(cv);tamanho();
if(!calmo)setInterval(()=>{if(!ocupado&&!document.hidden&&scrollY<innerHeight){bob^=1;desenha()}},450);
