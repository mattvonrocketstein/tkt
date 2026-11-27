// typing that an embedded gamja posts up turns the page's thinking mark on, until done or a quiet spell
(function () {
  if (window.tktIrcTyping) return;
  var typists = {}, quiet = null;
  function sync() {
    var on = Object.keys(typists).length > 0;
    if (window.tktUi && tktUi.thinking) tktUi.thinking(on);
    clearTimeout(quiet);
    if (on) quiet = setTimeout(function () { typists = {}; sync(); }, 8000);
  }
  window.tktIrcTyping = function (e) {
    var d = e.data;
    if (e.origin !== location.origin || !d || d.tkt !== 'irc-typing') return;
    var tags = d.tags || {}, key = d.nick + ' ' + d.target, lines = tags['+tkt/history'];
    var n = function (k) { return k + ' line' + (k === '1' ? '' : 's'); };
    if (d.state === 'active' && !typists[key] && lines != null && window.tktUi && tktUi.toast) {
      var ctx = tags['+tkt/context'] ? ' and ' + n(tags['+tkt/context-lines'] || '0') + ' of the ' + (tags['+tkt/context'] === 'wiki' ? 'wiki page' : tags['+tkt/context']) : '';
      var msg = document.createElement('span');
      msg.textContent = d.nick + ' is working in ' + d.target;
      msg.title = msg.textContent + ', with ' + n(lines) + ' of channel history' + ctx;
      tktUi.toast(msg);
    }
    if (d.state === 'active') typists[key] = 1;
    else delete typists[key];
    sync();
  };
  window.addEventListener('message', window.tktIrcTyping);
})();
