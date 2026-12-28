// The top half of the reel: one focused picture per scene, drawn as SVG from the time alone.
const C={blue:"#2563eb",violet:"#7c3aed",green:"#059669",pink:"#db2777",amber:"#d97706",red:"#e11d48",ink:"#0f172a",dim:"#64748b",panel:"#ffffff"};
const clamp=x=>x<0?0:x>1?1:x;
const out=x=>1-Math.pow(1-clamp(x),3);
const back=x=>{x=clamp(x)-1;return 1+2.2*x*x*x+1.2*x*x};
const io=x=>{x=clamp(x);return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2};
const ICON={
 doc:"M6 2h9l5 5v15H6z M15 2v5h5 M9 12h8 M9 16h8",
 db:"M4 5c0-4 16-4 16 0s-16 4-16 0z M4 5v14c0 4 16 4 16 0V5 M4 12c0 4 16 4 16 0",
 search:"M10.5 3a7.5 7.5 0 1 1 0 15a7.5 7.5 0 1 1 0-15 M16 16l5 5",
 shield:"M12 2l8 3v6c0 5-3.5 9-8 11c-4.500-2-8-6-8-11V5z",
 pen:"M4 20l4-1L20 7l-3-3L5 16z M14 7l3 3", check:"M4 12.500l5 5L20 6.500", x:"M6 6l12 12 M18 6L6 18",
 send:"M22 2L11 13 M22 2l-7 20-4-9-9-4z", mail:"M3 5h18v14H3z M3 6l9 7 9-7",
 spark:"M12 2l2.2 7.8L22 12l-7.8 2.2L12 22l-2.2-7.8L2 12l7.8-2.2z",
 chat:"M4 4h16v12H10l-5 4v-4H4z", user:"M12 4a4 4 0 1 1 0 8a4 4 0 1 1 0-8 M4 21c1-8 15-8 16 0"};
const esc=s=>String(s).replace(/&/g,"&amp;").replace(/</g,"&lt;");
const txt=(x,y,s,size=34,fill=C.ink,w=700,anchor="middle",extra="")=>`<text x="${x}" y="${y}" font-size="${size}" font-weight="${w}" fill="${fill}" text-anchor="${anchor}" ${extra}>${esc(s)}</text>`;
const icon=(n,cx,cy,s,col,w=1.8)=>`<path d="${ICON[n]}" transform="translate(${cx-s/2},${cy-s/2}) scale(${s/24})" fill="none" stroke="${col}" stroke-width="${w}" stroke-linecap="round" stroke-linejoin="round"/>`;
// pop: fade and spring in around (cx,cy), starting at time "at"
const pop=(r,at,cx,cy,body,extra=1)=>{const p=clamp((r-at)/.55); if(!p) return ""; const k=.6+.4*back(p); return `<g opacity="${out(p*1.6)*extra}" transform="translate(${cx},${cy}) scale(${k}) translate(${-cx},${-cy})">${body}</g>`};
const panel=(x,y,w,h,col,on=false,rad=36)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rad}" fill="url(#glass)" stroke="${col}" stroke-opacity="${on?1:.35}" stroke-width="${on?4:2}" style="filter:drop-shadow(0 ${on?16:8}px ${on?30:16}px ${on?col+"40":"#0f172a14"})"/>`;
// round agent badge with a name under it
const agent=(cx,cy,rad,ic,col,label,sub,on)=>`<circle cx="${cx}" cy="${cy}" r="${rad}" fill="${C.panel}" stroke="${col}" stroke-width="${on?6:3}" ${on?`style="filter:drop-shadow(0 14px 28px ${col}55)"`:""}/>`+icon(ic,cx,cy,rad,col)+txt(cx,cy+rad+52,label,36)+(sub?txt(cx,cy+rad+90,sub,26,C.dim,500):"");
// curved link with light travelling along it
const link=(x1,y1,x2,y2,col,r,at,flow=true)=>{const d=`M${x1} ${y1} C${x1} ${(y1+y2)/2} ${x2} ${(y1+y2)/2} ${x2} ${y2}`; const g=out((r-at)/.5); if(r<at) return "";
  let o=`<path d="${d}" pathLength="1" fill="none" stroke="${col}" stroke-opacity=".35" stroke-width="4" stroke-dasharray="${g} 1"/>`;
  if(flow&&g>.99) o+=`<path d="${d}" pathLength="1" fill="none" stroke="${col}" stroke-width="7" stroke-linecap="round" stroke-dasharray=".14 1.2" stroke-dashoffset="${.14-((r-at)*.8%1)*1.14}" style="filter:drop-shadow(0 0 10px ${col})"/>`;
  return o};
const chip=(cx,cy,s,col,w)=>`<rect x="${cx-w/2}" y="${cy-36}" width="${w}" height="72" rx="36" fill="${col}" fill-opacity=".16" stroke="${col}" stroke-width="2"/>`+txt(cx,cy+11,s,30,C.ink,700);
// a little map of passages in "meaning space"
const DOTS=Array.from({length:70},(_,i)=>{const a=i*2.39996,d=28*Math.sqrt(i+1);return [540+d*Math.cos(a)*1.55,d*Math.sin(a)]});
const cloud=(cy,r,at,hot=[])=>DOTS.map(([x,y],i)=>{const p=clamp((r-at-i*.012)/.4); if(!p) return ""; const h=hot.includes(i);
  return `<circle cx="${x}" cy="${cy+y+Math.sin(r*1.5+i)*4}" r="${(h?17:9)*back(p)}" fill="${h?C.amber:["#a78bfa","#60a5fa","#cbd5e1"][i%3]}" opacity="${h?1:.55}" ${h?`style="filter:drop-shadow(0 0 16px ${C.amber})"`:""}/>`}).join("");

const SCENE=[
// 0 hook
(r,L)=>{let o=""; const A=[["search",C.violet],["shield",C.red],["pen",C.blue],["check",C.pink],["mail",C.green],["db",C.amber]];
 A.forEach(([ic,col],i)=>{const a=i/6*Math.PI*2+r*.35-Math.PI/2,x=540+330*Math.cos(a),y=460+300*Math.sin(a);
  o+=link(540,460,x,y,col,r,.3+i*.12)+pop(r,.2+i*.12,x,y,`<circle cx="${x}" cy="${y}" r="70" fill="${C.panel}" stroke="${col}" stroke-width="4" style="filter:drop-shadow(0 10px 20px #0f172a1f)"/>`+icon(ic,x,y,66,col))});
 return o+pop(r,0,540,460,`<circle cx="540" cy="460" r="${125+8*Math.sin(r*4)}" fill="url(#core)" style="filter:drop-shadow(0 0 50px #6366f1)"/>`+icon("spark",540,460,120,"#fff",1.6))},
null,
// 2 empty index
(r,L)=>pop(r,.2,540,150,panel(190,80,700,140,C.blue)+icon("chat",270,150,60,C.blue)+txt(590,164,L("“Growth plan price?”","„Preis Growth-Tarif?“"),40))
 +link(540,220,540,370,C.violet,r,1.4)+pop(r,1.6,540,470,agent(540,450,92,"search",C.violet,L("Search","Suche"),"",r<4))
 +pop(r,3,540,750,`<rect x="240" y="650" width="600" height="220" rx="36" fill="none" stroke="${C.red}" stroke-width="4" stroke-dasharray="18 14"/>`+icon("db",350,760,100,C.red)+txt(610,748,L("0 passages","0 Treffer"),52)+txt(610,802,L("nothing to guess from","nichts zum Raten"),30,C.dim,500))
 +link(540,600,540,645,C.red,r,2.8),
// 3 ingest
(r,L)=>{let o=""; const F=["pricing","features","security","stories"];
 F.forEach((f,i)=>{const x=165+i*250, go=io((r-2.2-i*.18)/.9), y=170+go*330, k=1-go*.55;
  if(go<1) o+=pop(r,.1+i*.15,x,y,`<g transform="translate(${x+(540-x)*go},${y}) scale(${k})" opacity="${1-go*go*go}">${panel(-100,-115,200,230,C.amber,false,24)}${icon("doc",0,-22,92,C.amber)}${txt(0,78,f,30)}</g>`)});
 o+=cloud(520,r,3.1);
 const step=r<2.4?0:r<5.4?1:2, S=[L("Documents in","Dokumente rein"),L("Split & embedded","Zerlegt & eingebettet"),L("Searchable","Durchsuchbar")];
 return o+S.map((s,i)=>chip(200+i*340,860,s,i<=step?C.amber:"#94a3b8",320)).join("")},
// 4 retrieval
(r,L)=>{const near=r>1.3?[3,8]:[]; let o=cloud(400,r,-2,near); const q=io((r-.3)/1), qx=140+(540-140)*q, qy=110+(400-110)*q;
 near.forEach(i=>{const [x,y]=DOTS[i];o+=link(qx,qy,x,400+y,C.amber,r,1.3)});
 o+=`<circle cx="${qx}" cy="${qy}" r="24" fill="${C.blue}" style="filter:drop-shadow(0 0 20px ${C.blue})"/>`+txt(540,70,L("Find the closest passages","Die passendsten Abschnitte finden"),36,C.dim,600);
 return o+pop(r,2.8,540,770,panel(170,680,740,190,C.green,true)+txt(540,768,"39 € "+L("per agent / month","pro Agent / Monat"),54)+txt(540,828,"pricing.md · Growth plan",30,C.green,600))},
// 5 team
(r,L)=>{ if(r<2.6){ const ok=r>1.3; return pop(r,.1,540,400,agent(540,360,170,ok?"check":"shield",ok?C.green:C.red,"Guardrail",ok?L("request is safe","Anfrage ist sicher"):L("checking the request…","prüft die Anfrage…"),true))}
 const t=r-2.6, W=[[190,L("Formal","Formell"),C.blue],[540,L("Friendly","Freundlich"),C.violet],[890,L("Short","Kurz"),C.green]], win=t>4.6;
 let o=pop(t,0,540,110,agent(540,110,80,"spark",C.green,"Sales Manager","",true));
 W.forEach(([x,n,col],i)=>{const me=win&&i===1, lines=[1,.8,.95,.6,.88,.45].map((w,j)=>`<rect x="${x-125}" y="${500+j*44}" width="${250*w*out((t-1.1-j*.33-i*.12)/.5)}" height="18" rx="9" fill="${col}" opacity=".75"/>`).join("");
  o+=link(540,250,x,400,col,t,.3+i*.12,!win||me)+pop(t,.6+i*.15,x,590,`<g opacity="${win&&!me?.28:1}">${panel(x-155,400,310,400,col,me)}${icon("pen",x-105,452,46,col)}${txt(x+22,464,n,34)}${lines}</g>`)});
 return o+pop(t,4.8,540,865,chip(540,865,L("✔ Best draft picked","✔ Bester Entwurf gewählt"),C.violet,520))},
// 6 reviewer
(r,L)=>{let o=pop(r,0,540,230,panel(230,40,620,400,C.pink)+[.5,1,.92,.97,.7,1,.6].map((w,j)=>`<rect x="290" y="${96+j*46}" width="${500*w}" height="18" rx="9" fill="#dbe3ee"/>`).join(""));
 if(r<5.6){const y=70+(Math.sin(r*2.2-1.5)+1)*170; o+=`<rect x="232" y="${y}" width="616" height="6" fill="${C.pink}" style="filter:drop-shadow(0 0 22px ${C.pink})"/>`}
 [L("Price matches the documents","Preis stimmt mit Dokumenten"),L("Customer story is real","Kundenstory ist echt"),L("No forbidden promises","Keine verbotenen Zusagen"),L("Short enough","Kurz genug")].forEach((s,i)=>{const y=520+i*104, at=1.2+i*1.05;
  o+=pop(r,at,540,y,panel(170,y-44,740,88,C.green,false,44)+`<circle cx="222" cy="${y}" r="30" fill="${C.green}"/>`+icon("check",222,y,36,"#ffffff",3)+txt(290,y+12,s,34,C.ink,700,"start"))});
 return o},
// 7 human in the loop
(r,L)=>{const fly=io((r-10)/1.1), change=r>4.2&&r<7.6, ex=540+fly*1100, ey=270-fly*330;
 let o=`<g transform="translate(${ex},${ey}) rotate(${-fly*25})">${pop(r,.1,0,0,panel(-230,-160,460,320,change?C.amber:C.blue,true)+icon("mail",0,-20,190,change?C.amber:C.blue,1.3)+txt(0,120,change?L("rewriting…","wird überarbeitet…"):r>7.6?L("new draft","neuer Entwurf"):L("draft","Entwurf"),34,C.dim,600))}</g>`;
 o+=pop(r,10.6,540,270,`<circle cx="540" cy="270" r="150" fill="${C.green}" fill-opacity=".14" stroke="${C.green}" stroke-width="7" style="filter:drop-shadow(0 0 40px ${C.green})"/>`+icon("check",540,270,170,C.green,2.6));
 o+=txt(540,540,r<10?L("Nothing is sent without you","Nichts geht ohne dich raus"):L("Sent ✔","Gesendet ✔"),44,r<10?C.ink:C.green,800);
 [["check",L("Send","Senden"),C.green,9.4],["pen",L("Change","Ändern"),C.amber,4],["x",L("Cancel","Abbrechen"),C.red,99]].forEach(([ic,n,col,tap],i)=>{const x=200+i*340, p=r-tap, hit=p>0&&p<1;
  o+=pop(r,1+i*.18,x,720,`<g transform="translate(${x},720) scale(${hit?1-.1*Math.sin(Math.PI*clamp(p*3)):1}) translate(${-x},-720)">${panel(x-145,620,290,200,col,hit)}${icon(ic,x,690,72,col,2.4)}${txt(x,786,n,36)}</g>`);
  if(hit) o+=`<circle cx="${x}" cy="720" r="${40+p*170}" fill="none" stroke="${col}" stroke-width="${8*(1-p)}" opacity="${1-p}"/>`});
 return o},
// 8 the email as it arrives
(r,L)=>pop(r,.2,540,460,panel(140,20,800,880,C.blue,true,30)+[C.red,"#f59e0b",C.green].map((c,i)=>`<circle cx="${180+i*34}" cy="60" r="10" fill="${c}"/>`).join("")
 +txt(540,70,L("Inbox","Posteingang"),28,C.dim,700)+`<line x1="140" y1="100" x2="940" y2="100" stroke="#e2e8f0" stroke-width="2"/>`
 +`<image href="${window.EMAIL_IMAGE}" x="162" y="112" width="756" height="766" preserveAspectRatio="xMidYMin meet"/>`),
// 9 new price
(r,L)=>{const flip=io((r-4)/.9);
 let o=pop(r,.1,330,130,panel(130,60,400,140,"#64748b")+icon("doc",200,130,70,C.dim)+txt(380,125,"pricing.md",32)+txt(380,168,L("older","älter"),26,C.dim,500));
 o+=pop(r,1,750,130,panel(550,60,400,140,C.amber,true)+icon("doc",620,130,70,C.amber)+txt(800,125,"update_2027",32)+txt(800,168,L("newer ✔","neuer ✔"),26,C.amber,700));
 o+=link(330,200,540,370,"#64748b",r,1.8,false)+link(750,200,540,370,C.amber,r,1.8);
 const k=Math.abs(Math.cos(flip*Math.PI)), v=flip<.5?39:45, col=flip<.5?C.ink:C.green;
 return o+pop(r,2,540,590,`<g transform="translate(540,590) scale(1,${Math.max(k,.02)}) translate(-540,-590)">${panel(230,380,620,420,flip<.5?C.violet:C.green,true,48)}${txt(540,650,v+" €",230,col,900)}${txt(540,740,"Growth · "+L("per agent / month","pro Agent / Monat"),32,C.dim,600)}</g>`)},
// 9 guardrails
(r,L)=>{const hit=r>1.5, y=r<1.5?70+out(r/1.5)*190:260-out((r-1.5)/.6)*130;
 let o=pop(r,0,540,y,chip(540,y,L("“Guarantee 2× faster replies”","„Garantiere 2× schnellere Antworten“"),C.red,760));
 o+=pop(r,.3,540,470,`<circle cx="540" cy="470" r="${165+(hit?40*Math.max(0,1-(r-1.5)*1.6):0)}" fill="${C.panel}" stroke="${hit?C.red:C.violet}" stroke-width="7" style="filter:drop-shadow(0 0 44px ${hit?C.red:C.violet})"/>`+icon("shield",540,470,190,hit?C.red:C.violet,1.6)+(hit?icon("x",540,466,84,C.red,3):""));
 return o+link(540,645,540,720,C.green,r,2.4)+pop(r,2.8,540,800,panel(130,725,820,150,C.green,true)+txt(540,815,L("“We can’t guarantee that.”","„Das können wir nicht garantieren.“"),46))},
null];

window.drawScene=function(i,r,len,L){
 const f=SCENE[i]; if(!f) return "";
 const fade=Math.min(out(r/.35),out((len-r)/.3));
 return `<defs><linearGradient id="glass" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#ffffff"/><stop offset="1" stop-color="#fbfcfe"/></linearGradient><radialGradient id="core"><stop offset="0" stop-color="#818cf8"/><stop offset="1" stop-color="#4f46e5"/></radialGradient></defs><g opacity="${fade}">${f(r,L)}</g>`;
};
