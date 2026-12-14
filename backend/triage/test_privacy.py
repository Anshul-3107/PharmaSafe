import logging
from unittest.mock import patch

from django.test import SimpleTestCase, override_settings

from .privacy import RequestLogFilter
from .views import HealthView


class PrivacyTests(SimpleTestCase):
    def test_access_log(self):
        record = logging.makeLogRecord(dict(msg="GET /?secret", request="secret", status_code=400))
        RequestLogFilter().filter(record)
        self.assertNotIn("secret", str(vars(record)))
        self.assertIn("400", record.getMessage())

    @override_settings(DEBUG=True)
    def test_api_failure(self):
        with patch.object(HealthView, "dispatch", side_effect=RuntimeError("private input")):
            with self.assertLogs("triage.privacy") as logs:
                response = self.client.get("/api/v1/health/")
        self.assertEqual(response.status_code, 500)
        self.assertNotIn("private input", str(logs.output))
        self.assertNotIn(b"private input", response.content)
        self.assertIn("no-store", response["Cache-Control"])
