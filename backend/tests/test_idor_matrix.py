from unittest import TestCase

from support import IDOR_MATRIX, ApiHarness, seed_owned_resources


class IdorMatrixTests(TestCase):
    def setUp(self):
        self.h = ApiHarness()
        owner = self.h.make_user("owner@example.com")
        self.ids = seed_owned_resources(self.h, owner)
        self.h.login_as(self.h.make_user("intruder@example.com"))

    def tearDown(self):
        self.h.close()

    def test_other_users_ids_return_404(self):
        for method, template, kind, body in IDOR_MATRIX:
            path = template.format(id=self.ids[kind])
            with self.subTest(method=method, path=template):
                kwargs = {"json": {key: self.ids[kind] if value == "{id}" else value for key, value in body.items()}} if body is not None else {}
                response = getattr(self.h.client, method)(path, **kwargs)
                self.assertEqual(404, response.status_code, response.text[:200])
