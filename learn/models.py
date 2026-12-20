import uuid

from django.conf import settings
from django.db import models


class Learner(models.Model):
    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE)
    language = models.CharField(max_length=8, blank=True)
    goal = models.PositiveSmallIntegerField(default=30)
    zone = models.CharField(max_length=64, default="UTC")
    hearts = models.PositiveSmallIntegerField(default=5)
    heart_day = models.DateField(null=True)
    demo = models.BooleanField(default=False)


class Activity(models.Model):
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE)
    day = models.DateField()
    xp = models.PositiveIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["learner", "day"], name="one_activity_per_day"
            )
        ]


class Run(models.Model):
    id = models.UUIDField(primary_key=True, default=uuid.uuid4, editable=False)
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE)
    lesson = models.CharField(max_length=48)
    questions = models.JSONField()
    answers = models.JSONField(default=list)
    correct = models.PositiveSmallIntegerField(default=0)
    xp = models.PositiveSmallIntegerField(default=0)
    started = models.DateTimeField(auto_now_add=True)
    finished = models.DateTimeField(null=True)
    passed = models.BooleanField(default=False)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["learner", "lesson"],
                condition=models.Q(finished=None),
                name="one_open_attempt",
            )
        ]


class Review(models.Model):
    learner = models.ForeignKey(Learner, on_delete=models.CASCADE)
    question = models.CharField(max_length=64)
    due = models.DateField()
    stage = models.PositiveSmallIntegerField(default=0)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["learner", "question"], name="one_review_per_question"
            )
        ]
