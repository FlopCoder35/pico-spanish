# Pico · Spanish for English speakers

Learn the Spanish you need for a first day in a new city. Meet a classmate, order coffee and make weekend plans in **nine five-question lessons**. A phrase coach turns an English situation into Spanish you can use.

**Reviewer login** · Username `demo` · Password `HolaPico!` · Or choose **Try the demo**.

Every demo sign-in opens an isolated practice account with one passed lesson and one mistake. Create a personal account to try language selection and daily goals from scratch.

![Pico desktop learning path with daily goal, lessons and AI Coach](docs/learning-path.png)

## A quick tour

1. Open **Study guide** to read a bilingual dialogue. The speaker buttons use your device’s Spanish voice.
2. In **Review**, answer “Good morning” with **Buenos días**. Watch one heart return and the card move to tomorrow.
3. Choose **Continue learning** and complete “Nice to meet you”. Try a wrong answer and open **Explain**. Exit halfway and return to resume from the next unanswered question.
4. In **AI Coach**, enter *I’m lost and need to catch a train*. The MiniLM model should surface *¿Dónde está la estación de tren?* Try phrasing it differently.
5. In **Progress**, inspect completed lessons, the weekly calendar and daily XP. The pencil opens goal and time zone settings.

<p>
  <img src="docs/phone.png" alt="Phone learning path" width="29%">
  <img src="docs/study-guide.png" alt="Classroom dialogue in Spanish and English" width="29%">
  <img src="docs/results.png" alt="Lesson score, XP and accuracy" width="29%">
</p>

## Run locally

Use **Python 3.13** on a 64-bit machine. Initial setup needs internet access for dependencies and a roughly 24 MB model download. The web app needs no Node build, cloud credentials or paid API.

**Windows** · Double-click `start-windows.cmd` from the extracted folder or use PowerShell.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe manage.py fetch_model
.\.venv\Scripts\python.exe manage.py migrate
.\.venv\Scripts\python.exe manage.py runserver
```

**macOS or Linux**

```bash
python3.13 -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
python manage.py fetch_model
python manage.py migrate
python manage.py runserver
```

Open [localhost:8000](http://127.0.0.1:8000/). SQLite stores local progress in `db.sqlite3`. To start again after setup, only the last command is needed. Use the venv’s Python for all commands below.

## How learning works

| Mechanic | Behaviour |
| --- | --- |
| Path | Three units, nine lessons, 45 exercises. Get three of five right to unlock the next lesson. Passed lessons remain open for replay. |
| Exercises | Choose a translation, fill a gap, order word tiles or type a short translation. Server feedback includes a correction and optional explanation. |
| XP | A correct lesson answer earns 5 XP. A correct review earns 2 XP. Replays earn practice XP. |
| Hearts | Start with five. A lesson mistake costs one. Finish the active lesson even at zero. Review without penalty to restore one heart per correct answer. |
| Review | A mistake is due immediately. Successful reviews schedule the next attempt after 1, 3 and 7 days. The fourth successful review retires the card. A miss resets it. |
| Daily progress | Choose 10, 20, 30 or 50 XP. Any earned XP counts toward a streak. A streak stays alive until the next local day ends without XP. Hearts refill at local midnight. |

## Architecture

A single Django application serves the HTML shell, plain JavaScript and same-origin JSON endpoints. Django sessions keep credentials out of browser storage. CSRF middleware protects writes. There is no separate frontend service to configure.

- **Curriculum** lives in [Spanish lesson data](course/spanish.json), [unit dialogues](course/guides.json) and [phrase pairs](course/phrases.json). Stable IDs connect versioned content to progress. Preserve IDs for attempts already in the database.
- **State** lives in SQLite locally and PostgreSQL on Render. A learner owns daily activity rows, lesson runs and review cards. Database constraints enforce one active attempt per lesson, one XP record per local date and one card per missed question.
- **Grading** happens in [game.py](learn/game.py). The client submits an attempt ID, question index and answer. A transaction locks the learner on PostgreSQL. SQLite starts an immediate transaction for writes. Retrying the last identical submission returns the grade without awarding XP twice.
- **Time** uses UTC instants and IANA time zones. Each XP entry is assigned to the local date when earned. A time zone change leaves earlier calendar entries intact.

See the [API and verification notes](docs/engineering.md) for routes and test coverage.

## AI features

**AI Coach** calls the app’s `POST /api/coach/` inference API. The backend uses the [all-MiniLM-L6-v2 encoder](https://huggingface.co/Xenova/all-MiniLM-L6-v2) through ONNX Runtime. It embeds the learner’s situation and ranks 36 curated scenarios by cosine similarity. Up to three matching Spanish phrases include translations, usage notes and audio controls. The query stays on the app server. [See the coach](docs/coach.png).

The setup command downloads a pinned model revision, verifies both files against SHA-256 digests and reuses them between starts. The first request loads the model. If inference is unavailable, the page explicitly labels the simpler fallback **Keyword search**.

**Explain** can use the [Gemini API](https://ai.google.dev/gemini-api/docs/text-generation) for a short teaching tip and example. Set `GEMINI_API_KEY` on the server and optionally set `GEMINI_MODEL` to an available text model. Restart after changing settings. The request uses the exercise, expected answer and a selected curriculum choice when applicable. Free-text responses, names and account details stay out of the prompt. Without a key or during API failure the learner sees **Course note**. An actual provider response is labelled **Gemini**.

## Verification

```bash
python manage.py makemigrations --check --dry-run
python manage.py collectstatic --noinput
python manage.py test
```

The 23 tests include real MiniLM search after `fetch_model`, simulated Gemini responses, account isolation, lesson gates, retries, spaced reviews and midnight transitions. The model test skips when weights are absent. The simultaneous submission test requires row locks and runs on PostgreSQL. The [CI workflow](.github/workflows/check.yml) covers both SQLite and PostgreSQL.

For the optional end-to-end check, start an isolated local development server on port 8000. In a second terminal with Node.js 22 and Chrome installed, run the following. The script creates two disposable test users and plays the whole course at desktop and phone sizes.

```bash
npm install --no-save --package-lock=false playwright@1.66.1
node tests/browser.cjs
```

To repeat the walkthrough with WebKit, run `npx playwright install webkit` and set `ENGINE=webkit` before running the script again. Both browser runs use emulated viewport sizes.

## Deploy with Render

1. Create a dedicated PostgreSQL database for Pico. For instance, create a Free project in the [Neon console](https://console.neon.tech/), choose **Connect** and copy the direct PostgreSQL connection string, including its SSL options.
2. In the [Render dashboard](https://dashboard.render.com/), select **New → Blueprint** and choose this repository and the `main` branch. [render.yaml](render.yaml) creates one free Python web service in Singapore. Paste the connection string into the `DATABASE_URL` field and deploy.
3. If you already synced this Blueprint, set `DATABASE_URL` under the web service’s **Environment** tab and choose **Save, rebuild, and deploy**. Render prompts for that secret during initial Blueprint creation. The build prepares MiniLM and collects static assets. The start command runs migrations and starts Gunicorn. Render supplies the hostname and generates the Django secret key. Set the optional Gemini key in the web service environment.
4. Open the assigned HTTPS URL in a private window. Check `/health/`, sign in with the demo and confirm that **AI Coach** reports **MiniLM**.

Run `python tests/check_deployment.py https://YOUR-SERVICE.onrender.com` against your own deployment with the actual HTTPS URL. This creates one isolated demo session, checks a static asset and CSRF, corrects a mistake, confirms server-side XP and hearts, runs a real MiniLM query and signs out. It exits with a non-zero status if a check fails.

For another host, use the commands from `render.yaml` and supply environment variables from [.env.example](.env.example) in the host settings. Production requires `DEBUG=0`, a strong unique `SECRET_KEY`, PostgreSQL `DATABASE_URL`, an allowed hostname and an HTTPS proxy that sets `X-Forwarded-Proto`. Local .env files are not loaded automatically.

## Known limitations

- One beginner language pair. Typed answers accept case, punctuation and missing acute accents. They expect the taught wording and distinguish ñ from n.
- AI Coach retrieves phrases from the curated set. Out-of-scope queries may return imperfect matches. Spanish playback depends on browser and OS voices. AI explanations may be inaccurate.
- No email recovery or cross-device sync for demo accounts. Personal accounts retain progress. The deployment purges demo users over 14 days old at service startup.
- Request limits and explanation caching are per process. This deployment uses one Gunicorn worker. A multi-worker deployment should use a shared cache.
- [Free Render services](https://render.com/docs/free) can sleep when idle. Database availability and quotas depend on your PostgreSQL provider.

## Credits and AI use

Built by Nitesh Kumar with AI assistance. The [AI assistance record](ai-chat-history/) documents the design choices and implementation process and states the status of the original conversation export. The bird and landscape illustrations were generated for Pico. UI icons use Lucide. DM Sans and Nunito are served locally. See [licenses](licenses/) for attribution. The pinned MiniLM conversion is distributed by Xenova under Apache 2.0 and fetched separately at setup.
