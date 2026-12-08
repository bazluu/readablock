from django.core.cache import cache
from django.core.management.base import BaseCommand

from app import constants as app_constants


class Command(BaseCommand):
    help = "Process pending batches"

    def handle(self, *args, **options):
        pass
