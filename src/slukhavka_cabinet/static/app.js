const $=s=>document.querySelector(s),app=$('#app');let tok=localStorage.tok||'',me=null,calls=[],tab='calls',flt='all';
const KIND={lead:'Лід',spam:'Спам',other:'Інше'},DAYS=['Нд','Пн','Вт','Ср','Чт','Пт','Сб'];
const api=async(p,b)=>{const r=await fetch('/api/'+p,{method:b?'POST':'GET',headers:{Authorization:'Bearer '+tok,'Content-Type':'application/json'},body:b?JSON.stringify(b):undefined});
 if(r.status==401){localStorage.tok='';tok='';login();throw 0}return r.json()};
const e=s=>String(s).replace(/[&<>"]/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;'}[c]));
const fmt=t=>{const d=new Date(t);return d.toLocaleDateString('uk',{day:'2-digit',month:'2-digit'})+' '+d.toLocaleTimeString('uk',{hour:'2-digit',minute:'2-digit'})};
function login(msg){app.innerHTML=`<div class="center"><h1>Слухавка</h1><p class="sub">Вхід за кодом із повідомлення в Telegram</p>
<p><input id=code type=text placeholder="Код, напр. DEMO-4821" autocapitalize=characters></p><p><button class=pri id=go>Увійти</button></p><p class=spam>${msg||''}</p></div>`;
 $('#go').onclick=()=>enter($('#code').value)}
async function enter(code){const r=await fetch('/api/login',{method:'POST',body:JSON.stringify({code})});const j=await r.json();
 if(j.token){tok=j.token;localStorage.tok=tok;history.replaceState(0,'','/');start()}else login('Код недійсний або вже використаний')}
async function start(){try{me=await api('me');calls=await api('calls');render()}catch(x){}}
function render(){const nl=calls.filter(c=>c.kind=='lead'&&!c.done).length;
 app.innerHTML=`<header><div><h1>${e(me.name)}</h1><div class=sub>${me.settings.enabled?'🟢 Помічник приймає дзвінки':'⚪ Помічник вимкнено'}</div></div></header><main id=m></main>
 <nav><button data-t=calls class="${tab=='calls'?'on':''}">📞<br>Дзвінки</button><button data-t=leads class="${tab=='leads'?'on':''}">✅<br>Заявки${nl?' ('+nl+')':''}</button><button data-t=set class="${tab=='set'?'on':''}">⚙️<br>Налаштування</button></nav>`;
 document.querySelectorAll('nav button').forEach(b=>b.onclick=()=>{tab=b.dataset.t;render()});
 $('#m').innerHTML=tab=='set'?settings():list();bind()}
function card(c){return `<div class=card data-id=${c.id}><div class=row><b>${e(c.phone)}${c.name?' · '+e(c.name):''}</b><span class="tag ${c.kind}">${KIND[c.kind]}</span></div>
<div class=mut>${fmt(c.time)} · ${c.duration} с</div><div class=sum>${e(c.summary)}</div>
<div class=row>${c.kind=='lead'?`<button data-a=done>${c.done?'↩︎ Відновити':'✔ Опрацьовано'}</button>`:`<button data-a=lead>Це лід</button>`}${c.kind!='spam'?`<button data-a=spam>Це спам</button>`:'<span></span>'}</div></div>`}
function list(){let a=tab=='leads'?calls.filter(c=>c.kind=='lead'):calls;
 if(tab=='calls'&&flt!='all')a=a.filter(c=>c.kind==flt);
 const f=tab=='calls'?`<div class=filters>${['all','lead','spam','other'].map(k=>`<button data-f=${k} class="${flt==k?'on':''}">${k=='all'?'Усі':KIND[k]}</button>`).join('')}</div>`:'';
 return f+(a.sort((x,y)=>y.time.localeCompare(x.time)).map(card).join('')||'<p class=mut>Поки порожньо</p>')}
function settings(){const s=me.settings;return `<div class=card><div class=row><b>Помічник увімкнено</b><button class="sw ${s.enabled?'on':''}" id=en aria-label="Увімкнути"></button></div>
<div class=mut>Вимкнено — дзвінки не приймаються, лишається ваш звичайний номер.</div></div>
<div class=card><b>Привітання</b><p><textarea id=gr rows=4>${e(s.greeting)}</textarea></p><div class=mut>Прочитає голосовий помічник на початку дзвінка.</div></div>
<div class=card><b>Графік роботи</b><p class=mut>Поза графіком помічник каже, що ви передзвоните.</p>
<div class=row><input type=time id=h1 value="${s.hours.from}"><span>—</span><input type=time id=h2 value="${s.hours.to}"></div>
<p class=days>${[1,2,3,4,5,6,0].map(d=>`<button data-d=${d} class="${s.hours.days.includes(d)?'on':''}">${DAYS[d]}</button>`).join('')}</p></div>
<button class=pri id=sv style="width:100%">Зберегти</button><p class=mut id=msg></p><p class=mut><button id=out>Вийти</button></p>`}
function bind(){document.querySelectorAll('[data-f]').forEach(b=>b.onclick=()=>{flt=b.dataset.f;render()});
 document.querySelectorAll('.card [data-a]').forEach(b=>b.onclick=async()=>{const id=b.closest('.card').dataset.id,c=calls.find(x=>x.id==id),a=b.dataset.a;
  const p=a=='done'?{done:!c.done}:{kind:a};Object.assign(c,p);await api('call',{id,...p});render()});
 const en=$('#en');if(!en)return;let S=JSON.parse(JSON.stringify(me.settings));
 en.onclick=()=>{S.enabled=!S.enabled;en.classList.toggle('on',S.enabled)};
 document.querySelectorAll('[data-d]').forEach(b=>b.onclick=()=>{const d=+b.dataset.d,i=S.hours.days.indexOf(d);i<0?S.hours.days.push(d):S.hours.days.splice(i,1);b.classList.toggle('on')});
 $('#sv').onclick=async()=>{S.greeting=$('#gr').value;S.hours.from=$('#h1').value;S.hours.to=$('#h2').value;me.settings=await api('settings',S);$('#msg').textContent='Збережено ✓ (на прототипі — лише в мок-даних)';}
 $('#out').onclick=()=>{localStorage.tok='';tok='';login()}}
if('serviceWorker'in navigator)navigator.serviceWorker.register('sw.js').catch(()=>{});
const q=new URLSearchParams(location.search).get('code');
q?enter(q):tok?start():login();
