"""Transitions run inside a transaction holding the learner's row lock."""

from datetime import timedelta
from zoneinfo import ZoneInfo

from django.utils import timezone

from .course import (
    INTERVALS,
    LESSONS,
    ORDER,
    QUESTIONS,
    course_path,
    graded,
    public_question,
)
from .models import Activity, Learner, Review, Run


class GameError(Exception):
    def __init__(self, message, status=400):
        self.status = status
        super().__init__(message)


def today(learner):
    return timezone.localdate(timezone=ZoneInfo(learner.zone))


def refresh(learner):
    day = today(learner)
    if learner.heart_day != day:
        learner.hearts = 5
        learner.heart_day = day
        learner.save(update_fields=["hearts", "heart_day"])
    return day


def streak(days, day):
    cursor = day if day in days else day - timedelta(days=1)
    count = 0
    while cursor in days:
        count += 1
        cursor -= timedelta(days=1)
    return count


def due_cards(learner, day):
    return Review.objects.filter(learner=learner, due__lte=day).order_by("due", "pk")


def dashboard(user):
    learner = user.learner
    day = today(learner)
    xp = dict(learner.activity_set.values_list("day", "xp"))
    runs = learner.run_set
    finished = set(runs.filter(passed=True).values_list("lesson", flat=True))
    active = {r.lesson: len(r.answers) for r in runs.filter(finished=None)}
    cards = learner.review_set
    due = due_cards(learner, day)
    monday = day - timedelta(days=day.weekday())
    week = [monday + timedelta(days=i) for i in range(7)]
    return {
        "name": user.first_name,
        "demo": learner.demo,
        "language": learner.language,
        "goal": learner.goal,
        "zone": learner.zone,
        "today": day,
        "xp": sum(xp.values()),
        "daily": xp.get(day, 0),
        "streak": streak(xp, day),
        "hearts": learner.hearts if day == learner.heart_day else 5,
        "week": [{"date": d, "xp": xp.get(d, 0)} for d in week],
        "units": course_path(finished, active),
        "due": [
            {
                "id": c.question,
                "prompt": QUESTIONS[c.question]["prompt"],
                "stage": c.stage,
            }
            for c in due
        ],
        "scheduled": list(
            cards.filter(due__gt=day).order_by("due").values_list("due", flat=True)
        ),
        "recent": [
            {
                "title": LESSONS[r.lesson]["title"]
                if r.lesson in LESSONS
                else "Mistake review",
                "score": r.correct,
                "size": len(r.questions),
                "xp": r.xp,
                "date": timezone.localdate(r.finished, ZoneInfo(learner.zone)),
            }
            for r in runs.exclude(finished=None).order_by("-finished")[:8]
        ],
    }


def new_demo(user, zone):
    """Give each demo session an isolated, partially completed course."""
    learner = Learner.objects.create(user=user, language="es", zone=zone, demo=True)
    day = refresh(learner)
    lesson = ORDER[0]
    questions = [q["id"] for q in LESSONS[lesson]["exercises"]]
    run = Run.objects.create(learner=learner, lesson=lesson, questions=questions)
    for i, key in enumerate(questions):
        q = QUESTIONS[key]
        value = q["options"][1] if i == 1 else q["answer"]
        submit(learner, run, i, value, day)


def present(run, learner):
    n = len(run.answers)
    data = {
        "id": str(run.id),
        "lesson": run.lesson,
        "size": len(run.questions),
        "position": n,
        "hearts": learner.hearts,
        "xp": run.xp,
        "correct": run.correct,
    }
    if run.finished:
        data.update({"accuracy": round(run.correct * 100 / n), "passed": run.passed})
    else:
        data["question"] = public_question(run.questions[n])
    return data


def start_run(learner, lesson):
    day = refresh(learner)
    runs = learner.run_set
    if not learner.language:
        raise GameError("Choose your language first.")
    previous = runs.filter(lesson=lesson, finished=None).first()
    if previous:
        return present(previous, learner)
    if lesson == "review":
        questions = list(
            due_cards(learner, day).values_list("question", flat=True)[:10]
        )
        if not questions:
            raise GameError("You’re all caught up. No cards are due.")
    else:
        if lesson not in LESSONS:
            raise GameError("Unknown lesson.", 404)
        i = ORDER.index(lesson)
        if i and not runs.filter(lesson=ORDER[i - 1], passed=True).exists():
            raise GameError("Pass the previous lesson to unlock this one.", 403)
        if not learner.hearts:
            raise GameError("Practise a mistake in Review to recover a heart.", 409)
        questions = [q["id"] for q in LESSONS[lesson]["exercises"]]
    run = runs.create(lesson=lesson, questions=questions)
    return present(run, learner)


def advance_card(learner, key, day):
    card = learner.review_set.get(question=key)
    if card.stage == len(INTERVALS):
        card.delete()
    else:
        card.due = day + timedelta(days=INTERVALS[card.stage])
        card.stage += 1
        card.save()


def submit(learner, run, position, value, day=None):
    day = day or refresh(learner)
    if position > len(run.answers) or position >= len(run.questions) or position < 0:
        raise GameError("This question is out of date. Resume the lesson.", 409)
    key = run.questions[position]
    q = QUESTIONS[key]
    is_review = run.lesson == "review"
    right = graded(q, value)
    earned = (2 if is_review else 5) if right else 0
    # An identical retry after a lost response must return the original grade, not pay twice.
    if position < len(run.answers):
        if run.answers[position] != value or position != len(run.answers) - 1:
            raise GameError(
                "This question was answered in another tab. Resume the lesson.", 409
            )
    else:
        if right:
            activity, _ = Activity.objects.get_or_create(learner=learner, day=day)
            activity.xp += earned
            activity.save()
            if is_review:
                learner.hearts = min(5, learner.hearts + 1)
                advance_card(learner, key, day)
            run.correct += 1
            run.xp += earned
        else:
            if not is_review:
                learner.hearts = max(0, learner.hearts - 1)
            Review.objects.update_or_create(
                learner=learner, question=key, defaults={"stage": 0, "due": day}
            )
        learner.save(update_fields=["hearts"])
        run.answers.append(value)
        if len(run.answers) == len(run.questions):
            run.finished = timezone.now()
            run.passed = not is_review and run.correct * 100 >= 60 * len(run.questions)
        run.save()
    return {
        "right": right,
        "solution": q["answer"],
        "note": q["note"],
        "earned": earned,
        "run": present(run, learner),
    }
