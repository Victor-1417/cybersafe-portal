/* Watch tracking for topic videos.
 * Records only the parts of the video that are actually played: seeking starts a new segment
 * and does not count the skipped part. Segments are sent to the server every few seconds; the
 * server merges them, checks them against the clock and decides when the quiz unlocks. */
(function () {
  var v = document.getElementById('lessonVideo');
  if (!v) return;
  var api = v.dataset.api;
  var duration = parseFloat(v.dataset.duration) || 0;
  var threshold = parseFloat(v.dataset.threshold) || 0.85;
  var maxRate = parseFloat(v.dataset.maxRate) || 2;
  var known = [];
  try { known = JSON.parse(v.dataset.intervals || '[]'); } catch (e) {}
  var csrf = (document.querySelector('meta[name="csrf-token"]') || {}).content;
  var pending = [];      // closed segments not yet sent
  var segStart = null;   // start of the segment being played
  var last = null;       // last position seen during normal playback
  var sending = false;
  var unlocked = false;

  var pctEl = document.getElementById('wPct');
  var segEl = document.getElementById('wSeg');
  var btn = document.getElementById('quizBtn');
  var msg = document.getElementById('gateMsg');

  function draw(intervals, pct) {
    if (pctEl) pctEl.textContent = Math.floor(pct * 100) + '%';
    if (!segEl || !duration) return;
    segEl.innerHTML = '';
    intervals.forEach(function (iv) {
      var b = document.createElement('b');
      b.style.left = (iv[0] / duration * 100) + '%';
      b.style.width = ((iv[1] - iv[0]) / duration * 100) + '%';
      segEl.appendChild(b);
    });
  }

  function unlock() {
    if (unlocked || !btn) return;
    unlocked = true;
    btn.disabled = false;
    btn.textContent = 'Take the Quiz';
    if (msg) msg.textContent = 'Quiz unlocked. You can take it now or keep watching.';
    btn.classList.add('pulse');
  }

  function closeSegment() {
    if (segStart !== null && last !== null && last - segStart > 0.25) {
      pending.push([segStart, last]);
    }
    segStart = null;
  }

  function flush(useBeacon) {
    var resume = last;
    var playing = !v.paused && !v.seeking && segStart !== null;
    closeSegment();
    // keep the segment continuous across reports so no fraction of a second is lost
    if (playing) { segStart = resume; last = resume; }
    if (!pending.length || sending) return;
    var batch = pending.splice(0, pending.length);
    var body = JSON.stringify({intervals: batch});
    if (useBeacon && navigator.sendBeacon) {
      // keepalive fetch so the CSRF header is still sent when the page closes
      try {
        fetch(api, {method: 'POST', keepalive: true, credentials: 'same-origin',
          headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf}, body: body});
      } catch (e) {}
      return;
    }
    sending = true;
    fetch(api, {method: 'POST', credentials: 'same-origin',
      headers: {'Content-Type': 'application/json', 'X-CSRFToken': csrf}, body: body})
      .then(function (r) { if (!r.ok) throw new Error(r.status); return r.json(); })
      .then(function (d) {
        known = d.intervals || known;
        draw(known, d.pct || 0);
        if (d.unlocked) unlock();
      })
      .catch(function () { pending = batch.concat(pending); })  // retry with the next flush
      .then(function () { sending = false; });
  }

  v.addEventListener('play', function () { segStart = v.currentTime; last = v.currentTime; });
  v.addEventListener('timeupdate', function () {
    if (v.paused || v.seeking || segStart === null) return;
    var t = v.currentTime;
    // a jump of more than ~2s between updates is a seek, not playback
    if (t < last || t - last > 1.5 * Math.max(1, v.playbackRate) + 0.6) {
      closeSegment();
      segStart = t;
    }
    last = t;
  });
  v.addEventListener('seeking', function () { closeSegment(); });
  v.addEventListener('seeked', function () { if (!v.paused) { segStart = v.currentTime; last = v.currentTime; } });
  v.addEventListener('pause', function () { flush(); });
  v.addEventListener('ended', function () { last = duration || v.duration; flush(); });
  v.addEventListener('ratechange', function () { if (v.playbackRate > maxRate) v.playbackRate = maxRate; });
  setInterval(function () { if (!v.paused) flush(); }, 5000);
  document.addEventListener('visibilitychange', function () { if (document.hidden) flush(true); });
  window.addEventListener('pagehide', function () { flush(true); });

  draw(known, known.reduce(function (n, iv) { return n + iv[1] - iv[0]; }, 0) / (duration || 1));
  if (btn && !btn.disabled) unlocked = true;
})();
