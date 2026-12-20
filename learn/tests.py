"""Run with python manage.py test. No external API calls are required."""

from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, date, datetime, timedelta
from threading import Barrier
from unittest.mock import patch

import requests
from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.db import connections
from django.test import (
    Client,
    TestCase,
    TransactionTestCase,
    override_settings,
    skipUnlessDBFeature,
)

from . import game, tutor
from .course import LESSONS, QUESTIONS, UNITS, graded, normalize
from .models import Learner, Review, Run


class ApiTests(TestCase):
    def setUp(self):
        cache.clear()
        self.user = User.objects.create_user("student", first_name="Ana")
        self.learner = Learner.objects.create(
            user=self.user, language="es", zone="Asia/Kolkata"
        )
        self.client.force_login(self.user)

    def post(self, path, data, status=200):
        res = self.client.post(f"/api/{path}/", data, content_type="application/json")
        self.assertEqual(res.status_code, status, res.content[:500])
        return res.json()

    def state(self):
        return self.client.get("/api/session/").json()

    def start(self, slug="hello", status=200):
        return self.post("runs", {"lesson": slug}, status)

    def answer(self, run, answer=None, status=200):
        if answer is None:
            answer = QUESTIONS[run["question"]["id"]]["answer"]
        return self.post(
            f"runs/{run['id']}/answer",
            {"position": run["position"], "answer": answer},
            status,
        )

    def finish(self, slug="hello", mistakes=0):
        run = self.start(slug)
        while "question" in run:
            r = self.answer(run, "wrong" if run["position"] < mistakes else None)
            run = r["run"]
        return run

    def test_register_logout_login_and_preferences(self):
        self.post("logout", {})
        data = {
            "username": "Rio_23",
            "name": "Rio",
            "password": "Sample-pass-3894",
            "zone": "UTC",
        }
        self.assertFalse(self.post("signup", data)["language"])
        self.start(status=400)
        profile = {"zone": "America/Los_Angeles", "language": "es", "goal": 20}
        self.assertEqual(self.post("profile", profile)["goal"], 20)
        self.finish()
        self.post("logout", {})
        self.assertEqual(self.state(), {})
        self.start(status=401)
        self.post("login", {**data, "password": "bad"}, 400)
        restored = self.post("login", data)
        self.assertEqual(restored["zone"], profile["zone"])
        self.assertEqual(restored["xp"], 25)
        self.post("signup", data, 400)

    def test_validation_and_csrf(self):
        profile = {"zone": "UTC", "language": "es", "goal": 20}
        for change in [
            {"goal": -1},
            {"goal": 20.0},
            {"language": "xy"},
            {"zone": "Invalid/Here"},
        ]:
            self.post("profile", {**profile, **change}, 400)
        self.assertEqual(
            self.client.post(
                "/api/runs/", "oops", content_type="application/json"
            ).status_code,
            400,
        )
        self.assertEqual(self.client.get("/api/runs/").status_code, 405)
        strict = Client(enforce_csrf_checks=True)
        self.assertEqual(strict.post("/api/login/", {}).status_code, 403)
        self.assertEqual(strict.get("/").status_code, 200)
        self.assertIn("csrftoken", strict.cookies)

    def test_demo_sandboxes(self):
        demo = {"username": "demo", "password": "HolaPico!", "zone": "Asia/Kolkata"}
        self.assertEqual(self.post("login", demo)["xp"], 20)
        self.finish("review")
        self.assertEqual(self.state()["xp"], 22)
        self.post("logout", {})
        fresh = self.post("login", demo)
        self.assertEqual((fresh["xp"], fresh["hearts"], len(fresh["due"])), (20, 4, 1))

    def test_content_and_all_nine_lessons(self):
        total = 0
        kinds = set()
        self.assertEqual(len(UNITS), 3)
        for slug, lesson in LESSONS.items():
            self.assertEqual(len(lesson["exercises"]), 5)
            for q in lesson["exercises"]:
                kinds.add(q["kind"])
                if q["kind"] == "build":
                    self.assertTrue(set(q["answer"].split()) <= set(q["options"]))
                elif "options" in q:
                    self.assertIn(q["answer"], q["options"])
                    self.assertEqual(len(q["options"]), len(set(q["options"])))
            result = self.finish(slug)
            self.assertTrue(result["passed"])
            self.assertEqual(result["accuracy"], 100)
            total += result["xp"]
        self.assertEqual(len(kinds), 4)
        self.assertEqual((len(QUESTIONS), total, self.state()["xp"]), (45, 225, 225))
        self.assertTrue(
            all(item["done"] for u in self.state()["units"] for item in u["lessons"])
        )

    def test_study_guides_match_units(self):
        units = self.state()["units"]
        for unit in units:
            self.assertGreaterEqual(len(unit["guide"]["lines"]), 4)
            for speaker, es, en in unit["guide"]["lines"]:
                self.assertTrue(speaker and es and en)

    def test_review_retry_on_last_card_earns_once(self):
        self.finish(mistakes=1)
        run = self.start("review")
        self.answer(run)
        self.answer(run)
        self.assertEqual(self.state()["xp"], 22)
        self.assertEqual(Review.objects.get().stage, 1)

    def test_bad_signup_rolls_back(self):
        data = {
            "name": "Test",
            "username": "littlebird",
            "password": "Violet5077!",
            "zone": "../bad",
        }
        self.post("signup", data, 400)
        self.assertFalse(User.objects.filter(username="littlebird").exists())
        self.post("signup", {**data, "zone": "UTC", "username": "demo"}, 400)

    def test_pass_threshold_and_locked_lessons(self):
        self.start("names", 403)
        self.start("madeup", 404)
        failed = self.finish(mistakes=3)
        self.assertEqual(
            (failed["passed"], failed["accuracy"], failed["xp"]), (False, 40, 10)
        )
        self.start("names", 403)
        self.finish("review")
        self.assertTrue(self.finish(mistakes=2)["passed"])
        self.assertTrue(self.state()["units"][0]["lessons"][1]["open"])
        self.start("names")

    def test_resume_retry_no_answer_leak_and_ownership(self):
        run = self.start()
        self.assertNotIn("answer", run["question"])
        self.assertNotIn("note", run["question"])
        self.post(f"runs/{run['id']}/explain", {"position": 0}, 400)
        self.answer(run)
        self.answer(run)
        self.answer(run, "changed", 409)
        self.assertEqual(self.state()["xp"], 5)
        self.assertEqual(self.start()["position"], 1)
        self.assertEqual(self.start()["id"], run["id"])
        self.assertEqual(Run.objects.count(), 1)
        self.answer({**run, "position": 4}, "hi", 409)
        self.answer({**run, "position": -1}, "hi", 409)
        self.answer({**run, "position": True}, "hi", 400)
        user = User.objects.create_user("other")
        Learner.objects.create(user=user)
        self.client.force_login(user)
        self.answer(run, "Hola", 404)

    def test_review_costs_hearts_only_in_lessons(self):
        self.finish(mistakes=5)
        self.assertEqual(self.state()["hearts"], 0)
        self.start(status=409)
        self.finish("review", mistakes=1)
        after = self.state()
        self.assertEqual((after["hearts"], after["xp"], len(after["due"])), (4, 8, 1))
        self.finish("review")
        self.assertEqual(self.state()["hearts"], 5)
        self.start("review", 400)
        self.start()

    def test_spaced_repetition_due_dates_and_graduation(self):
        day = date(2026, 3, 15)
        with patch("learn.game.today", return_value=day) as clock:
            self.finish(mistakes=1)
            for gap in (1, 3, 7):
                self.finish("review")
                self.assertFalse(self.state()["due"])
                day += timedelta(days=gap)
                self.assertEqual(Review.objects.get().due, day)
                clock.return_value = day
                self.assertEqual(len(self.state()["due"]), 1)
            self.finish("review")
            self.assertFalse(Review.objects.exists())

    def test_midnight_rollover_and_streak(self):
        instant = datetime(2026, 1, 3, 18, 29, tzinfo=UTC)
        with patch("django.utils.timezone.now", return_value=instant) as clock:
            self.finish(mistakes=1)
            self.assertEqual(self.state()["today"], "2026-01-03")
            clock.return_value = instant + timedelta(minutes=2)
            after = self.state()
            self.assertEqual(
                (after["today"], after["hearts"], after["daily"], after["streak"]),
                ("2026-01-04", 5, 0, 1),
            )
            self.finish("names")
            self.assertEqual(self.state()["streak"], 2)
            clock.return_value = instant + timedelta(days=3)
            self.assertEqual(self.state()["streak"], 0)

    def test_zone_and_dst(self):
        self.learner.zone = "America/New_York"
        with patch(
            "django.utils.timezone.now",
            return_value=datetime(2026, 3, 9, 4, 1, tzinfo=UTC),
        ):
            self.assertEqual(game.today(self.learner), date(2026, 3, 9))
            self.learner.zone = "America/Los_Angeles"
            self.assertEqual(game.today(self.learner), date(2026, 3, 8))

    def test_spanish_normalization(self):
        self.assertTrue(graded(QUESTIONS["hello-5"], " ¡ADIOS! "))
        self.assertEqual(normalize("Sí,  café."), "si cafe")
        self.assertNotEqual(normalize("año"), normalize("ano"))

    @override_settings(GEMINI_API_KEY="")
    def test_course_note_without_secrets(self):
        run = self.start()
        self.answer(run, "wrong")
        self.assertEqual(
            self.post(f"runs/{run['id']}/explain", {"position": 0})["source"],
            "Course note",
        )

    def test_attempt_can_span_local_midnight(self):
        with patch(
            "django.utils.timezone.now",
            return_value=datetime(2026, 10, 1, 18, 29, tzinfo=UTC),
        ) as clock:
            run = self.start()
            run = self.answer(run)["run"]
            run = self.answer(run, "incorrect")["run"]
            clock.return_value += timedelta(minutes=2)
            while "question" in run:
                run = self.answer(run)["run"]
            current = self.state()
            self.assertEqual(run["xp"], 20)
            self.assertEqual(current["daily"], 15)
            self.assertEqual(current["streak"], 2)
            self.assertEqual(current["hearts"], 5)
            self.assertEqual(len(current["due"]), 1)

    def test_client_cannot_supply_xp_or_pass_status(self):
        run = self.start()
        self.post(
            f"runs/{run['id']}/answer",
            {
                "position": 0,
                "answer": "wrong",
                "xp": 900,
                "correct": True,
                "passed": True,
            },
        )
        self.assertEqual(self.state()["xp"], 0)
        self.assertEqual(self.state()["hearts"], 4)
        self.start("names", 403)

    def test_failed_spaced_review_returns_to_first_interval(self):
        with patch("learn.game.today", return_value=date(2026, 2, 27)) as clock:
            self.finish(mistakes=1)
            self.finish("review")
            clock.return_value += timedelta(days=1)
            self.finish("review", mistakes=1)
            self.assertEqual(Review.objects.get().stage, 0)
            self.finish("review")
            self.assertEqual(Review.objects.get().due, date(2026, 3, 1))

    def test_demo_cleanup_preserves_regular_accounts(self):
        from io import StringIO

        from django.core.management import call_command

        self.post("login", {"username": "demo", "password": "HolaPico!", "zone": "UTC"})
        User.objects.update(date_joined=datetime(2000, 1, 1, tzinfo=UTC))
        self.post("login", {"username": "demo", "password": "HolaPico!", "zone": "UTC"})
        call_command("purge_demos", stdout=StringIO())
        self.assertEqual(User.objects.filter(learner__demo=True).count(), 1)
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())

    @override_settings(GEMINI_API_KEY="test-only")
    @patch("learn.tutor.requests.post")
    def test_gemini_adapter_and_privacy(self, post):
        post.return_value.json.return_value = {
            "candidates": [{"content": {"parts": [{"text": "Example."}]}}]
        }
        res = tutor.explain(QUESTIONS["hello-5"], "sensitive input")
        self.assertEqual(res, {"source": "Gemini", "text": "Example."})
        self.assertNotIn("sensitive input", str(post.call_args))
        post.side_effect = requests.Timeout()
        self.assertEqual(
            tutor.explain(QUESTIONS["names-1"], "X")["source"], "Course note"
        )

    def test_neural_phrase_search(self):
        if not (settings.BASE_DIR / "weights/model_quantized.onnx").is_file():
            self.skipTest("Run manage.py fetch_model first")
        for query, expected in [
            ("I want a latte", "café"),
            ("I need a train", "estación"),
            ("find a library", "biblioteca"),
        ]:
            result = self.post("coach", {"query": query})
            self.assertEqual(result["source"], "MiniLM")
            self.assertIn(expected, result["results"][0]["es"])

    @patch("learn.tutor.encoder", side_effect=OSError)
    def test_missing_encoder_fallback(self, _):
        with self.assertLogs("learn.tutor", level="ERROR"):
            res = self.post("coach", {"query": "coffee"})
        self.assertEqual(res["source"], "Keyword search")
        self.assertTrue(res["results"])


@skipUnlessDBFeature("has_select_for_update")
class ConcurrentSubmissionTest(TransactionTestCase):
    def test_two_simultaneous_requests_are_paid_once(self):
        user = User.objects.create_user("race", first_name="Ana")
        learner = Learner.objects.create(user=user, language="es")
        run = game.start_run(learner, "hello")
        clients = [Client(), Client()]
        for client in clients:
            client.force_login(user)
        ready = Barrier(2, timeout=8)

        def submit(client):
            try:
                ready.wait()
                response = client.post(
                    f"/api/runs/{run['id']}/answer/",
                    {"position": 0, "answer": "Hola"},
                    content_type="application/json",
                )
                return response.status_code
            finally:
                connections.close_all()

        with ThreadPoolExecutor(max_workers=2) as workers:
            self.assertEqual(list(workers.map(submit, clients)), [200, 200])
        self.assertEqual(learner.activity_set.get().xp, 5)
        self.assertEqual(learner.run_set.get().answers, ["Hola"])
