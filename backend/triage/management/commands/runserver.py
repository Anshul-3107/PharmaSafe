from django.conf import settings
from django.contrib.staticfiles.management.commands.runserver import Command as StaticServer
from django.core.management.base import CommandError


class Command(StaticServer):
    def run(self, **options):
        if settings.ENVIRONMENT != "development":
            raise CommandError("Use a production ASGI or WSGI server in production.")
        if self.addr == "localhost":
            self.addr = "127.0.0.1"
        if self.addr not in {"127.0.0.1", "::1"}:
            raise CommandError("Local testing only. Use manage.py runserver 127.0.0.1:8000.")
        super().run(**options)
