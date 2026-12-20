from datetime import timedelta

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.utils import timezone


class Command(BaseCommand):
    help = "Clear disposable demo accounts older than the default two-week session lifetime."

    def handle(self, *args, **options):
        expired = User.objects.filter(
            learner__demo=True, date_joined__lt=timezone.now() - timedelta(days=14)
        )
        count = expired.count()
        expired.delete()
        self.stdout.write(f"Removed {count} expired demos.")
