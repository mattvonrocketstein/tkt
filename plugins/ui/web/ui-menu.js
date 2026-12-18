// ui.js's menus, loaded after it: a menu at a point, a list dropped from a button, the icon menu, and menu items standing for a page's own controls
(function () {
  'use strict';
  var ui = window.tktUi;

  // a box shown in the top layer, over floats and clipping bars: at a point, beside it to the left where x overflows and alt is given, or dropped from an anchor, below it or above where the window has no room
  function pop(box, at) {
    var modals = document.querySelectorAll('dialog:modal'), x, y;
    box.popover = 'manual';
    if (!box.isConnected) (modals[modals.length - 1] || document.body).append(box);
    box.showPopover();
    var r = box.getBoundingClientRect();
    if (at.nodeType) {
      var b = at.getBoundingClientRect();
      x = b.right - r.width;
      y = b.bottom + 4 + r.height > innerHeight && b.top - 4 - r.height > 0 ? b.top - 4 - r.height : b.bottom + 4;
    } else {
      x = at.alt != null && at.x + r.width > innerWidth - 4 ? at.alt - r.width : at.x;
      y = at.y;
    }
    box.style.left = Math.max(4, Math.min(x, innerWidth - r.width - 4)) + 'px';
    box.style.top = Math.max(4, Math.min(y, innerHeight - r.height - 4)) + 'px';
  }

  // a menu at a point of labelled actions: an icon a ui icon's name or a node, items a submenu beside it, lamp and on a lamp lit, off disabled, marks the elements it acts on outlined, key a shortcut that opts.keys matches and labels; it goes on a pick, a click elsewhere, escape or a scroll
  ui.menu = function (x, y, items, opts) {
    opts = opts || {};
    var box = document.createElement('div'), marked = [], parent = opts.parent, keys = opts.keys, self = { box: box, sub: null };
    box.className = 'tkt-menu';
    box.setAttribute('role', 'menu');
    box.tktMenu = self;
    function mark(els) {
      marked.forEach(function (el) { el.classList.remove('tkt-menu-target'); });
      marked = els || [];
      marked.forEach(function (el) { el.classList.add('tkt-menu-target'); });
    }
    self.shut = function () { if (self.sub) self.sub.shut(); self.sub = null; mark([]); box.remove(); };
    var close = self.close = parent ? parent.close : function () { self.shut(); document.removeEventListener('pointerdown', away, true); document.removeEventListener('keydown', key, true); removeEventListener('scroll', close, true); };
    function away(e) { if (!(e.target.closest && e.target.closest('.tkt-menu'))) close(); }
    function opened(b, it, focus) {
      if (self.sub && self.sub.opener === b) { if (focus) self.sub.box.querySelector('button').focus(); return; }
      if (self.sub) self.sub.shut();
      var r = b.getBoundingClientRect();
      self.sub = ui.menu(0, 0, it.items, { parent: self, keys: keys, at: { x: r.right + 2, y: r.top - 5, alt: box.getBoundingClientRect().left - 2 } });
      self.sub.opener = b;
      if (focus) self.sub.box.querySelector('button').focus();
    }
    function key(e) {
      if (e.key === 'Escape') { e.preventDefault(); return close(); }
      var hit = keys && items.filter(function (it) { return it.key && keys.match(e, it.key); })[0];
      if (hit) { e.preventDefault(); e.stopPropagation(); close(); return hit.run(); }
      if (e.ctrlKey || e.altKey || e.metaKey) return;
      var a = document.activeElement, cur = (a && a.closest('.tkt-menu') || box).tktMenu;
      var list = [].slice.call(cur.box.querySelectorAll(':scope > button')), i = list.indexOf(a);
      if (e.key === 'ArrowDown' || e.key === 'ArrowUp') { e.preventDefault(); list[(i + (e.key === 'ArrowDown' ? 1 : -1) + list.length) % list.length].focus(); }
      else if (e.key === 'ArrowRight' && a && a.tktOpen) { e.preventDefault(); a.tktOpen(true); }
      else if (e.key === 'ArrowLeft' && cur.opener) { e.preventDefault(); var o = cur.opener; o.closest('.tkt-menu').tktMenu.sub = null; cur.shut(); o.focus(); }
    }
    items.forEach(function (it) {
      if (it.sep) { var hr = document.createElement('hr'); hr.className = 'tkt-menu-sep'; return box.append(hr); }
      var b = document.createElement('button'), label = document.createElement('span');
      b.type = 'button';
      b.setAttribute('role', it.on != null ? 'menuitemradio' : 'menuitem');
      if (it.on != null) b.setAttribute('aria-checked', String(!!it.on));
      if (it.danger) b.className = 'tkt-menu-danger';
      if (it.lamp) b.classList.add('tkt-mode-lamp');
      if (it.lamp && it.on) b.classList.add('tkt-on');
      // a row's tooltip: its own, else its label, with its shortcut
      b.title = (it.title || it.label) + (it.key && keys ? ' (' + keys.label(it.key) + ')' : '');
      if (it.off) b.setAttribute('aria-disabled', 'true');
      if (it.icon) b.append(it.icon.nodeType ? it.icon : ui.icon(it.icon, { size: 16 }));
      label.textContent = it.label;
      b.append(label);
      if (it.key && keys) {
        var kbd = document.createElement('kbd');
        kbd.textContent = keys.label(it.key);
        b.append(kbd);
        if (keys.aria) b.setAttribute('aria-keyshortcuts', keys.aria(it.key));
      }
      if (it.items) {
        var more = document.createElement('span');
        more.className = 'tkt-menu-more';
        more.textContent = '›';
        b.append(more);
        b.setAttribute('aria-haspopup', 'menu');
        b.tktOpen = function (focus) { opened(b, it, focus); };
      }
      b.addEventListener('pointerenter', function () {
        mark(it.marks);
        if (it.items) opened(b, it, false);
        else if (self.sub) { self.sub.shut(); self.sub = null; }
      });
      b.addEventListener('focus', function () { mark(it.marks); });
      b.addEventListener('click', function (e) {
        e.preventDefault();
        e.stopPropagation();
        if (it.items) return opened(b, it, true);
        if (it.off) return;
        close();
        it.run();
      });
      box.append(b);
    });
    pop(box, opts.at || { x: x, y: y });
    if (parent) return self;
    document.addEventListener('pointerdown', away, true);
    document.addEventListener('keydown', key, true);
    addEventListener('scroll', close, true);
    box.querySelector('button').focus();
    return self;
  };

  // a menu item standing for a control: its name past prefix or else before any colon, its tooltip, icon, lamp and disabled state; a pick clicks it
  ui.menu.item = function (b, prefix) {
    var name = b.getAttribute('aria-label') || b.title || b.textContent.trim(), icon = b.querySelector('.tkt-ui-icon'), lamp = b.classList.contains('tkt-mode-lamp');
    return {
      label: prefix && name.indexOf(prefix) === 0 ? name.slice(prefix.length) : name.split(': ')[0],
      title: b.title, icon: icon && icon.cloneNode(true), lamp: lamp, on: lamp ? b.classList.contains('tkt-on') : undefined,
      off: b.disabled || b.getAttribute('aria-disabled') === 'true',
      run: function () { b.click(); },
    };
  };

  // a submenu of controls under head, a control or a label and icon: each part a run of controls, an icon menu among them giving its options, those not shown left out and the runs apart; none shown, none at all
  ui.menu.group = function (head, parts) {
    var it = head.nodeType ? ui.menu.item(head) : Object.assign({}, head), prefix = it.label + ': ';
    function shown(c) { return c && c.isConnected && c.checkVisibility(); }
    var items = parts.map(function (part) {
      return part.filter(shown).reduce(function (a, c) {
        return a.concat(c.options ? c.options().map(function (o) { return ui.menu.item(o, prefix); }) : [ui.menu.item(c, prefix)]);
      }, []);
    }).filter(function (p) { return p.length; }).reduce(function (a, p) { return a.length ? a.concat([{ sep: true }], p) : p; }, []);
    if (!items.length) return null;
    // a head with no icon of its own wears its first item's
    if (!it.icon) it.icon = items[0].icon && items[0].icon.cloneNode ? items[0].icon.cloneNode(true) : items[0].icon;
    delete it.run;
    it.items = items;
    return it;
  };

  // a button dropping a list in the top layer, both held in box; escape, a click elsewhere or a scroll shuts it, and box.shut does
  ui.menu.drop = function (box, btn, list) {
    box.classList.add('tkt-iconmenu');
    list.classList.add('tkt-card-iconmenu-list');
    list.setAttribute('role', 'menu');
    btn.setAttribute('aria-haspopup', 'menu');
    btn.setAttribute('aria-expanded', 'false');
    function shut() {
      box.classList.remove('tkt-iconmenu-open');
      btn.setAttribute('aria-expanded', 'false');
      if (list.matches(':popover-open')) list.hidePopover();
      removeEventListener('scroll', shut, true);
    }
    btn.addEventListener('click', function (e) {
      e.preventDefault(); e.stopPropagation();
      if (box.classList.contains('tkt-iconmenu-open')) return shut();
      box.classList.add('tkt-iconmenu-open');
      btn.setAttribute('aria-expanded', 'true');
      pop(list, btn);
      addEventListener('scroll', shut, true);
    });
    document.addEventListener('mousedown', function (e) { if (!box.contains(e.target)) shut(); });
    box.addEventListener('keydown', function (e) { if (e.key === 'Escape') { e.stopPropagation(); shut(); } });
    box.append(btn, list);
    box.button = btn;
    box.list = list;
    box.shut = shut;
    return box;
  };

  // an icon menu: places as key, icon and label, its button showing the current one and naming it in its tooltip; pick hears a chosen key, set marks one current, options gives the places' buttons; opts.lamps lights the current one, and the button, as lamps
  ui.iconmenu = function (places, current, pick, tip, opts) {
    var lamps = !!(opts && opts.lamps), box = document.createElement('span'), list = document.createElement('span'), items = {};
    tip = tip || 'Menu';
    var btn = ui.iconButton(places[0][1], tip);
    if (lamps) btn.classList.add('tkt-mode-lamp', 'tkt-on');
    places.forEach(function (p) {
      var b = items[p[0]] = ui.iconButton(p[1], p[2]);
      b.setAttribute('role', 'menuitemradio');
      b.setAttribute('data-tkt-menu-name', p[2]);
      if (lamps) b.classList.add('tkt-mode-lamp');
      b.addEventListener('click', function (e) { e.preventDefault(); e.stopPropagation(); box.shut(); pick(p[0]); });
      list.append(b);
    });
    ui.menu.drop(box, btn, list);
    box.options = function () { return [].slice.call(list.children); };
    box.set = function (key) {
      Object.keys(items).forEach(function (k) {
        items[k].setAttribute('aria-pressed', String(k === key));
        if (lamps) items[k].classList.toggle('tkt-on', k === key);
      });
      var hit = places.filter(function (p) { return p[0] === key; })[0];
      if (hit) btn.replaceChildren(ui.icon(hit[1]));
      if (hit) btn.title = tip + ': ' + (hit[2].indexOf(tip + ': ') === 0 ? hit[2].slice(tip.length + 2) : hit[2]);
    };
    box.set(current);
    return box;
  };
})();
