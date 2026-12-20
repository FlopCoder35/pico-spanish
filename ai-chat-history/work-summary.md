# Pico development with AI assistance

This English summary records the main requests, decisions and verification steps. Request descriptions are paraphrased for readability.

| Step | Request or candidate decision | Work completed |
| --- | --- | --- |
| 1. Understand the assignment | Read the brief, map each required feature and prepare the app for submission. | The assistant reviewed the brief and identified the learning, authentication, AI, deployment, documentation and conversation-history requirements. |
| 2. Choose the architecture | The candidate selected Django with vanilla JavaScript, SQL progress, JSON lesson data, REST endpoints and Django session login. SQLite was chosen for local development and PostgreSQL for deployment. | The assistant implemented a single same-origin Django application, Django sessions and CSRF, a JSON curriculum and database-backed learner progress. |
| 3. Build the learner experience | Create a working mobile-friendly language prep app and check every required journey. | The assistant authored an English-to-Spanish course with 3 units, 9 lessons and 45 exercises. It implemented signup, onboarding, sequential unlocks, grading, results, daily XP, hearts, streaks and a mistake queue with spaced repetition. |
| 4. Add AI assistance | Deliver a useful AI feature that works in the reviewer demo. | The assistant implemented an AI Coach endpoint with a local MiniLM encoder that ranks curated Spanish phrases by meaning. A separate Gemini explanation adapter supports a server-side API key and falls back to course notes. |
| 5. Recheck the assignment | Verify the app against the brief and prepare the repository and deploy configuration. | The assistant exercised all 45 questions and the login, review and persistence flows at desktop and phone sizes in Chrome and WebKit. PostgreSQL passed 23 tests. SQLite passed its 22 applicable tests, with the PostgreSQL concurrency test skipped. The model ran locally. The Gemini adapter was tested with simulated responses. |
| 6. Prepare delivery | Push the project to GitHub, provide an English process summary and document the remaining deployment steps. | The assistant prepared a private submission repository, a Render Blueprint, a demo login, a deployment smoke test and a draft reply. |

Implementation, testing, lesson drafting and artwork generation used AI assistance. The source, architecture notes and test commands are available in this repository. See the [engineering notes](../docs/engineering.md).
