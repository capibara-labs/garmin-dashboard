import json
h=open("plantilla.html").read();r=json.load(open("rutas.json"))
assert "/*ROUTES*/{}" in h
h=h.replace("/*ROUTES*/{}",json.dumps(r,ensure_ascii=False,separators=(",",":")))
assert "/*PHOTOS*/[]" in h
h=h.replace("/*PHOTOS*/[]",open("creditos.json").read().strip())
open("pagina/index.html","w").write(h.replace("/*TEST*/\n",""))
t='<script>window.ERR=[];addEventListener("error",e=>ERR.push((e.message||("load "+(e.target.src||e.target.href)))+" "+(e.lineno||"")),true);</script>'
q='''
const out={w:innerWidth,sw:document.documentElement.scrollWidth,r:[]};
for(const g of document.images)g.loading='eager';const V=$("vista").getBoundingClientRect(),rel=n=>{const b=n.getBoundingClientRect();return [b.left-V.left,b.top-V.top,b.right-V.left,b.bottom-V.top].map(v=>Math.round(v*360/V.width))};
CASES.forEach((c,i)=>{try{choose(i);pause();
{let p=null,max=0,mt=0,slow=9e9,bad=[];const names=new Set(),r0=c.run[1]&&c.run[1][0],r1=c.run[2]&&c.run[2][0];
for(let t=0;t<=c.total;t+=1/60){now=t;show();names.add($("tit").textContent);const m=document.querySelector("#vista svg>.v-peloton").getBoundingClientRect();const q=[m.left+m.width/2,m.bottom];if(p){const j=Math.hypot(q[0]-p[0],q[1]-p[1]);if(j>max){max=j;mt=t}}p=q;
if((q[0]-V.left)<0||q[0]>V.right||q[1]>V.bottom+1)bad.push(t.toFixed(1));
if(r1&&t>r0+.6&&t<r1-.6)slow=Math.min(slow,(kmAt(c.run,t+.02)-kmAt(c.run,t))/.02);}
out.r.push("ARRIBA "+Math.round($("cine").getBoundingClientRect().top+scrollY));out.r.push("SALTO "+c.name+" max "+max.toFixed(1)+"px en "+mt.toFixed(1)+" | km/s min "+slow.toFixed(1)+" | fuera "+[...new Set(bad)]+" | "+[...names].join(" > "))}const ts=[1,...c.cam.map(x=>x[0]+.1),...c.cities.flatMap(k=>[k.in[1]+.1,(k.go||k.halt)+.1]).filter(t=>t>0),c.total];
[...new Set(ts)].forEach(t=>{now=Math.min(t,c.total);show();
const lab=[...document.querySelectorAll("#vista svg .rot")].filter(n=>n.textContent&&+n.getAttribute("opacity")>.5).map(n=>[n.textContent,...rel(n)]);
const clash=[];lab.forEach((a,x)=>lab.slice(x+1).forEach(b=>{if(a[1]<b[3]&&a[3]>b[1]&&a[2]<b[4]&&a[4]>b[2])clash.push(a[0]+"/"+b[0])}));
const off=lab.filter(a=>a[1]<0||a[3]>360||a[4]>467).map(a=>a.join(","));
const A=document.querySelector(".arriba"),n=$("num"),s=$("sub");
out.r.push([c.name,t.toFixed(1),"mono "+rel(document.querySelector("#vista svg>.v-peloton")),"clash "+clash,"off "+off,"top "+rel(A)[3],"num "+Math.round(n.offsetHeight*360/V.width)+"/"+Math.round((s.getBoundingClientRect().bottom-$("linea").getBoundingClientRect().top)),document.querySelector("#vista svg").getAttribute("viewBox").split(" ").map(v=>Math.round(v)).join(" ")].join(" | "))})}catch(e){out.r.push(c.name+" FAIL "+e.stack.slice(0,300))}});

/*PUERTAS*/
try{const card=(w)=>{const P=$("pantalla"),K=P.querySelector(".postal"),k=rel(K);const cs=[...P.querySelectorAll(".cara")].map(c=>{const b=c.getBoundingClientRect(),t=c.querySelector(".txt").getBoundingClientRect(),g=c.querySelector("img");return Math.round((b.bottom-t.bottom)*360/V.width)+(g?"img"+g.naturalWidth:"")});
out.r.push("PUERTA carta "+w+" "+k+" sobra por cara "+cs+" monos "+rel(P.querySelector(".dibujo .v-peloton"))+" marco "+rel(P.querySelector(".dibujo"))+" pie "+rel(P.querySelector(".otravez"))+" pasar "+rel(P.querySelector(".pasar"))+" caras "+P.querySelector(".pista").scrollWidth/P.querySelector(".pista").clientWidth)};
DOORS.forEach((d,i)=>{doors.children[i].click();const P=$("pantalla");const s=[d.name,"visible "+!P.hidden];
if(i==2){P.querySelector(".sellos button").click();card("pasaporte");P.querySelector(".cerrar").click();s.push("regresa "+!!P.querySelector(".sellos"));P.querySelector(".sellos button").click()}
const H=P.querySelector(".hoja");if(H)s.push("fondo "+rel(H.lastElementChild)[3]);if(P.querySelector(".mapita"))s.push("mapa "+rel(P.querySelector(".mapita")),"monos "+rel(P.querySelector(".mapita .v-peloton")));
const b=P.querySelector(".verlo,.aviso,.otravez");s.push("boton "+rel(b));b.click();s.push("corre "+playing+" "+data.name+" cerrado "+P.hidden);pause();out.r.push("PUERTA "+s.join(" | "))});
choose(2);pause();now=data.total;show();out.r.push("PUERTA abrir visible "+!$("abrir").hidden+" "+rel($("abrir"))+" gente "+$("det").textContent);$("abrir").click();card("final");$("pantalla").querySelector(".cerrar").click();out.r.push("PUERTA cierra "+$("pantalla").hidden);
choose(2);pause();{const L=[];for(const t of [8.4,8.6,8.8,9,9.2,9.5,9.9,10.4,12]){now=t;show();const F=document.querySelectorAll("#vista .foto>svg>g");const fr=[...F].find(g=>g.querySelector(":scope>path[stroke='#d8434e']"));const n=rel(fr.querySelector("path"));const m=[...document.querySelectorAll("#vista .v-peloton>g")].map(rel).filter(b=>b[2]>b[0]).map(b=>Math.round((b[0]+b[2])/2));L.push(t+": palo "+n[0]+" monos "+m.join("/")+" listón "+rel(fr.querySelectorAll("path")[2]).join(","))}{const K=[];for(const t of [8.7,9.2,10,11,12,13.3]){now=t;show();const b=[...document.querySelectorAll("#vista .foto>svg rect[rx='1.5']")].filter(n=>n.parentNode.children.length===64&&+n.getAttribute("opacity")>.1).map(rel);K.push(t+":"+b.length+" dentro "+b.filter(q=>q[0]>0&&q[2]<360&&q[1]>84&&q[3]<467).length)}out.r.push("PUERTA CONFETI "+K.join(" ; "))}out.r.push("PUERTA META "+L.join(" ; "))}
choose(3);pause();now=data.total;show();out.r.push("PUERTA grande "+$("det").textContent+" alto "+rel($("det"))+" tramos "+document.querySelectorAll("#linea .ya span").length+" monos "+rel(document.querySelector("#vista .v-peloton")));
choose(1);pause();now=data.total;show();out.r.push("PUERTA colores "+[...document.querySelectorAll("#linea .ya span")].map(n=>n.style.left+"+"+n.style.width).join(" ")+" gente "+$("det").textContent+" alto "+rel($("det")));
choose(2);pause();now=data.total;show();out.r.push("POSTAL papel "+rel(document.querySelector(".papel"))+" texto "+rel(document.querySelector(".papel p"))+" sello "+rel(document.querySelector(".timbre"))+" clip "+document.querySelector(".foto").style.clipPath+" titulo "+rel(document.querySelector(".arriba h2")));
const sk=[];now=0;for(let i=0;i<5;i++){jump();pause();sk.push(now.toFixed(1))}out.r.push("SALTAR "+sk);
}catch(e){out.r.push("PUERTAS FAIL "+e.stack.slice(0,300))}
out.err=ERR;document.body.innerHTML="";const x=document.createElement("pre");x.id="R";x.textContent=JSON.stringify(out,null,0);document.body.append(x);
'''
open("pagina/_t.html","w").write(h.replace("<head>","<head>"+t).replace("/*TEST*/",q))
open("pagina/_m.html","w").write('<iframe id=f src="_t.html" style="width:360px;height:800px;border:0"></iframe><pre id=R></pre><script>setInterval(()=>{const r=f.contentDocument.getElementById("R");if(r)R.textContent=r.textContent},300)</script>')
