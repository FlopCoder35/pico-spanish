# API and verification

All application routes end with a trailing slash. Use JSON request bodies and send the Django CSRF cookie value in `X-CSRFToken` on POST requests. The initial HTML response sets the cookie. Login rotates it. Session cookies identify the learner, so no learner ID is accepted in a request body.

| Method and path | Input | Outcome |
| --- | --- | --- |
| GET `/api/session/` | Session cookie | Dashboard, or an empty object before login |
| POST `/api/signup/` | name, username, password, zone | Create account and session |
| POST `/api/login/` | username, password, zone | Restore progress or start an isolated demo |
| POST `/api/logout/` | Empty object | Invalidate the session |
| POST `/api/profile/` | language, goal, zone | Save onboarding or edit preferences |
| POST `/api/runs/` | lesson slug or `review` in the lesson field | Start or resume an attempt |
| POST `/api/runs/{id}/answer/` | position (zero-based), answer | Grade and advance the run atomically |
| POST `/api/runs/{id}/explain/` | position of an answered item | Additional explanation and its source |
| POST `/api/coach/` | query in English, up to 180 characters | Ranked Spanish phrases and source |
| GET `/health/` | None | Process health, independent of AI providers |

The API returns 400 for invalid input, 401 for a missing session, 403 for a locked lesson or CSRF failure, 404 for unknown resources, 409 for stale submissions or exhausted hearts, and 429 for request limits. Attempts belonging to another learner return 404.

## Local verification record

| Check | Observed result |
| --- | --- |
| Django suite on Python 3.13 | All 23 passed on PostgreSQL 17. SQLite passed the 22 applicable tests and skipped the row-lock test. |
| Concurrent submissions | Two PostgreSQL sessions answered the same question simultaneously. Both received a successful response. The database recorded one answer and 5 XP. |
| Desktop and phone emulation | Chrome and WebKit via Playwright at 1366 × 840 and 390 × 844 completed all nine lessons from new accounts. Each of the four runs covered a wrong answer, exit and resume, review, goal changes, sign-out and sign-in. |
| Score reconciliation | 44 correct lesson responses × 5 XP plus one corrected review × 2 XP gave 222 XP. |
| Narrow layout | Checked the learning path at 320 px and the sign-in, path, feedback and results at 390 px. |
| Automated accessibility scan | axe-core WCAG A/AA checks on sign-in, learning path, quiz and coach found no flagged violations. Manual assistive-technology testing remains open. |
| Production configuration | Local Django test client with PostgreSQL, HTTPS simulation, CSRF enforcement, WhiteNoise assets, secure session cookies and real MiniLM inference. Django deployment checks passed. |
| Release checks | The Render Blueprint passed validation against the [Render JSON schema](https://render.com/schema/render.yaml.json). The HTTP [deployment check](../tests/check_deployment.py) passed on the local app. |
| External services | Gemini success and timeout branches used test doubles. No hosted deployment or live Gemini credentials were used in these checks. |

## Example to trace

A learner chooses the wrong greeting. The browser sends an answer for the current run and question index. Django checks session ownership, obtains the learner lock, grades against the JSON answer, removes a heart and upserts a card due today. A correct review adds two XP, restores one heart and schedules the next review. These changes commit together.

The daily calendar uses the date at the instant of the answer. A lesson may cross midnight. Its results show total XP for the run while the daily goal counts only the portion earned on each local day.

## Files worth reading

- [Models and unique constraints](../learn/models.py)
- [Course loading and answer normalization](../learn/course.py)
- [Transactions and API validation](../learn/views.py)
- [Lessons, reviews and streaks](../learn/game.py)
- [Inference and Gemini adapter](../learn/tutor.py)
- [Integration tests](../learn/tests.py) and [browser walkthrough](../tests/browser.cjs)
