// Exercise the real UI against an isolated, running server. See README for setup.
const assert = require("node:assert/strict");
const { chromium, webkit } = require("playwright");
const units = require("../course/spanish.json");

async function walkthrough(browser, mobile) {
  const context = await browser.newContext({
    viewport: mobile
      ? { width: 390, height: 844 }
      : { width: 1366, height: 840 },
    isMobile: mobile,
    hasTouch: mobile,
  });
  const page = await context.newPage();
  const errors = [];
  page.on("pageerror", (e) => errors.push(e.message));
  page.on("response", (r) => {
    if (r.status() >= 400) errors.push(r.url() + " " + r.status());
  });
  page.setDefaultTimeout(15000);
  const click = (selector) => page.locator(selector).first().click();
  const see = (selector) =>
    page.locator(selector).first().waitFor({ state: "visible" });
  const capture = async (name) => {
    assert(
      await page.evaluate(
        () => document.documentElement.scrollWidth <= window.innerWidth,
      ),
      name + " has overflow",
    );
    if (process.env.SHOTS)
      await page.screenshot({
        path: process.env.SHOTS + "/" + name + (mobile ? "-m" : "") + ".png",
      });
  };
  const user = "qa_" + Date.now();
  const password = "Test-Only!" + Date.now();
  await page.goto(process.env.BASE_URL || "http://127.0.0.1:8000/");
  await click('[data-action="switch"]');
  await page.fill('[name="name"]', "Sam");
  await page.fill('[name="username"]', user);
  await page.fill('[name="password"]', password);
  await click("#auth .primary");
  await see(".language");
  await capture("language");
  await click(".language");
  await click(".goals label:nth-child(2) span");
  await capture("preferences");
  await click("#prefs .primary");
  await see(".banner");
  await click('[data-guide="0"]');
  await see(".dialogue");
  await capture("guide");
  await click('[data-action="close"]');
  assert.equal(await page.locator(".lesson:disabled").count(), 8);
  const lessons = units.flatMap((u) => u.lessons);
  for (const [n, lesson] of lessons.entries()) {
    await click(".banner button");
    for (const [i, q] of lesson.exercises.entries()) {
      await see("#exercise");
      assert.equal(await page.locator(".prompt span").textContent(), q.prompt);
      const wrong = n === 0 && i === 0;
      if (q.kind === "type") {
        await page.fill("#typed", q.answer);
      } else if (q.kind === "build") {
        for (const word of q.answer.split(" ")) {
          await page
            .locator(".tokens")
            .getByText(word, { exact: true })
            .click();
        }
        if (!n) await capture("word-bank");
      } else {
        await page
          .locator(".choices")
          .getByText(wrong ? q.options[1] : q.answer, { exact: true })
          .click();
      }
      await click("#submit");
      await see(wrong ? ".incorrect" : ".correct");
      if (wrong) {
        await see('.bad use[href="#i-circle-x"]');
        await see('.good use[href="#i-circle-check"]');
        await click('[data-action="why"]');
        await see("#tip b");
        await capture("mistake");
      }
      await click("#submit");
      if (!n && i === 1) {
        await click('[data-action="exit"]');
        await page.reload();
        await see(".banner");
        assert.match(
          await page.locator(".banner button").innerText(),
          /Resume/,
        );
        await click(".banner button");
      }
    }
    await see(".metrics");
    const result = await page.locator(".metrics b").allTextContents();
    assert.deepEqual(
      result,
      n ? ["+25", "100%", "5/5"] : ["+20", "80%", "4/5"],
    );
    if (!n) await capture("results");
    await click(".result .outline");
    await see(".banner");
    assert.equal(await page.locator(".lesson.done").count(), n + 1);
  }
  await click('nav [href="#review"]');
  await see(".due");
  await capture("review");
  await click('[data-lesson="review"]');
  await page.locator(".choices").getByText("Hola", { exact: true }).click();
  await click("#submit");
  await see(".correct");
  await click("#submit");
  await see(".metrics");
  await click(".result .outline");
  await see(".banner");
  await click('nav [href="#progress"]');
  await see(".summary");
  assert.equal(await page.locator(".summary .gold").innerText(), "222 XP");
  await capture("progress");
  await click('[data-action="settings"]');
  await click(".goals label:last-of-type span");
  await click("#prefs .primary");
  await see(".summary");
  await page.locator("dialog").waitFor({ state: "hidden" });
  assert.match(await page.locator(".goal-row").innerText(), /50 XP/);
  await click('[data-action="account"]');
  await click('[data-action="logout"]');
  await see("#auth");
  await page.fill('[name="username"]', user);
  await page.fill('[name="password"]', password);
  await click("#auth .primary");
  await see(".banner");
  assert.equal(await page.locator(".lesson.done").count(), 9);
  await click('nav [href="#coach"]');
  await click("[data-query]:first-child");
  await see(".phrase");
  assert.match(await page.locator("#matches").innerText(), /MiniLM/);
  await capture("coach-results");
  assert.deepEqual(errors, []);
  console.log(
    mobile ? "Phone" : "Desktop",
    "OK: registration, preferences, all 45 questions, resume, 9 results, review, XP, settings, login persistence, AI",
  );
  await context.close();
}
(async () => {
  const browser =
    process.env.ENGINE === "webkit"
      ? await webkit.launch()
      : await chromium.launch({ channel: process.env.CHANNEL || "chrome" });
  try {
    await walkthrough(browser, false);
    await walkthrough(browser, true);
  } finally {
    await browser.close();
  }
})().catch((err) => {
  console.error(err);
  process.exitCode = 1;
});
