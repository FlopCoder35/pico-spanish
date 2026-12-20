"use strict";
let state = {},
  page = "learn",
  register = false,
  busy = false,
  toastTimer;
function notify(message) {
  const toast = $("#toast");
  clearTimeout(toastTimer);
  toast.textContent = message;
  toast.hidden = false;
  toastTimer = setTimeout(() => (toast.hidden = true), 4200);
}
async function api(route, data) {
  const token = document.cookie
    .split("; ")
    .find((s) => s.startsWith("csrftoken="))
    ?.split("=")[1];
  const response = await fetch(
    "/api/" + route + "/",
    data
      ? {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            "X-CSRFToken": token || "",
          },
          body: JSON.stringify(data),
        }
      : { cache: "no-store" },
  );
  const obj = await response
    .json()
    .catch(() => ({ error: "Please refresh the page and try again." }));
  if (response.status === 401) {
    state = {};
    render();
  }
  if (!response.ok || obj.error) throw Error(obj.error || "Please try again.");
  return obj;
}
async function refresh() {
  state = await api("session");
}
async function task(fn) {
  if (busy) return;
  busy = true;
  document.body.setAttribute("aria-busy", "true");
  try {
    await fn();
  } catch (err) {
    const message =
      err instanceof TypeError
        ? "Check your connection and try again."
        : err.message;
    if ($(".form-error")) $(".form-error").textContent = message;
    else notify(message);
  } finally {
    busy = false;
    document.body.removeAttribute("aria-busy");
    if (navigationPending) {
      navigationPending = false;
      navigate();
    }
  }
}
function render() {
  dialog.close();
  run = feedback = null;
  page = location.hash.slice(1);
  if (!tabs.some(([id]) => id === page)) page = "learn";
  if (!state.name) root.innerHTML = auth(register);
  else if (!state.language) root.innerHTML = onboarding(false);
  else root.innerHTML = header() + { learn, review, progress, coach }[page]();
  window.scrollTo(0, 0);
}
function go(to) {
  if (location.hash === "#" + to) render();
  else location.hash = to;
}
function modal(content) {
  dialog.innerHTML = `<button data-action="close" class="close quiet" aria-label="Close">${icon("x")}</button>${content}`;
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
}
function speak(text) {
  if (!window.speechSynthesis || !window.SpeechSynthesisUtterance)
    return notify("Speech playback requires a compatible browser.");
  speechSynthesis.cancel();
  const speech = new SpeechSynthesisUtterance(text);
  speech.lang = "es-ES";
  speech.rate = 0.85;
  const voice = speechSynthesis
    .getVoices()
    .find((v) => v.lang.startsWith("es"));
  if (voice) speech.voice = voice;
  speech.onerror = (e) => {
    if (!["canceled", "interrupted"].includes(e.error))
      notify("Audio unavailable. Enable a Spanish voice on this device.");
  };
  speechSynthesis.speak(speech);
}
async function login(data, signup = register) {
  state = await api(signup ? "signup" : "login", { ...data, zone: localZone });
  register = false;
  go("learn");
}
async function search(query) {
  $("#matches").innerHTML = "<p>Finding phrases…</p>";
  try {
    const result = await api("coach", { query });
    if ($("#matches")) $("#matches").innerHTML = matches(result);
  } catch (e) {
    if ($("#matches")) $("#matches").innerHTML = "";
    throw e;
  }
}
const actions = {
  switch: () => {
    register = !register;
    render();
  },
  demo: () => login({ username: "demo", password: "HolaPico!" }, false),
  reveal: () => {
    const input = $("input[name=password]");
    const visible = input.type === "text";
    input.type = visible ? "password" : "text";
    const btn = $("[data-action=reveal]");
    btn.innerHTML = icon(visible ? "eye" : "eye-off");
    btn.setAttribute("aria-label", visible ? "Show password" : "Hide password");
  },
  account: () =>
    modal(`<h2 id="dialog-title">${esc(state.name)}</h2><p>${state.demo ? "Demo session · Progress resets on next login." : "Spanish · A1 Beginner"}</p>
 <button class="outline wide" data-action="settings">${icon("settings")} Learning settings</button>
 <button class="wide text-btn" data-action="logout">${icon("log-out")} Sign out</button>`),
  settings: () => modal(preferences()),
  close: () => dialog.close(),
  logout: async () => {
    state = await api("logout", {});
    go("learn");
  },
  language: () => (root.innerHTML = onboarding(false)),
  goal: () => (root.innerHTML = onboarding(true)),
  exit: async () => {
    await refresh();
    render();
  },
  why: explain,
};
document.addEventListener("click", (e) => {
  const btn = e.target.closest("button");
  if (e.target === dialog) {
    const rect = dialog.getBoundingClientRect();
    if (
      e.clientX < rect.left ||
      e.clientX > rect.right ||
      e.clientY < rect.top ||
      e.clientY > rect.bottom
    )
      dialog.close();
  }
  if (
    !btn ||
    btn.disabled ||
    (btn.type === "submit" &&
      btn.closest("form") &&
      !Object.keys(btn.dataset).length)
  )
    return;
  e.preventDefault();
  if (busy) return;
  const d = btn.dataset;
  task(async () => {
    if (d.say) return speak(d.say);
    if (d.guide !== undefined) return modal(guide(d.guide));
    if (d.action) return actions[d.action]();
    if (d.page) return go(d.page);
    if (d.lesson) return begin(d.lesson);
    if (d.query) {
      $("#search").value = d.query;
      return search(d.query);
    }
    if (!run || feedback) return;
    if (d.pick !== undefined) {
      if (run.question.kind === "build") picked.push(Number(d.pick));
      else picked = [Number(d.pick)];
    } else if (d.remove !== undefined) picked.splice(Number(d.remove), 1);
    else if (d.letter) {
      const box = $("#typed");
      box.setRangeText(d.letter, box.selectionStart, box.selectionEnd, "end");
      box.focus();
      box.dispatchEvent(new Event("input", { bubbles: true }));
      return;
    } else return;
    drawAnswers();
    if (d.pick !== undefined && run.question.kind !== "build")
      $("#submit").focus({ preventScroll: true });
  });
});
document.addEventListener("submit", (e) => {
  e.preventDefault();
  const data = Object.fromEntries(new FormData(e.target));
  task(async () => {
    switch (e.target.id) {
      case "auth":
        return login(data);
      case "prefs":
        state = await api("profile", {
          language: "es",
          goal: Number(data.goal),
          zone: data.zone,
        });
        render();
        return;
      case "query":
        return search(data.query);
      case "exercise":
        return submitQuiz();
    }
  });
});
document.addEventListener("input", (e) => {
  if (e.target.id === "typed") {
    picked = [e.target.value];
    $("#submit").disabled = !answerText().trim();
  }
});
document.addEventListener("keydown", (e) => {
  if (!run || busy || dialog.open || e.altKey || e.ctrlKey || e.metaKey) return;
  if (e.key === "Enter" && e.target.tagName !== "BUTTON") {
    e.preventDefault();
    if (!$("#submit").disabled) $("#exercise").requestSubmit();
  } else if (
    !feedback &&
    /^[1-6]$/.test(e.key) &&
    run.question.kind !== "type"
  ) {
    $(`[data-pick="${Number(e.key) - 1}"]`)?.click();
  }
});
// Recheck the local calendar when a tab stays open overnight. Do not interrupt
// an exercise, an open dialog, or a phrase being typed in the coach.
function checkLocalDay() {
  if (busy || !state.language || document.hidden || dialog.open || !$(".daily"))
    return;
  const parts = new Intl.DateTimeFormat("en", {
    timeZone: state.zone,
    year: "numeric",
    month: "2-digit",
    day: "2-digit",
  }).formatToParts(new Date());
  const fields = Object.fromEntries(
    parts.map(({ type, value }) => [type, value]),
  );
  if (`${fields.year}-${fields.month}-${fields.day}` !== state.today) {
    task(async () => {
      const y = window.scrollY;
      await refresh();
      render();
      window.scrollTo(0, y);
    });
  }
}
document.addEventListener("visibilitychange", checkLocalDay);
window.setInterval(checkLocalDay, 30000);

// A navigation click can arrive while a request is pending. Apply the latest
// hash once the request settles, including when the user pressed Back.
let navigationPending = false;
function navigate() {
  if (busy) {
    navigationPending = true;
    return;
  }
  task(async () => {
    if (state.name) await refresh();
    render();
  });
}
window.addEventListener("hashchange", navigate);
window.addEventListener("pageshow", (event) => {
  if (event.persisted) location.reload();
});
task(async () => {
  try {
    await refresh();
    render();
  } catch (e) {
    root.innerHTML =
      '<main class="loading"><p>Couldn’t load your session.</p><a href="/">Try again</a></main>';
    throw e;
  }
});
