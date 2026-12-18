// the metadata-complete indicator in a ticket's or wiki page's Metadata card resource chip, which runs Guess Empties while any field is empty
(function () {
  function mark() { if (window.tktUi && window.tktUi.metadataIndicator) window.tktUi.metadataIndicator(); }
  if (document.readyState === 'complete') mark(); else window.addEventListener('load', mark);
})();
