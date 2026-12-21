"use strict";
const find = selector => document.querySelector(selector);
const all = selector => Array.from(document.querySelectorAll(selector));

function switches(selector, activate) {
  const buttons = all(selector);
  buttons.forEach((button, index) => {
    button.addEventListener("click", () => {
      for (const b of buttons) b.setAttribute("aria-pressed", String(b === button));
      activate(index, button);
    });
    button.addEventListener("keydown", event => {
      if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
      event.preventDefault();
      const delta = event.key === "ArrowRight" ? 1 : -1;
      const next = buttons[(index + buttons.length + delta) % buttons.length];
      next.focus();
      next.click();
    });
  });
}
switches("[data-mode]", selected => {
  all(".screens figure").forEach((panel, i) => panel.setAttribute("aria-hidden", String(i !== selected)));
});
switches("[data-output]", selected => {
  all(".exhibit figure").forEach((panel, i) => panel.hidden = i !== selected);
});

const labels = find("#pricing").dataset;
const money = cents => labels.currency + (cents / 100).toFixed(cents % 100 ? 2 : 0);
switches("[data-cycle]", (_, button) => {
  const annual = button.dataset.cycle === "year";
  const factor = annual ? 100 - Number(find("#pricing").dataset.discount) : 100;
  for (const rate of all("[data-price]")) {
    const cents = Number(rate.dataset.price) * factor;
    rate.textContent = money(cents);
    rate.nextElementSibling.textContent = annual ? labels.annual.replace("{total}", () => money(12 * cents)) : labels.monthly;
  }
});

const dialog = find("dialog");
const form = find("form");
const ready = find("#ready");
const save = find("#save");
const email = find("#email");
const org = find("#org");
const issue = find("#issue");

function resetFeedback() {
  issue.textContent = "";
  for (const control of [email, org]) control.removeAttribute("aria-invalid");
}
function edit() {
  if (save.href) URL.revokeObjectURL(save.href);
  save.removeAttribute("href");
  if (find("#send")) find("#send").removeAttribute("href");
  ready.hidden = true;
  form.hidden = false;
  resetFeedback();
  email.focus({preventScroll:true});
}
for (const open of all("[data-request]")) {
  open.addEventListener("click", () => {
    find("#plan").selectedIndex = Number(open.dataset.request);
    dialog.showModal();
    edit();
  });
}
find("#dismiss").onclick = () => dialog.close();
dialog.addEventListener("click", event => {
  if (event.target === dialog && event.clientX < dialog.getBoundingClientRect().left) dialog.close();
});
dialog.addEventListener("close", () => {
  form.reset();
  edit();
});
find("#edit").onclick = edit;
form.addEventListener("input", resetFeedback);
form.addEventListener("submit", event => {
  event.preventDefault();
  const emailOK = email.validity.valid && /@[^@]+\.[^@.]+$/.test(email.value);
  const orgOK = org.value.trim().length > 0;
  if (!emailOK || !orgOK) {
    issue.textContent = [
      emailOK ? "" : form.dataset.emailError,
      orgOK ? "" : form.dataset.orgError
    ].join(" ").trim();
    if (!emailOK) email.setAttribute("aria-invalid","true");
    if (!orgOK) org.setAttribute("aria-invalid","true");
    (emailOK ? org : email).focus();
    return;
  }
  const subject = find("#request-title").textContent;
  const message = [subject, org.value.trim(), email.value, find("#plan").value,
    find("[data-cycle][aria-pressed=true]").dataset.cycle === "year" ? form.dataset.year : form.dataset.month].join("\n");
  save.href = URL.createObjectURL(new Blob([message], {type:"text/plain;charset=utf-8"}));
  if (form.dataset.inbox) {
    find("#send").href = "mailto:" + form.dataset.inbox + "?subject=" +
      encodeURIComponent(subject) + "&body=" + encodeURIComponent(message);
  }
  form.hidden = true;
  ready.hidden = false;
  ready.focus();
});
