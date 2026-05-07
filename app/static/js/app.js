(function () {
  // ===========================================================
  // Theme toggle — persists to localStorage, toggles data-theme on <html>.
  // ===========================================================
  function currentTheme() {
    var t = document.documentElement.getAttribute('data-theme');
    if (t === 'dark' || t === 'light') return t;
    var prefersDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
    return prefersDark ? 'dark' : 'light';
  }

  function applyThemeIcon() {
    var t = currentTheme();
    document.querySelectorAll('.theme-toggle__icon--light').forEach(function (el) {
      el.style.display = (t === 'dark') ? 'inline-flex' : 'none';
    });
    document.querySelectorAll('.theme-toggle__icon--dark').forEach(function (el) {
      el.style.display = (t === 'light') ? 'inline-flex' : 'none';
    });
  }

  function toggleTheme() {
    var next = currentTheme() === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem('theme', next); } catch (_) {}
    applyThemeIcon();
  }

  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-action="theme-toggle"]');
    if (btn) toggleTheme();
  });
  applyThemeIcon();

  // React to system theme change when no explicit user preference set.
  if (window.matchMedia) {
    var mq = window.matchMedia('(prefers-color-scheme: dark)');
    mq.addEventListener && mq.addEventListener('change', function () {
      try {
        if (!localStorage.getItem('theme')) applyThemeIcon();
      } catch (_) {}
    });
  }

  // ===========================================================
  // htmx — wire CSRF token from a meta tag if present.
  // ===========================================================
  document.addEventListener('htmx:configRequest', function (evt) {
    var meta = document.querySelector('meta[name="csrf-token"]');
    if (meta) {
      evt.detail.headers['X-CSRFToken'] = meta.getAttribute('content');
    }
  });

  // ===========================================================
  // Auto-dismiss flashes after 4s.
  // ===========================================================
  setTimeout(function () {
    document.querySelectorAll('.flash').forEach(function (n) {
      n.style.transition = 'opacity 240ms ease, transform 240ms ease';
      n.style.opacity = '0';
      n.style.transform = 'translateY(8px)';
      setTimeout(function () { n.remove(); }, 280);
    });
  }, 4000);

  // ===========================================================
  // Admin drawer (mobile sidebar).
  // ===========================================================
  document.addEventListener('click', function (e) {
    var openBtn = e.target.closest('[data-action="admin-drawer-open"]');
    if (openBtn) {
      var sb = document.getElementById('admin-sidebar');
      if (sb) sb.classList.add('is-open');
      var scrim = document.querySelector('.admin-sidebar__scrim');
      if (scrim) scrim.hidden = false;
    }
    var closeBtn = e.target.closest('[data-action="admin-drawer-close"]');
    if (closeBtn) {
      var sb2 = document.getElementById('admin-sidebar');
      if (sb2) sb2.classList.remove('is-open');
      var scrim2 = document.querySelector('.admin-sidebar__scrim');
      if (scrim2) scrim2.hidden = true;
    }
  });
})();
