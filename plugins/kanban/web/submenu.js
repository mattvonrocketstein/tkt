// the Recent Activity report's and the ticket main menu's submenus lead to the board
(function(){
  function add(){
    var m=document.querySelector('.submenu'), ticket=/\/ticket$/.test(location.pathname);
    if(!m||m.querySelector('a.tkt-kanbanlink')||!(ticket||/^Recent Activity$/.test(document.title.replace(/^[^:]*:\s*/,'')))) return;
    m.classList.remove('tkt-bare');
    var base=location.pathname.replace(/\/(rptview|ticket)$/,''), icon=base+'/uv/plugin/kanban/icons/layout-kanban.svg';
    var a=document.createElement('a'); a.className='label tkt-subicon tkt-kanbanlink'; a.href=base+'/ext/tkt/plugin/kanban';
    a.title='Kanban board';
    var i=document.createElement('span'); i.className='tkt-kanbanlink-icon';
    i.style.webkitMaskImage=i.style.maskImage='url('+icon+')';
    var t=document.createElement('span'); t.textContent='Kanban';
    a.append(i,t); m.appendChild(a);
  }
  if(document.readyState==='loading') document.addEventListener('DOMContentLoaded',add); else add();
})();
