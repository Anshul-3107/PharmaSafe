"""Local USB and emulator testing only."""
import secrets

DEBUG = True
SECRET_KEY = secrets.token_urlsafe(64)
ALLOWED_HOSTS = ["127.0.0.1", "localhost", "[::1]", "10.0.2.2"]
