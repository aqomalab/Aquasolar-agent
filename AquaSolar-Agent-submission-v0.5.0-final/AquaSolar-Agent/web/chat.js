/* Conversation is rendered as escaped text with a tiny safe Markdown subset, never executable model HTML. */
(() => {
const section=document.createElement('section');section.id='chat';section.className='view';
section.innerHTML=`<div class="chat-shell">
<aside class="chat-side" aria-label="Conversations">
<button id="chat-new" class="new-chat" type="button"><span aria-hidden="true">＋</span> New conversation</button>
<p class="side-head">Recent</p>
<div id="chat-sessions" role="list"></div>
<div class="side-foot"><p id="model-state" role="status">Checking local model…</p><button id="model-refresh" class="link-button" type="button">Check model</button><span class="link-sep" aria-hidden="true"> · </span><button id="key-open" class="link-button" type="button" aria-expanded="false" aria-controls="key-form">API key</button><form id="key-form" class="key-form" hidden><label for="key-input">DeepSeek or Claude API key</label><input id="key-input" type="password" autocomplete="off" spellcheck="false" maxlength="200"><p id="key-state" class="key-note" role="status"></p><div class="key-row"><button type="submit" class="key-save">Save key</button><button id="key-remove" class="link-button" type="button" hidden>Remove key</button></div><p class="key-note">Claude keys start with sk-ant-; other keys are used with DeepSeek.</p><p class="key-note">Saved only on this computer, in cloud-api-key.txt.</p></form></div>
</aside>
<div class="chat-main">
<div id="chat-scroll" class="chat-scroll">
<div id="chat-empty" class="chat-empty"><p class="eyebrow">AQUASOLAR RESEARCH AGENT</p><h1>What would you like to investigate?</h1><p class="subtitle">Ask about lakes, reservoirs or a hydropower dam.</p>
<div class="examples"><button type="button" class="example">Find water bodies in Putrajaya for a 1 MWp floating solar project and estimate the annual energy.</button><button type="button" class="example">Assess a hydropower plant at latitude 15.1997, longitude 105.4437 with 36 MW hydro capacity. Add 45 MW of floating PV.</button><button type="button" class="example">Show my previous assessments.</button></div></div>
<div id="chat-messages" aria-live="polite"></div>
<details id="chat-trace" hidden><summary>Tool activity</summary><div id="chat-events" data-original></div></details>
<div id="chat-artifacts"></div>
</div>
<div class="composer-wrap">
<form id="chat-form" class="composer"><label for="chat-input" class="visually-hidden">Your message</label><textarea id="chat-input" rows="1" maxlength="6000" placeholder="Ask AquaSolar…  (Enter to send, Shift+Enter for a new line)"></textarea>
<div class="composer-row"><span class="composer-note">AquaSolar can make mistakes. Results are preliminary research.</span>
<button id="chat-stop" type="button" class="round-button stop" hidden aria-label="Stop" title="Stop"><span aria-hidden="true">■</span></button>
<button id="chat-send" class="round-button send" disabled aria-label="Send message" title="Send message"><span aria-hidden="true">↑</span></button></div></form>
<p id="chat-error" role="alert" data-original></p></div>
</div></div>`;
document.querySelector('main header').after(section);
let sid=null,job=null,poller=null,localMessages=[],busy=false,modelReady=false;

/* Safe Markdown: escape everything first, then add a few formatting tags. */
function esc(t){return t.replace(/[&<>"']/g,c=>({'&':'&amp;','<':'&lt;','>':'&gt;','"':'&quot;',"'":'&#39;'})[c]);}
function inline(t){return esc(t).replace(/\*\*([^*]+)\*\*/g,'<b>$1</b>').replace(/`([^`]+)`/g,'<code>$1</code>').replace(/(^|[\s(])\*([^*\s][^*]*)\*(?=[\s).,;:]|$)/g,'$1<i>$2</i>');}
function markdown(text){
  const lines=String(text).replace(/\r/g,'').split('\n');let html='',i=0;
  while(i<lines.length){const line=lines[i];
    if(/^\s*\|.*\|\s*$/.test(line)){const rows=[];while(i<lines.length&&/^\s*\|.*\|\s*$/.test(lines[i])){rows.push(lines[i]);i++;}
      const cells=r=>r.trim().replace(/^\||\|$/g,'').split('|').map(c=>c.trim());const body=rows.filter(r=>!/^\s*\|[\s:|-]+\|\s*$/.test(r));
      html+='<div class="md-table"><table>'+body.map((r,n)=>'<tr>'+cells(r).map(c=>n===0?`<th>${inline(c)}</th>`:`<td>${inline(c)}</td>`).join('')+'</tr>').join('')+'</table></div>';continue;}
    if(/^\s*[-*•]\s+/.test(line)){html+='<ul>';while(i<lines.length&&/^\s*[-*•]\s+/.test(lines[i])){html+='<li>'+inline(lines[i].replace(/^\s*[-*•]\s+/,''))+'</li>';i++;}html+='</ul>';continue;}
    if(/^\s*\d+[.)]\s+/.test(line)){html+='<ol>';while(i<lines.length&&/^\s*\d+[.)]\s+/.test(lines[i])){html+='<li>'+inline(lines[i].replace(/^\s*\d+[.)]\s+/,''))+'</li>';i++;}html+='</ol>';continue;}
    const h=line.match(/^\s*(#{1,4})\s+(.*)$/);if(h){html+=`<p class="md-h">${inline(h[2])}</p>`;i++;continue;}
    if(!line.trim()){i++;continue;}
    const para=[];while(i<lines.length&&lines[i].trim()&&!/^\s*(\||[-*•]\s|\d+[.)]\s|#{1,4}\s)/.test(lines[i])){para.push(inline(lines[i]));i++;}
    html+='<p>'+para.join('<br>')+'</p>';}
  return html;}

function scrollDown(){const s=$('chat-scroll');s.scrollTop=s.scrollHeight;}
function drawMessages(){const container=$('chat-messages');container.replaceChildren();$('chat-empty').hidden=localMessages.length>0;
  for(const m of localMessages){const a=document.createElement('article');a.className='msg '+(m.role==='user'?'user':'assistant');a.dataset.original='';
    if(m.role==='user'){const p=document.createElement('div');p.className='msg-text';p.textContent=m.content;a.append(p);}
    else{const who=document.createElement('p');who.className='msg-who';who.textContent='AquaSolar';const body=document.createElement('div');body.className='msg-text md';body.innerHTML=markdown(m.content);a.append(who,body);}
    container.append(a);}
  scrollDown();}
function artifacts(ids){$('chat-artifacts').innerHTML='';for(const id of ids||[]){if(!/^[a-f0-9]{32}$/.test(id))continue;const b=document.createElement('button');b.type='button';b.className='secondary';b.textContent='Open assessment';b.onclick=()=>loadResult(id);$('chat-artifacts').append(b);}}
function updateSend(){$('chat-send').disabled=busy||!modelReady||!$('chat-input').value.trim();}
function setBusy(value){busy=value;$('chat-input').disabled=value;$('chat-new').disabled=value;$('chat-stop').hidden=!value;$('chat-send').hidden=value;document.querySelectorAll('#chat-sessions button').forEach(b=>b.disabled=value);updateSend();}
function grow(){const t=$('chat-input');t.style.height='auto';t.style.height=Math.min(t.scrollHeight,220)+'px';}
let keyInfo={};
function keyState(){const s=$('key-state');s.textContent='';const a=document.createElement('span');a.textContent=keyInfo.has_key?'Key saved':'No key saved';s.append(a,keyInfo.has_key&&keyInfo.key_hint?' '+keyInfo.key_hint:'');$('key-remove').hidden=!keyInfo.has_key;}
async function saveKey(value){try{const r=await api('/api/chat/key',{key:value});$('key-input').value='';keyInfo=r;keyState();$('key-form').hidden=true;$('key-open').setAttribute('aria-expanded','false');$('chat-error').textContent='';await model();}catch(e){$('key-state').textContent=e.message;}}
async function model(){try{const r=await api('/api/chat/model');modelReady=!!r.ready;keyInfo={has_key:!!r.has_key,key_hint:r.key_hint||''};keyState();const st=$('model-state');st.textContent='';if(r.ready){const a=document.createElement('span');a.textContent='Model ready';st.append(a,' · '+(r.label||'Qwen3 4B'));}else st.textContent=r.error||'Local model not ready. Start AquaSolar Desktop.';$('model-state').classList.toggle('ok',!!r.ready);updateSend();if(!r.ready)setTimeout(model,5000);}catch(e){$('model-state').textContent=e.message;}}
async function openSession(id){if(busy)return;try{const r=await api('/api/chat/session/'+id);sid=id;localMessages=r.messages;drawMessages();artifacts(r.artifacts);$('chat-events').textContent='';$('chat-trace').hidden=true;$('chat-error').textContent='';markActive();}catch(e){$('chat-error').textContent=e.message;}}
function markActive(){document.querySelectorAll('.session-row').forEach(r=>r.classList.toggle('active',r.dataset.id===sid));}
async function sessions(){const rows=await api('/api/chat/sessions');$('chat-sessions').replaceChildren();
  for(const s of rows){const row=document.createElement('div');row.className='session-row';row.dataset.id=s.id;row.setAttribute('role','listitem');
    const b=document.createElement('button');b.type='button';b.className='session-title';b.textContent=s.title;b.title=s.title;b.dataset.original='';b.disabled=busy;b.onclick=()=>openSession(s.id);
    const x=document.createElement('button');x.type='button';x.className='session-remove';x.setAttribute('aria-label','Remove conversation');x.title='Remove conversation';x.textContent='×';x.disabled=busy;
    x.onclick=async()=>{if(busy)return;try{await api('/api/chat/archive',{id:s.id});if(sid===s.id){sid=null;localMessages=[];drawMessages();artifacts([]);}await sessions();}catch(e){$('chat-error').textContent=e.message;}};
    row.append(b,x);$('chat-sessions').append(row);}
  markActive();}
async function poll(){try{const r=await api('/api/chat/job/'+job);$('chat-events').textContent=r.events.map(e=>e.tool+' · '+e.message).join('\n');artifacts(r.artifacts);
  if(r.status==='running'){poller=setTimeout(poll,1200);return;}
  localStorage.removeItem('aquasolar.chat.job');setBusy(false);
  if(r.status==='complete'){sid=r.session_id;const s=await api('/api/chat/session/'+sid);localMessages=s.messages;drawMessages();$('chat-trace').open=false;await sessions();history();}
  else{$('chat-error').textContent=r.error||r.status;}
  await model();}catch(e){$('chat-error').textContent=e.message+' — retrying connection';poller=setTimeout(poll,5000);}}
$('chat-form').onsubmit=async e=>{e.preventDefault();const message=$('chat-input').value.trim();if(!message||busy)return;$('chat-error').textContent='';
  try{setBusy(true);const r=await api('/api/chat/send',{message,session_id:sid});job=r.id;sid=r.session_id;localStorage.setItem('aquasolar.chat.job',job);
    localMessages.push({role:'user',content:message});drawMessages();$('chat-input').value='';grow();$('chat-events').textContent='';$('chat-trace').hidden=false;$('chat-trace').open=true;scrollDown();poll();}
  catch(e){setBusy(false);$('chat-error').textContent=e.message;model();}};
$('chat-input').addEventListener('keydown',e=>{if(e.key==='Enter'&&!e.shiftKey&&!e.isComposing){e.preventDefault();if(!$('chat-send').disabled)$('chat-form').requestSubmit();}});
$('chat-input').addEventListener('input',()=>{grow();updateSend();});
document.querySelectorAll('#chat .example').forEach(b=>b.onclick=()=>{$('chat-input').value=b.textContent;grow();updateSend();$('chat-input').focus();});
$('chat-stop').onclick=async()=>{if(job){await api('/api/chat/cancel',{id:job});$('chat-error').textContent='Stopping after the current model or data request returns…';}};
$('chat-new').onclick=()=>{if(busy)return;sid=null;localMessages=[];drawMessages();artifacts([]);$('chat-events').textContent='';$('chat-trace').hidden=true;$('chat-error').textContent='';markActive();$('chat-input').focus();};
$('model-refresh').onclick=model;
$('key-open').onclick=()=>{const f=$('key-form');f.hidden=!f.hidden;$('key-open').setAttribute('aria-expanded',String(!f.hidden));if(!f.hidden)$('key-input').focus();};
$('key-form').addEventListener('submit',e=>{e.preventDefault();const v=$('key-input').value.trim();if(!v){$('key-state').textContent='Enter a key first.';return;}saveKey(v);});
$('key-remove').onclick=()=>saveKey('');
// Dedicated config handshake prevents a submit racing the existing UI initializer.
api('/api/config').then(async c=>{token=c.token;await model();await sessions();const saved=localStorage.getItem('aquasolar.chat.job');if(saved&&/^[a-f0-9]{32}$/.test(saved)){try{const r=await api('/api/chat/job/'+saved);job=saved;sid=r.session_id;$('chat-trace').hidden=false;setBusy(true);poll();}catch(_){localStorage.removeItem('aquasolar.chat.job');}}}).catch(e=>$('chat-error').textContent=e.message);
showView('chat');
})();
