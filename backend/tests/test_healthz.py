import json
import logging
from unittest import TestCase

from support import ApiHarness

from main import app
from models.database import get_db
from observability import JsonFormatter, request_id_var


class BrokenSession:
    def execute(self, *args, **kwargs):
        raise RuntimeError("database is down")


class HealthzTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()

    def tearDown(self):
        self.h.close()

    def test_healthz_ok(self):
        response = self.h.client.get("/healthz")
        self.assertEqual(200, response.status_code)
        self.assertEqual({"status": "ok", "db": "ok"}, response.json())

    def test_healthz_503_when_db_down(self):
        def broken():
            yield BrokenSession()

        app.dependency_overrides[get_db] = broken
        response = self.h.client.get("/healthz")
        self.assertEqual(503, response.status_code)
        self.assertEqual({"status": "degraded", "db": "error"}, response.json())

    def test_request_id_echoed(self):
        response = self.h.client.get("/healthz", headers={"X-Request-ID": "abc-123"})
        self.assertEqual("abc-123", response.headers["X-Request-ID"])

    def test_request_id_generated_when_missing(self):
        response = self.h.client.get("/healthz")
        self.assertEqual(32, len(response.headers["X-Request-ID"]))

    def test_unsafe_inbound_request_id_replaced(self):
        response = self.h.client.get("/healthz", headers={"X-Request-ID": "x" * 200})
        self.assertEqual(32, len(response.headers["X-Request-ID"]))


class JsonFormatterTests(TestCase):
    def test_log_line_is_json_with_request_id(self):
        token = request_id_var.set("req-9")
        try:
            record = logging.LogRecord("careerpilot", logging.WARNING, __file__, 1, "hello %s", ("world",), None)
            line = json.loads(JsonFormatter().format(record))
        finally:
            request_id_var.reset(token)
        self.assertEqual("hello world", line["message"])
        self.assertEqual("WARNING", line["level"])
        self.assertEqual("req-9", line["request_id"])
