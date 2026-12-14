#!/usr/bin/env python
"""Django's command-line utility for administrative tasks."""
import os
import sys
from pathlib import Path


def main() -> None:
    project_root = Path(__file__).resolve().parent.parent
    if str(project_root) not in sys.path:
        sys.path.insert(0, str(project_root))

    # Preserve legacy DEBUG=false deployments. Deployment checks fail closed.
    if "PHARMASAFE_ENV" not in os.environ:
        local = os.environ.get("PHARMASAFE_DEBUG", "true").strip().lower() in {"true", "1", "yes", "on"}
        os.environ["PHARMASAFE_ENV"] = "development" if local and "--deploy" not in sys.argv else "production"
    os.environ.setdefault("DJANGO_SETTINGS_MODULE", "pharmasafe_api.settings")
    try:
        from django.core.management import execute_from_command_line
    except ImportError as exc:
        raise ImportError(
            "Couldn't import Django. Are you sure it's installed and "
            "available on your PYTHONPATH environment variable?"
        ) from exc
    execute_from_command_line(sys.argv)


if __name__ == "__main__":
    main()
