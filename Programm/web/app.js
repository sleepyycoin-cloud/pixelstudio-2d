'use strict';
const $=(s,w=document)=>w.querySelector(s),$$=(s,w=document)=>[...w.querySelectorAll(s)];
const esc=t=>String(t??'').replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'}[c]));
let A,S={v:0},seite='',gewaehlt=localStorage.stil||'erklaer',liste=[],sys=null,entwurf='',offen=new Set(),letztesVideo='';
const VID=/\.(mp4|mov|webm|m4v|mkv|avi)$/i;
async function hole(u){const r=await fetch(u);if(!r.ok)throw Error((await r.json().catch(()=>({}))).fehler||'Verbindung verloren');return r.json()}
async function tu(name,daten={}){
  try{const r=await fetch('/api/'+name,{method:'POST',headers:{'X-Studio':'1','Content-Type':'application/json'},body:JSON.stringify(daten)});const x=await r.json();if(!r.ok)throw Error(x.fehler);await frisch(true);return true}
  catch(e){toast(e.message);return false}}
let tt;function toast(t){const e=$('#toast');e.textContent=t;e.classList.add('da');clearTimeout(tt);tt=setTimeout(()=>e.classList.remove('da'),4200)}
/* ---- Zustand */
let holt=false,weg=0;
async function frisch(sofort){
  if(holt&&!sofort)return;holt=true;
  try{const x=await hole('/api/stand?v='+S.v);weg=0;if(!x.gleich){const alt=S;S=x;zeichne(alt)}}
  catch(e){if(++weg===4)toast('Das Studio wurde beendet. Starte es über die Verknüpfung neu.')}
  finally{holt=false}}
const jobbt=p=>[S.job,...(S.warten||[])].filter(j=>j&&p&&j.pid===p.id);
const TITEL={alles:'',bilder:'',video:'',text:'',bild:''};
function rahmenteile(alt){
  if(S.probe?.datei&&S.probe.datei!==alt?.probe?.datei&&alt?.v&&S.probe.pid===S.projekt?.id){$('#gross').innerHTML=`<video src="/probe_szene/${S.probe.pid}/${S.probe.datei}" autoplay controls></video>`;$('#gross').hidden=false}
  if(S.stern?.nr&&S.stern.nr!==alt?.stern?.nr&&alt?.v){const e=$('#'+S.stern.ziel);if(e){e.value=S.stern.wert;e.dispatchEvent(new Event('input',{bubbles:true}))}}
  if(seite==='einst')for(const p of S.pakete||[]){const e=document.querySelector(`[data-paket="${p.key}"]`);if(e&&e.innerHTML!==paket(p))e.innerHTML=paket(p)}
  const j=S.job,l=$('#lauf');l.hidden=!j||(j.art==='chat'&&seite==='chat');
  if(j){$('span',l).textContent=j.text+(S.warten.length?`  ·  ${S.warten.length} weitere${S.warten.length>1?'':'r'} in der Schlange`:'');$('i',l).style.width=Math.max(4,j.prozent)+'%'}
  const f=$('#fehler');f.hidden=!S.fehler;
  if(S.fehler){f.innerHTML=`<p>${esc(S.fehler.text)}</p>`+(S.fehler.modell?'<button class="haupt" data-tu="modell">Jetzt laden</button>':'<button class="haupt" data-tu="nochmal">Nochmal</button>')+'<button class="still" data-tu="weg">Schließen</button>'}
  if(S.hinweis&&S.hinweis!==alt?.hinweis&&alt?.v)toast(S.hinweis);
  $('[data-seite=short]').disabled=!S.projekt;
  $$('nav button').forEach(b=>b.classList.toggle('an',b.dataset.seite===seite))}
function geh(s){if(s==='short'&&!S.projekt)s='neu';seite=s;$('#seite').innerHTML='';$('main').scrollTop=0;rahmenteile(S);({neu:start,short:editor,chat,trends,shorts,einst,hilfe})[s]()}
function zeichne(alt){
  rahmenteile(alt);
  if(!seite)return;
  if(seite==='short'){if(!S.projekt)return geh('neu');if(alt.projekt?.id!==S.projekt.id)return geh('short');editor()}
  if(seite==='trends')trends();
  if(seite==='neu')materialliste();
  if(seite==='chat')chat()}
/* ---- Start */
async function start(){
  $('#seite').innerHTML=`<div class="start"><h1>Neuer Short</h1><p class="leise">Stil wählen, fertig. Skript, Bilder, Stimme, Titel und Video entstehen von allein.</p>
  <div class="mitstern gross"><textarea id="idee" placeholder="Leer lassen: Das Studio nimmt eine fertige Geschichte. Oder Thema eingeben. Oder ein fertiges Skript einfügen, dann bleibt jeder Satz genau so. Bei Dramen: Mia: Satz. Sonst mit Skript: beginnen." maxlength="6000">${esc(entwurf)}</textarea>${stern('data-frei="idee"')}</div>
  <div class="zeile unterm"><button class="still" id="mat">Fotos, Videos oder Töne einbauen</button><button class="still" data-seite="trends">Themen aus YouTube-Trends</button><span id="matliste" class="zeile"></span></div>
  <h2>Stil</h2><div class="stile">${A.stile.map(s=>`<button class="stil" data-stil="${s.key}" style="--f:${s.farbe}"><i></i><span><b>${esc(s.name)}</b><small>${esc(s.info)}</small></span></button>`).join('')}</div>
  <div class="fuss"><label>Länge <select id="dauer"><option value="Auto">Passend zum Stil</option>${[15,20,30,45,60,75].map(n=>`<option value="${n}">${n} Sekunden</option>`).join('')}</select></label>
  <label id="wstimme">Stimme <select id="stimme"><option value="">Passend zum Stil</option>${wahl(A.stimmen,'')}</select></label>
  <label><input type="checkbox" data-e="auto_video" ${S.einst.auto_video?'checked':''}> Ohne Pause bis zum fertigen Video</label>
  <button class="haupt" id="los">Short erstellen</button></div></div>`;
  const mark=()=>{$$('.stil').forEach(b=>{b.classList.toggle('an',b.dataset.stil===gewaehlt);b.setAttribute('aria-pressed',b.dataset.stil===gewaehlt)});$('#wstimme').hidden=A.stile.find(s=>s.key===gewaehlt)?.art!=='erzaehler'};mark();materialliste();$('#mat').onclick=()=>waehle('material');
  $('#idee').oninput=e=>entwurf=e.target.value;
  $$('.stil').forEach(b=>b.onclick=()=>{gewaehlt=localStorage.stil=b.dataset.stil;mark()});
  $('#los').onclick=async e=>{e.target.disabled=true;if(await tu('neu',{stil:gewaehlt,idee:$('#idee').value,dauer:$('#dauer').value,stimme:$('#stimme').value})){entwurf='';geh('short')}else e.target.disabled=false};
  liste=await hole('/api/liste').catch(()=>[]);
  for(const b of $$('.stil')){const x=liste.find(l=>l.stil===b.dataset.stil&&l.fertig);if(x)$('i',b).style.backgroundImage=`url(/cover/${x.id})`}}
function materialliste(){const e=$('#matliste');if(e)setze(e,(S.material||[]).map(m=>`<span class="chip">${esc(m.name)}<button data-matweg="${esc(m.datei)}" aria-label="Entfernen">×</button></span>`).join(''),JSON.stringify(S.material))}
/* ---- Editor */
const stern=(attr,t='Mit KI ausfüllen oder verbessern')=>`<button type="button" class="stern" ${attr} title="${t}" aria-label="${t}">✦</button>`;
const mini=(p,d,mehr='')=>d?(VID.test(d)?`<video src="/medien/${p.id}/${encodeURIComponent(d)}" muted loop playsinline preload="metadata" ${mehr}></video>`:`<img src="/medien/${p.id}/${encodeURIComponent(d)}" alt="" loading="lazy">`):'';
const wahl=(opt,v)=>(Array.isArray(opt)?opt.map(o=>[o,o]):Object.entries(opt)).map(([k,t])=>`<option value="${esc(k)}" ${k===v?'selected':''}>${esc(t)}</option>`).join('');
function karte(p,s,i,st){
  const j=jobbt(p),arbeit=j.some(x=>x.szene===s.id||(['alles','bilder','video'].includes(x.art)&&!s.datei));
  const rollen=Object.fromEntries(p.figuren.map(f=>[f.rolle,f.name])),bl=st.motor==='blender';
  return `<button class="bild ${arbeit?'wartet':''}" data-gross="${esc(s.datei)}" aria-label="Bild groß ansehen">${mini(p,s.datei,'data-lauf')||(arbeit?'Bild entsteht …':'Noch kein Bild')}</button>
  <div class="innen"><div class="zeile"><span class="nr">${s.cta?'Follow':i+1}</span>
    ${st.art==='dialog'?`<select data-sf="rolle" aria-label="Wer spricht">${wahl(rollen,s.rolle)}</select><select data-sf="gefuehl" aria-label="Gefühl">${wahl(A.gefuehle,s.gefuehl)}</select>`:''}
    <span class="ende"><button class="still" data-sz="hoch" title="Nach oben" aria-label="Nach oben" ${i?'':'disabled'}>↑</button><button class="still" data-sz="runter" title="Nach unten" aria-label="Nach unten" ${i<p.szenen.length-1?'':'disabled'}>↓</button><button class="still" data-sz="loeschen">Löschen</button></span></div>
  <div class="mitstern"><textarea class="text" data-sf="text" rows="2" aria-label="${st.art==='stumm'?'Einblendung':'Sprechertext'}" placeholder="${st.art==='stumm'?'Einblendung (optional)':'Was wird gesagt?'}">${esc(s.text)}</textarea>${stern('data-sz="text"',s.text?'Text verbessern':'Text schreiben lassen')}</div>
  <label class="feld"><span>Bild</span><div class="mitstern"><textarea data-sf="bild" rows="1" ${s.eigen?'disabled':''}>${esc(s.eigen?'Dein eigenes Material':s.bild)}</textarea>${s.eigen?'':stern('data-stern="bild"')}</div></label>
  <div class="zeile"><button data-sz="probe">Szene ansehen</button><button data-sz="bild" class="${!s.eigen&&s.datei&&s.bild_von!==undefined&&s.bild_von!==s.bild?'haupt klein':''}">${s.eigen?'KI-Bild nehmen':'Neues Bild'}</button><button data-sz="foto">Eigenes Foto</button>${s.datei&&!VID.test(s.datei)&&st.motor!=='blender'&&S.wan?'<button data-sz="bewegung">Lebendig machen</button>':''}</div>
  <details data-mehr="${s.id}" ${offen.has(s.id)?'open':''}><summary>Mehr</summary><div class="mehr">
    <label class="feld breit"><span>Wunsch für ✦ beim Text (optional)</span><input type="text" data-wunsch placeholder="z. B. lustiger, kürzer, mehr Drama"></label>
    ${bl?`<label class="feld"><span>Ort</span><select data-sf="ort">${wahl(A.orte[p.stil],s.ort)}</select></label><label class="feld"><span>Aktion</span><select data-sf="aktion">${wahl(A.aktionen,s.aktion)}</select></label><label class="feld"><span>Gefühl</span><select data-sf="gefuehl">${wahl(A.gefuehle,s.gefuehl)}</select></label><label class="feld"><span>Gegenstand</span><select data-sf="requisite">${wahl(A.requisiten[p.stil],s.requisite)}</select></label>`:''}
    <label class="feld"><span>Kamera</span><select data-sf="kamera">${wahl(A.kameras,s.kamera)}</select></label>
    <div class="zeile breit"><button class="still" data-sz="kopie">Duplizieren</button>${s.datei&&!VID.test(s.datei)?'<button class="still" data-sz="cover">Als Thumbnail</button>':''}<button class="still" data-sz="ton">${s.ton?'Geräusch ersetzen':'Geräusch dazu'}</button>${s.ton?'<button class="still" data-sz="tonweg">Geräusch weg</button>':''}</div>
    ${s.dateien.length>1?`<div class="breit"><span class="leise">Bisherige Bilder</span><div class="alte">${s.dateien.map(d=>`<button data-alt="${esc(d)}" class="${d===s.datei?'an':''}" aria-label="Dieses Bild nehmen">${mini(p,d)}</button>`).join('')}</div></div>`:''}
  </div></details></div>`}
function zeigePruefung(p){
  const box=$('#pruefung'), q=p.aktuell?p.pruefung:null;
  if(!q){setze(box,'','leer');return}
  const offen=q.offen||[], gut=q.behoben||[];
  const titel=q.fehler?'Prüfung unvollständig':offen.length?offen.length+' zu prüfen':'Keine technischen Auffälligkeiten';
  const zeile=(x,art)=>{
    const zeit=Math.max(0,Number(x.zeit)||0);
    return `<button class="fund ${art}" data-zeit="${zeit}"><b>Szene ${esc(x.szene)} · ${zeit.toFixed(1).replace('.',',')} s</b><span>${esc(x.text)}</span></button>`;
  };
  const inhalt=`<details ${offen.length||q.fehler?'open':''}><summary>${titel}${gut.length?' · '+gut.length+' korrigiert':''}</summary>
    <p>${esc(q.fehler||'Technische Stichproben. Szene anklicken, um im Video zur Stelle zu springen.')}</p>
    ${offen.map(x=>zeile(x,'offen')).join('')}
    ${gut.length?'<strong>Automatisch korrigiert</strong>'+gut.map(x=>zeile(x,'gut')).join(''):''}</details>`;
  if(setze(box,inhalt,JSON.stringify([p.video,q])))box.onclick=e=>{
    const ziel=e.target.closest('[data-zeit]'),video=$('.vorschau video');
    if(!ziel||!video)return;
    video.currentTime=Number(ziel.dataset.zeit);
    video.play().catch(()=>{});
  };
}
function setze(el,html,sig){
  if(el.dataset.sig===sig)return false;
  if(el.contains(document.activeElement)&&/TEXTAREA|INPUT/.test(document.activeElement.tagName)){   // gerade wird getippt: nur Bild auffrischen
    const t=document.createElement('div');t.innerHTML=html;const n=$('.bild',t),b=$('.bild',el);if(n&&b&&b.outerHTML!==n.outerHTML)b.replaceWith(n);return true}
  el.innerHTML=html;el.dataset.sig=sig;return true}
function editor(){
  const p=S.projekt;if(!p)return geh('neu');
  const st=A.stile.find(s=>s.key===p.stil),j=jobbt(p),voll=j.find(x=>x.art==='alles'||x.art==='video');
  if(!$('.werk'))$('#seite').innerHTML=`<div class="kopf"></div><ol class="schritte"></ol><div class="werk"><section id="szenen"></section><aside class="seitlich"><div class="vorschau"></div><button class="haupt" id="rendern"></button><div id="pruefung"></div><div class="zeile" id="kleine"></div><div id="posten"></div><div id="ton"></div></aside></div>`;
  setze($('.kopf'),`<h1>${esc(p.titel||p.idee||'Dein Short entsteht')}</h1><span class="leise">${esc(st.name)}</span>${p.zurueck?'<button class="still" data-tu="zurueck">Rückgängig</button>':''}`,JSON.stringify([p.titel,p.idee,p.zurueck]));
  const bilderda=p.szenen.length&&p.szenen.every(s=>s.datei),nr=!p.szenen.length?0:!bilderda?1:p.aktuell?4:voll?3:2;
  setze($('.schritte'),['Skript','Bilder','Drüberschauen','Video'].map((t,i)=>`<li class="${i<nr?'fertig':i===nr?'jetzt':''}">${t}</li>`).join(''),'s'+nr);
  const W=$('#szenen');
  if(!p.szenen.length){setze(W,`<p class="leise">${j.length?'Das Skript wird gerade geschrieben. Danach erscheinen hier deine Szenen.':'Noch keine Szenen.'}</p>${j.length?'':'<br><button class="haupt" data-job="alles">Short erstellen</button>'}`,'leer'+j.length)}
  else{
    if(W.dataset.sig){W.innerHTML='';delete W.dataset.sig}
    const da=new Map($$('.szene',W).map(e=>[e.dataset.id,e]));let vor=null;
    p.szenen.forEach((s,i)=>{let e=da.get(s.id);if(!e){e=document.createElement('article');e.className='szene';e.dataset.id=s.id}da.delete(s.id);
      const soll=vor?vor.nextSibling:W.firstChild;if(soll!==e)W.insertBefore(e,soll);vor=e;
      const a=j.some(x=>x.szene===s.id)||(!s.datei&&j.length>0);
      setze(e,karte(p,s,i,st),JSON.stringify([s,i,p.szenen.length,a,p.figuren.map(f=>f.name)]))});
    da.forEach(e=>e.remove());
    if(!$('#dazu')){const b=document.createElement('button');b.id='dazu';b.textContent='Szene hinzufügen';b.onclick=()=>tu('szene',{aktion:'neu'});W.append(b)}else W.append($('#dazu'))}
  const v=$('.vorschau');v.classList.toggle('wartet',!!voll);
  zeigePruefung(p);
  const quelle=p.hat_video?`/video/${p.id}?${p.video_stand}${encodeURIComponent(p.video.slice(-4))}`:'';
  const hatbild=p.szenen.some(s=>s.datei),covers=JSON.stringify([p.cover,p.cover_datei,p.szenen[0]?.datei]);
  if(quelle)setze(v,`<video src="${quelle}" poster="/cover/${p.id}?${encodeURIComponent(covers)}" controls playsinline preload="metadata"></video>`,quelle);
  else setze(v,hatbild?`<img src="/cover/${p.id}?${encodeURIComponent(covers)}" alt="Thumbnail">`:'<span>Hier läuft gleich<br>dein Video</span>',covers+hatbild);
  const r=$('#rendern');r.disabled=!!voll||!p.szenen.length;r.textContent=voll?'Wird erstellt …':p.aktuell?'Ordner öffnen':p.hat_video?'Video aktualisieren':'Video erstellen';
  r.onclick=()=>p.aktuell?tu('ordner',{video:true}):tu('job',{art:'video'});
  setze($('#kleine'),`${p.aktuell||!p.hat_video?'':'<span class="leise">Du hast etwas geändert.</span>'}${p.szenen.length?'<button class="still" data-job="alles">Alles neu erfinden</button>':''}`,JSON.stringify([p.aktuell,p.hat_video,p.szenen.length>0]));
  const post=(k,t,n)=>`<div class="kopier"><label class="feld"><span>${t}</span><div class="mitstern"><textarea data-f="${k}" rows="${n}">${esc(p[k])}</textarea>${stern(`data-stern="${k}"`)}</div></label><button class="still" data-kopie="${k}">Kopieren</button></div>`;
  if(p.szenen.length)setze($('#posten'),`<details data-mehr="posten" ${offen.has('posten')?'open':''}><summary>Titel und Texte</summary><div class="stapel">${post('titel','YouTube-Titel',2)}${post('cover','Text auf dem Thumbnail',1)}${post('tiktok','TikTok',3)}${post('youtube','YouTube-Beschreibung',3)}<div class="zeile"><button data-job="posting">Neu schreiben</button><button data-job="cover">Neues Thumbnail</button></div></div></details>`,JSON.stringify([p.titel,p.cover,p.tiktok,p.youtube]));
  const probe=`<button class="still" data-probe>Anhören</button>`;
  if(p.szenen.length)setze($('#ton'),`<details data-mehr="ton" ${offen.has('ton')?'open':''}><summary>Stimme und Länge</summary><div class="stapel">
    ${st.art==='erzaehler'?`<label class="feld"><span>Stimme</span><select data-f="stimme">${wahl(A.stimmen,p.stimme)}</select></label>${probe}`:''}
    ${p.figuren.map(f=>`<div data-figur="${f.rolle}" class="stapel"><label class="feld"><span>Figur ${f.rolle}</span><input type="text" data-ff="name" value="${esc(f.name)}"></label>${st.art==='dialog'?`<select data-ff="stimme" aria-label="Stimme von ${esc(f.name)}">${wahl(A.stimmen,f.stimme)}</select>${p.stil==='frucht'?`<select data-ff="frucht" aria-label="Frucht">${wahl(A.fruechte,f.frucht)}</select>`:''}`:''}<label class="feld"><span>Aussehen (Englisch)</span><div class="mitstern"><textarea data-ff="aussehen" rows="1">${esc(f.aussehen)}</textarea>${stern('data-stern="aussehen"')}</div></label></div>`).join('')}
    <label class="feld"><span>Länge</span><select data-f="dauer">${wahl({Auto:'Passend zum Stil',15:'15 Sekunden',20:'20 Sekunden',30:'30 Sekunden',45:'45 Sekunden',60:'60 Sekunden',75:'75 Sekunden'},String(p.dauer))}</select></label>
    <label class="schalter">Musik und Effekte<input type="checkbox" data-f="musik" ${p.musik?'checked':''}></label>
    ${st.art==='stumm'?'':`<label class="schalter">Follow-Schluss<input type="checkbox" data-f="cta" ${p.cta?'checked':''}></label>`}</div></details>`,JSON.stringify([p.stimme,p.figuren,p.dauer,p.musik,p.cta]))}
/* ---- Chat */
function chat(){
  const neu=!$('.chat');
  if(neu){$('#seite').innerHTML=`<div class="chat"><h1>Chat</h1><p class="leise" id="bezug"></p><div class="verlauf"></div><form class="eingabe"><textarea id="msg" rows="1" placeholder="Schreib einfach drauflos …" maxlength="1800"></textarea><button class="haupt">Senden</button></form></div>`;
    const los=async()=>{const t=$('#msg').value.trim();if(!t)return;$('#msg').value='';if(!await tu('chat',{text:t}))$('#msg').value=t};
    $('.eingabe').onsubmit=e=>{e.preventDefault();los()};$('#msg').onkeydown=e=>{if(e.key==='Enter'&&!e.shiftKey){e.preventDefault();los()}};$('#msg').focus()}
  setze($('#bezug'),S.projekt?.szenen.length?`Kennt deinen offenen Short „${esc(S.projekt.titel)}“ und kann ihn ändern.`+(S.chat.length?' <button class="still" data-tu="chat_leeren">Chat leeren</button>':''):'Frag nach Ideen oder sag, was für ein Video du willst.'+(S.chat.length?' <button class="still" data-tu="chat_leeren">Chat leeren</button>':''),(S.projekt?.titel||'')+!!S.chat.length);
  const V=$('.verlauf'),unten=V.scrollHeight-V.scrollTop-V.clientHeight<90,denkt=[S.job,...S.warten].some(j=>j?.art==='chat');
  const vor=S.projekt?.szenen.length?['Mach den Einstieg krasser','Gib mir eine bessere letzte Szene','Drei Ideen für den nächsten Short']:['Gib mir eine richtig kranke Frucht-Drama-Idee','Welche Alltagsfrage hat noch keiner erklärt?','Eine Grusel-Regel für meine Stadt'];
  setze(V,(S.chat.length?S.chat.map((m,i)=>`<div class="sag ${m.von}">${esc(m.text)}${m.info?`<small>${esc(m.info)}</small>`:''}${m.idee?`<button class="haupt" data-idee="${i}">Short daraus machen (${esc(A.stile.find(s=>s.key===m.stil)?.name)})</button>`:''}</div>`).join(''):`<div class="vorschlaege">${vor.map(t=>`<button data-frag>${esc(t)}</button>`).join('')}</div>`)+(denkt?`<div class="sag ki leise">${esc(S.chatlive)||esc(S.job?.text||'Einen Moment …')}</div>`:''),JSON.stringify([S.chat,S.chatlive,denkt&&S.job?.text]));
  if(unten||neu)V.scrollTop=V.scrollHeight}
/* ---- Trends */
const kompakt=n=>new Intl.NumberFormat('de',{notation:'compact',maximumFractionDigits:1}).format(n);
function trends(){
  const neu=!$('#suche'),T=S.trends||{},laufend=[S.job,...S.warten].some(j=>j?.art==='trends');
  if(neu){$('#seite').innerHTML=`<h1>Trends</h1><p class="leise">Wähl einen Stil. Das Studio sucht passende Shorts auf YouTube und macht daraus fertige Themen für dich.</p><div class="zeile auswahl">${A.stile.map(s=>`<button data-trendstil="${s.key}">${esc(s.name)}</button>`).join('')}</div><form id="suche" class="eingabe"><input type="text" id="begriff" placeholder="Oder eigenes Thema suchen" value=""><button>Suchen</button></form><div id="treffer"></div>`;
    $('#suche').onsubmit=e=>{e.preventDefault();tu('trends',{begriff:$('#begriff').value})}}
  const denkt=S.job?.art==='trendidee'?S.job.video_info?.id:'';
  const TR=$('#treffer');setze(TR,laufend&&!T.videos?`<p class="leise">Suche läuft …</p>`:(T.ideen?.length?`<h2>Deine Themen</h2><div class="themen">${T.ideen.map((m,i)=>`<div><b>${esc(m.idee)}</b><small>${esc(m.warum)}</small><button class="haupt klein" data-themalos="${i}">Short erstellen</button> <span class="leise">${esc(A.stile.find(s=>s.key===m.stil)?.name)}</span></div>`).join('')}</div>`:laufend?`<p class="leise">${esc(S.job?.text||'')}</p>`:'')+(T.videos?`<h2>Das läuft gerade bei „${esc(T.begriff)}“</h2>`:'')+(T.videos||[]).map(v=>`<div class="trend"><img src="https://i.ytimg.com/vi/${esc(v.id)}/mqdefault.jpg" alt="" loading="lazy" referrerpolicy="no-referrer"><div><b>${esc(v.titel)}</b><small>${esc(v.kanal)} · ${kompakt(v.aufrufe)} Aufrufe${v.faktor>=2?` · <em>${String(v.faktor).replace('.',',')}× so viel wie üblich hier</em>`:''}</small>
    ${v.eigen?`<p><span class="leise">${esc(v.eigen.warum)}</span><br>${esc(v.eigen.idee)}</p><button class="haupt" data-trendlos="${v.id}">Short daraus machen (${esc(A.stile.find(s=>s.key===v.eigen.stil)?.name)})</button>`:`<button data-trend="${v.id}" ${denkt===v.id?'disabled':''}>${denkt===v.id?'KI überlegt …':'Eigene Idee daraus'}</button>`} <a class="leise" href="https://www.youtube.com/watch?v=${esc(v.id)}" target="_blank" rel="noreferrer">Ansehen</a></div></div>`).join(''),JSON.stringify([T,laufend,denkt]))}
/* ---- Meine Shorts */
async function shorts(){
  liste=await hole('/api/liste').catch(()=>[]);if(seite!=='shorts')return;
  $('#seite').innerHTML=`<div class="kopf"><h1>Meine Shorts</h1><button class="still" data-tu="ordner">Exportordner öffnen</button></div>`+(liste.length?`<div class="karten">${liste.map(l=>`<div class="karte"><button data-oeffne="${l.id}"><span class="bild">${l.bild?`<img src="/cover/${l.id}?${l.zeit}" alt="" loading="lazy" onerror="this.remove()">`:''}</span><b>${esc(l.titel)}</b><small>${esc(A.stile.find(s=>s.key===l.stil)?.name||'')}${l.fertig?' · fertig':''}</small></button><button class="weg" data-weg="${l.id}">Löschen</button></div>`).join('')}</div>`:'<p class="leise">Noch nichts da. Dein erster Short ist einen Klick entfernt.</p>')}
/* ---- Einstellungen */
const paket=p=>`<i class="lampe ${p.da?'gut':''}"></i><div>${esc(p.name)}<small>${esc(p.fehler||(p.da?p.zweck+' Bereit.':p.text||p.zweck))}</small></div>${p.da?'':p.laeuft?'<button data-ladestopp="1">Anhalten</button>':`<button data-lade="${p.key}">Laden</button>`}`;
async function einst(){
  $('#seite').innerHTML='<div class="einst"><h1>Einstellungen</h1><p class="leise">Prüfe Programme …</p></div>';
  sys=await hole('/api/system').catch(()=>null);if(seite!=='einst'||!sys)return;const e=S.einst;
  const z=(gut,t,s)=>`<div class="punkt"><i class="lampe ${gut?'gut':''}"></i><div>${t}<small>${esc(s)}</small></div></div>`;
  const an=(k,t,s)=>`<label class="punkt"><div>${t}<small>${s}</small></div><input type="checkbox" data-e="${k}" ${e[k]?'checked':''}></label>`;
  $('.einst').innerHTML=`<h1>Einstellungen</h1><br><h2>Programme</h2>
  ${z(sys.ki,'Text-KI',sys.ki||'Noch nicht eingerichtet. Siehe EINRICHTEN.md.')}${z(sys.comfy&&sys.bild,'Bilder',!sys.comfy?'ComfyUI fehlt noch. Siehe EINRICHTEN.md.':sys.bild?(sys.flux?'FLUX.2 Klein, Reserve: ComfyUI mit SDXL':'ComfyUI mit SDXL Lightning')+(sys.wan?' · Bewegung: Wan 2.2':''):'Bildmodell fehlt, wird beim ersten Short angeboten.')}
  ${z(sys.stimme,'Stimme',sys.stimme?'Qwen3-TTS'+(sys.cuda?' (Grafikkarte, sonst Prozessor)':' (Prozessor)'):'Wird beim ersten Mal geladen (2,8 GB).')}
  <br><br><h2>Zusatzmodelle</h2>${(S.pakete||[]).map(p=>`<div class="punkt" data-paket="${p.key}">${paket(p)}</div>`).join('')}  <br><br><h2>Ablauf</h2>
  ${an('denken','Vor dem Schreiben nachdenken','Die KI prüft erst Fakten und wählt den stärksten Winkel. Dauert ein paar Minuten länger, halluziniert deutlich weniger.')}
  ${sys.wan?`<label class="punkt"><div>Echte Bewegung<small>Figuren sprechen und bewegen sich, statt nur Bilder zu zeigen. Gilt für Frucht-Drama, Realitäts-Drama und Strichmännchen. Dauert ein paar Minuten pro Szene.</small></div><select data-e="bewegung">${wahl({sprechen:'Dialoge und Strichmännchen',alle:'In allen Videos',aus:'Aus'},e.bewegung)}</select></label>`:''}
  <label class="punkt"><div>Bildmodell<small>Automatisch nimmt FLUX.2, wenn es da ist: bessere Bilder und gleiche Gesichter. Sonst SDXL in ComfyUI.</small></div><select data-e="bildmodell">${wahl({auto:'Automatisch',flux:'FLUX.2 Klein',sdxl:'SDXL (ComfyUI)'},e.bildmodell)}</select></label>
  ${an('drehbuecher','Fertige Drehbücher zuerst','Bleibt das Thema leer, nimmt das Studio eine fertig geschriebene Geschichte. Danach schreibt die KI wieder selbst.')}
  ${an('auto_video','Ohne Pause bis zum fertigen Video','Aus: Das Studio zeigt dir erst alle Szenen, das Video startest du selbst.')}
  <div class="punkt"><div>Profilbild für den Follow-Knopf<small>${S.profilbild?'Ist gespeichert. Hier kannst du es ersetzen.':'Fehlt noch. Bis dahin nimmt das Studio das Gesicht der Hauptfigur.'}</small></div><button data-profil>Bild wählen</button></div>
  ${an('atomic_entladen','Speicher automatisch freimachen','Entlädt das Modell in Atomic Chat, wenn die Bild-KI den Platz braucht. Ein laufender Chat dort bricht dann ab.')}
  <label class="punkt"><div>Bilder pro Sekunde<small>60 wirkt flüssiger, 30 rendert schneller.</small></div><select data-e="fps">${wahl(['60','30'],String(e.fps))}</select></label>
  <label class="punkt"><div>Sprachmodell<small>Gilt, wenn das Studio die KI selbst startet.</small></div><select data-e="modell"><option value="">Automatisch</option>${wahl(sys.modelle,e.modell)}</select></label>
  <label class="punkt"><div>Monid-Schlüssel für Trends<small>Optional. Ohne Schlüssel sucht das Studio über yt-dlp. Mit Schlüssel nutzt es nur die kostenlosen Monid-Abrufe; deine Suchbegriffe gehen dann an Monid. Liegt lokal in Schluessel.json.</small></div><input type="password" data-e="monid" autocomplete="off" placeholder="${S.monid?'Gespeichert':'Kein Schlüssel'}"></label>
  <label class="punkt"><div>Studio neu starten<small>Nach einem Update oder wenn etwas klemmt. Deine Shorts bleiben erhalten.</small></div><button data-tu="neustart">Neu starten</button></label>
  <br><details><summary>Eigener lokaler KI-Server (z. B. Atomic Chat, LM Studio)</summary><label class="punkt"><div>Port</div><input type="text" data-e="port" value="${esc(e.port)}" inputmode="numeric"></label><label class="punkt"><div>Schlüssel<small>Nur nötig, wenn du dort einen vergeben hast. Wird nicht gespeichert.</small></div><input type="password" data-e="key" autocomplete="off"></label></details>`}
async function hilfe(){const t=await (await fetch('/web/hilfe.html')).text();if(seite==='hilfe')$('#seite').innerHTML=t}
/* ---- Ereignisse */
const szene=e=>e.closest('.szene')?.dataset.id;let hochziel=null;
function waehle(id,ton){hochziel=id;const d=$('#datei');d.accept=ton?'.mp3,.wav,.m4a,.ogg':id==='material'?'image/*,video/*,.mkv,.mp3,.wav,.m4a,.ogg':'image/*,video/*,.mkv';d.multiple=id==='material';d.value='';d.click()}
async function hoch(id,f){
  if(id==='profil'){try{const r=await fetch('/api/hochladen?profil=1',{method:'POST',headers:{'X-Studio':'1'},body:f});const x=await r.json();if(!r.ok)throw Error(x.fehler);await frisch(true);toast('Profilbild gespeichert.');geh('einst')}catch(e){toast(e.message)}return}
  if(id==='material'){try{const r=await fetch('/api/hochladen?material=1&name='+encodeURIComponent(f.name),{method:'POST',headers:{'X-Studio':'1'},body:f});const x=await r.json();if(!r.ok)throw Error(x.fehler);await frisch(true)}catch(e){toast(e.message)}return}
 toast('Wird eingebaut …');try{const r=await fetch(`/api/hochladen?szene=${id}&name=${encodeURIComponent(f.name)}`,{method:'POST',headers:{'X-Studio':'1'},body:f});const x=await r.json();if(!r.ok)throw Error(x.fehler);await frisch(true);toast('Eingebaut.')}catch(e){toast(e.message)}}
$('#datei').onchange=async e=>{const l=[...e.target.files];if(hochziel==='material'){for(const f of l)await hoch(hochziel,f)}else if(l[0]&&hochziel)hoch(hochziel,l[0])};
document.addEventListener('click',async e=>{
  if(!$('#gross').hidden){if(e.target.tagName==='VIDEO'&&e.target.controls)return;$('#gross').hidden=true;$('#gross').innerHTML='';return}
  const b=e.target.closest('button');if(!b)return;const d=b.dataset;
  if(d.seite)return geh(d.seite);
  if(d.tu){if(d.tu==='stopp')return tu('job',{art:'stopp'});if(d.tu==='modell')return tu('job',{art:'modell'});return tu(d.tu)}
  if(d.job){if(d.job==='alles'&&S.projekt.szenen.length&&!confirm('Skript und Bilder komplett neu erstellen? Über „Rückgängig“ kommst du zurück.'))return;await senden();return tu('job',{art:d.job})}
  if(d.oeffne){if(await tu('oeffnen',{id:d.oeffne}))geh('short');return}
  if(d.weg){if(confirm('Diesen Short löschen? Er landet im Papierkorb des Studios.')&&await tu('loeschen',{id:d.weg}))shorts();return}
  if(d.lade)return tu('laden',{key:d.lade});if(d.ladestopp)return tu('laden_stopp');
  if(d.trend)return tu('trendidee',{id:d.trend});
  if(d.trendlos){const m=S.trends.videos.find(v=>v.id===d.trendlos).eigen;if(await tu('neu',{stil:m.stil,idee:m.idee}))geh('short');return}
  if('frag' in d)return tu('chat',{text:b.textContent});
  if(d.idee){const m=S.chat[d.idee];if(await tu('neu',{stil:m.stil,idee:m.idee}))geh('short');return}
  if(d.kopie){await navigator.clipboard.writeText($(`[data-f="${d.kopie}"]`).value);return toast('Kopiert.')}
  if('probe' in d){const a=$('#probe'),u='/probe/'+encodeURIComponent(S.projekt.stimme);if(!a.paused){a.pause();return}a.src=u;return a.play().catch(()=>toast('Für diese Stimme gibt es noch keine Probe.'))}
  if(d.gross){const p=S.projekt;$('#gross').innerHTML=mini(p,d.gross,'autoplay');$('#gross').hidden=false;return}
  if('hilfe' in d)return geh('hilfe');
  if('profil' in d)return waehle('profil');
  if(d.matweg)return tu('material_weg',{datei:d.matweg});
  if(d.frei){const e=$('#'+d.frei);return tu('stern',{feld:d.frei,wert:e.value,frei:d.frei,stil:gewaehlt})}
  if(d.stern){const t=$('textarea,input',b.parentElement);await senden();return tu('stern',{feld:d.stern,wert:t.value,szene:szene(b),figur:b.closest('[data-figur]')?.dataset.figur})}
  if(d.trendstil!==undefined)return tu('trends',{stil:d.trendstil});
  if(d.themalos){const m=S.trends.ideen[d.themalos];if(await tu('neu',{stil:m.stil,idee:m.idee}))geh('short');return}
  const id=szene(b);if(!id)return;
  if(d.alt)return tu('szene',{id,aktion:'waehlen',datei:d.alt});
  const i=S.projekt.szenen.findIndex(s=>s.id===id);await senden();
  if(d.sz==='foto')return waehle(id);
  if(d.sz==='ton')return waehle(id,true);
  if(d.sz==='tonweg')return tu('feld',{szene:id,feld:'ton',wert:''});
  if(d.sz==='hoch'||d.sz==='runter')return tu('szene',{id,aktion:'nach',ziel:i+(d.sz==='hoch'?-1:1)});
  if(d.sz==='text')return tu('szene',{id,aktion:'text',wunsch:$('[data-wunsch]',b.closest('.szene')).value});
  if(d.sz)return tu('szene',{id,aktion:d.sz})});
/* Tippen speichert automatisch */
const warte=new Map();
function daten(t){const d=t.dataset;if(d.sf)return{szene:szene(t),feld:d.sf,wert:t.value};if(d.ff)return{figur:t.closest('[data-figur]').dataset.figur,feld:d.ff,wert:t.value};if(d.f)return{feld:d.f,wert:t.type==='checkbox'?t.checked:t.value}}
async function senden(){const l=[...warte.values()];warte.clear();for(const x of l){clearTimeout(x.t);await tu('feld',x.d)}}
document.addEventListener('input',e=>{const t=e.target;if(!/TEXTAREA|INPUT/.test(t.tagName)||t.type==='checkbox')return;const d=daten(t);if(!d)return;const k=[d.szene,d.figur,d.feld].join();clearTimeout(warte.get(k)?.t);warte.set(k,{d,t:setTimeout(()=>{warte.delete(k);tu('feld',d)},600)})});
document.addEventListener('change',e=>{const t=e.target;if(t.dataset.e)return tu('einstellung',{feld:t.dataset.e,wert:t.type==='checkbox'?t.checked:t.value});if(t.tagName==='SELECT'||t.type==='checkbox'){const d=daten(t);if(d)tu('feld',d)}else senden()});
document.addEventListener('focusout',()=>setTimeout(()=>{if(seite==='short')editor()},700));
document.addEventListener('toggle',e=>{const k=e.target.dataset?.mehr;if(k)e.target.open?offen.add(k):offen.delete(k)},true);
document.addEventListener('mouseover',e=>{const v=e.target.closest('.bild')?.querySelector('video[data-lauf]');if(v)v.play().catch(()=>{})});
document.addEventListener('mouseout',e=>{const v=e.target.closest('.bild')?.querySelector('video[data-lauf]');if(v)v.pause()});
document.addEventListener('dragover',e=>{e.preventDefault();$$('.ziel').forEach(x=>x.classList.remove('ziel'));e.target.closest?.('.szene')?.classList.add('ziel')});
document.addEventListener('drop',e=>{e.preventDefault();$$('.ziel').forEach(x=>x.classList.remove('ziel'));const id=szene(e.target),f=[...e.dataTransfer.files];if(id&&f[0])hoch(id,f[0]);else if(seite==='neu')(async()=>{for(const x of f)await hoch('material',x)})()});
document.addEventListener('keydown',e=>{if(e.key==='Escape'&&!$('#gross').hidden){$('#gross').hidden=true;$('#gross').innerHTML=''}if(e.ctrlKey&&e.key==='s'){e.preventDefault();senden();toast('Speichert von allein.')}});
document.addEventListener('error',e=>{if(e.target.closest?.('.trend')&&e.target.tagName==='IMG')e.target.style.visibility='hidden'},true);
addEventListener('beforeunload',()=>{for(const x of warte.values())fetch('/api/feld',{method:'POST',keepalive:true,headers:{'X-Studio':'1','Content-Type':'application/json'},body:JSON.stringify(x.d)})});
(async()=>{A=await hole('/api/anfang');if(!A.stile.some(s=>s.key===gewaehlt))gewaehlt='erklaer';await frisch(true);geh(S.projekt?'short':'neu');setInterval(frisch,900)})();
