// the hub demo page: one tktMux, and a card per socket that opens, sends on and closes it
(function () {
  var root = document.getElementById('tkt-hub');
  if (!root) return;
  var mux = window.tktMux(root.dataset.ws), hub = document.getElementById('tkt-hub-state');

  mux.onstate = function (state) {
    hub.textContent = state === 'hello' ? 'open' : state;
    if (state === 'hello') document.getElementById('tkt-hub-names').textContent = mux.names.join(', ') || 'none';
  };

  root.querySelectorAll('.tkt-hub-sock').forEach(function (card) {
    var name = card.dataset.socket, arg = card.dataset.arg || undefined, sock = null;
    var log = card.querySelector('.tkt-hub-log'), state = card.querySelector('.tkt-hub-sock-state');
    var input = card.querySelector('input');

    function say(text, cls) {
      var line = document.createElement('div');
      line.textContent = text;
      if (cls) line.className = cls;
      log.appendChild(line);
      while (log.childNodes.length > 200) log.removeChild(log.firstChild);
      log.scrollTop = log.scrollHeight;
    }

    function open() {
      if (sock) return;
      sock = mux.open(name, arg);
      state.textContent = 'opening';
      sock.onopen = function () { state.textContent = 'open'; };
      sock.onmessage = function (e) { say(e.data); };
      sock.onerror = function (e) { say(e.message, 'tkt-hub-err'); };
      sock.onclose = function (e) {
        state.textContent = e.reconnecting ? 'reconnecting' : 'closed';
        if (!e.reconnecting) sock = null;
      };
    }

    function send() {
      if (!sock || !input.value) return;
      say('> ' + input.value, 'tkt-hub-out');
      sock.send(input.value);
      input.value = '';
    }

    card.addEventListener('click', function (e) {
      var act = e.target.dataset && e.target.dataset.do;
      if (act === 'open') open();
      else if (act === 'close' && sock) { sock.close(); sock = null; state.textContent = 'closed'; }
      else if (act === 'send') send();
    });
    input.addEventListener('keydown', function (e) { if (e.key === 'Enter') send(); });
  });
})();
