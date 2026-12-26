(function () {
  'use strict';
  var KEY = 'inhabit-2027-background';
  var ALLOWED = { parchment: 1, white: 1, sage: 1, night: 1 };
  function read() {
    try {
      var value = localStorage.getItem(KEY);
      return ALLOWED[value] ? value : 'parchment';
    } catch (e) {
      return 'parchment';
    }
  }
  function apply(name) {
    var choice = ALLOWED[name] ? name : 'parchment';
    if (choice === 'parchment') document.documentElement.removeAttribute('data-bg');
    else document.documentElement.setAttribute('data-bg', choice);
    try { localStorage.setItem(KEY, choice); } catch (e) {}
    document.querySelectorAll('[data-bg-choice]').forEach(function (btn) {
      btn.setAttribute('aria-pressed', String(btn.getAttribute('data-bg-choice') === choice));
    });
    return choice;
  }
  window.InhabitTheme = { read: read, apply: apply };
  apply(read());
})();
