// Shared UI: flash auto-hide, mobile menu, show/hide password, password strength
(function () {
  document.querySelectorAll('.flash').forEach(function (el) {
    setTimeout(function () { el.style.transition = 'opacity .4s'; el.style.opacity = '0'; }, 4500);
    setTimeout(function () { el.remove(); }, 5000);
  });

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
})();
