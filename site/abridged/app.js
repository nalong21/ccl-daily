(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var idx = null;
  var state = { date: null };
  var MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function localToday() { var d = new Date(); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function parse(s) { var p = s.split('-'); return new Date(+p[0], +p[1] - 1, +p[2], 12); }
  function iso(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function addDays(s, n) { var d = parse(s); d.setDate(d.getDate() + n); return iso(d); }
  function longDate(s) { var d = parse(s); return ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'][d.getDay()] + ', ' + MONTHS[d.getMonth()] + ' ' + d.getDate() + ', ' + d.getFullYear(); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function clamp(date) {
    if (!idx) return date;
    if (date < idx.first) return idx.first;
    if (date > idx.last) return idx.last;
    return date;
  }

  function readState() {
    var q = new URLSearchParams(location.search);
    var date = q.get('date');
    if (!date || !/^\d{4}-\d{2}-\d{2}$/.test(date)) date = localToday();
    state.date = date;
  }
  function url(date) { return '?date=' + date; }
  function go(date, push) {
    state.date = date;
    history[push ? 'pushState' : 'replaceState'](null, '', url(state.date));
    show();
  }

  function renderExcerpt(ex) {
    var h = '<section class="part"><h2>' + esc(ex.section) + '</h2>';
    h += '<div class="reading">';
    h += '<p class="cite">' + esc(ex.excerpt) + '</p>';
    h += '<p class="fromline">from ' + esc(ex.appointed) + '</p>';
    (ex.notes || []).forEach(function (n) { h += '<p class="excerpt-note">' + esc(n) + '</p>'; });
    h += '<div class="text">' + (ex.html || '<p class="note">Text unavailable.</p>') + '</div>';
    if (speechReady()) h += '<button type="button" class="readone">Read aloud</button>';
    h += '</div></section>';
    return h;
  }

  function speechReady() {
    return !!(window.speechSynthesis && window.SpeechSynthesisUtterance);
  }
  function scriptureFrom(section) {
    var text = section.querySelector('.text');
    if (!text) return '';
    var clone = text.cloneNode(true);
    clone.querySelectorAll('sup.v').forEach(function (n) { n.remove(); });
    return clone.textContent.replace(/\s+/g, ' ').trim();
  }
  function portionSpeech(section) {
    var cite = section.querySelector('.cite');
    var words = scriptureFrom(section);
    if (!words) return '';
    return (cite ? cite.textContent.trim() + '. ' : '') + words;
  }
  var speakQueue = [];
  function stopSpeech() {
    speakQueue = [];
    if (speechReady()) window.speechSynthesis.cancel();
  }
  function speakNext() {
    if (!speakQueue.length || !speechReady()) return;
    var utter = new SpeechSynthesisUtterance(speakQueue.shift());
    utter.onend = speakNext;
    utter.onerror = speakNext;
    window.speechSynthesis.speak(utter);
  }
  function speakLines(lines) {
    if (!speechReady()) return;
    stopSpeech();
    speakQueue = lines.filter(Boolean);
    speakNext();
  }
  function setupReader() {
    if (window.InhabitTheme) window.InhabitTheme.apply(window.InhabitTheme.read());
    document.querySelectorAll('[data-bg-choice]').forEach(function (btn) {
      btn.onclick = function () {
        if (window.InhabitTheme) window.InhabitTheme.apply(btn.getAttribute('data-bg-choice'));
      };
    });
    if (!speechReady()) {
      $('read-day').hidden = true;
      $('stop-read').hidden = true;
      $('speak-note').hidden = false;
      return;
    }
    $('read-day').onclick = function () {
      var lines = [];
      document.querySelectorAll('main section.part').forEach(function (section) {
        var line = portionSpeech(section);
        if (line) lines.push(line);
      });
      speakLines(lines);
    };
    $('stop-read').onclick = stopSpeech;
  }

  function render(day) {
    var h = '<div class="dayhead"><p class="date">' + longDate(day.date) + '</p><h1>' + esc(day.title) + '</h1>';
    if (day.feast) h += '<p class="feast">' + esc(day.feast) + '</p>';
    if (day.orientation) h += '<p class="orient">' + esc(day.orientation) + '</p>';
    h += '<p class="orient">Lectionary Year ' + day.year + (day.week ? ' · Week ' + day.week : '') + '</p></div>';
    var gaps = {};
    (day.gaps || []).forEach(function (g) { gaps[g.section] = g.reason; });
    var by = {};
    (day.excerpts || []).forEach(function (ex) { by[ex.section] = ex; });
    var slots = [
      ['First Testament', by['First Testament']],
      ['Epistle', by['Epistle'] || by['Acts']],
      ['Gospel', by['Gospel']],
      ['Psalm', by['Psalm']],
      ['Proverbs', by['Proverbs']]
    ];
    slots.forEach(function (slot, i) {
      if (i) h += '<hr class="rule">';
      if (slot[1]) h += renderExcerpt(slot[1]);
      else h += '<section class="part"><h2>' + esc(slot[0]) + '</h2><p class="gap">' + esc(gaps[slot[0]] || 'No reading is appointed for this section.') + '</p></section>';
    });
    $('main').innerHTML = h;
    document.title = 'Inhabit Readings for 2027';
    stopSpeech();
  }

  function outOfRange() {
    var target = state.date < idx.first ? idx.first : idx.last;
    $('main').innerHTML = '<div class="dayhead"><p class="date">' + longDate(state.date) + '</p></div>' +
      '<p class="quiet">This preview covers ' + longDate(idx.first) + ' to ' + longDate(idx.last) + '.</p>' +
      '<p class="quiet"><a href="' + url(target) + '" data-date="' + target + '">Go to ' + longDate(target) + '</a></p>';
    document.title = 'Inhabit Readings for 2027';
  }

  function show() {
    $('date').value = clamp(state.date);
    if (!idx) return;
    if (state.date < idx.first || state.date > idx.last) return outOfRange();
    var want = state.date;
    fetch('data/days/' + want + '.json').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (day) { if (want === state.date) render(day); })
      .catch(function () { $('main').innerHTML = '<p class="quiet">The readings could not be loaded. Please try again.</p>'; });
  }

  $('prev').onclick = function () { if (idx) go(clamp(addDays(state.date, -1)), true); };
  $('next').onclick = function () { if (idx) go(clamp(addDays(state.date, 1)), true); };
  $('today').onclick = function () { go(clamp(localToday()), true); };
  $('date').onchange = function () { if (this.value) go(this.value, true); };
  $('main').addEventListener('click', function (e) {
    var a = e.target.closest('a[data-date]');
    if (a) { e.preventDefault(); go(a.getAttribute('data-date'), true); window.scrollTo(0, 0); return; }
    var btn = e.target.closest('.readone');
    if (!btn) return;
    var section = btn.closest('section.part');
    speakLines([portionSpeech(section)]);
  });
  window.addEventListener('pagehide', stopSpeech);
  window.onpopstate = function () { readState(); show(); };
  document.addEventListener('keydown', function (e) {
    if (e.target.tagName === 'INPUT') return;
    if (e.key === 'ArrowLeft') $('prev').click(); else if (e.key === 'ArrowRight') $('next').click();
  });

  setupReader();
  readState();
  fetch('data/index.json').then(function (r) { return r.json(); }).then(function (j) {
    idx = j;
    if (state.date < idx.first || state.date > idx.last) state.date = clamp(localToday());
    show();
  }).catch(function () { $('main').innerHTML = '<p class="quiet">The readings could not be loaded.</p>'; });
})();
