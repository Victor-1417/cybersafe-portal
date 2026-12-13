// Shared UI: flash auto-hide, mobile menu, show/hide password, password strength
(function () {
  document.querySelectorAll('.flash').forEach(function (el) {
    setTimeout(function () { el.style.transition = 'opacity .4s'; el.style.opacity = '0'; }, 4500);
    setTimeout(function () { el.remove(); }, 5000);
  });

  // The menu hides the sidebar on small screens only once this script runs
  document.documentElement.classList.add('js-menu');
  var btn = document.getElementById('menuBtn'), side = document.getElementById('side');
  if (btn && side) {
    btn.addEventListener('click', function () {
      var open = side.classList.toggle('open');
      btn.setAttribute('aria-expanded', open);
      btn.textContent = open ? 'Close' : 'Menu';
    });
  }

  document.querySelectorAll('[data-show]').forEach(function (b) {
    b.addEventListener('click', function () {
      var input = document.getElementById(b.dataset.show);
      var hidden = input.type === 'password';
      input.type = hidden ? 'text' : 'password';
      b.textContent = hidden ? 'Hide' : 'Show';
      b.setAttribute('aria-label', hidden ? 'Hide password' : 'Show password');
    });
  });

  var pw = document.querySelector('[data-strength]');
  if (pw) {
    var bar = document.getElementById('pwBar'), txt = document.getElementById('pwTxt');
    var update = function () {
      var v = pw.value, s = 0;
      if (v.length >= 8) s++;
      if (v.length >= 12) s++;
      if (/[A-Za-z]/.test(v) && /\d/.test(v)) s++;
      if (/[^A-Za-z0-9]/.test(v) || v.length >= 16) s++;
      if (/^(password|qwerty|12345)/i.test(v)) s = Math.min(s, 1);
      var labels = ['Too short', 'Weak', 'Fair', 'Good', 'Strong'];
      var colors = ['#e23b3b', '#e23b3b', '#e0a800', '#15a35f', '#15a35f'];
      bar.style.width = (v ? Math.max(8, s * 25) : 0) + '%';
      bar.style.background = colors[s];
      txt.textContent = v ? labels[s] : 'At least 8 characters with a letter and a number. A long passphrase is best.';
    };
    pw.addEventListener('input', update);
    update();
  }

  // Full names on hover, for labels shortened with "…" in a narrow sidebar
  document.querySelectorAll('.side nav a').forEach(function (a) { a.title = a.textContent.trim(); });

  // Resizable sidebar (learners and admin). Width is remembered on this device.
  var handle = document.getElementById('sideResize');
  if (handle) {
    var MIN = 224, MAX = 420, DEF = 240, root = document.documentElement;
    var current = function () {
      return parseInt(getComputedStyle(root).getPropertyValue('--side-w'), 10) || DEF;
    };
    var setW = function (w, save) {
      w = Math.max(MIN, Math.min(MAX, Math.round(w)));
      root.style.setProperty('--side-w', w + 'px');
      handle.setAttribute('aria-valuenow', w);
      if (save) { try { localStorage.setItem('sideW', w); } catch (e) {} }
    };
    handle.setAttribute('aria-valuenow', current());
    handle.addEventListener('pointerdown', function (e) {
      e.preventDefault();
      handle.setPointerCapture(e.pointerId);
      handle.classList.add('drag'); root.classList.add('resizing');
      var left = handle.parentElement.getBoundingClientRect().left;
      var move = function (ev) { setW(ev.clientX - left, false); };
      var up = function () {
        handle.classList.remove('drag'); root.classList.remove('resizing');
        handle.removeEventListener('pointermove', move);
        handle.removeEventListener('pointerup', up);
        handle.removeEventListener('pointercancel', up);
        setW(current(), true);
      };
      handle.addEventListener('pointermove', move);
      handle.addEventListener('pointerup', up);
      handle.addEventListener('pointercancel', up);
    });
    handle.addEventListener('dblclick', function () { setW(DEF, true); });
    handle.addEventListener('keydown', function (e) {
      var step = e.shiftKey ? 40 : 16, w = current();
      if (e.key === 'ArrowLeft') setW(w - step, true);
      else if (e.key === 'ArrowRight') setW(w + step, true);
      else if (e.key === 'Home') setW(MIN, true);
      else if (e.key === 'End') setW(MAX, true);
      else if (e.key === 'Enter') setW(DEF, true);
      else return;
      e.preventDefault();
    });
  }
})();
