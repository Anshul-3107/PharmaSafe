"""Bounded per-process counters. Never retain request or account data."""
import logging
from collections import deque
from threading import Lock
from time import monotonic

logger = logging.getLogger("pharmasafe.alerts")


class SecurityMonitor:
    limits = {"login_rejected": 8, "access_denied": 20, "throttled": 5,
              "service_failure": 3, "internal_error": 1}

    def __init__(self):
        self.lock = Lock()
        self.events = {key: deque(maxlen=n) for key, n in self.limits.items()}
        self.next_alert = {}

    def observe(self, path, status):
        if status == 400 and path == "/api/v1/auth/login/":
            event = "login_rejected"
        elif status in (401, 403):
            event = "access_denied"
        elif status == 429:
            event = "throttled"
        elif status in (503, 504):
            event = "service_failure"
        elif status >= 500:
            event = "internal_error"
        else:
            return
        with self.lock:
            now = monotonic()
            window = self.events[event]
            window.append(now)
            if len(window) < window.maxlen or now - window[0] >= 60:
                return
            if now < self.next_alert.get(event, 0):
                return
            self.next_alert[event] = now + 300
        logger.warning("security_alert event=%s threshold=%d window_seconds=60",
                       event, window.maxlen)


monitor = SecurityMonitor()
