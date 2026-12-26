(function () {
  'use strict';
  var $ = function (id) { return document.getElementById(id); };
  var idx = null;
  var reflections = {};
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
    return !!(window.speechSynthesis && window.SpeechSynthesisUtterance) || !!window.AudioContext || !!window.webkitAudioContext;
  }
  var VOICE_KEY = 'inhabit-2027-voice';
  var chosenVoice = 'heart';
  var deviceVoices = [];
  var kokoroPromise = null;
  var audioCtx = null;
  var currentSource = null;
  var speakGen = 0;
  function readVoiceChoice() {
    try {
      var saved = localStorage.getItem(VOICE_KEY);
      if (saved) return saved;
    } catch (e) {}
    return 'heart';
  }
  function saveVoiceChoice(value) {
    chosenVoice = value || 'heart';
    try { localStorage.setItem(VOICE_KEY, chosenVoice); } catch (e) {}
  }
  function voiceScore(v) {
    var label = ((v.name || '') + ' ' + (v.voiceURI || '')).toLowerCase();
    if (!/^en/i.test(v.lang || '')) return -1;
    if (/novelty|whisper|bells|bad news|good news|zarvox|trinoids|cellos|bubbles|boing|superstar|organ|jester/.test(label)) return -1;
    var score = 0;
    if (/natural|neural/.test(label)) score += 100;
    if (/premium/.test(label)) score += 90;
    if (/enhanced/.test(label)) score += 80;
    if (/google/.test(label)) score += 70;
    if (/samantha|ava|zoe|allison|susan|karen|moira|daniel|aria|jenny|guy|sonia/.test(label)) score += 20;
    if (/en-us|en_us/.test((v.lang || '').toLowerCase())) score += 5;
    if (/super-compact|compact/.test(label)) score -= 10;
    return score;
  }
  function refreshDeviceVoices() {
    if (!window.speechSynthesis) return;
    var seen = {};
    deviceVoices = window.speechSynthesis.getVoices().filter(function (v) {
      if (voiceScore(v) < 0 || seen[v.voiceURI]) return false;
      seen[v.voiceURI] = 1;
      return true;
    }).sort(function (a, b) { return voiceScore(b) - voiceScore(a) || a.name.localeCompare(b.name); });
    fillVoiceSelect();
  }
  function fillVoiceSelect() {
    var sel = $('voice-choice');
    if (!sel) return;
    var keep = chosenVoice;
    sel.innerHTML = '';
    function add(value, label) {
      var opt = document.createElement('option');
      opt.value = value;
      opt.textContent = label;
      sel.appendChild(opt);
    }
    add('heart', 'Heart, warmer voice');
    add('auto', 'Best device voice');
    deviceVoices.slice(0, 8).forEach(function (v) {
      add('device:' + v.voiceURI, v.name);
    });
    var ok = Array.prototype.some.call(sel.options, function (o) { return o.value === keep; });
    sel.value = ok ? keep : 'heart';
    chosenVoice = sel.value;
  }
  function bestDeviceVoice() {
    return deviceVoices[0] || null;
  }
  function selectedDeviceVoice() {
    if (chosenVoice.indexOf('device:') === 0) {
      var uri = chosenVoice.slice(7);
      for (var i = 0; i < deviceVoices.length; i++) if (deviceVoices[i].voiceURI === uri) return deviceVoices[i];
    }
    return bestDeviceVoice();
  }
  var heartWorker = null;
  var heartWait = {};
  var heartSeq = 0;
  function loadKokoro() {
    if (!kokoroPromise) {
      kokoroPromise = new Promise(function (resolve, reject) {
        try {
          heartWorker = new Worker('voice-worker.js', { type: 'module' });
        } catch (err) {
          reject(err);
          return;
        }
        heartWorker.onmessage = function (event) {
          var pending = heartWait[event.data.id];
          if (!pending) return;
          delete heartWait[event.data.id];
          if (event.data.error) pending.reject(new Error(event.data.error));
          else pending.resolve(event.data);
        };
        heartWorker.onerror = function () {
          kokoroPromise = null;
          reject(new Error('Heart voice worker failed'));
        };
        resolve(heartWorker);
      }).catch(function (err) {
        kokoroPromise = null;
        throw err;
      });
    }
    return kokoroPromise;
  }
  function generateHeart(text) {
    return loadKokoro().then(function () {
      return new Promise(function (resolve, reject) {
        var id = ++heartSeq;
        heartWait[id] = { resolve: resolve, reject: reject };
        heartWorker.postMessage({ id: id, text: text });
      });
    });
  }
  function playSamples(samples, rate, gen) {
    return new Promise(function (resolve) {
      if (gen !== speakGen) return resolve();
      var Ctx = window.AudioContext || window.webkitAudioContext;
      if (!Ctx) return resolve();
      if (!audioCtx) audioCtx = new Ctx();
      var start = function () {
        if (gen !== speakGen) return resolve();
        var buf = audioCtx.createBuffer(1, samples.length, rate);
        buf.copyToChannel(samples, 0);
        var src = audioCtx.createBufferSource();
        src.buffer = buf;
        src.connect(audioCtx.destination);
        src.onended = function () { if (currentSource === src) currentSource = null; resolve(); };
        currentSource = src;
        src.start();
      };
      if (audioCtx.state === 'suspended') audioCtx.resume().then(start).catch(resolve);
      else start();
    });
  }
  function splitSpeech(text) {
    var parts = text.match(/[^.!?]+[.!?]+|[^.!?]+$/g) || [text];
    var chunks = [];
    var buf = '';
    parts.forEach(function (part) {
      var next = (buf + ' ' + part).trim();
      if (next.length > 280 && buf) { chunks.push(buf); buf = part.trim(); }
      else buf = next;
    });
    if (buf) chunks.push(buf);
    return chunks;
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
    speakGen += 1;
    speakQueue = [];
    var note = $('voice-note');
    if (note) note.textContent = 'Heart is a warmer in-browser voice, not a studio narrator. The first reading downloads the voice model. Device voices depend on this phone or computer.';
    if (window.speechSynthesis) window.speechSynthesis.cancel();
    if (currentSource) {
      try { currentSource.stop(); } catch (e) {}
      currentSource = null;
    }
    heartWait = {};
  }
  function speakDevice(text, gen) {
    return new Promise(function (resolve) {
      if (!window.speechSynthesis || gen !== speakGen) return resolve();
      var utter = new SpeechSynthesisUtterance(text);
      var voice = selectedDeviceVoice();
      if (voice) utter.voice = voice;
      utter.onend = resolve;
      utter.onerror = resolve;
      window.speechSynthesis.speak(utter);
    });
  }
  async function speakHeart(text, gen) {
    var note = $('voice-note');
    if (note) note.textContent = 'Preparing the Heart voice. The first reading downloads the voice model.';
    var chunks = splitSpeech(text);
    for (var i = 0; i < chunks.length; i++) {
      if (gen !== speakGen) return;
      var audio = await generateHeart(chunks[i]);
      if (gen !== speakGen) return;
      if (note) note.textContent = 'Reading with the Heart voice.';
      await playSamples(audio.samples, audio.rate, gen);
    }
    if (note && gen === speakGen) note.textContent = 'Heart is a warmer in-browser voice, not a studio narrator. The first reading downloads the voice model. Device voices depend on this phone or computer.';
  }
  async function speakNext() {
    if (!speakQueue.length) return;
    var gen = speakGen;
    var text = speakQueue.shift();
    try {
      if (chosenVoice === 'heart') await speakHeart(text, gen);
      else await speakDevice(text, gen);
    } catch (err) {
      if (gen !== speakGen) return;
      var note = $('voice-note');
      if (note) note.textContent = 'The Heart voice could not be prepared, so this reading uses the best device voice.';
      await speakDevice(text, gen);
    }
    if (gen === speakGen) speakNext();
  }
  function speakLines(lines) {
    stopSpeech();
    speakQueue = lines.filter(Boolean);
    speakNext();
  }
  function visibleText(node) {
    return node ? node.textContent.replace(/\s+/g, ' ').trim() : '';
  }
  function passageSpeech() {
    var lines = [];
    var office = state.office === 'evening' ? 'Evening.' : 'Morning.';
    lines.push(office);
    document.querySelectorAll('.passagelist .passages, .passagelist .placeholder').forEach(function (node) {
      var text = visibleText(node);
      if (text) lines.push(text);
    });
    return lines;
  }
  function reflectionSpeech() {
    var reflection = document.querySelector('.reflection');
    if (!reflection) return '';
    var parts = [];
    reflection.querySelectorAll('p').forEach(function (node) {
      var text = visibleText(node);
      if (text) parts.push(text);
    });
    return parts.length ? 'Reflection. ' + parts.join(' ') : '';
  }
  function defaultViewSpeech() {
    return passageSpeech().concat([reflectionSpeech()]);
  }
  function setupReader() {
    if (window.InhabitTheme) window.InhabitTheme.apply(window.InhabitTheme.read());
    document.querySelectorAll('[data-bg-choice]').forEach(function (btn) {
      btn.onclick = function () {
        if (window.InhabitTheme) window.InhabitTheme.apply(btn.getAttribute('data-bg-choice'));
      };
    });
    chosenVoice = readVoiceChoice();
    fillVoiceSelect();
    if (window.speechSynthesis) {
      refreshDeviceVoices();
      window.speechSynthesis.addEventListener('voiceschanged', refreshDeviceVoices);
    }
    if ($('voice-choice')) {
      $('voice-choice').onchange = function () { saveVoiceChoice(this.value); stopSpeech(); };
    }
    if (!speechReady() && !window.speechSynthesis) {
      $('read-day').hidden = true;
      $('stop-read').hidden = true;
      $('speak-note').hidden = false;
      return;
    }
    $('read-day').onclick = function () {
      speakLines(defaultViewSpeech());
    };
    $('stop-read').onclick = stopSpeech;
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
  function renderReflection(draft) {
    var paragraphs = reflectionParagraphs(draft, state.office);
    var h = '<section class="reflection"><h2>Reflection</h2>';
    if (paragraphs) {
      paragraphs.forEach(function (p) { h += '<p>' + esc(p) + '</p>'; });
    } else {
      h += '<p class="placeholder">Reflection coming soon.</p>';
    }
    if (speechReady()) h += '<button type="button" class="readone readreflection">Read aloud</button>';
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
    h += renderReflection(draft);
    h += renderDig(day);
    h += '<p class="fulllink"><a href="https://nalong21.github.io/ccl-daily/?date=' + esc(day.date) + '">Read the full readings</a></p>';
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
        var reflection = document.querySelector('.reflection');
        if (reflection) reflection.outerHTML = renderReflection(reflections[currentDay.date] || null);
      }
      return;
    }
    var reflectionBtn = e.target.closest('.readreflection');
    if (reflectionBtn) {
      speakLines([reflectionSpeech()]);
      return;
    }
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
  state.office = officeFromClock();
  Promise.all([
    fetch('data/index.json').then(function (r) { return r.json(); }),
    fetch('data/reflections.json').then(function (r) { return r.ok ? r.json() : {}; }).catch(function () { return {}; })
  ]).then(function (res) {
    idx = res[0];
    reflections = res[1] || {};
    if (state.date < idx.first || state.date > idx.last) state.date = clamp(localToday());
    show();
  }).catch(function () { $('main').innerHTML = '<p class="quiet">The readings could not be loaded.</p>'; });
})();
