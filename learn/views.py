import json
import re
import uuid
from functools import wraps
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

from django.conf import settings
from django.contrib.auth import authenticate, login, logout, password_validation
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.http import JsonResponse
from django.shortcuts import render
from django.views.decorators.cache import never_cache
from django.views.decorators.csrf import ensure_csrf_cookie
from django.views.decorators.http import require_GET, require_POST

from . import game, tutor
from .course import QUESTIONS
from .game import GameError
from .models import Learner, Run


@ensure_csrf_cookie
@never_cache
def index(request):
    return render(request, "index.html")


def health(request):
    return JsonResponse({"ok": True})


def action(public=False):
    def decorate(fn):
        @require_POST
        @wraps(fn)
        def view(request, **kwargs):
            if not public and not request.user.is_authenticated:
                return JsonResponse({"error": "Sign in again to continue."}, status=401)
            try:
                data = json.loads(request.body)
                if not isinstance(data, dict):
                    raise GameError("Expected a JSON object.")
                return JsonResponse(fn(request, data, **kwargs))
            except (json.JSONDecodeError, UnicodeDecodeError):
                return JsonResponse({"error": "Invalid JSON."}, status=400)
            except GameError as err:
                return JsonResponse({"error": str(err)}, status=err.status)

        return view

    return decorate


def limit(key, count, seconds=60):
    if cache.add(key, 1, timeout=seconds):
        return
    try:
        attempts = cache.incr(key)
    except ValueError:
        # The key expired between add and incr.
        cache.add(key, 1, timeout=seconds)
        return
    if attempts > count:
        raise GameError("Too many requests. Please try again in a minute.", 429)


def field(data, key, maximum=100):
    value = data.get(key)
    if (
        not isinstance(value, str)
        or not value.strip()
        or len(value) > maximum
        or "\x00" in value
        or re.search(r"[\ud800-\udfff]", value)
    ):
        raise GameError(f"Check the {key} field.")
    return value if key == "password" else value.strip()


def zone(data):
    name = field(data, "zone", 64)
    try:
        ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise GameError("Choose a valid time zone.") from None
    return name


def credentials(request, data):
    limit("auth:" + request.META.get("REMOTE_ADDR", "local"), 30)
    return field(data, "username", 32).lower(), field(data, "password", 128)


@require_GET
@never_cache
def session(request):
    return JsonResponse(
        game.dashboard(request.user) if request.user.is_authenticated else {}
    )


@action(public=True)
@transaction.atomic
def signup(request, data):
    username, password = credentials(request, data)
    if not re.fullmatch("[a-z0-9_]{3,24}", username) or username == "demo":
        raise GameError(
            "Pick a username with 3–24 letters, digits or underscores. Demo is reserved."
        )
    user = User(username=username, first_name=field(data, "name", 24))
    try:
        password_validation.validate_password(password, user)
    except ValidationError as error:
        raise GameError(error.messages[0]) from error
    user.set_password(password)
    try:
        user.save()
    except IntegrityError:
        raise GameError("That username is taken. Try another.") from None
    Learner.objects.create(user=user, zone=zone(data))
    login(request, user)
    return game.dashboard(user)


@action(public=True)
@transaction.atomic
def signin(request, data):
    username, password = credentials(request, data)
    if username == "demo" and password == "HolaPico!":
        user = User.objects.create_user("guest-" + uuid.uuid4().hex, first_name="Alex")
        game.new_demo(user, zone(data))
    else:
        user = authenticate(request, username=username, password=password)
        if not user:
            raise GameError("Username or password didn’t match.")
    login(request, user)
    return game.dashboard(user)


@action()
def signout(request, data):
    logout(request)
    return {}


def locked(request):
    return Learner.objects.select_for_update().get(user=request.user)


@action()
@transaction.atomic
def profile(request, data):
    learner = locked(request)
    if (
        data.get("language") != "es"
        or type(data.get("goal")) is not int
        or data["goal"] not in (10, 20, 30, 50)
    ):
        raise GameError("Choose Spanish and a valid daily goal.")
    learner.goal = data["goal"]
    learner.language = "es"
    learner.zone = zone(data)
    learner.save()
    return game.dashboard(request.user)


@action()
@transaction.atomic
def start(request, data):
    return game.start_run(locked(request), field(data, "lesson", 48))


def owned(learner, pk):
    try:
        return learner.run_set.get(pk=pk)
    except Run.DoesNotExist:
        raise GameError("Attempt not found.", 404) from None


@action()
@transaction.atomic
def answer(request, data, pk):
    learner = locked(request)
    if type(data.get("position")) is not int:
        raise GameError("Missing question number.")
    return game.submit(
        learner, owned(learner, pk), data["position"], field(data, "answer", 160)
    )


@action()
def explain(request, data, pk):
    run = owned(request.user.learner, pk)
    n = data.get("position")
    if type(n) is not int or not 0 <= n < len(run.answers):
        raise GameError("Answer this question first.")
    limit(f"notes:{request.user.pk}", 12)
    if settings.GEMINI_API_KEY:
        limit("notes:global", 30)
    return tutor.explain(QUESTIONS[run.questions[n]], run.answers[n])


@action()
def coach(request, data):
    limit(f"coach:{request.user.pk}", 30)
    return tutor.search(field(data, "query", 180))
