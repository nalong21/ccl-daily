(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var idx = null;
  var reflections = {};
  var keyPhrases = {};
  var currentDay = null;
  var state = { date: null, office: null, officeChosen: false };
  var GOSPEL_BOOKS = { Matthew: 1, Mark: 1, Luke: 1, John: 1 };
  var EPISTLE_BOOKS = {
    Romans: 1, '1 Corinthians': 1, '2 Corinthians': 1, Galatians: 1, Ephesians: 1,
    Philippians: 1, Colossians: 1, '1 Thessalonians': 1, '2 Thessalonians': 1,
    '1 Timothy': 1, '2 Timothy': 1, Titus: 1, Philemon: 1, Hebrews: 1, James: 1,
    '1 Peter': 1, '2 Peter': 1, '1 John': 1, '2 John': 1, '3 John': 1, Jude: 1
  };
  var MONTHS = ['January','February','March','April','May','June','July','August','September','October','November','December'];

  function pad(n) { return (n < 10 ? '0' : '') + n; }
  function localToday() { var d = new Date(); return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function parse(s) { var p = s.split('-'); return new Date(+p[0], +p[1] - 1, +p[2], 12); }
  function iso(d) { return d.getFullYear() + '-' + pad(d.getMonth() + 1) + '-' + pad(d.getDate()); }
  function addDays(s, n) { var d = parse(s); d.setDate(d.getDate() + n); return iso(d); }
  function longDate(s) { var d = parse(s); return ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'][d.getDay()] + ', ' + MONTHS[d.getMonth()] + ' ' + d.getDate() + ', ' + d.getFullYear(); }
  function esc(s) { return String(s).replace(/[&<>"]/g, function (c) { return { '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;' }[c]; }); }
  function md(s) { return esc(s).replace(/\*([^*]+)\*/g, '<em>$1</em>'); }
  var fullDays = {};
  var companions = null;
  var companionsPromise = null;
  function loadCompanions() {
    if (!companionsPromise) {
      companionsPromise = fetch('../data/psalter_companions.json').then(function (r) {
        if (!r.ok) throw new Error(r.status);
        return r.json();
      }).then(function (j) { companions = j; }).catch(function () { companions = {}; });
    }
    return companionsPromise;
  }
  function loadFullDay(date) {
    if (fullDays[date]) return Promise.resolve(fullDays[date]);
    return fetch('../data/days/' + date + '.json').then(function (r) {
      if (!r.ok) throw new Error(r.status);
      return r.json();
    }).then(function (day) { fullDays[date] = day; return day; });
  }
  function companionBoxes(reading) {
    if (!reading.ps || !reading.ps.length || !companions) return '';
    var items = reading.ps.map(function (k) { return companions[k]; }).filter(Boolean);
    if (!items.length) return '';
    function box(title, field) {
      var h = '<details><summary>' + title + '</summary><div class="compbody">';
      items.forEach(function (entry) {
        if (items.length > 1) h += '<p class="comphead">' + esc(entry.h) + '</p>';
        h += '<p>' + esc(entry[field]) + '</p>';
      });
      return h + '</div></details>';
    }
    return '<div class="companions">' + box('Collect upon this Psalm', 'c') + box('Devotional thought', 't') + '</div>';
  }
  function renderFullReading(reading) {
    var h = '<div class="reading">';
    if (reading.label) h += '<p class="label">' + md(reading.label) + '</p>';
    h += '<p class="cite">' + (reading.title ? '<span class="rl">' + md(reading.title) + '</span>' : '') + esc(reading.cite) + (reading.more ? ' …' : '') + '</p>';
    if (reading.gloss) h += '<p class="gloss">' + md(reading.gloss) + '</p>';
    if (reading.partial) h += '<p class="partial">Part-verses are shown in full.</p>';
    h += '<div class="text">' + (reading.html || '<p class="note">Text unavailable.</p>') + '</div>' + companionBoxes(reading) + '</div>';
    return h;
  }
  function renderFullPart(part) {
    if (part.sub) return '<h3 class="subhead">' + md(part.heading) + '</h3>';
    var h = '<section class="part"><h2>' + md(part.heading) + '</h2>';
    if (part.link) h += '<p class="link">' + md(part.link) + '</p>';
    (part.readings || []).forEach(function (reading) { h += renderFullReading(reading); });
    (part.notes || []).forEach(function (note) { h += '<p class="note">' + md(note) + '</p>'; });
    return h + '</section>';
  }
  function renderOptional(optional) {
    var h = '<details class="optional"><summary>Optional observance</summary><p class="note">' + md(optional.note) + '</p>';
    if (optional.page) h += '<p class="ofeast"><a href="../feasts/' + esc(optional.page) + '.html">See the ' + md(optional.page_title) + ' page</a></p>';
    if (optional.title) h += '<p class="label">' + md(optional.title) + '</p>';
    (optional.parts || []).forEach(function (part) { h += renderFullPart(part); });
    return h + '</details>';
  }
  function renderFullOffice(day) {
    var office = day.offices && day.offices[state.office];
    if (!office) return '<p class="quiet">The full readings for this office are not available.</p>';
    var h = '<h2 class="office-title">' + md(office.title || (state.office === 'evening' ? 'Evening Prayer' : 'Morning Prayer')) + '</h2>';
    if (office.note) h += '<p class="note">' + md(office.note) + '</p>';
    (office.parts || []).forEach(function (part, i) {
      if (i && !part.sub && !office.parts[i - 1].sub) h += '<hr class="rule">';
      h += renderFullPart(part);
    });
    if (day.optional) h += renderOptional(day.optional);
    return h;
  }
  function renderFullSection() {
    return '<details class="full" id="full"><summary>Read the full readings</summary><div class="fullbody" id="fullbody"></div></details>';
  }
  function fillFullReadings() {
    var details = document.getElementById('full');
    var body = document.getElementById('fullbody');
    if (!details || !body || !details.open) return;
    var date = state.date;
    body.innerHTML = '<p class="quiet">Loading the full readings…</p>';
    Promise.all([loadFullDay(date), loadCompanions()]).then(function (res) {
      if (date !== state.date || !details.open) return;
      body.innerHTML = renderFullOffice(res[0]);
    }).catch(function () {
      if (date !== state.date || !details.open) return;
      body.innerHTML = '<p class="quiet">The full readings could not be loaded.</p>';
    });
  }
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
    h += '</div></section>';
    return h;
  }

  function setupReader() {
    if (window.InhabitTheme) window.InhabitTheme.apply(window.InhabitTheme.read());
    document.querySelectorAll('[data-bg-choice]').forEach(function (btn) {
      btn.onclick = function () {
        if (window.InhabitTheme) window.InhabitTheme.apply(btn.getAttribute('data-bg-choice'));
      };
    });
  }


  function officeFromClock() {
    return new Date().getHours() >= 16 ? 'evening' : 'morning';
  }
  function bookOf(cite) {
    var m = String(cite).match(/^(?:[1-3] )?[A-Za-z]+(?: [A-Za-z]+)*/);
    if (!m) return '';
    var book = m[0];
    if (/^[1-3] /.test(cite)) return cite.split(' ').slice(0, 2).join(' ');
    return book.split(' ')[0] === 'Song' ? 'Song of Songs' : book.split(' ')[0];
  }
  function readingLabel(item) {
    if (item.heading === 'First Testament') return 'First Testament';
    if (item.heading === 'Psalm' || item.heading === 'Proper Psalm') return 'Psalm';
    var book = bookOf(item.cite);
    if (book === 'Acts') return 'Acts';
    if (GOSPEL_BOOKS[book]) return 'Gospel';
    if (EPISTLE_BOOKS[book]) return 'Epistle';
    if (item.heading === 'Gospel' || item.heading === 'Epistle') return item.heading;
    return 'New Testament';
  }
  function citeText(item) {
    return item.label ? item.cite + ' (' + item.label + ')' : item.cite;
  }
  function anchorsFor(day, office) {
    var rows = (day.appointed || []).filter(function (item) { return item.office === office; });
    var first = rows.filter(function (item) { return item.heading === 'First Testament' && item.label !== 'Alternative'; });
    if (!first.length) first = rows.filter(function (item) { return item.heading === 'First Testament'; });
    var psalms = rows.filter(function (item) { return item.heading === 'Psalm' || item.heading === 'Proper Psalm'; });
    var mainPsalms = psalms.filter(function (item) { return !item.label; });
    if (!mainPsalms.length) mainPsalms = psalms.filter(function (item) { return item.label !== 'Alternative'; });
    var nt = rows.filter(function (item) {
      return (item.heading === 'New Testament' || item.heading === 'Epistle' || item.heading === 'Gospel') && item.label !== 'Alternative epistle';
    });
    return first.concat(mainPsalms, nt);
  }
  function renderOfficeToggle() {
    return '<div class="officepick" role="group" aria-label="Morning or evening">' +
      '<button type="button" data-office="morning" aria-pressed="' + (state.office === 'morning') + '">Morning</button>' +
      '<button type="button" data-office="evening" aria-pressed="' + (state.office === 'evening') + '">Evening</button>' +
      '</div>';
  }
  function renderPassages(day) {
    var rows = anchorsFor(day, state.office);
    var h = '<section class="passagelist"><h2>Passages</h2>' + renderOfficeToggle();
    if (!rows.length) h += '<p class="placeholder">No anchor readings are appointed for this office.</p>';
    rows.forEach(function (item) {
      h += '<p class="passages"><span class="passlabel">' + esc(readingLabel(item)) + ':</span> ' + esc(citeText(item)) + '</p>';
    });
    return h + '</section>';
  }
  function reflectionParagraphs(draft, office) {
    if (!draft) return null;
    var own = office === 'evening' ? draft.eveningParagraphs : draft.morningParagraphs;
    if (own && own.length) return own;
    if (draft.paragraphs && draft.paragraphs.length) return draft.paragraphs;
    return null;
  }
  function quotedPhrase(text) {
    var phrase = String(text || '');
    var open = /^[“"]/.test(phrase) ? '' : '“';
    var close = /[”"]$/.test(phrase) ? '' : '”';
    return open + phrase + close;
  }
  function renderKeyPhrase(day) {
    var choice = ((keyPhrases[day.date] || {})[state.office]) || null;
    var h = '<section class="keyphrase">';
    if (choice && choice.text) {
      h += '<blockquote><p>' + esc(quotedPhrase(choice.text)) + '</p></blockquote>';
      h += '<p class="keycite">' + esc(choice.cite) + '</p>';
    }
    return h + '</section>';
  }
  function renderReflection(draft) {
    var paragraphs = reflectionParagraphs(draft, state.office);
    var h = '<section class="reflection"><h2>Reflection</h2>';
    if (paragraphs) {
      paragraphs.forEach(function (p) { h += '<p>' + esc(p) + '</p>'; });
    } else {
      h += '<p class="placeholder">Reflection coming soon.</p>';
    }
    return h + '</section>';
  }
  function renderDig(day) {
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
    var h = '<details class="dig" id="dig"><summary>Dig deeper</summary><div class="digbody">';
    slots.forEach(function (slot, i) {
      if (i) h += '<hr class="rule">';
      if (slot[1]) h += renderExcerpt(slot[1]);
      else h += '<section class="part"><h2>' + esc(slot[0]) + '</h2><p class="gap">' + esc(gaps[slot[0]] || 'No reading is appointed for this section.') + '</p></section>';
    });
    return h + '</div></details>';
  }

  function render(day) {
    var draft = reflections[day.date] || null;
    var h = '<div class="dayhead"><p class="date">' + longDate(day.date) + '</p><h1>' + esc(day.title) + '</h1>';
    if (day.feast) h += '<p class="feast">' + esc(day.feast) + '</p>';
    if (day.orientation) h += '<p class="orient">' + esc(day.orientation) + '</p>';
    h += '<p class="orient">Lectionary Year ' + day.year + (day.week ? ' · Week ' + day.week : '') + '</p></div>';
    h += renderPassages(day);
    h += renderKeyPhrase(day);
    h += renderReflection(draft);
    h += renderDig(day);
    h += renderFullSection();
    $('main').innerHTML = h;
    document.title = 'Inhabit Readings for 2027';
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
      .then(function (day) { if (want === state.date) { currentDay = day; render(day); } })
      .catch(function () { $('main').innerHTML = '<p class="quiet">The readings could not be loaded. Please try again.</p>'; });
  }

  $('prev').onclick = function () { if (idx) go(clamp(addDays(state.date, -1)), true); };
  $('next').onclick = function () { if (idx) go(clamp(addDays(state.date, 1)), true); };
  $('today').onclick = function () { go(clamp(localToday()), true); };
  $('date').onchange = function () { if (this.value) go(this.value, true); };
  $('main').addEventListener('click', function (e) {
    var a = e.target.closest('a[data-date]');
    if (a) { e.preventDefault(); go(a.getAttribute('data-date'), true); window.scrollTo(0, 0); return; }
    var officeBtn = e.target.closest('[data-office]');
    if (officeBtn) {
      state.office = officeBtn.getAttribute('data-office');
      state.officeChosen = true;
      if (currentDay) {
        var list = document.querySelector('.passagelist');
        if (list) list.outerHTML = renderPassages(currentDay);
        var phrase = document.querySelector('.keyphrase');
        if (phrase) phrase.outerHTML = renderKeyPhrase(currentDay);
        var reflection = document.querySelector('.reflection');
        if (reflection) reflection.outerHTML = renderReflection(reflections[currentDay.date] || null);
        fillFullReadings();
      }
      return;
    }
  });
  $('main').addEventListener('toggle', function (e) {
    if (e.target && e.target.id === 'full' && e.target.open) fillFullReadings();
  }, true);
  window.onpopstate = function () { readState(); show(); };
  document.addEventListener('keydown', function (e) {
    if (e.target.tagName === 'INPUT') return;
    if (e.key === 'ArrowLeft') $('prev').click(); else if (e.key === 'ArrowRight') $('next').click();
  });

  setupReader();
  readState();
  state.office = officeFromClock();
  Promise.all([
    fetch('data/index.json').then(function (r) { return r.json(); }),
    fetch('data/reflections.json').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; }),
    fetch('data/key-phrases.json').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })
  ]).then(function (res) {
    idx = res[0];
    reflections = res[1] || {};
    keyPhrases = res[2] || {};
    if (state.date < idx.first || state.date > idx.last) state.date = clamp(localToday());
    show();
  }).catch(function () { $('main').innerHTML = '<p class="quiet">The readings could not be loaded.</p>'; });
})();
