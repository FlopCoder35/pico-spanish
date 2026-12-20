import json
import random
import unicodedata

from django.conf import settings

UNITS = json.loads(
    (settings.BASE_DIR / "course/spanish.json").read_text(encoding="utf-8")
)
GUIDES = json.loads(
    (settings.BASE_DIR / "course/guides.json").read_text(encoding="utf-8")
)
LESSONS = {item["id"]: item for unit in UNITS for item in unit["lessons"]}
QUESTIONS = {q["id"]: q for lesson in LESSONS.values() for q in lesson["exercises"]}
ORDER = list(LESSONS)
INTERVALS = (1, 3, 7)


def public_question(qid):
    question = QUESTIONS[qid]
    data = {k: question[k] for k in ("id", "kind", "prompt")}
    if "options" in question:
        data["options"] = random.sample(question["options"], len(question["options"]))
    return data


def normalize(text):
    # Beginners may omit written accents, but ñ is a different letter from n.
    lowered = unicodedata.normalize("NFC", text).casefold()
    plain = lowered.translate(str.maketrans("áéíóúü", "aeiouu", "¿?¡!.,"))
    return " ".join(plain.split())


def graded(question, value):
    return normalize(value) == normalize(question["answer"])


def course_path(completed, active):
    units = []
    for unit, guide in zip(UNITS, GUIDES, strict=True):
        items = []
        for lesson in unit["lessons"]:
            slug = lesson["id"]
            index = ORDER.index(slug)
            items.append(
                {
                    **{k: lesson[k] for k in ("id", "title", "icon", "description")},
                    "size": len(lesson["exercises"]),
                    "done": slug in completed,
                    "open": index == 0 or ORDER[index - 1] in completed,
                    "position": active.get(slug, 0),
                }
            )
        units.append({"title": unit["title"], "lessons": items, "guide": guide})
    return units
