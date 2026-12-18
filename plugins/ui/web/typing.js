// typing that an embedded gamja posts up turns the page's thinking mark on, until done or a quiet spell
(function () {
  if (window.tktIrcTyping) return;
  var typists = {}, quiet = null;
  function sync() {
    var on = Object.keys(typists).length > 0;
    if (window.tktUi && tktUi.thinking) tktUi.thinking(on, 'irc.typing');
    clearTimeout(quiet);
    if (on) quiet = setTimeout(function () { typists = {}; sync(); }, 8000);
  }
  // a run's job followed in a console toast, its log streamed until it ends; false with no job or no console
  function following(job, label, about) {
    var ui = window.tktUi;
    if (!/^[\d-]+$/.test(job || '') || !(ui.console && ui.console.toast)) return false;
    var log = ui.log('session.typing');
    var toast = ui.console.toast(null, { label: label, key: 'tkt-ask-' + job, ceiling: 330000 }, 8000);
    toast.say(log.info(about.split('\n')[0], { job: job }));
    toast.follow('jobs/' + job + '/log').then(function (info) {
      var ok = !info || info.exit === 0;
      toast.say(log[ok ? 'info' : 'error']('job ' + job + (ok ? ' finished' : ' failed'), info ? { exit: info.exit } : undefined));
      toast.end(ok, !ok);
    }, function () { toast.end(false, true); });
    return true;
  }
  window.tktIrcTyping = function (e) {
    var d = e.data;
    if (e.origin !== location.origin || !d || d.tkt !== 'irc-typing') return;
    var tags = d.tags || {}, key = d.nick + ' ' + d.target, lines = tags['+tkt/history'];
    var n = function (k) { return k + ' line' + (k === '1' ? '' : 's'); };
    if (d.state === 'active' && !typists[key] && lines != null && window.tktUi && tktUi.toast) {
      var ctx = tags['+tkt/context'] ? ' and ' + n(tags['+tkt/context-lines'] || '0') + ' of the ' + (tags['+tkt/context'] === 'wiki' ? 'wiki page' : tags['+tkt/context']) : '';
      var msg = document.createElement('span'), urn = tags['+tkt/urn'], said = ' is working in ' + d.target;
      if (urn && tktUi.chip) msg.append(tktUi.chip('bot', { nick: d.nick, kind: 'tool', tool: urn }), said);
      else msg.append(d.nick + said);
      msg.title = d.nick + said + ', with ' + n(lines) + ' of channel history' + ctx + (urn ? '\n' + urn : '');
      if (!following(tags['+tkt/job'], d.nick + ' in ' + d.target, msg.title)) tktUi.toast(msg);
    }
    if (d.state === 'active') typists[key] = 1;
    else delete typists[key];
    sync();
  };
  window.addEventListener('message', window.tktIrcTyping);
})();
