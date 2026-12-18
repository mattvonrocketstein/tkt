// the diagrammer's comments on a ticket or wiki page, each drawn as its Diagram job's card
(function () {
  function mark() {
    if (window.tktJobCard) document.querySelectorAll('.tkt-card-comment[data-tkt-author="bot:diagrammer"]').forEach(function (c) {
      window.tktJobCard(c, 'diagram', 'Diagram: how this ticket\'s parts connect');
    });
  }
  if (document.readyState === 'complete') mark(); else window.addEventListener('load', mark);
})();
