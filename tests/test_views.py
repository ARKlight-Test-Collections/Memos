import sqlite3
import unittest

from fastapi import FastAPI
from fastapi.testclient import TestClient


class SavedViews(unittest.TestCase):
    url = "/api/users/alice/views"
    payload = {"title": "Work", "filter": 'tag in ["work"]'}

    def setUp(self):
        from backend import userdata

        db = sqlite3.connect(":memory:", check_same_thread=False)
        self.addCleanup(db.close)
        db.row_factory = sqlite3.Row
        db.executescript("""
            CREATE TABLE users(id INTEGER PRIMARY KEY, username TEXT);
            INSERT INTO users VALUES (1, 'alice'), (2, 'bob');
        """)
        userdata.init(db)
        self.user = dict(id=1, username="alice", state="NORMAL")
        app = FastAPI()
        app.include_router(userdata.router)
        app.dependency_overrides[userdata.connection] = lambda: db
        app.dependency_overrides[userdata.current] = lambda: self.user
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def create(self, title):
        response = self.client.post(self.url, json=dict(self.payload, title=title))
        self.assertEqual(response.status_code, 200, response.text)
        return response.json()

    def test_order(self):
        reorder = self.url + ":reorder"
        self.assertEqual(self.client.post(reorder, json={"names": []}).json(), {"memoViews": []})
        a, b = self.create("A"), self.create("B")
        names = [b["name"], a["name"]]
        self.assertEqual(self.client.post(reorder, json={"names": names}).json(), {"memoViews": [b, a]})
        for value, code in [
            (names[:1], 9), (names[:1] * 2, 9), ([names[0], "users/alice/views/missing"], 9),
            (["users/bob/views/x"], 3), ([names[0] + "/extra"], 3),
            (["users/alice/views/"], 3), ([None], 3), (names[0], 3),
        ]:
            with self.subTest(value=value):
                response = self.client.post(reorder, json={"names": value})
                self.assertEqual(response.status_code, 400)
                self.assertEqual(response.json()["code"], code)
                self.assertEqual(self.client.get(self.url).json()["memoViews"], [b, a])
        c = self.create("C")
        self.assertEqual(self.client.get(self.url).json()["memoViews"], [b, a, c])

    def test_validation(self):
        url = self.url + "?validateOnly=true"
        preview = self.client.post(url, json=self.payload).json()
        self.assertEqual(preview["title"], "Work")
        self.assertEqual(self.client.get("/api/" + preview["name"]).status_code, 404)
        for fields in [{"title": ""}, {"filter": ""}, {"filter": "invalid))"},
                       {"icon": {}}, {"icon": {"emoji": "abc"}},
                       {"icon": {"lucide": "Bad Name"}}, {"icon": {"emoji": "⭐", "lucide": "star"}}]:
            with self.subTest(fields=fields):
                self.assertEqual(self.client.post(url, json=self.payload | fields).status_code, 400)
        self.assertEqual(self.client.get(self.url).json()["memoViews"], [])

    def test_patch_and_delete(self):
        view = self.create("A")
        url = "/api/" + view["name"]
        icon = {"lucide": "book-open"}
        updated = self.client.patch(url, json={"icon": icon}).json()
        self.assertEqual(updated, view | {"icon": icon})
        for mask in ["", "name", "icon.emoji", "title,filter"]:
            with self.subTest(mask=mask):
                response = self.client.patch(url, params={"updateMask": mask}, json={"title": "B"})
                self.assertEqual(response.status_code, 400)
        self.assertEqual(self.client.get(url).json(), updated)
        self.assertEqual(self.client.patch(url, json={"icon": None}).json(), view)
        self.assertEqual(self.client.delete(url).json(), {})
        self.assertEqual(self.client.delete(url).status_code, 404)

    def test_owner(self):
        view = self.create("Private")
        self.user = dict(id=2, username="bob", state="NORMAL")
        self.assertEqual(self.client.get(self.url).status_code, 403)
        self.assertEqual(self.client.post(self.url + ":reorder", json={"names": []}).status_code, 403)
        self.assertEqual(self.client.get("/api/" + view["name"]).status_code, 403)
        self.assertEqual(self.client.get("/api/" + view["name"].replace("alice", "bob")).status_code, 404)
        self.user = None
        self.assertEqual(self.client.get(self.url).status_code, 401)
