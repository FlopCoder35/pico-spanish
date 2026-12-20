"use strict";
const root = document.querySelector("#root");
const dialog = document.querySelector("#dialog");
const $ = (selector) => document.querySelector(selector);
const esc = (s) =>
  String(s).replace(
    /[&<>"']/g,
    (c) =>
      ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[
        c
      ],
  );
const icon = (name, size = 20) =>
  `<svg aria-hidden="true" class="icon" width="${size}" height="${size}"><use href="#i-${name}"/></svg>`;
const brand = `<span class="brand"><img src="/static/pico.svg" alt="">Pico</span>`;
const bird = `<img class="bird" src="/static/study.webp" alt="">`;
const flag = '<span class="flag" aria-hidden="true"></span>';
const audioBtn = (text) =>
  `<button type="button" class="speak" aria-label="Listen in Spanish" data-say="${esc(text)}">${icon("volume-2")}</button>`;
const goals = [10, 20, 30, 50];
const tabs = [
  ["learn", "book-open", "Learn"],
  ["review", "rotate-ccw", "Review"],
  ["coach", "sparkles", "AI Coach"],
  ["progress", "chart-no-axes-column", "Progress"],
];
const localZone = Intl.DateTimeFormat().resolvedOptions().timeZone || "UTC";
const fmtDay = (day) =>
  new Date(day + "T12:00:00").toLocaleDateString("en", {
    month: "short",
    day: "numeric",
  });
const lessonList = () => state.units.flatMap((u) => u.lessons);
const countDone = () => lessonList().filter((l) => l.done).length;
const active = () => lessonList().find((l) => l.open && !l.done);
function auth(register) {
  return `<main class="landing">
<section class="intro">
${brand}
<div class="copy"><span class="label">${flag} Spanish for beginners</span>
<h1>Say <em>hola</em> to<br>your next adventure.</h1>
<p>Practise real conversations in five questions a day.</p></div>
</section>
<section class="access">
<div class="smallbrand">${brand}</div>
<form id="auth">
<h2>${register ? "Create your account" : "Welcome back!"}</h2>
<p>${register ? "Let’s get your Spanish lessons set up." : "Sign in to continue learning Spanish."}</p>
${register ? '<label>First name<input name="name" autocomplete="given-name" maxlength="24" placeholder="Your name" required></label>' : ""}
<label>Username<input name="username" autocomplete="username" autocapitalize="none" maxlength="24" minlength="3" placeholder="${register ? "Choose a username" : "Enter your username"}" required></label>
<label>Password<span class="password"><input name="password" type="password" autocomplete="${register ? "new-password" : "current-password"}" placeholder="${register ? "At least 8 characters" : "Enter your password"}" required minlength="8" maxlength="128"><button data-action="reveal" type="button" aria-label="Show password">${icon("eye")}</button></span></label>
<p class="form-error" role="alert"></p>
<button class="primary wide" type="submit">${register ? "Create account" : "Sign in"} ${icon("arrow-right")}</button>
<div class="divider">or</div>
<button class="outline wide" type="button" data-action="demo">${icon("circle-play")} Try the demo</button>
<p class="switch">${register ? "Have an account?" : "New to Pico?"} <button type="button" data-action="switch">${register ? "Sign in" : "Create account"}</button></p>
</form></section></main>`;
}
function preferences(first = false) {
  const zones = [
    ...new Set([
      localZone,
      state.zone,
      "UTC",
      ...(Intl.supportedValuesOf?.("timeZone") || []),
    ]),
  ];
  return `<form id="prefs">
 <h2 id="dialog-title">${first ? "What’s your daily goal?" : "Learning settings"}</h2>
 <p>${first ? "One lesson has five questions. Each correct answer earns 5 XP." : "Pick a target you can come back to every day."}</p>
 <fieldset><legend>Daily XP</legend><div class="goals">${goals.map((n, i) => `<label><input type="radio" name="goal" value="${n}" ${n === state.goal ? "checked" : ""}><span><b>${n} XP</b>${["Light", "Steady", "Focused", "Intense"][i]}</span></label>`).join("")}</div></fieldset>
 <label>Time zone<select name="zone">${zones.map((z) => `<option ${state.zone === z ? "selected" : ""}>${esc(z)}</option>`).join("")}</select></label>
 <p class="hint">Your day resets at midnight in this time zone.</p>
 <button class="primary wide">${first ? "Start learning" : "Save changes"} ${icon("arrow-right")}</button></form>`;
}
function onboarding(goal) {
  return `<main class="setup"><div class="setuphead">${brand}<button data-action="logout">Sign out</button></div><section class="panel">
${goal ? `<button data-action="language" class="back">${icon("arrow-left", 16)} Spanish</button>${preferences(true)}` : `${bird}<h1>Hi, ${esc(state.name)}!</h1><p>Which language would you like to learn?</p><button class="language" data-action="goal">${flag}<span><b>Spanish</b>For English speakers · Beginner</span>${icon("chevron-right")}</button>`}</section></main>`;
}
function stats() {
  return `<div class="stats"><span class="orange" title="Day streak">${icon("flame", 23)} ${state.streak}<span class="sr"> day streak</span></span><span class="red" title="Hearts remaining">${icon("heart", 22)} ${state.hearts}<span class="sr"> hearts</span></span><span class="gold" title="Total XP">${icon("zap", 22)} ${state.xp} XP</span></div>`;
}
function header() {
  return `<header><div class="shell bar"><a href="#learn" aria-label="Pico home">${brand}</a>
 <nav aria-label="Main">${tabs.map(([id, ic, label]) => `<a href="#${id}" ${page === id ? 'aria-current="page"' : ""}>${icon(ic)}${label}${id === "review" && state.due.length ? `<span class="count">${state.due.length}</span>` : ""}</a>`).join("")}</nav>
 ${stats()}<button data-action="account" class="account" aria-label="Account menu" aria-haspopup="dialog"><span>${esc([...state.name][0].toUpperCase())}</span>${icon("chevron-down", 16)}</button>
 </div></header>`;
}
function daily() {
  const percent = Math.min(100, Math.round((state.daily / state.goal) * 100));
  return `<section class="panel daily"><div class="row"><h2>Daily goal</h2><button class="quiet" data-action="settings" aria-label="Edit daily goal">${icon("pencil", 17)}</button></div>
 <div class="goal-row"><div class="ring" style="--p:${percent}%"><span>${icon(percent === 100 ? "check" : "zap", 32)}</span></div>
 <div><strong>${state.daily} <small>/ ${state.goal} XP</small></strong><p>${percent === 100 ? "Goal reached. ¡Muy bien!" : `${state.goal - state.daily} XP to go today`}</p></div></div>
 <div class="row weektitle"><b>This week</b><span class="fire">${icon("flame", 17)}${state.streak}-day streak</span></div>
 <div class="week">${state.week.map(({ date, xp }, i) => `<span class="${date === state.today ? "today" : ""}" title="${fmtDay(date)} · ${xp} XP">${"MTWTFSS"[i]}<i class="${xp ? "hit" : ""}">${xp ? icon("check", 15) : ""}</i></span>`).join("")}</div></section>`;
}
function guide(index) {
  const { scene, tip, lines } = state.units[index].guide;
  return `<div class="eyebrow">UNIT ${Number(index) + 1} · STUDY GUIDE</div><h2 id="dialog-title">${esc(scene)}</h2>
 ${lines.map(([speaker, es, en]) => `<div class="row dialogue"><div><small>${esc(speaker)}</small><b lang="es">${esc(es)}</b><p>${esc(en)}</p></div>${audioBtn(es)}</div>`).join("")}
 <div class="study-tip">${icon("lightbulb", 18)} ${esc(tip)}</div>`;
}
function unitCard(unit, i) {
  return `<section class="panel unit"><div class="unit-head row"><div><div class="eyebrow">UNIT ${i + 1}</div><h3>${unit.title}</h3></div><button class="outline guide" data-guide="${i}">${icon("notebook-tabs", 17)} Study guide</button></div>
 <div class="track">${unit.lessons
   .map(
     (
       l,
     ) => `<button data-lesson="${l.id}" class="lesson ${l.done ? "done" : l.open ? "next" : "locked"}" ${!l.open ? "disabled" : ""}>
 <span class="node">${icon(l.icon, 23)}</span>
 <span class="desc"><b>${l.title}</b><small>${l.description}</small></span>
 ${l.open ? (l.position ? `<span class="link">Resume · ${l.position}/${l.size}</span>` : l.done ? `<span class="linked">${icon("circle-check")} Completed</span>` : `<span class="link">Start ${icon("arrow-right", 17)}</span>`) : icon("lock-keyhole", 19)}
 </button>`,
   )
   .join("")}</div></section>`;
}
function learn() {
  const lesson = active();
  const completed = countDone();
  return `<main class="shell layout"><div class="path">
 <section class="banner">
 <span class="label">${flag} Spanish <i></i> A1 Beginner</span>
 <h1>¡Hola, ${esc(state.name)}!</h1>
 <p>${lesson ? `Up next · <b>${lesson.title}</b>` : "You finished the course. ¡Enhorabuena!"}</p>
 <button class="primary" ${lesson ? `data-lesson="${lesson.id}"` : 'data-page="review"'}>${!lesson ? "Review mistakes" : lesson.position ? "Resume lesson" : completed ? "Continue learning" : "Start first lesson"} ${icon("arrow-right")}</button>
 </section>
 <button class="mobile-goal" data-action="settings">${icon("target", 18)}Daily goal <progress aria-label="Today's XP" value="${Math.min(state.goal, state.daily)}" max="${state.goal}"></progress>${state.daily}/${state.goal} XP ${icon("pencil", 14)}</button>
 <div class="row path-title"><h2>Learning path</h2><span>${completed} / ${lessonList().length} lessons</span></div>
 ${state.units.map(unitCard).join("")}</div>
 <aside>${daily()}
 <section class="panel coach-card"><div class="eyebrow">${icon("sparkles", 16)} AI COACH</div><h3>How do I say it?</h3><p>Describe a situation. Find the Spanish words for it.</p><button class="text-btn" data-page="coach">Ask Pico ${icon("arrow-right", 17)}</button>${bird}</section>
 <section class="panel review-card"><div class="row"><h3>Review queue</h3>${icon("layers")}</div>
 <p>${state.due.length ? `${state.due.length} ${state.due.length === 1 ? "phrase is" : "phrases are"} ready to practise.` : "You’re all caught up for now."}</p>
 <button class="text-btn" data-page="review">View review ${icon("arrow-right", 17)}</button></section>
 </aside></main>`;
}
function review() {
  const n = state.due.length;
  return `<main class="shell layout"><div>
 <div class="page-title"><h1>Review</h1><p>Revisit tricky phrases and earn back hearts.</p></div>
 <section class="panel review-main">
 <div class="row"><h2>${n ? `${n} ${n === 1 ? "phrase" : "phrases"} due` : "All caught up!"}</h2>${icon("rotate-ccw", 26)}</div>
 ${state.due.map((d) => `<div class="row due"><b>${esc(d.prompt)}</b><small>${d.stage ? "Spaced review" : "Mistake"}</small></div>`).join("")}
 ${n ? `<button class="primary" data-lesson="review">Practise now ${icon("arrow-right")}</button>` : `<p>New mistakes from lessons will appear here.</p><button class="primary" data-page="learn">Back to lessons ${icon("arrow-right")}</button>`}</section>
 <section class="panel info"><h3>How review works</h3><p>Each correct review earns 2 XP and restores a heart, up to five. Mistakes here cost no hearts. Correct answers come back after 1, 3 and 7 days, then graduate.</p><p><b>${state.scheduled.length} scheduled</b> ${state.scheduled.length ? "· Next review on " + fmtDay(state.scheduled[0]) : ""}</p></section></div><aside>${daily()}</aside></main>`;
}
function coach() {
  const examples = [
    "Order coffee with milk",
    "Find a train station",
    "Meet a new classmate",
    "Ask for the bill",
  ];
  return `<main class="solo"><section class="panel coach-page">
 ${bird}<div class="eyebrow">${icon("sparkles", 18)} AI COACH</div><h1>How do I say it?</h1>
 <p>Describe a situation in English. Pico finds the closest phrases from your Spanish phrasebook.</p>
 <form id="query"><label class="sr" for="search">Situation in English</label><input id="search" name="query" placeholder="I want to order a coffee…" maxlength="180" required><button class="primary" aria-label="Find phrases">${icon("arrow-right")}</button></form>
 <div class="chips">${examples.map((q) => `<button data-query="${q}">${q}</button>`).join("")}</div>
 </section><div id="matches" aria-live="polite"></div></main>`;
}
function matches({ source, results }) {
  return `<div class="row path-title"><h2>${results.length ? "Suggested phrases" : "No close match"}</h2><span>${esc(source)}</span></div>${results.map((r) => `<section class="panel phrase"><div class="row"><h3 lang="es">${esc(r.es)}</h3>${audioBtn(r.es)}</div><p>${esc(r.en)}</p><div class="hint">${icon("lightbulb", 17)}${esc(r.note)}</div></section>`).join("") || "<p>Try a greeting, a café order or a question about travel.</p>"}`;
}
function progress() {
  const all = lessonList().length;
  return `<main class="shell layout"><div><div class="page-title"><h1>Your progress</h1><p>${flag} Spanish · A1 Beginner</p></div>
 <section class="panel summary"><h2>${countDone()} of ${all} lessons complete</h2><progress value="${countDone()}" max="${all}" aria-label="Course progress"></progress>${stats()}</section>
 <section class="panel info"><h2>Recent practice</h2>
 ${state.recent.map((r) => `<div class="row due"><div><b>${esc(r.title)}</b><p>${fmtDay(r.date)} · ${r.score}/${r.size} correct</p></div><b>+${r.xp} XP</b></div>`).join("") || "<p>Complete a lesson to see your results.</p>"}</section></div>
 <aside>${daily()}<section class="panel info"><h3>Keeping your streak</h3><p>Earn XP each day to keep your streak alive. Hearts refill at local midnight in ${esc(state.zone)}.</p></section></aside></main>`;
}
