"""Single production worker behind the same-host Caddy proxy."""
import os


def main():
    os.environ["PHARMASAFE_ENV"] = "production"
    os.environ["DJANGO_SETTINGS_MODULE"] = "pharmasafe_api.settings"
    # Waitress validates the proxy hop and sets wsgi.url_scheme itself.
    os.environ["PHARMASAFE_BEHIND_PROXY"] = "false"

    from pharmasafe_api.wsgi import application
    from django.core.management import call_command
    from waitress import serve

    call_command("check", deploy=True, fail_level="WARNING")
    call_command("migrate", check_unapplied=True, interactive=False)
    from triage.model_registry import get_mode1_engine, get_mode2_predictor, get_mode3_predictor
    get_mode1_engine()
    get_mode2_predictor()
    get_mode3_predictor()
    serve(
        application, host="127.0.0.1", port=8081, threads=12,
        trusted_proxy="127.0.0.1", trusted_proxy_count=1,
        trusted_proxy_headers={"x-forwarded-for", "x-forwarded-proto"},
        clear_untrusted_proxy_headers=True,
        max_request_header_size=16384, max_request_body_size=13 * 1024**2 + 1,
        inbuf_overflow=14 * 1024**2, connection_limit=32,
        channel_timeout=65, expose_tracebacks=False,
    )


if __name__ == "__main__":
    main()
