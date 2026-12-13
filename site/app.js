(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var idx = null, state = { date: null, office: null };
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
  }
  function url(date, office) { return '?date=' + date + '&office=' + office; }
  function go(date, office, push) {
    state.date = date; state.office = office || state.office;
    history[push ? 'pushState' : 'replaceState'](null, '', url(state.date, state.office));
    show();
  }

  var comp = null, compP = null;
  function loadComp() {
    if (!compP) compP = fetch('data/psalter_companions.json').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (j) { comp = j; }).catch(function () { comp = {}; });
    return compP;
  }
  function companions(r) {
    if (!r.ps || !r.ps.length || !comp) return '';
    var items = r.ps.map(function (k) { return comp[k]; }).filter(Boolean);
    if (!items.length) return '';
    function box(title, field) {
      var h = '<details><summary>' + title + '</summary><div class="compbody">';
      items.forEach(function (e) {
        if (items.length > 1) h += '<p class="comphead">' + esc(e.h) + '</p>';
        h += '<p>' + esc(e[field]) + '</p>';
      });
      return h + '</div></details>';
    }
    return '<div class="companions">' + box('Collect upon this Psalm', 'c') + box('Devotional thought', 't') + '</div>';
  }

  function renderReading(r) {
    var h = '<div class="reading">';
    if (r.label) h += '<p class="label">' + md(r.label) + '</p>';
    h += '<p class="cite">' + (r.title ? '<span class="rl">' + md(r.title) + '</span>' : '') + esc(r.cite) + (r.more ? ' …' : '') + '</p>';
    if (r.gloss) h += '<p class="gloss">' + md(r.gloss) + '</p>';
    if (r.partial) h += '<p class="partial">Part-verses are shown in full.</p>';
    h += '<div class="text">' + (r.html || '<p class="note">Text unavailable.</p>') + '</div>' + companions(r) + '</div>';
    return h;
  }
  function renderPart(p) {
    if (p.sub) return '<h3 class="subhead">' + md(p.heading) + '</h3>';
    var h = '<section class="part"><h2>' + md(p.heading) + '</h2>';
    if (p.link) h += '<p class="link">' + md(p.link) + '</p>';
    p.readings.forEach(function (r) { h += renderReading(r); });
    (p.notes || []).forEach(function (n) { h += '<p class="note">' + md(n) + '</p>'; });
    return h + '</section>';
  }
  function renderOptional(o) {
    var h = '<details class="optional"><summary>Optional observance</summary><p class="note">' + md(o.note) + '</p>';
    if (o.page) h += '<p class="ofeast"><a href="feasts/' + o.page + '.html">See the ' + md(o.page_title) + ' page</a></p>';
    if (o.title) h += '<p class="label">' + md(o.title) + '</p>';
    (o.parts || []).forEach(function (p) { h += renderPart(p); });
    return h + '</details>';
  }

  function render(day) {
    var h = '<div class="dayhead"><p class="date">' + longDate(day.date) + '</p><h1>' + md(day.title) + '</h1>';
    if (day.feast) h += '<p class="feast">' + md(day.feast) + '</p>';
    if (day.orientation) h += '<p class="orient">' + md(day.orientation) + '</p>';
    h += '<p class="orient">Year ' + day.year + ' · Week ' + day.week + '</p></div>';
    var o = day.offices[state.office];
    h += '<h2 class="office-title">' + md(o.title) + '</h2>';
    if (o.note) h += '<p class="note">' + md(o.note) + '</p>';
    o.parts.forEach(function (p, i) { if (i && !p.sub && !o.parts[i - 1].sub) h += '<hr class="rule">'; h += renderPart(p); });
    if (day.optional) h += renderOptional(day.optional);
    $('main').innerHTML = h;
  }

  function outOfRange() {
    $('main').innerHTML = '<div class="dayhead"><p class="date">' + longDate(state.date) + '</p></div>' +
      '<p class="quiet">Readings for this day are not yet available.<br>This edition covers ' + longDate(idx.first) + ' to ' + longDate(idx.last) + '.</p>' +
      '<p class="quiet"><a href="' + url(state.date < idx.first ? idx.first : idx.last, state.office) + '" data-date="' + (state.date < idx.first ? idx.first : idx.last) + '">Go to the ' + (state.date < idx.first ? 'first' : 'last') + ' day</a></p>';
  }

  function setTabLabels(day) {
    // an office may name its own tab (Sunday evening is Compline); otherwise the default labels
    ['morning', 'evening'].forEach(function (k) {
      var o = day && day.offices && day.offices[k];
      $('tab-' + k).textContent = (o && o.tab) ? o.tab : (k === 'morning' ? 'Morning Prayer' : 'Evening Prayer');
    });
    var eo = day && day.offices && day.offices.evening;
    if (eo && eo.tab && state.office === 'evening') document.title = eo.tab + ' · ' + longDate(state.date) + ' — Covenant Coherence Lectionary';
  }

  function show() {
    $('date').value = state.date;
    ['morning', 'evening'].forEach(function (o) {
      var t = $('tab-' + o); t.setAttribute('aria-selected', String(o === state.office)); t.href = url(state.date, o);
    });
    setTabLabels(null);
    document.title = (state.office === 'morning' ? 'Morning' : 'Evening') + ' Prayer · ' + longDate(state.date) + ' — Covenant Coherence Lectionary';
    if (!idx) return;
    if (state.date < idx.first || state.date > idx.last) return outOfRange();
    var want = state.date;
    Promise.all([fetch('data/days/' + want + '.json').then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); }), loadComp()])
      .then(function (res) { var day = res[0]; if (want === state.date) { render(day); setTabLabels(day); } })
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
