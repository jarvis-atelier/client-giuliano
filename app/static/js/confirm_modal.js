(function () {
  // Reusable confirm modal — replaces native window.confirm().
  // Trigger pattern (preferred — declarative):
  //   - On a form: <form data-confirm="Are you sure?"> intercepts submit.
  //   - On a button inside a form: <button data-confirm="..."> intercepts click.
  //
  // Programmatic API:
  //   window.appConfirm("Message", function onConfirm() { ... });

  function ensureModal() {
    var modal = document.getElementById('app-confirm-modal');
    if (!modal) return null;
    return modal;
  }

  function openModal(message, onConfirm) {
    var modal = ensureModal();
    if (!modal) {
      // Fallback if the partial wasn't included on the page.
      if (window.confirm(message || '¿Confirmar?')) onConfirm();
      return;
    }
    var body = modal.querySelector('#app-confirm-body');
    if (body) body.textContent = message || '¿Confirmar la acción?';

    var okBtn = modal.querySelector('[data-confirm-ok]');
    var cancelBtn = modal.querySelector('[data-confirm-cancel]');

    function cleanup() {
      okBtn.removeEventListener('click', okHandler);
      cancelBtn.removeEventListener('click', cancelHandler);
      modal.removeEventListener('cancel', cancelHandler);
    }

    function okHandler() {
      cleanup();
      try { modal.close('confirm'); } catch (_) {}
      onConfirm();
    }
    function cancelHandler(e) {
      cleanup();
      try { modal.close('cancel'); } catch (_) {}
    }

    okBtn.addEventListener('click', okHandler);
    cancelBtn.addEventListener('click', cancelHandler);
    modal.addEventListener('cancel', cancelHandler);

    if (typeof modal.showModal === 'function') {
      try { modal.showModal(); } catch (_) {
        // Already-open dialog → ignore.
      }
    } else {
      // <dialog> not supported — fall back to native confirm.
      cleanup();
      if (window.confirm(message)) onConfirm();
    }
  }

  window.appConfirm = openModal;

  // Declarative wiring — intercept clicks on [data-confirm] inside forms.
  document.addEventListener('click', function (e) {
    var btn = e.target.closest('[data-confirm]');
    if (!btn) return;
    if (btn.dataset.confirmed === '1') return; // already confirmed, let it through
    var form = btn.form || btn.closest('form');
    if (!form) return;
    e.preventDefault();
    var msg = btn.getAttribute('data-confirm') || '¿Confirmar la acción?';
    openModal(msg, function () {
      btn.dataset.confirmed = '1';
      // If the button has a name/value, replicate via hidden input so the
      // server still sees it after re-submit.
      if (btn.name && btn.value) {
        var hidden = document.createElement('input');
        hidden.type = 'hidden';
        hidden.name = btn.name;
        hidden.value = btn.value;
        form.appendChild(hidden);
      }
      form.requestSubmit ? form.requestSubmit() : form.submit();
    });
  });

  // Forms with data-confirm on the form itself (rather than the submit button).
  document.addEventListener('submit', function (e) {
    var form = e.target;
    if (!form || form.tagName !== 'FORM') return;
    var msg = form.getAttribute('data-confirm');
    if (!msg) return;
    if (form.dataset.confirmed === '1') return;
    e.preventDefault();
    openModal(msg, function () {
      form.dataset.confirmed = '1';
      form.requestSubmit ? form.requestSubmit() : form.submit();
    });
  });
})();
