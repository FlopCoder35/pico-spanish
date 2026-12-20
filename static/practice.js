"use strict";
let run,
  feedback,
  picked = [];
const labels = {
  choice: "Choose the translation",
  blank: "Fill in the blank",
  build: "Build the sentence",
  type: "Write it in Spanish",
};

function exercise() {
  const q = run.question;
  const lesson = lessonList().find((l) => l.id === run.lesson);
  const pos = run.position + Number(Boolean(feedback));
  root.innerHTML = `<main class="practice">
 <div class="quiz-top">
 <button class="quiet" aria-label="Save and exit" data-action="exit">${icon("x", 24)}</button>
 <progress value="${pos}" max="${run.size}" aria-label="Exercise progress"></progress>
 <b>${pos}/${run.size}</b><span class="red" aria-label="Hearts">${icon("heart", 22)} ${feedback?.run.hearts ?? run.hearts}</span>
 </div>
 <form id="exercise">
 <div class="quiz-body">
 <div class="eyebrow">${lesson ? lesson.title : "Mistake review"} · ${run.position + 1} of ${run.size}</div>
 <h1>${labels[q.kind]}</h1>
 <div class="prompt">${bird}<span>${esc(q.prompt)}</span></div>
 <div id="answers"></div>
 </div>
 <div class="quiz-bottom ${feedback ? (feedback.right ? "correct" : "incorrect") : ""}">
 <div class="bottom-content">${feedback ? gradeMessage() : `<span class="muted">${lesson ? "Get 3 of 5 right to pass." : "Correct reviews restore a heart."}</span>`}
 <button type="submit" class="primary" id="submit" disabled>${feedback ? (feedback.run.question ? "Continue" : "See results") : "Check answer"} ${icon("arrow-right", 19)}</button>
 </div></div></form></main>`;
  drawAnswers();
  if (feedback) {
    $("#submit").disabled = false;
    $("#submit").focus({ preventScroll: true });
    $(".quiz-bottom").scrollIntoView({ block: "nearest" });
  } else {
    window.scrollTo(0, 0);
    if (q.kind === "type") $("#typed").focus({ preventScroll: true });
  }
}
function gradeMessage() {
  const { right, solution, earned } = feedback;
  return `<div class="grade" role="status"><div class="grade-title">${icon(right ? "circle-check" : "circle-x", 23)} ${right ? "Correct! +" + earned + " XP" : "Not quite. Added to review."}</div>
 <div class="solution"><span lang="es">${esc(solution)}</span> ${audioBtn(solution)}
 <button type="button" class="why" data-action="why">${icon("lightbulb", 16)} Explain</button></div><div id="tip"></div></div>`;
}
function drawAnswers() {
  const q = run.question;
  const off = feedback ? "disabled" : "";
  const token = (key, used, idx) =>
    `<button type="button" class="token" data-${used ? "remove" : "pick"}="${used ? idx : key}" ${off || (!used && picked.includes(key) ? "disabled" : "")}>${esc(q.options[key])}</button>`;
  if (q.kind === "build") {
    $("#answers").innerHTML =
      `<div class="bank" aria-label="Your answer">${picked.map((key, i) => token(key, true, i)).join("") || "<span>Tap the words in order</span>"}</div><div class="tokens">${q.options.map((_, i) => token(i, false)).join("")}</div>`;
  } else if (q.kind === "type") {
    $("#answers").innerHTML =
      `<label for="typed" class="sr">Your answer in Spanish</label><input id="typed" lang="es" autocomplete="off" autocapitalize="off" spellcheck="false" value="${esc(picked[0] || "")}" placeholder="Type in Spanish…" maxlength="160" ${off}>
  <div class="accents">${[..."áéíóúñü"].map((c) => `<button type="button" data-letter="${c}" ${off}>${c}</button>`).join("")}</div>`;
  } else {
    $("#answers").innerHTML = `<div class="choices">${q.options
      .map((word, i) => {
        const chosen = picked.includes(i);
        const cls =
          feedback && feedback.solution === word
            ? "good"
            : chosen
              ? feedback
                ? "bad"
                : "chosen"
              : "";
        const marker =
          cls === "bad"
            ? "circle-x"
            : cls === "good" || chosen
              ? "circle-check"
              : null;
        return `<button type="button" aria-pressed="${chosen}" data-pick="${i}" class="${cls}" ${off}><span>${i + 1}</span><b lang="es">${esc(word)}</b>${marker ? icon(marker, 19) : ""}</button>`;
      })
      .join("")}</div>`;
  }
  $("#submit").disabled = !answerText().trim();
}
function answerText() {
  return run.question.kind === "type"
    ? picked[0] || ""
    : picked.map((i) => run.question.options[i]).join(" ");
}
async function begin(lesson) {
  // The day may have rolled over or the learner may have reviewed in another tab.
  if (!state.hearts && lesson !== "review") await refresh();
  if (!state.name) return render();
  if (
    !state.hearts &&
    lesson !== "review" &&
    !lessonList().find((l) => l.id === lesson)?.position
  ) {
    modal(
      '<h2 id="dialog-title">Time for a review</h2><p>Restore hearts by getting a review right, or wait until midnight.</p><button class="primary wide" data-page="review">Go to Review</button>',
    );
    return;
  }
  run = await api("runs", { lesson });
  feedback = null;
  picked = [];
  exercise();
}
async function submitQuiz() {
  if (!feedback) {
    const answer = answerText();
    if (!answer.trim()) return;
    feedback = await api("runs/" + run.id + "/answer", {
      position: run.position,
      answer,
    });
    exercise();
    return;
  }
  const next = feedback.run;
  if (next.question) {
    run = next;
    feedback = null;
    picked = [];
    exercise();
  } else {
    await refresh();
    run = null;
    feedback = null;
    result(next);
  }
}
function result(done) {
  const review = done.lesson === "review";
  const next = active();
  const text = review
    ? "Review complete!"
    : !done.passed
      ? "Keep practising!"
      : done.accuracy === 100
        ? "Perfect lesson!"
        : "Lesson passed!";
  const note = review
    ? `${state.due.length} left to review today.`
    : !done.passed
      ? "Get at least 3 answers right to unlock the next lesson."
      : next
        ? `Next up · ${next.title}`
        : "You’ve completed every lesson!";
  const slug = review
    ? state.due.length
      ? "review"
      : null
    : done.passed
      ? next?.id
      : done.lesson;
  root.innerHTML = `<main class="solo result"><section class="panel">
 ${bird}<h1>${text}</h1><p>${note}</p>
 <div class="metrics"><div>${icon("zap", 24)}<b>+${done.xp}</b>XP</div><div>${icon("target", 24)}<b>${done.accuracy}%</b>Accuracy</div><div>${icon("circle-check", 24)}<b>${done.correct}/${done.size}</b>Correct</div></div>
 ${slug ? `<button class="primary wide" data-lesson="${slug}">${review ? "Keep reviewing" : done.passed ? "Next lesson" : "Try again"} ${icon("arrow-right")}</button>` : ""}
 <button class="outline wide" data-page="learn">Back to learning path</button>
 ${!review && state.due.length ? `<button class="text-btn" data-page="review">Review mistakes (${state.due.length})</button>` : ""}
 </section></main>`;
  window.scrollTo(0, 0);
}
async function explain() {
  $("#tip").textContent = feedback.note;
  const result = await api("runs/" + run.id + "/explain", {
    position: run.position,
  });
  if ($("#tip"))
    $("#tip").innerHTML = `<b>${esc(result.source)}</b> · ${esc(result.text)}`;
  $(".quiz-bottom")?.scrollIntoView({ block: "nearest" });
}
