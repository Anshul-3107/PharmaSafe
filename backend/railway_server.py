"""Single CPU inference process served only behind Railway's HTTPS edge."""
import os
import sys


def port():
    value = int(os.environ["PORT"])
    if not 1 <= value <= 65535:
        raise ValueError("Invalid PORT")
    return value


def main(action):
    os.environ.update(PHARMASAFE_ENV="production", PHARMASAFE_RAILWAY="true",
                      DJANGO_SETTINGS_MODULE="pharmasafe_api.settings",
                      HF_HUB_OFFLINE="1", CUDA_VISIBLE_DEVICES="-1")
    from pharmasafe_api.wsgi import application
    from django.conf import settings
    from django.core.management import call_command

    if (settings.MODE1_VERSION, settings.MODE2_VERSION) != ("v4", "v5.2"):
        raise RuntimeError("Railway inventory requires symptom V4 and skin V5.2")
    call_command("check", deploy=True, fail_level="WARNING")
    if action == "migrate":
        call_command("migrate", interactive=False)
        return
    if action != "serve":
        raise ValueError("Expected migrate or serve")

    listen_port = port()
    call_command("migrate", check_unapplied=True, interactive=False)
    from railway_assets import bucket, hydrate
    from triage.model_registry import get_mode1_engine, get_mode2_predictor, get_mode3_predictor
    from waitress import serve

    try:
        hydrate(*bucket())
    except Exception as exc:
        # SDK exceptions can include credential identifiers, URLs or response bodies.
        raise RuntimeError(f"Private model provisioning failed ({type(exc).__name__})") from None
    get_mode1_engine()
    get_mode2_predictor()
    get_mode3_predictor()
    print("Models ready. Starting Railway API.", flush=True)
    # Public HTTP only, never add a TCP proxy. Railway terminates TLS and
    # overwrites X-Forwarded-Proto. Do not trust forwarded host or client chains.
    serve(application, host="0.0.0.0", port=listen_port, threads=6,
          trusted_proxy="*", trusted_proxy_count=1, trusted_proxy_headers={"x-forwarded-proto"},
          clear_untrusted_proxy_headers=True, expose_tracebacks=False,
          max_request_header_size=16384, max_request_body_size=13 * 1024**2 + 1,
          inbuf_overflow=14 * 1024**2, connection_limit=16, channel_timeout=65)


if __name__ == "__main__":
    main(sys.argv[1])
