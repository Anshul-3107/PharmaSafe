from unittest.mock import patch

from django.test import SimpleTestCase

from .monitoring import SecurityMonitor


class MonitorTests(SimpleTestCase):
    @patch("triage.monitoring.monotonic")
    def test_window_and_cooldown(self, clock):
        monitor = SecurityMonitor()
        clock.return_value = 0
        with self.assertNoLogs("pharmasafe.alerts"):
            for _ in range(7):
                monitor.observe("/api/v1/auth/login/", 400)
            clock.return_value = 61
            monitor.observe("/api/v1/auth/login/", 400)
        with self.assertLogs("pharmasafe.alerts") as logs:
            for _ in range(100):
                monitor.observe("/api/v1/auth/login/", 400)
            clock.return_value = 362
            for _ in range(8):
                monitor.observe("/api/v1/auth/login/", 400)
        self.assertEqual(len(logs.output), 2)
        self.assertIn("login_rejected", logs.output[0])

    def test_api_alert_omits_request_details(self):
        with patch("triage.privacy.monitor", SecurityMonitor()):
            with self.assertLogs("pharmasafe.alerts") as logs:
                for _ in range(20):
                    self.client.get("/api/v1/mode1/catalog/?secret=data")
        self.assertEqual(len(logs.output), 1)
        self.assertIn("access_denied", logs.output[0])
        self.assertNotIn("secret", logs.output[0])
