/* तुकाराम महाराज गाथा — शोध (search) */
(function () {
  'use strict';
  var input = document.getElementById('q');
  var form = document.getElementById('searchForm');
  if (!input) return;
  var results = document.getElementById('results');
  var hint = document.getElementById('hint');
  var titles = null;
  var full = null;
  var fullLoading = false;
  var fullFailed = false;

  function norm(s) {
    s = String(s || '');
    if (s.normalize) s = s.normalize('NFC');
    s = s.replace(/[\u200c\u200d]/g, '');
    s = s.replace(/[।॥,;:"'’‘“”()\[\]|!?]/g, ' ');
    return s.replace(/\s+/g, ' ').trim().toLowerCase();
  }
  var DEVD = '०१२३४५६७८९';
  function toEnDigits(s) {
    var out = '';
    for (var i = 0; i < s.length; i++) {
      var k = DEVD.indexOf(s[i]);
      out += (k >= 0 ? String(k) : s[i]);
    }
    return out;
  }
  function toDev(n) {
    return String(n).replace(/[0-9]/g, function (d) { return DEVD[+d]; });
  }

  var normTitles = null;
  function ensureTitles() {
    if (normTitles) return Promise.resolve(normTitles);
    normTitles = fetch('data/titles.json').then(function (r) { return r.json(); }).then(function (arr) {
      titles = arr;
      return arr.map(function (t) { return { num: t[0], title: t[1], slug: t[2], n: norm(t[1]) }; });
    });
    return normTitles;
  }
  function loadFull() {
    if (full || fullLoading || fullFailed) return;
    fullLoading = true;
    fetch('data/full.json').then(function (r) { return r.json(); }).then(function (arr) {
      full = arr.map(function (e) { return { num: e[0], n: norm(e[1]), lines: e[1].split('\n') }; });
      fullLoading = false;
      run();
    }).catch(function () { fullLoading = false; fullFailed = true; });
  }

  function row(item, excerpt) {
    var li = document.createElement('li');
    var n = document.createElement('span');
    n.className = 'n';
    n.textContent = 'अभंग ' + toDev(item.num);
    li.appendChild(n);
    var a = document.createElement('a');
    a.href = 'abhang/' + item.slug + '/';
    a.textContent = item.title;
    li.appendChild(a);
    if (excerpt) {
      var ex = document.createElement('span');
      ex.className = 'ex';
      ex.textContent = excerpt;
      li.appendChild(ex);
    }
    return li;
  }

  var timer = null;
  function run() {
    var q = input.value.trim();
    if (q && results.children.length === 0) {}
    if (!q) { results.innerHTML = ''; if (hint) hint.textContent = 'उदा. १२३, “समचरणदृष्टि”, “पांडुरंग”, “देहू”'; return; }
    ensureTitles().then(function (list) {
      var nq = norm(q);
      var qEn = toEnDigits(q).replace(/\s+/g, '');
      var isNum = /^[0-9]+$/.test(qEn);
      var shown = [];
      var seen = {};
      function add(item, excerpt) {
        if (seen[item.num]) return false;
        seen[item.num] = 1; shown.push([item, excerpt]); return true;
      }
      if (isNum) {
        var hit = list.filter(function (t) { return t.num === parseInt(qEn, 10); })[0];
        if (hit) add(hit, null);
      }
      var tmatches = list.filter(function (t) { return t.n.indexOf(nq) >= 0; });
      tmatches.slice(0, 30).forEach(function (t) { add(t, null); });
      var titleCount = shown.length;
      if (hint) {
        if (nq.length < 2 && !isNum) hint.textContent = 'अधिक अक्षरे लिहा…';
        else if (tmatches.length > 30) hint.textContent = 'पहिले ३० निकाल — अधिक अक्षरे लिहा';
        else hint.textContent = titleCount ? titleCount + ' निकाल' : 'शीर्षकात नाही — अभंगाच्या ओळींत शोधत आहे…';
      }
      if (nq.length >= 2 && !full && !fullFailed) loadFull();
      if (full) {
        var count = 0;
        for (var i = 0; i < full.length && count < 30; i++) {
          var f = full[i];
          if (f.n.indexOf(nq) < 0) continue;
          if (seen[f.num]) continue;
          var exLine = '';
          for (var j = 0; j < f.lines.length; j++) {
            if (norm(f.lines[j]).indexOf(nq) >= 0) { exLine = f.lines[j].trim(); break; }
          }
          if (exLine.length > 140) {
            var src = f.lines.join(' ');
            var p = norm(src).indexOf(nq);
            exLine = src.substring(Math.max(0, p - 50), p + 90);
          }
          var tt = null;
          for (var k = 0; k < list.length; k++) { if (list[k].num === f.num) { tt = list[k]; break; } }
          if (tt) { add(tt, exLine); count++; }
        }
        if (hint && count > 0 && titleCount === 0) hint.textContent = 'अभंगाच्या ओळींत सापडले';
      }
      var frag = document.createDocumentFragment();
      shown.slice(0, 40).forEach(function (pair) { frag.appendChild(row(pair[0], pair[1])); });
      results.innerHTML = '';
      results.appendChild(frag);
      if (shown.length >= 40) {
        var more = document.createElement('li');
        more.className = 'hint';
        more.textContent = 'आणखी अक्षरे लिहून निकाल कमी करा.';
        results.appendChild(more);
      }
    }).catch(function () { if (hint) hint.textContent = 'शोध लोड होऊ शकला नाही.'; });
  }

  input.addEventListener('input', function () {
    clearTimeout(timer); timer = setTimeout(run, 160);
  });
  if (form) {
    form.addEventListener('submit', function (e) {
      e.preventDefault();
      run();
      try {
        var u = new URL(window.location.href);
        if (input.value.trim()) u.searchParams.set('q', input.value.trim()); else u.searchParams.delete('q');
        history.replaceState(null, '', u.toString());
      } catch (err) {}
    });
  }
  ensureTitles().then(function () { setTimeout(loadFull, 1500); }).catch(function () {});
  try {
    var p = new URLSearchParams(window.location.search).get('q');
    if (p) { input.value = p; run(); }
  } catch (err) {}
})();
