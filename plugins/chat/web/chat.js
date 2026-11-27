// tkt chat: a flat, grouped message list for fossil's /chat, with an icon menu per message and an icon composer
(function(){
  if(!document.body||!document.body.classList.contains('chat')) return;
  var P={eye:'<path d="M10 12a2 2 0 1 0 4 0a2 2 0 0 0 -4 0"/><path d="M21 12c-2.4 4 -5.4 6 -9 6c-3.6 0 -6.6 -2 -9 -6c2.4 -4 5.4 -6 9 -6c3.6 0 6.6 2 9 6"/>',
    search:'<path d="M10 10m-7 0a7 7 0 1 0 14 0a7 7 0 1 0 -14 0"/><path d="M21 21l-6 -6"/>',
    clip:'<path d="M15 7l-6.5 6.5a1.5 1.5 0 0 0 3 3l6.5 -6.5a3 3 0 0 0 -6 -6l-6.5 6.5a4.5 4.5 0 0 0 9 9l6.5 -6.5"/>',
    gear:'<path d="M10.325 4.317c.426 -1.756 2.924 -1.756 3.35 0a1.724 1.724 0 0 0 2.573 1.066c1.543 -.94 3.31 .826 2.37 2.37a1.724 1.724 0 0 0 1.065 2.572c1.756 .426 1.756 2.924 0 3.35a1.724 1.724 0 0 0 -1.066 2.573c.94 1.543 -.826 3.31 -2.37 2.37a1.724 1.724 0 0 0 -2.572 1.065c-.426 1.756 -2.924 1.756 -3.35 0a1.724 1.724 0 0 0 -2.573 -1.066c-1.543 .94 -3.31 -.826 -2.37 -2.37a1.724 1.724 0 0 0 -1.065 -2.572c-1.756 -.426 -1.756 -2.924 0 -3.35a1.724 1.724 0 0 0 1.066 -2.573c-.94 -1.543 .826 -3.31 2.37 -2.37c1 .608 2.296 .07 2.572 -1.065z"/><path d="M9 12a3 3 0 1 0 6 0a3 3 0 0 0 -6 0"/>',
    send:'<path d="M10 14l11 -11"/><path d="M21 3l-6.5 18a.55 .55 0 0 1 -1 0l-3.5 -7l-7 -3.5a.55 .55 0 0 1 0 -1l18 -6.5"/>',
    trash:'<path d="M4 7l16 0"/><path d="M10 11l0 6"/><path d="M14 11l0 6"/><path d="M5 7l1 12a2 2 0 0 0 2 2h8a2 2 0 0 0 2 -2l1 -12"/><path d="M9 7v-3a1 1 0 0 1 1 -1h4a1 1 0 0 1 1 1v3"/>',
    eraser:'<path d="M19 20h-10.5l-4.21 -4.3a1 1 0 0 1 0 -1.41l10 -10a1 1 0 0 1 1.41 0l5 5a1 1 0 0 1 0 1.41l-9.2 9.3"/><path d="M18 13.3l-6.3 -6.3"/>',
    bellx:'<path d="M13 17h-9a4 4 0 0 0 2 -3v-3a7 7 0 0 1 4 -6a2 2 0 1 1 4 0a7 7 0 0 1 4 6v2"/><path d="M9 17v1a3 3 0 0 0 4.194 2.753"/><path d="M22 22l-5 -5"/><path d="M17 22l5 -5"/>',
    above:'<path d="M12 10l0 10"/><path d="M12 10l4 4"/><path d="M12 10l-4 4"/><path d="M4 4l16 0"/>',
    text:'<path d="M14 3v4a1 1 0 0 0 1 1h4"/><path d="M17 21h-10a2 2 0 0 1 -2 -2v-14a2 2 0 0 1 2 -2h7l5 5v11a2 2 0 0 1 -2 2z"/><path d="M9 9l1 0"/><path d="M9 13l6 0"/><path d="M9 17l6 0"/>',
    timeline:'<path d="M4 16l6 -7l5 5l5 -6"/><path d="M15 14m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M10 9m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M4 16m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M20 8m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/>',
    zoom:'<path d="M4 8v-2a2 2 0 0 1 2 -2h2"/><path d="M4 16v2a2 2 0 0 0 2 2h2"/><path d="M16 4h2a2 2 0 0 1 2 2v2"/><path d="M16 20h2a2 2 0 0 0 2 -2v-2"/>',
    focus:'<path d="M12 12m-.5 0a.5 .5 0 1 0 1 0a.5 .5 0 1 0 -1 0"/><path d="M12 12m-7 0a7 7 0 1 0 14 0a7 7 0 1 0 -14 0"/><path d="M12 3l0 2"/><path d="M3 12l2 0"/><path d="M12 19l0 2"/><path d="M19 12l2 0"/>',
    dots:'<path d="M5 12m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M12 12m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/><path d="M19 12m-1 0a1 1 0 1 0 2 0a1 1 0 1 0 -2 0"/>'};
  // icons are css masks rather than child svgs, since fossil's delete confirmer rewrites its button's text
  function mask(e,k){ e.style.setProperty('--tkt-icon','url("data:image/svg+xml,'+encodeURIComponent('<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="black" stroke-width="2" stroke-linecap="round" stroke-linejoin="round">'+P[k]+'</svg>')+'")'); }
  [['preview','eye'],['search','search'],['attach','clip'],['settings','gear'],['submit','send']].forEach(function(b){
    var e=document.getElementById('chat-button-'+b[0]); if(!e) return;
    e.classList.add('tkt-chatbtn'); mask(e,b[1]);
    e.setAttribute('aria-label',(e.getAttribute('title')||'').replace(/ \(.*\)$/,'').replace('Enter submits message.','Send')); e.removeAttribute('title');
  });
  var ACTS=[[/^Delete locally/,'eraser','Hide for me'],[/^Delete globally/,'trash','Delete for everyone'],[/^Delete \/chat/,'bellx','Clear notifications'],
    [/^Locally remove/,'above','Hide earlier messages'],[/^Toggle text/,'text','Show as plain text'],[/Timeline/,'timeline','User timeline'],[/^Zoom/,'zoom','Zoom'],[/^Message in context/,'focus','Show in context']];
  function popup(p){
    [].forEach.call(p.querySelectorAll('.toolbar > button, .toolbar > a'),function(b){
      if(b.classList.contains('tkt-chatact')) return;
      var t=b.textContent.trim(), m=ACTS.filter(function(a){ return a[0].test(t); })[0];
      b.classList.add('tkt-chatact'); if(!m) return;
      mask(b,m[1]);
      // the delete confirmer restores its own label, so that one keeps fossil's wording
      if(m[1]==='trash') b.classList.add('tkt-danger'); else b.textContent=m[2];
    });
    var spans=[].filter.call(p.children,function(c){ return c.tagName==='SPAN'; });
    spans.forEach(function(s,i){ s.className='tkt-chatwhen'+(i?' tkt-chatwhen2':''); });
    // open upward when the menu would run past the bottom of the message list
    p.classList.remove('tkt-up');
    var box=(document.getElementById('chat-messages-wrapper')||document.body).getBoundingClientRect(), r=p.getBoundingClientRect();
    if(r.bottom>Math.min(box.bottom,window.innerHeight)&&r.height<r.top-box.top) p.classList.add('tkt-up');
  }
  var NORD=['#bf616a','#d08770','#ebcb8b','#a3be8c','#b48ead','#8fbcbb','#88c0d0','#81a1c1','#5e81ac'];
  function nord(s){ var h=0; for(var i=0;i<s.length;i++) h=(h*31+s.charCodeAt(i))%NORD.length; return NORD[h]; }
  function decorate(w){
    if(w.tktDone) return; w.tktDone=1;
    var who=w.dataset.xfrom, d=new Date(w.dataset.timestamp), ts=w.querySelector('.message-widget-tab .timestamp');
    if(who){
      var av=document.createElement('span'); av.className='tkt-avatar'; av.setAttribute('aria-hidden','true');
      av.textContent=who.charAt(0).toUpperCase(); av.style.setProperty('--tkt-avatar',nord(who));
      if(!isNaN(d)) av.setAttribute('data-time',d.toLocaleTimeString([],{hour:'numeric',minute:'2-digit'}));
      w.insertBefore(av,w.firstChild);
    }
    if(ts&&!isNaN(d)){ ts.textContent=d.toLocaleTimeString([],{hour:'numeric',minute:'2-digit'}); ts.setAttribute('aria-label',d.toLocaleString([],{dateStyle:'medium',timeStyle:'short'})+' · #'+w.dataset.msgid); }
    var mb=document.createElement('a'); mb.href='#'; mb.className='tkt-msgmenu'; mb.setAttribute('aria-label','More actions'); mask(mb,'dots');
    w.appendChild(mb);
    render(w);
  }
  // messages arrive after load, so the skin's diagrams and code highlighting are applied to each one as it lands
  function render(w){
    var c=w.querySelector('.message-widget-content'); if(!c) return;
    tasks(c);
    if(window.tktMermaid) window.tktMermaid(c);
    if(window.Prism) Prism.highlightAllUnder(c);
  }
  // a list item opening with a bracketed space or x is a task, drawn as a read-only checkbox
  function tasks(c){
    [].forEach.call(c.querySelectorAll('li'),function(li){
      var w=document.createTreeWalker(li,NodeFilter.SHOW_TEXT), t;
      while((t=w.nextNode())&&!t.nodeValue.trim()){}
      var m=t&&/^\s*\[([ xX])\]\s+/.exec(t.nodeValue); if(!m) return;
      t.nodeValue=t.nodeValue.slice(m[0].length);
      var box=document.createElement('input'); box.type='checkbox'; box.disabled=true; box.checked=m[1]!==' ';
      t.parentNode.insertBefore(box,t);
      li.classList.add('tkt-task'); if(box.checked) li.classList.add('tkt-done');
      li.parentNode.classList.add('tkt-tasks');
    });
  }
  // a message continues the run above it when the same person sent it within five minutes
  function group(){
    var prev=null;
    [].forEach.call(document.querySelectorAll('.message-widget'),function(w){
      decorate(w);
      var cont=prev&&w.dataset.xfrom&&prev.dataset.xfrom===w.dataset.xfrom&&Math.abs(new Date(w.dataset.timestamp)-new Date(prev.dataset.timestamp))<300000;
      w.classList.toggle('tkt-cont',!!cont); prev=w;
    });
    [].forEach.call(document.querySelectorAll('.chat-message-popup:not(.hidden)'),popup);
  }
  var queued=false;
  new MutationObserver(function(){ if(queued) return; queued=true; setTimeout(function(){ queued=false; group(); },0); }).observe(document.body,{childList:true,subtree:true});
  group();
  // fossil opens and closes a message's menu from a click on its header, which the menu button and outside clicks reuse
  function toggle(w){ var s=w&&w.querySelector('.message-widget-tab > span'); if(s) s.click(); }
  document.addEventListener('click',function(e){
    var mb=e.target.closest&&e.target.closest('.tkt-msgmenu');
    if(mb){ e.preventDefault(); toggle(mb.closest('.message-widget')); return; }
    var open=document.querySelector('.chat-message-popup:not(.hidden)');
    if(open&&!open.contains(e.target)&&!e.target.closest('.message-widget-tab')) toggle(open.closest('.message-widget'));
  });
  document.addEventListener('keydown',function(e){
    var open=e.key==='Escape'&&document.querySelector('.chat-message-popup:not(.hidden)'); if(open) toggle(open.closest('.message-widget'));
  });
  // a submenu holding fossil's load-older buttons, then the coordination group's other pages; the buttons follow their toolbar's state
  var lt=null, content=document.querySelector('.container > .content');
  if(content){
    var sm=document.createElement('div'); sm.className='submenu tkt-submenu-group tkt-chat-submenu';
    content.insertBefore(sm,content.firstChild);
    var take=function(){
      lt=document.getElementById('load-msg-toolbar');
      var held=lt&&lt.querySelector(':scope > div'); if(!held) return false;
      held.className='tkt-chat-older'; sm.insertBefore(held,sm.firstChild);
      var sync=function(){ held.hidden=lt.disabled||lt.classList.contains('hidden')||lt.hidden; };
      new MutationObserver(sync).observe(lt,{attributes:true}); sync();
      return true;
    };
    if(!take()){ var wait=new MutationObserver(function(){ if(take()) wait.disconnect(); }); wait.observe(content,{childList:true,subtree:true}); }
  }
})();
