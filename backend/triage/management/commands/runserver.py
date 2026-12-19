from django.conf import settings
from django.contrib.staticfiles.management.commands.runserver import Command as StaticServer
from django.core.management.base import CommandError


class Command(StaticServer):
    def get_handler(self, *args, **options):
        handler = super().get_handler(*args, **options)
        from services.integrity import IntegrityError
        from triage.model_registry import get_mode2_predictor, run_mode1_triage, use_mode2_v4, use_v4

        if use_v4():
            try:
                # Load in the serving process before accepting the first request.
                run_mode1_triage(symptom_text="warmup")
            except IntegrityError as exc:
                raise CommandError(
                    "Check the V4 artifact, local MiniLM files and V4 packages, "
                    "or set PHARMASAFE_DEV_MODE1=v1 and restart."
                ) from exc
        if use_mode2_v4():
            try:
                get_mode2_predictor()
            except IntegrityError as exc:
                raise CommandError(
                    "Verify Mode 2 assets including CLIPSeg for V5.1/V5.2 and MobileNet for V5.2, or set PHARMASAFE_DEV_MODE2=v3 and restart."
                ) from exc
        return handler

    def run(self, **options):
        if settings.ENVIRONMENT != "development":
            raise CommandError("Use a production ASGI or WSGI server in production.")
        if self.addr == "localhost":
            self.addr = "127.0.0.1"
        if self.addr not in {"127.0.0.1", "::1"}:
            raise CommandError("Local testing only. Use manage.py runserver 127.0.0.1:8000.")
        super().run(**options)
