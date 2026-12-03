/* Clinic Queue - small page helpers (no libraries needed) */
(function () {
  "use strict";

  /* ---------- 1. Verification before every update / delete ----------
     Any <form data-verify="message"> asks for the user's password in a pop-up.
     The password is sent as "verify_password" and checked again on the server. */
  const dialog = document.getElementById("verify-dialog");
  let pendingForm = null;

  function openVerify(form) {
    pendingForm = form;
    document.getElementById("verify-msg").textContent = form.dataset.verify || "Enter your password to save this change.";
    dialog.classList.toggle("danger", form.dataset.verifyDanger === "1");
    const ok = document.getElementById("verify-ok");
    ok.className = "btn " + (form.dataset.verifyDanger === "1" ? "btn-danger-solid" : "btn-primary");
    document.getElementById("verify-error").textContent = "";
    const pw = document.getElementById("verify-password");
    pw.value = "";
    dialog.showModal();
    pw.focus();
  }

  document.addEventListener("submit", function (e) {
    const form = e.target;
    if (!form.matches || !form.matches("form[data-verify]")) return;
    if (form.dataset.verified === "1") return;          // already confirmed: let it submit
    e.preventDefault();
    if (typeof form.reportValidity === "function" && !form.reportValidity()) return;
    openVerify(form);
  }, true);

  if (dialog) {
    document.getElementById("verify-cancel").addEventListener("click", function () {
      pendingForm = null;
      dialog.close();
    });
    document.getElementById("verify-form").addEventListener("submit", function (e) {
      e.preventDefault();
      const pw = document.getElementById("verify-password").value;
      if (!pw) {
        document.getElementById("verify-error").textContent = "Please enter your password.";
        return;
      }
      if (!pendingForm) { dialog.close(); return; }
      let hidden = pendingForm.querySelector('input[name="verify_password"]');
      if (!hidden) {
        hidden = document.createElement("input");
        hidden.type = "hidden";
        hidden.name = "verify_password";
        pendingForm.appendChild(hidden);
      }
      hidden.value = pw;
      pendingForm.dataset.verified = "1";
      dialog.close();
      pendingForm.submit();
    });
  }

  /* ---------- 2. Show / hide password ---------- */
  document.addEventListener("click", function (e) {
    const btn = e.target.closest("[data-toggle-pw]");
    if (!btn) return;
    const input = document.getElementById(btn.dataset.togglePw);
    if (input) input.type = input.type === "password" ? "text" : "password";
  });

  /* ---------- 3. Live password rules checklist ---------- */
  const RULES = {
    length: function (p) { return p.length >= 8; },
    upper: function (p) { return /[A-Z]/.test(p); },
    lower: function (p) { return /[a-z]/.test(p); },
    number: function (p) { return /[0-9]/.test(p); },
  };
  document.querySelectorAll("[data-pw-rules]").forEach(function (list) {
    const input = document.getElementById(list.dataset.pwRules);
    const confirm = list.dataset.pwConfirm ? document.getElementById(list.dataset.pwConfirm) : null;
    const meter = list.parentElement.querySelector(".pw-meter span");
    const matchMsg = list.parentElement.querySelector(".match-msg");
    function update() {
      const p = input.value;
      let passed = 0;
      list.querySelectorAll("li[data-rule]").forEach(function (li) {
        const ok = RULES[li.dataset.rule](p);
        li.classList.toggle("ok", ok);
        if (ok) passed++;
      });
      if (meter) {
        const pct = (passed / 4) * 100;
        meter.style.width = pct + "%";
        meter.style.background = passed <= 1 ? "#b42318" : passed <= 3 ? "#d97706" : "#16a34a";
      }
      if (confirm && matchMsg) {
        if (!confirm.value) { matchMsg.textContent = ""; matchMsg.className = "match-msg"; }
        else if (confirm.value === p) { matchMsg.textContent = "✓ Passwords match"; matchMsg.className = "match-msg ok"; }
        else { matchMsg.textContent = "✗ Passwords do not match"; matchMsg.className = "match-msg bad"; }
      }
    }
    input.addEventListener("input", update);
    if (confirm) confirm.addEventListener("input", update);
    update();
  });

  /* ---------- 4. Photo preview before upload ---------- */
  document.querySelectorAll("input[type=file][data-preview]").forEach(function (input) {
    input.addEventListener("change", function () {
      const img = document.getElementById(input.dataset.preview);
      const file = input.files && input.files[0];
      if (!img || !file) return;
      img.src = URL.createObjectURL(file);
      img.hidden = false;
      const fallback = document.getElementById(input.dataset.preview + "-fallback");
      if (fallback) fallback.hidden = true;
    });
  });

  /* ---------- 5. Close mobile menu when a link is chosen ---------- */
  document.querySelectorAll(".nav a").forEach(function (a) {
    a.addEventListener("click", function () { document.body.classList.remove("nav-open"); });
  });
})();
