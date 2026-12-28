from django.core.management.base import BaseCommand

from app import services


class Command(BaseCommand):
    help = "Process pending batches"

    def handle(self, *args, **options):
        pass
