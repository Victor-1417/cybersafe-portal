// One-question-at-a-time quiz with a review screen. Without JavaScript the form still works
// as a single long page.
(function () {
  var form = document.getElementById('quizForm');
  if (!form) return;
  var cards = Array.prototype.slice.call(form.querySelectorAll('.qcard.q'));
  var review = document.getElementById('review');
  var prev = document.getElementById('prevBtn'), next = document.getElementById('nextBtn');
  var submit = document.getElementById('submitBtn');
  var dots = document.getElementById('dots'), rdots = document.getElementById('reviewDots');
  var prog = document.getElementById('qProg'), count = document.getElementById('qCount');
  var total = cards.length, cur = 0, submitting = false;
  var key = 'quiz-' + location.pathname;

  function answered(card) { return !!card.querySelector('input:checked'); }
  function nAnswered() { return cards.filter(answered).length; }

  // restore answers if the page was reloaded
  try {
    var saved = JSON.parse(sessionStorage.getItem(key) || '{}');
    Object.keys(saved).forEach(function (name) {
      var el = form.querySelector('input[name="' + name + '"][value="' + saved[name] + '"]');
      if (el) el.checked = true;
    });
  } catch (e) {}

  function save() {
    var data = {};
    form.querySelectorAll('input[type=radio]:checked').forEach(function (r) { data[r.name] = r.value; });
    try { sessionStorage.setItem(key, JSON.stringify(data)); } catch (e) {}
  }

  function buildDots(holder, toReview) {
    holder.innerHTML = '';
    cards.forEach(function (c, i) {
      var b = document.createElement('button');
      b.type = 'button';
      b.textContent = i + 1;
      b.className = (answered(c) ? 'ans' : '') + (!toReview && i === cur ? ' cur' : '');
      b.setAttribute('aria-label', 'Question ' + (i + 1) + (answered(c) ? ', answered' : ', not answered'));
      b.addEventListener('click', function () { show(i); });
      holder.appendChild(b);
    });
  }

  function show(i) {
    cur = i;
    var inReview = i >= total;
    cards.forEach(function (c, j) { c.classList.toggle('on', j === i); });
    review.classList.toggle('on', inReview);
    prev.hidden = i === 0;
    next.hidden = inReview;
    next.innerHTML = i === total - 1 ? 'Review answers &rarr;' : 'Next &rarr;';
    submit.hidden = !inReview;
    var a = nAnswered();
    prog.style.width = (a / total * 100) + '%';
    count.textContent = a + ' of ' + total + ' answered';
    dots.hidden = inReview;
    buildDots(dots, inReview);
    if (inReview) {
      var left = total - a;
      document.getElementById('reviewTxt').textContent = left === 0
        ? 'You have answered all ' + total + ' questions. You can still go back and change any answer.'
        : 'You have ' + left + ' unanswered question' + (left > 1 ? 's' : '') + '. Unanswered questions count as wrong. Tap a number to go back.';
      buildDots(rdots, true);
      review.querySelector('h2').focus && review.querySelector('h2').setAttribute('tabindex', '-1');
    }
    window.scrollTo({ top: 0, behavior: 'smooth' });
  }

  prev.addEventListener('click', function () { show(Math.max(0, cur - 1)); });
  next.addEventListener('click', function () { show(cur + 1); });

  form.addEventListener('change', function () {
    save();
    var a = nAnswered();
    prog.style.width = (a / total * 100) + '%';
    count.textContent = a + ' of ' + total + ' answered';
    buildDots(dots, cur >= total);
  });

  form.addEventListener('keydown', function (e) {
    if (e.key === 'Enter' && cur < total) { e.preventDefault(); show(cur + 1); }
  });

  form.addEventListener('submit', function (e) {
    if (cur < total) { e.preventDefault(); show(total); return; }
    submitting = true;
    submit.disabled = true;
    submit.textContent = 'Marking…';
    try { sessionStorage.removeItem(key); } catch (err) {}
  });

  window.addEventListener('beforeunload', function (e) {
    if (!submitting && nAnswered() > 0) { e.preventDefault(); e.returnValue = ''; }
  });

  // elapsed timer (display only; the server records the real time)
  var t = document.getElementById('timer');
  var start = Date.parse(t.dataset.start);
  function tick() {
    var s = Math.max(0, Math.floor((Date.now() - start) / 1000));
    t.textContent = Math.floor(s / 60) + ':' + String(s % 60).padStart(2, '0');
  }
  if (!isNaN(start)) { tick(); setInterval(tick, 1000); }

  show(0);
})();
