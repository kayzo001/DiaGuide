"""Review-only permissions are checked by the API, independently of the frontend."""
import unittest
from unittest.mock import patch
from fastapi.testclient import TestClient
from diaguide import api,admin


class SessionScope(unittest.TestCase):
    def setUp(self):
        self.client=TestClient(api.app)
        self.auth={"Authorization":"Bearer example"}

    def test_session_is_protected(self):
        self.assertEqual(self.client.get("/admin/session").status_code,401)

    def test_logout_invalidates_session(self):
        with patch.dict(admin._tokens,{"example":1e15}):
            self.assertEqual(self.client.get("/admin/session",headers=self.auth).status_code,200)
            self.assertEqual(self.client.post("/admin/logout",headers=self.auth).status_code,200)
            self.assertEqual(self.client.get("/admin/session",headers=self.auth).status_code,401)

    def test_isolated_permissions(self):
        with patch.object(api,"REVIEW_ONLY",True), patch.object(admin,"check",return_value=True):
            self.assertTrue(self.client.get("/admin/session",headers=self.auth).json()["review_only"])
            for method,path in (("GET","status"),("POST","models"),("POST","reload"),
                                ("POST","submissions"),("GET","documents"),("DELETE","documents/example"),
                                ("GET","releases/DG-0016"),("POST","releases/DG-0016"),
                                ("POST","relations/test"),("GET","graph-stats")):
                with self.subTest(method=method,path=path):
                    result=self.client.request(method,"/admin/"+path,headers=self.auth)
                    self.assertEqual(result.status_code,403)

    def test_review_only_keeps_both_queues(self):
        with patch.object(api,"REVIEW_ONLY",True), patch.object(admin,"check",return_value=True), \
             patch.object(api.medical,"queue",return_value=[]),patch.object(api.conflicts,"queue",return_value=[]):
            for route in ("medical","conflicts"):
                self.assertEqual(self.client.get("/admin/"+route,headers=self.auth).status_code,200)

