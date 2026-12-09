(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var idx = null, state = { date: null, office: null, choice: 'evening' };
  var MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function localToday() { var d = new Date(); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function parse(s) { var p = s.split('-'); return new Date(+p[0], +p[1] - 1, +p[2], 12); }
  function iso(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function addDays(s, n) { var d = parse(s); d.setDate(d.getDate() + n); return iso(d); }
  function longDate(s) { var d = parse(s); return ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'][d.getDay()] + ', ' + MONTHS[d.getMonth()] + ' ' + d.getDate() + ', ' + d.getFullYear(); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function md(s) { return esc(s).replace(/\*([^*]+)\*/g, '<em>$1</em>'); }

  function readState() {
    var q = new URLSearchParams(location.search);
    var date = q.get('date'), office = q.get('office');
    if (!date || !/^\d{4}-\d{2}-\d{2}$/.test(date)) date = localToday();
    if (office !== 'morning' && office !== 'evening') office = (date === localToday() && new Date().getHours() >= 16) ? 'evening' : 'morning';
    state.date = date; state.office = office;
    state.choice = q.get('choice') === 'vespers' ? 'vespers' : 'evening';
  }
  function url(date, office, choice) {
    return '?date=' + date + '&office=' + office + (office === 'evening' && choice === 'vespers' ? '&choice=vespers' : '');
  }
  function go(date, office, push, choice) {
    var sameDate = date === state.date;
    state.date = date; state.office = office || state.office;
    state.choice = choice || (sameDate ? state.choice : 'evening');
    if (state.office !== 'evening') state.choice = 'evening';
    history[push ? 'pushState' : 'replaceState'](null, '', url(state.date, state.office, state.choice));
    show();
  }

  function renderReading(r) {
    var h = '<div class="reading">';
    if (r.label) h += '<p class="label">' + md(r.label) + '</p>';
    h += '<p class="cite">' + (r.title ? '<span class="rl">' + md(r.title) + '</span>' : '') + esc(r.cite) + (r.more ? ' …' : '') + '</p>';
    if (r.partial) h += '<p class="partial">Part-verses are shown in full.</p>';
    h += '<div class="text">' + (r.html || '<p class="note">Text unavailable.</p>') + '</div></div>';
    return h;
  }
  function renderPart(p) {
    var h = '<section class="part"><h2>' + md(p.heading) + '</h2>';
    if (p.link) h += '<p class="link">“' + md(p.link) + '”</p>';
    p.readings.forEach(function (r) { h += renderReading(r); });
    (p.notes || []).forEach(function (n) { h += '<p class="note">' + md(n) + '</p>'; });
    return h + '</section>';
  }
  function renderOptional(o) {
    var h = '<details class="optional"><summary>Optional observance</summary><p class="note">' + md(o.note) + '</p>';
    (o.offices || []).forEach(function (f) { f.readings.forEach(function (r) { h += renderReading(r); }); });
    return h + '</details>';
  }

  function render(day) {
    var h = '<div class="dayhead"><p class="date">' + longDate(day.date) + '</p><h1>' + md(day.title) + '</h1>';
    if (day.feast) h += '<p class="feast">' + md(day.feast) + '</p>';
    if (day.orientation) h += '<p class="orient">' + md(day.orientation) + '</p>';
    h += '<p class="orient">Year ' + day.year + ' · Week ' + day.week + '</p></div>';
    var office = state.office;
    var isSatEve = office === 'evening' && day.weekday === 'Saturday' && day.vespers;
    var parts = day[office];
    if (isSatEve) {
      var ves = state.choice === 'vespers';
      h += '<div class="choice" role="tablist" aria-label="Saturday evening">' +
        '<a href="' + url(day.date, 'evening', 'evening') + '" data-choice="evening" aria-selected="' + !ves + '">Evening Prayer</a>' +
        '<a href="' + url(day.date, 'evening', 'vespers') + '" data-choice="vespers" aria-selected="' + ves + '">Principal Service (Vespers)</a></div>';
      if (ves) {
        h += '<h2 class="office-title">Principal Service (Vespers)</h2>';
        h += '<p class="note">The Principal Service of ' + md(day.vespers.title) + ', kept from Saturday evening into Sunday.</p>';
        parts = day.vespers.parts;
      } else {
        h += '<h2 class="office-title">Evening Prayer</h2>';
        parts = day.evening_prayer || [];
        if (day.evening_prayer_source === 'psalm_proverbs') {
          h += '<p class="note">The lectionary appoints no evening office on Saturday; the echo is read in the morning. The day’s psalm and proverb are given here.</p>';
        }
      }
    } else {
      h += '<h2 class="office-title">' + (office === 'morning' ? 'Morning Prayer' : 'Evening Prayer') + '</h2>';
      if (office === 'evening' && day.weekday === 'Sunday') {
        h += '<p class="note">Sunday is kept with the Principal Service, from Saturday evening into Sunday. No separate evening readings are appointed.</p>';
        parts = day.morning;
      } else if (office === 'evening' && (!parts || !parts.length)) {
        h += '<p class="note">No evening readings are appointed for this day.</p>';
        parts = [];
      }
    }
    parts.forEach(function (p, i) { if (i) h += '<hr class="rule">'; h += renderPart(p); });
    if (day.optional) h += renderOptional(day.optional);
    $('main').innerHTML = h;
  }

  function outOfRange() {
    $('main').innerHTML = '<div class="dayhead"><p class="date">' + longDate(state.date) + '</p></div>' +
      '<p class="quiet">Readings for this day are not yet available.<br>This edition covers ' + longDate(idx.first) + ' to ' + longDate(idx.last) + '.</p>' +
      '<p class="quiet"><a href="' + url(state.date < idx.first ? idx.first : idx.last, state.office) + '" data-date="' + (state.date < idx.first ? idx.first : idx.last) + '">Go to the ' + (state.date < idx.first ? 'first' : 'last') + ' day</a></p>';
  }

  function show() {
    $('date').value = state.date;
    ['morning', 'evening'].forEach(function (o) {
      var t = $('tab-' + o); t.setAttribute('aria-selected', String(o === state.office)); t.href = url(state.date, o);
    });
    document.title = (state.office === 'morning' ? 'Morning' : 'Evening') + ' Prayer · ' + longDate(state.date) + ' — Covenant Coherence Lectionary';
    if (!idx) return;
    if (state.date < idx.first || state.date > idx.last) return outOfRange();
    var want = state.date;
    fetch('data/days/' + want + '.json').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (day) { if (want === state.date) { render(day); } })
      .catch(function () { $('main').innerHTML = '<p class="quiet">The readings could not be loaded. Please try again.</p>'; });
  }

  $('prev').onclick = function () { go(addDays(state.date, -1), null, true); };
  $('next').onclick = function () { go(addDays(state.date, 1), null, true); };
  $('today').onclick = function () { go(localToday(), null, true); };
  $('date').onchange = function () { if (this.value) go(this.value, null, true); };
  document.querySelectorAll('.tabs a').forEach(function (a) {
    a.onclick = function (e) { e.preventDefault(); go(state.date, a.getAttribute('data-office'), true); };
  });
  $('main').addEventListener('click', function (e) {
    var c = e.target.closest('a[data-choice]');
    if (c) { e.preventDefault(); go(state.date, 'evening', true, c.getAttribute('data-choice')); return; }
    var a = e.target.closest('a[data-date]');
    if (a) { e.preventDefault(); go(a.getAttribute('data-date'), 'morning', true, 'evening'); window.scrollTo(0, 0); }
  });
  window.onpopstate = function () { readState(); show(); };
  document.addEventListener('keydown', function (e) {
    if (e.target.tagName === 'INPUT') return;
    if (e.key === 'ArrowLeft') $('prev').click(); else if (e.key === 'ArrowRight') $('next').click();
  });

  readState(); show();
  fetch('data/index.json').then(function (r) { return r.json(); }).then(function (j) { idx = j; show(); })
    .catch(function () { $('main').innerHTML = '<p class="quiet">The readings could not be loaded.</p>'; });
})();
