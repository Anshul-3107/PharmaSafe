import hashlib
import io
import os
import tempfile
from pathlib import Path
from unittest.mock import Mock, patch

from django.conf import settings
from django.core.exceptions import ImproperlyConfigured
from django.db import DatabaseError
from django.http import JsonResponse
from django.test import RequestFactory, SimpleTestCase, TestCase, override_settings

import railway_assets
from railway_server import port
from pharmasafe_api.railway_config import PROBE_HOST, READY_PATH, RailwayEdge, database_config


class DeploymentTests(SimpleTestCase):
    def test_private_postgres_only(self):
        db = database_config("postgresql://app:a%40b%2Fc@postgres.railway.internal:5432/pharma")
        self.assertEqual(db["PASSWORD"], "a@b/c")
        self.assertEqual(db["ENGINE"], "django.db.backends.postgresql")
        self.assertEqual(db["NAME"], "pharma")
        self.assertEqual(db["OPTIONS"]["sslmode"], "require")
        for value in ("", "sqlite:///file", "postgres://a:b@public.example/db",
                      "postgres://a:b@pg.railway.internal/db?sslmode=disable",
                      "postgres://a:b@pg.railway.internal:bad/db"):
            with self.assertRaises(ImproperlyConfigured):
                database_config(value)

    def test_port(self):
        with patch.dict(os.environ, PORT="4312"):
            self.assertEqual(port(), 4312)
        with patch.dict(os.environ, PORT="65536"):
            with self.assertRaises(ValueError):
                port()

    @override_settings(ALLOWED_HOSTS=["api.example.test", PROBE_HOST])
    def test_edge(self):
        edge = RailwayEdge(lambda req: JsonResponse({"ip": req.META["REMOTE_ADDR"]}))
        rf = RequestFactory()
        request = rf.get("/", secure=True, HTTP_HOST="api.example.test",
                         HTTP_X_REAL_IP="192.0.2.8", HTTP_X_FORWARDED_FOR="192.0.2.9")
        self.assertEqual(edge(request).status_code, 200)
        self.assertEqual(request.META["REMOTE_ADDR"], "192.0.2.8")
        request.META["HTTP_X_REAL_IP"] = "garbage"
        self.assertEqual(edge(request).status_code, 400)
        self.assertEqual(edge(rf.get("/api/v1/auth/login/", HTTP_HOST=PROBE_HOST)).status_code, 404)
        self.assertEqual(edge(rf.get(READY_PATH, HTTP_HOST=PROBE_HOST)).status_code, 200)

    def test_model_inventory(self):
        import json
        pins = json.loads((settings.PROJECT_ROOT / "services/model_hashes.json").read_bytes())
        self.assertEqual(len(railway_assets.FILES), 20)
        for path, info in railway_assets.FILES.items():
            self.assertRegex(info["sha256"], r"^[a-f0-9]{64}$")
            if path.startswith("artifacts/") or path.endswith(".onnx"):
                self.assertEqual(pins[path], info["sha256"])

    def test_upload_rejects_unverified_weights_before_contacting_bucket(self):
        info = {"sha256": hashlib.sha256(b"known").hexdigest(), "size": 5}
        with patch.object(railway_assets, "FILES", {"test.pt": info}), patch.object(
                railway_assets, "local_source", return_value=io.BytesIO(b"other")), patch.object(
                railway_assets, "bucket") as bucket:
            with self.assertRaises(ValueError):
                railway_assets.upload_models()
            bucket.assert_not_called()

    def test_upload_only_uses_inventory_and_normalizes_adapter(self):
        data = b"{}\n"
        info = {"sha256": hashlib.sha256(data).hexdigest(), "size": len(data)}
        sent = []
        client = Mock()
        client.put_object.side_effect = lambda **kw: sent.append(
            (kw["Bucket"], kw["Key"], kw["Body"].read(), kw["ContentLength"]))
        with tempfile.TemporaryDirectory() as folder, patch.object(
                railway_assets, "ROOT", Path(folder)), patch.object(
                railway_assets, "FILES", {railway_assets.CANDIDATE: info}), patch.object(
                railway_assets, "bucket", return_value=(client, "private")):
            path = Path(folder) / railway_assets.CANDIDATE
            path.parent.mkdir(parents=True)
            path.write_bytes(b"{}\r\n")
            (path.parent / "ignore.pt").write_bytes(b"unused")
            railway_assets.upload_models()
        self.assertEqual(sent, [("private", "pharmasafe/sha256/" + info["sha256"], data, len(data))])

    def test_bucket_verifies_before_replace_and_reuses_cache(self):
        info = {"sha256": hashlib.sha256(b"model").hexdigest(), "size": 5}
        client = Mock()
        with tempfile.TemporaryDirectory() as directory, patch.object(
                railway_assets, "FILES", {"test.pt": info}):
            root = Path(directory)
            target = root / "test.pt"
            target.write_bytes(b"older")
            for data in (b"wrong", b"ab", b"toolong"):
                client.get_object.return_value = {"Body": io.BytesIO(data), "ContentLength": 5}
                with self.assertRaises(ValueError):
                    railway_assets.hydrate(client, "private", root)
                self.assertEqual(target.read_bytes(), b"older")
                self.assertEqual(list(root.iterdir()), [target])
            client.reset_mock()
            client.get_object.return_value = {"Body": io.BytesIO(b"model"), "ContentLength": 5}
            railway_assets.hydrate(client, "private", root)
            railway_assets.hydrate(client, "private", root)
            self.assertEqual(target.read_bytes(), b"model")
            client.get_object.assert_called_once_with(Bucket="private", Key=railway_assets.object_key(info))


@override_settings(ALLOWED_HOSTS=["testserver", PROBE_HOST], SECURE_SSL_REDIRECT=True,
                   SECURE_REDIRECT_EXEMPT=["^api/v1/ready/$"],
                   MIDDLEWARE=["pharmasafe_api.railway_config.RailwayEdge", *settings.MIDDLEWARE])
class ReadinessTests(TestCase):
    @patch("triage.views.loaded_status")
    def test_ready_only_after_models_and_database(self, loaded):
        loaded.return_value = {"mode1_loaded": True, "mode2_loaded": True, "mode3_loaded": False}
        self.assertEqual(self.client.get(READY_PATH, HTTP_HOST=PROBE_HOST).status_code, 503)
        loaded.return_value["mode3_loaded"] = True
        response = self.client.get(READY_PATH, HTTP_HOST=PROBE_HOST)
        self.assertEqual(response.json(), {"status": "ready"})
        self.assertIn("no-store", response["Cache-Control"])
        self.assertEqual(self.client.post(READY_PATH, secure=True).status_code, 405)
        self.assertEqual(self.client.get("/api/v1/health/").status_code, 301)
        self.assertEqual(self.client.get("/api/v1/health/", HTTP_HOST=PROBE_HOST).status_code, 404)
        with patch("triage.views.connection.cursor", side_effect=DatabaseError("private")):
            response = self.client.get(READY_PATH, secure=True)
            self.assertEqual(response.status_code, 503)
            self.assertEqual(response.json(), {"status": "unavailable"})
