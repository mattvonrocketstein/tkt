// spike: the server's html board, read into a state and redrawn as a dragology svg; without the bundle the html stays
(function () {
var ui = window.tktUi, unmount = null, SRC = document.currentScript ? new URL(document.currentScript.src, location.href).pathname : location.pathname;
function boot(host) {
  if (!host) return;
  if (!ui || !ui.react) { host.classList.remove('tkt-kanban-pending'); return; }
  // set once the ui plugin's react and then this plugin's dragology bundle have loaded
  var D, R, html, translate, useEvent;

  var MIN_LANE_W = 160, GAP = 12, HEAD = 34, CARD_H = 58, CARD_GAP = 10, PAD = 8, GRIP = 20;
  // the app's own address, and the tracker's, from this script's, which a short route does not change
  var APP = SRC.replace(/(\/ext\/tkt\/plugin\/[^/]+).*$/, '$1'), HOME = APP.replace(/\/ext\/tkt\/plugin\/[^/]+$/, '');

  // a press on a card's body is kept from the board, so only the handle starts a drag
  function hold(e) { e.stopPropagation(); }

  // the board with the ticket's card where the server says it now belongs, refreshed, or gone when no lane finds it
  function placed(state, code, where) {
    var card = null;
    state.lanes.forEach(function (l) { l.cards.forEach(function (c) { if (c.code === code) card = c; }); });
    if (!card) return state;
    if (where.card) card = Object.assign({}, card, { title: where.card.title, tags: where.card.tags });
    return { lanes: state.lanes.map(function (l) {
      var cards = l.cards.filter(function (c) { return c.code !== code; });
      if (where.lane && l.name === where.lane) cards.splice(Math.min(where.index || 0, cards.length), 0, card);
      return Object.assign({}, l, { cards: cards });
    }) };
  }

  // after an edit in the preview, ask the board's own rules where the ticket goes; without the svg board, reload
  function settle(code) {
    var rpc = window.tkt && window.tkt.rpc;
    if (!live.setState || !rpc) { location.reload(); return; }
    rpc.call('kanban.where', { board: host.getAttribute('data-board'), ticket: code }, { error: false })
      .then(function (where) {
        var told = false;
        live.setState(function (now) {
          var from = laneOf(now, code);
          if (from !== where.lane && !told) { told = true; setTimeout(function () { explain(code, from, where.lane); }, 0); }
          return placed(now, code, where);
        });
      }, function () { location.reload(); });
  }

  function laneOf(state, code) {
    var hit = null;
    state.lanes.forEach(function (l) { l.cards.forEach(function (c) { if (c.code === code) hit = l.name; }); });
    return hit;
  }

  // a card that moves on its own, after an edit rather than a drag, says why
  function explain(code, from, to) {
    var title = function (name) { return (lanes.filter(function (l) { return l.name === name; })[0] || { title: name }).title; };
    if (to) window.tkt.rpc.toast(code + ' moved from ' + title(from) + ' to ' + title(to) + ', by this board\'s lane rules', 'info');
    else window.tkt.rpc.toast(code + ' left this board: none of its lanes covers the ticket now', 'info');
  }

  // the ui plugin's ticket preview over the board; once it closes after an edit, the board settles the card
  function preview(card) {
    ui.ticketPreview({ id: card.code, title: card.title, tags: card.tags, severity: card.severity, status: card.status, home: HOME,
      onClose: function (changed) { if (changed) settle(card.code); } });
  }

  var n = 0;
  var lanes = Array.prototype.map.call(host.querySelectorAll('.tkt-kanban-lane'), function (lane, i) {
    return {
      id: 'lane-' + i,
      name: lane.getAttribute('data-lane'),
      move: JSON.parse(lane.getAttribute('data-move') || '{}'),
      title: lane.querySelector('h3').firstChild.textContent.trim(),
      cards: Array.prototype.map.call(lane.querySelectorAll('.tkt-kanban-card'), function (card) {
        return { id: 'card-' + (n++), code: card.getAttribute('data-tkt-id'), title: card.querySelector('.tkt-kanban-title').textContent,
          tags: card.getAttribute('data-tags') || '', severity: card.getAttribute('data-severity') || '', status: card.getAttribute('data-status') || '' };
      })
    };
  });

  // every board reachable by moving one card: each lane, each slot in it
  function placements(state, li, ci) {
    var card = state.lanes[li].cards[ci], out = [];
    state.lanes.forEach(function (_, lj) {
      var without = state.lanes.map(function (l, k) {
        return k === li ? Object.assign({}, l, { cards: l.cards.filter(function (c) { return c !== card; }) }) : l;
      });
      for (var pos = 0; pos <= without[lj].cards.length; pos++) {
        out.push({ lanes: without.map(function (l, k) {
          if (k !== lj) return l;
          var cards = l.cards.slice(); cards.splice(pos, 0, card);
          return Object.assign({}, l, { cards: cards });
        }) });
      }
    });
    return out;
  }

  // a card's ticket chip, its id, tags, severity and status, rebuilt only when one changes; the card already carries the ticket marker, so the chip does not
  var chipFns = {}, chipCards = {};
  function chipInto(card) {
    chipCards[card.code] = card;
    var key = [card.code, card.tags, card.severity, card.status].join('\n');
    return chipFns[key] || (chipFns[key] = function (el) {
      if (el && el.dataset.key !== key) {
        el.dataset.key = key;
        el.replaceChildren(ui.ticket({ id: card.code, tags: card.tags, severity: card.severity, status: card.status, home: HOME, mark: false }));
      }
      if (el && !el.dataset.wired) {
        el.dataset.wired = '1';
        el.addEventListener('pointerdown', chipDown);
        el.addEventListener('pointerup', chipUp);
        el.addEventListener('click', chipClick);
        el.addEventListener('dragstart', function (e) { e.preventDefault(); });
      }
    });
  }
  // dragology takes html inside a foreignObject only from a component
  function Chip(p) { return html`<div ref=${chipInto(p.card)} />`; }
  function Title(p) { return html`<div class="tkt-kanban-card-title" title=${p.title}>${p.title}</div>`; }
  // a plain press and release on the chip opens the preview, since the browser drops the chip's click inside the svg; a modified click on its link still opens the ticket
  var chipPress = null;
  function plain(e) { return !(e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0); }
  function chipDown(e) {
    e.stopPropagation();
    chipPress = plain(e) && !e.target.closest('select') ? { el: e.currentTarget, x: e.clientX, y: e.clientY } : null;
  }
  function chipUp(e) {
    var p = chipPress;
    chipPress = null;
    if (!p || p.el !== e.currentTarget || !plain(e) || Math.abs(e.clientX - p.x) > 4 || Math.abs(e.clientY - p.y) > 4) return;
    e.stopPropagation();
    var card = chipCards[e.currentTarget.dataset.key.split('\n')[0]];
    if (card) preview(card);
  }
  function chipClick(e) {
    e.stopPropagation();
    if (plain(e)) e.preventDefault();
  }


  // the board's height for its longest lane, never less than it has been, so moving cards out of that lane does not shrink the page
  var tallest = 0;
  function height(state) {
    var most = Math.max.apply(null, state.lanes.map(function (l) { return l.cards.length; }).concat(1));
    tallest = Math.max(tallest, HEAD + (most + 1) * (CARD_H + CARD_GAP) + PAD);
    return tallest;
  }

  // the board for one lane width, which follows the width of the board's container
  function makeBoard(LANE_W) { return function (p) {
    var state = p.state, d = p.d, h = height(state), chipW = LANE_W - 2 * PAD - GRIP - 12;
    return html`<g>${state.lanes.map(function (lane, li) {
      return html`<g id=${lane.id} transform=${translate(li * (LANE_W + GAP), 0)}>
        <rect class="tkt-kanban-svg-lane" width=${LANE_W} height=${h} rx="6" />
        <text class="tkt-kanban-svg-title" x=${PAD + 2} y="22">${lane.title}</text>
        <text class="tkt-kanban-svg-count" x=${LANE_W - PAD - 2} y="22" text-anchor="end">${lane.cards.length}</text>
        ${lane.cards.map(function (card, ci) {
          return html`<g id=${card.id} class=${ui.focused(card.code) ? 'tkt-ticket tkt-agent-focus' : 'tkt-ticket'} data-tkt-id=${card.code} data-urn=${String(new window.tkt.urn.Urn('ticket', card.code))}
              transform=${translate(PAD, HEAD + ci * (CARD_H + CARD_GAP))}
              dragologyZIndex=${p.draggedId === card.id ? '/1' : false}
              dragologyOnDrag=${function () { return d.closest(placements(state, li, ci)).withFloating(); }}>
            <rect class="tkt-kanban-svg-card" width=${LANE_W - 2 * PAD} height=${CARD_H} rx="4" />
            <g class="tkt-kanban-svg-handle">
              <title>Drag to move</title>
              <rect width=${GRIP} height=${CARD_H} fill="transparent" />
              ${[0, 1, 2].map(function (row) { return [0, 1].map(function (col) {
                return html`<circle cx=${7 + col * 6} cy=${CARD_H / 2 - 6 + row * 6} r="1.4" />`;
              }); })}
            </g>
            <g class="tkt-kanban-svg-body" onPointerDown=${hold} onClick=${function () { preview(card); }}>
              <title>Open a preview</title>
              <rect x=${GRIP} width=${LANE_W - 2 * PAD - GRIP} height=${CARD_H} fill="transparent" />
              <foreignObject class="tkt-kanban-svg-chip" x=${GRIP + 4} y="8" width=${chipW} height="24">
                <${Chip} card=${card} />
              </foreignObject>
              <foreignObject class="tkt-kanban-svg-title-line" x=${GRIP + 6} y="33" width=${chipW - 2} height="18">
                <${Title} title=${card.title} />
              </foreignObject>
            </g>
          </g>`;
        })}
      </g>`;
    })}</g>`;
  }; }

  var init = { lanes: lanes };
  var mount = document.createElement('div');
  mount.className = 'tkt-kanban tkt-kanban-svg';

  // the card that changed lanes between two boards, with the lane it landed in; nothing for a move within a lane
  function moved(before, after) {
    var was = {}, hit = null;
    before.lanes.forEach(function (l) { l.cards.forEach(function (c) { was[c.id] = l.id; }); });
    after.lanes.forEach(function (l) { l.cards.forEach(function (c) { if (was[c.id] !== l.id) hit = { card: c, lane: l }; }); });
    return hit;
  }

  // the same board with some of one card's fields replaced
  function updated(state, id, changes) {
    return { lanes: state.lanes.map(function (l) {
      return Object.assign({}, l, { cards: l.cards.map(function (c) { return c.id === id ? Object.assign({}, c, changes) : c; }) });
    }) };
  }

  // write what the lane a card landed in changes, its fields then its tags, through the jsonrpc plugin; resolves to the new tags, if any
  function send(move, quiet) {
    var rpc = window.tkt && window.tkt.rpc, rule = move.lane.move || {}, code = move.card.code;
    var fields = rule.set || {}, add = rule.add || [], remove = rule.remove || [];
    var what = code + ' was not moved', fail = { error: quiet ? false : what };
    if (!rpc) return Promise.reject(window.tktUi.toast(what + ': the jsonrpc plugin is not installed', 'danger', 8000));
    if (!Object.keys(fields).length && !add.length && !remove.length) {
      return Promise.reject(rpc.toast(what + ': lane ' + move.lane.title + ' sets nothing', 'danger'));
    }
    var wrote = Object.keys(fields).length ? rpc.call('tkt.set', Object.assign({ id: code }, fields), fail) : Promise.resolve();
    return wrote.then(function () {
      return add.length || remove.length ? rpc.call('tkt.tag', { id: code, add: add, remove: remove }, fail).then(function (r) { return r.tags; }) : null;
    }).then(function (tags) {
      if (!quiet) rpc.toast(code + ' moved to ' + move.lane.title, 'success');
      return tags;
    });
  }

  // the svg board's state setter once it has mounted, so a batch can move its cards
  var live = { setState: null }, startW = 0;

  // the same board with the card of this ticket moved to the top of the named lane, its tags replaced when given
  function relocated(state, code, laneName, tags) {
    var card = null;
    state.lanes.forEach(function (l) { l.cards.forEach(function (c) { if (c.code === code) card = c; }); });
    if (!card) return state;
    if (tags) card = Object.assign({}, card, { tags: tags.join(' ') });
    return { lanes: state.lanes.map(function (l) {
      var cards = l.cards.filter(function (c) { return c.code !== code; });
      return Object.assign({}, l, { cards: l.name === laneName ? [card].concat(cards) : cards });
    }) };
  }

  // write a card's move to the named lane, then show it on whichever board is up
  function moveTo(code, laneName) {
    var lane = lanes.filter(function (l) { return l.name === laneName; })[0];
    if (!lane) return Promise.reject(new Error('no lane ' + laneName));
    return send({ card: { code: code }, lane: lane }, true).then(function (tags) {
      if (live.setState) live.setState(function (now) { return relocated(now, code, laneName, tags); });
    });
  }

  var ACTIONS = HOME + '/ext/tkt/plugin/jobs';

  // a batch action's run: the logo thinks, a bar counts the children, and each verdict the action maps to a lane moves its card there
  function watch(button, moves, status) {
    var job = (String(status).match(/\/job\/([^/]+)\.json/) || [])[1];
    function emit(kind, message, focus, display) {
      return window.tkt.events.emit(kind, message, { plugin: 'kanban', action: button.title, job: job, focus: focus, quiet: !display && kind === 'note' }, display);
    }
    var box = document.createElement('span'), counts = document.createElement('span');
    var bar = ui.progress(0, 0, { title: button.title + ' progress', className: 'tkt-kanban-batch-bar' });
    box.className = 'tkt-kanban-batch';
    counts.className = 'tkt-kanban-batch-counts';
    box.append(bar.el, counts);
    button.after(box);
    button.disabled = true;
    ui.thinking(true, button);
    function show(j) {
      if (j.progress) bar.set(j.progress); else bar.set(j.done || 0, j.total || 0);
      counts.textContent = Object.keys(j.verdicts || {}).map(function (w) { return w + ' ' + j.verdicts[w]; }).join(' · ');
      emit('note', counts.textContent, j.running === false ? [] : ((j.progress || {}).meta || {}).running || []);
    }
    return ui.poll(status, show).done.then(function (j) {
      show(j);
      var here = {};
      lanes.forEach(function (l) { l.cards.forEach(function (c) { here[c.code] = l.name; }); });
      var todo = (j.children || []).filter(function (c) {
        var to = c.verdict && moves[c.verdict.word], code = String(c.ticket || '').slice(0, 10);
        return to && here[code] && here[code] !== to;
      });
      // one move at a time, since each write takes the tracker's database lock
      var n = 0, missed = 0;
      return todo.reduce(function (p, c) {
        return p.then(function () {
          emit('note', 'moving ' + String(c.ticket).slice(0, 10), []);
          return moveTo(String(c.ticket).slice(0, 10), moves[c.verdict.word]).then(function () { n++; }, function () { missed++; });
        });
      }, Promise.resolve()).then(function () {
        emit('finish', button.title + ': ' + (j.ok || 0) + ' of ' + (j.total || 0) + ' checked, ' + n + ' moved' + (missed ? ', ' + missed + ' not moved' : ''),
          [], j.failed || missed ? { variant: 'warning' } : undefined);
        // the html board has no state to move cards in, so it reloads to show them
        if (n && !live.setState) location.reload();
      });
    }, function (e) {
      emit('fail', button.title + ': ' + e.message, [], { duration: 8000 });
    }).then(function () {
      ui.thinking(false, button);
      button.disabled = false;
    });
  }

  // the batch action-manager, kanban.batch, set again by each board drawn: its job param run over the tickets of its lane param's lane, offered only on a board with that lane, its verdicts' cards moved as its moves param says
  function laneOf(name) { return lanes.filter(function (l) { return l.name === name; })[0] || null; }
  ui.actionman('kanban.batch', {
    when: function () { return laneOf(this.lane); },
    render: function (urn, a) {
      var button = ui.iconButton(a.icon, a.label), board = window.tkt.urn.parse(urn).id, moves = this.moves || {};
      // a batch already running for this board, from an earlier visit, is picked up again
      fetch(ACTIONS + '?format=json&running=1&limit=1&action=' + encodeURIComponent(this.job) + '&ctx_board=' + encodeURIComponent(board), { credentials: 'same-origin', cache: 'no-store' })
        .then(function (r) { return r.ok ? r.json() : { jobs: [] }; })
        .then(function (j) { if (j.jobs && j.jobs[0]) watch(button, moves, ACTIONS + '/job/' + j.jobs[0].id + '.json'); }, function () {});
      return button;
    },
    callback: function (urn, a, button) {
      var lane = laneOf(this.lane), label = a.label, moves = this.moves || {};
      if (!lane) return;
      var body = new URLSearchParams({ ctx_board: window.tkt.urn.parse(urn).id, ctx_tickets: lane.cards.map(function (c) { return c.code; }).join(' '), format: 'json' });
      fetch(ACTIONS + '/run/' + encodeURIComponent(this.job), { method: 'POST', credentials: 'same-origin', body: body })
        .then(function (r) { return r.json().then(function (j) { if (!r.ok) throw new Error(j.error || r.statusText); return j; }); })
        .then(function (j) {
          var msg = document.createElement('span'), link = document.createElement('a');
          link.href = j.url;
          link.textContent = 'job ' + j.job;
          msg.append(label + ' started: ', link);
          ui.toast(msg, 'info', 8000);
          watch(button, moves, j.status);
        }, function (err) { ui.toast(label + ': ' + err.message, 'danger', 8000); });
    },
  });

  function laneWidth(w) { return Math.max(MIN_LANE_W, Math.floor((w - GAP * (lanes.length - 1)) / lanes.length)); }

  function Board() {
    var st = R.useState(laneWidth(mount.clientWidth || startW)), laneW = st[0], setLaneW = st[1];
    R.useEffect(function () { mount.style.minHeight = ''; }, []);
    var s = R.useState(init), state = s[0], setState = s[1];
    R.useEffect(function () {
      var ro = new ResizeObserver(function () { setLaneW(laneWidth(mount.clientWidth)); });
      ro.observe(mount);
      return function () { ro.disconnect(); };
    }, []);
    R.useEffect(function () { live.setState = setState; return function () { live.setState = null; }; }, []);
    useEvent(window.tkt.events.FOCUS);
    var focusKey = state.lanes.map(function (l) { return l.cards.filter(function (c) { return ui.focused(c.code); }).map(function (c) { return c.code; }).join(' '); }).join(' ');
    var draggable = R.useMemo(function () { return makeBoard(laneW); }, [laneW, focusKey]);
    return R.createElement(D.DraggableRenderer, {
      draggable: draggable,
      state: state,
      onDropState: function (next) {
        var move = moved(state, next), back = state;
        setState(next);
        if (!move) return;
        // a refused or failed write puts the card back where it was
        send(move).then(function (tags) {
          // the card shows what the lane changed: the status it sets, and the ticket's new tags
          var changes = {}, set = (move.lane.move || {}).set || {};
          if (set.status) changes.status = set.status;
          if (tags) changes.tags = tags.join(' ');
          if (Object.keys(changes).length) setState(function (now) { return updated(now, move.card.id, changes); });
        }, function () { setState(back); });
      },
      width: lanes.length * (laneW + GAP) - GAP,
      height: height(state) + CARD_H
    });
  }
  // the board swaps in only once both bundles have run; until then, or if either fails, the server's html board stays
  var FILES = APP.replace(/\/web\.py$/, '');
  ui.react().then(function (TR) {
    return ui.script(FILES + '/vendor/dragology/dragology.js').then(function () {
      D = window.Dragology;
      R = TR.React;
      html = TR.html;
      useEvent = TR.useEvent;
      translate = D.translate;
      // the empty mount keeps the html board's size until the svg has drawn, so the page does not jump
      startW = host.clientWidth;
      mount.style.minHeight = host.offsetHeight + 'px';
      host.replaceWith(mount);
      var root = TR.createRoot(mount);
      root.render(R.createElement(Board));
      unmount = function () { root.unmount(); };
    });
  }).catch(function (e) {
    host.classList.remove('tkt-kanban-pending');
    ui.toast('Kanban board: ' + e.message, 'warning');
  });
}
boot(document.querySelector('.tkt-kanban'));

// a board tab swaps in that board's card and submenu without reloading the page; a modified click still opens it
function swap(href, push) {
  var card = document.querySelector('.tkt-card:has(.tkt-tabs)');
  if (!card) { location.href = href; return; }
  if (ui && ui.thinking) ui.thinking(true, card);
  return fetch(href, { credentials: 'same-origin' })
    .then(function (r) { if (!r.ok) throw new Error(r.statusText); return r.text(); })
    .then(function (text) {
      var doc = new DOMParser().parseFromString(text, 'text/html');
      var next = doc.querySelector('.tkt-card:has(.tkt-tabs)');
      if (!next) throw new Error('no board');
      next = document.importNode(next, true);
      var menu = document.querySelector('.submenu'), want = next.querySelector('.submenu'), spa = ui && ui.spa && card.closest('.tkt-spa');
      if (want) want.remove();
      // a spa's submenu holds the tabs and the right side too, so only the board's own entries change
      if (spa && menu) {
        menu.querySelectorAll('.tkt-submenu-kept').forEach(function (n) { n.remove(); });
        if (want) ui.submenu.bar().put('lhs', Array.from(want.children));
      }
      else if (menu) { menu.replaceChildren.apply(menu, want ? Array.from(want.childNodes) : []); menu.hidden = !want; }
      else if (want) card.before(want);
      if (unmount) { unmount(); unmount = null; }
      card.replaceWith(next);
      if (spa) ui.spa(next);
      if (push) history.pushState({ kanban: href }, '', href);
      if (window.tktUi && window.tktUi.ticketChips) window.tktUi.ticketChips();
      boot(next.querySelector('.tkt-kanban'));
      if (window.tkt && window.tkt.kanban && window.tkt.kanban.handle) window.tkt.kanban.handle();
      if (ui && ui.submenuActions) ui.submenuActions();
    })
    .catch(function () { location.href = href; })
    .then(function () { if (ui && ui.thinking) ui.thinking(false, card); });
}
document.addEventListener('click', function (e) {
  var a = e.target.closest('.tkt-tabs a.tkt-tab');
  if (!a || !a.closest('.tkt-card')) return;
  if (e.metaKey || e.ctrlKey || e.shiftKey || e.altKey || e.button !== 0) return;
  if (!/\/ext\/tkt\/plugin\/kanban\/[a-z0-9-]+$/.test(a.pathname)) return;
  e.preventDefault();
  if (a.classList.contains('tkt-tab-active')) return;
  swap(a.href, true);
});
window.addEventListener('popstate', function () { swap(location.href, false); });
})();
