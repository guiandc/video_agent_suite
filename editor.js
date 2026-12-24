// Editor da thumbnail: camadas desenhadas num canvas de 1280x720 e salvas como JPG.
const Editor=(()=>{
const FONTES=["canal","Impact","Arial Black","Segoe UI Black","Bahnschrift","Verdana","Trebuchet MS","Georgia","Comic Sans MS"];
const raiz=document.getElementById("editor"),tela=raiz.querySelector("canvas"),lista=raiz.querySelector("#camadas");
const imagens={};let cam=[],chave="",pasta="",sel=null,arrasto=null,espera=null,ocupado=false,elementos=[];
let fonteCanal=null;
const carregarFonte=()=>fonteCanal||=new FontFace("canal","url(/fonte)").load().then(f=>document.fonts.add(f)).catch(()=>{});
const origem=c=>c.tipo=="fundo"?`/imagem/${c.arquivo||base}`:`/elemento/${encodeURIComponent(c.arquivo)}`;
let base="";
function imagem(url){const k=pasta+url;if(!imagens[k]){const i=new Image();imagens[k]={i,pronta:new Promise(ok=>{i.onload=i.onerror=ok})};i.src=url}return imagens[k]}
const familia=f=>`"${f}", Impact, sans-serif`;
function medida(ctx,c){
 if(c.tipo=="texto"){ctx.font=`bold ${c.tam}px ${familia(c.fonte)}`;return [ctx.measureText(c.texto||" ").width+c.espessura*2,c.tam*1.15+c.espessura*2]}
 const i=imagem(origem(c)).i;return [c.w,c.w*(i.naturalHeight||9)/(i.naturalWidth||16)]}
function pintar(ctx,c){
 ctx.save();ctx.translate(c.x,c.y);ctx.rotate(c.giro*Math.PI/180);
 if(c.tipo=="texto"){ctx.font=`bold ${c.tam}px ${familia(c.fonte)}`;ctx.textAlign="center";ctx.textBaseline="middle";ctx.lineJoin="round";
  if(c.espessura){ctx.lineWidth=c.espessura*2;ctx.strokeStyle=c.borda;ctx.strokeText(c.texto,0,0)}
  ctx.fillStyle=c.cor;ctx.fillText(c.texto,0,0)}
 else{const i=imagem(origem(c)).i,[w,h]=medida(ctx,c);if(i.naturalWidth)ctx.drawImage(i,-w/2,-h/2,w,h)}
 ctx.restore()}
function desenhar(ctx,camadas){ctx.fillStyle="#000";ctx.fillRect(0,0,1280,720);for(const c of camadas)if(c.visivel)pintar(ctx,c)}
async function preparar(camadas){await carregarFonte();await Promise.all(camadas.filter(c=>c.tipo!="texto").map(c=>imagem(origem(c)).pronta))}
function mostrar(){
 const ctx=tela.getContext("2d");desenhar(ctx,cam);const c=cam.find(c=>c.id===sel);if(!c)return;
 const [w,h]=medida(ctx,c);ctx.save();ctx.translate(c.x,c.y);ctx.rotate(c.giro*Math.PI/180);
 ctx.strokeStyle="#4f7cff";ctx.lineWidth=4;ctx.strokeRect(-w/2,-h/2,w,h);ctx.fillStyle="#fff";ctx.fillRect(w/2-12,h/2-12,24,24);ctx.strokeRect(w/2-12,h/2-12,24,24);ctx.restore()}
async function salvar(){
 espera=null;const copia=JSON.parse(JSON.stringify(cam)),onde=pasta;await preparar(copia);
 const fora=document.createElement("canvas");fora.width=1280;fora.height=720;desenhar(fora.getContext("2d"),copia);
 try{const r=await fetch("/thumb",{method:"POST",headers:{"X-Esteira":"1"},body:JSON.stringify({pasta:onde,camadas:copia,jpg:fora.toDataURL("image/jpeg",.92)})});
  if(r.status==409)agendar()}catch{agendar()}}
function agendar(){clearTimeout(espera);espera=setTimeout(salvar,500)}
function mudou(refazerLista){mostrar();if(refazerLista)listar();else icones();agendar()}

// posição do mouse nas coordenadas da imagem, e dentro da camada (desfazendo o giro)
const ponto=ev=>{const r=tela.getBoundingClientRect();return [(ev.clientX-r.left)*1280/r.width,(ev.clientY-r.top)*720/r.height]};
function local(c,x,y){const a=-c.giro*Math.PI/180,dx=x-c.x,dy=y-c.y;return [dx*Math.cos(a)-dy*Math.sin(a),dx*Math.sin(a)+dy*Math.cos(a)]}
tela.onpointerdown=ev=>{if(ocupado)return;const ctx=tela.getContext("2d"),[x,y]=ponto(ev),atual=cam.find(c=>c.id===sel);
 const canto=c=>{const [w,h]=medida(ctx,c),[px,py]=local(c,x,y);return Math.abs(px-w/2)<28&&Math.abs(py-h/2)<28};
 const dentro=c=>{const [w,h]=medida(ctx,c),[px,py]=local(c,x,y);return c.visivel&&Math.abs(px)<=w/2&&Math.abs(py)<=h/2};
 if(atual&&canto(atual))arrasto={c:atual,modo:"tamanho",d:Math.hypot(x-atual.x,y-atual.y),w:atual.w,tam:atual.tam};
 else{// o fundo só é pego quando já está selecionado na lista, para não sair do lugar sem querer
  const c=[...cam].reverse().find(c=>(c.tipo!="fundo"||c.id===sel)&&dentro(c));sel=c?c.id:null;
  arrasto=c?{c,modo:"mover",dx:x-c.x,dy:y-c.y}:null;listar()}
 mostrar();tela.setPointerCapture(ev.pointerId)};
tela.onpointermove=ev=>{if(!arrasto)return;const [x,y]=ponto(ev),a=arrasto,c=a.c;a.mexeu=true;
 if(a.modo=="mover"){c.x=Math.round(x-a.dx);c.y=Math.round(y-a.dy)}
 else{const f=Math.hypot(x-c.x,y-c.y)/a.d;if(c.tipo=="texto")c.tam=Math.round(Math.max(10,Math.min(500,a.tam*f)));else c.w=Math.round(Math.max(10,Math.min(3000,a.w*f)))}
 mostrar()};
tela.onpointerup=()=>{if(arrasto&&arrasto.mexeu)mudou(true);arrasto=null};

const el=(tag,props={},...filhos)=>{const e=Object.assign(document.createElement(tag),props);e.append(...filhos);return e};
const nome=c=>c.tipo=="fundo"?"Fundo":c.tipo=="texto"?c.texto||"(texto vazio)":c.arquivo.replace(/\.png$/i,"");
function icone(c,cv){const ctx=cv.getContext("2d");ctx.clearRect(0,0,64,48);
 const [w,h]=medida(ctx,c),f=Math.min(60/w,44/h);ctx.save();ctx.translate(32,24);ctx.scale(f,f);pintar(ctx,{...c,x:0,y:0,giro:0});ctx.restore()}
function icones(){for(const l of lista.querySelectorAll(".camada")){const c=cam.find(c=>c.id==l.dataset.id);if(c){icone(c,l.querySelector("canvas"));l.querySelector(".nome").textContent=nome(c)}}}
function campo(rotulo,c,k,tipo,opcoes){
 const i=el(opcoes?"select":"input");if(opcoes)for(const o of opcoes)i.append(el("option",{value:o,textContent:o}));else i.type=tipo;
 i.value=c[k];i.oninput=()=>{const v=tipo=="number"?Number(i.value):i.value;if(tipo=="number"&&(i.value===""||isNaN(v)))return;c[k]=v;mudou()};
 return el("label",{},rotulo,i)}
function listar(){
 lista.replaceChildren();
 for(const c of [...cam].reverse()){
  const cv=el("canvas",{width:64,height:48,className:"icone_camada"}),n=cam.indexOf(c);
  const botao=(t,titulo,acao,parado)=>el("button",{textContent:t,title:titulo,disabled:ocupado||parado,onclick:ev=>{ev.stopPropagation();acao();mudou(true)}});
  const trocar=m=>{[cam[n],cam[m]]=[cam[m],cam[n]]};
  const linha=el("div",{className:"linha_camada",onclick:()=>{sel=sel===c.id?null:c.id;mostrar();listar()}},cv,el("span",{className:"nome",textContent:nome(c)}),
   botao(c.visivel?"👁":"—",c.visivel?"Ocultar":"Mostrar",()=>c.visivel=!c.visivel),
   botao("▲","Trazer para a frente",()=>trocar(n+1),n==cam.length-1),botao("▼","Mandar para trás",()=>trocar(n-1),n==0),
   botao("✕","Remover",()=>{cam.splice(n,1);if(sel===c.id)sel=null},c.tipo=="fundo"));
  const d=el("div",{className:"camada"+(sel===c.id?" escolhida":"")},linha);d.dataset.id=c.id;
  if(sel===c.id&&!ocupado){const o=el("div",{className:"opcoes"});
   if(c.tipo=="texto")o.append(campo("Texto",c,"texto","text"),campo("Fonte",c,"fonte","text",FONTES),campo("Cor",c,"cor","color"),
    campo("Contorno",c,"borda","color"),campo("Espessura",c,"espessura","number"),campo("Tamanho",c,"tam","number"));
   else o.append(campo("Largura",c,"w","number"));
   o.append(campo("X",c,"x","number"),campo("Y",c,"y","number"),campo("Giro",c,"giro","number"));d.append(o)}
  lista.append(d);icone(c,cv)}}
const proximo=()=>Math.max(0,...cam.map(c=>c.id))+1;
function adicionar(c){cam.push({id:proximo(),x:640,y:360,giro:0,visivel:true,...c});sel=cam.at(-1).id;preparar(cam).then(()=>mudou(true))}
raiz.querySelector("#novo_texto").onclick=()=>adicionar({tipo:"texto",texto:"TEXTO",fonte:"canal",tam:110,cor:"#ffff00",borda:"#000000",espessura:10});
const escolha=raiz.querySelector("#nova_imagem");
escolha.onchange=()=>{if(escolha.value)adicionar({tipo:"imagem",arquivo:escolha.value,w:300});escolha.value=""};
raiz.querySelector("#desfazer").onclick=()=>enviar("/desfazer",{});

return {
 // chamado a cada atualização: recarrega só quando o servidor mudou a thumbnail
 async atualizar(e){
  const t=e.itens.thumbnail,visivel=!!(t&&t.camadas);
  if(JSON.stringify(elementos)!=JSON.stringify(e.elementos)){elementos=e.elementos;escolha.replaceChildren(el("option",{value:"",textContent:"+ Imagem…"}),
   ...elementos.map(n=>el("option",{value:n,textContent:n})))}
  const travado=!!e.ocupado,mudouTrava=travado!=ocupado;ocupado=travado;
  raiz.querySelectorAll("#barra button,#barra select").forEach(b=>b.disabled=travado);
  if(!visivel){chave="";cam=[];return}
  const k=e.pasta+"|"+t.versao;
  if(k!=chave){clearTimeout(espera);espera=null;chave=k;pasta=e.pasta;base=t.base;cam=JSON.parse(JSON.stringify(t.camadas));sel=null;
   await preparar(cam);mostrar();listar();if(!t.desenhada&&!travado)salvar()}
  else{if(mudouTrava)listar();if(!t.desenhada&&!travado&&!espera&&!arrasto)agendar()}
  raiz.querySelector("#desfazer").disabled=travado||!(t.historico||[]).length;
 }
};
})();
