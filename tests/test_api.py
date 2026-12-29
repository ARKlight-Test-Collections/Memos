import os
import tempfile
import unittest

from fastapi.testclient import TestClient

temp = tempfile.TemporaryDirectory()
os.environ["MEMOS_DB"] = temp.name + "/test.sqlite"
from server import app


class Contract(unittest.TestCase):
    def test_notebook(self):
        a, b = TestClient(app), TestClient(app)
        for client, name in [(a, "alice"), (b, "bob")]:
            creds = dict(username=name, password="sample-pass")
            self.assertEqual(client.post("/api/signup", json=creds).status_code, 403)
            client.headers["Origin"] = "http://testserver"
            self.assertEqual(client.post("/api/signup", json=creds).status_code, 200)
        for text in ["one", "two", "three"]:
            memo = a.post("/api/memos", json={"content":text}).json()
        url = "/api/" + memo["name"]
        for method in ["GET", "PATCH", "DELETE"]:
            args = {"json":{"pinned": True}} if method == "PATCH" else {}
            self.assertEqual(b.request(method, url, headers={"If-Match":'"1"'}, **args).status_code, 404)
        self.assertEqual(b.get("/api/memos").json()["items"], [])
        self.assertEqual(a.delete(url).status_code, 428)
        a.headers["If-Match"] = '"1"'
        active = a.post("/api/memos", json={"content":"active"}).json()
        active_url = "/api/" + active["name"]
        self.assertEqual(a.delete(active_url).status_code, 204)
        self.assertEqual(a.get(active_url).status_code, 404)
        self.assertEqual(a.patch(url, json={"pinned": True}).status_code, 200)
        self.assertEqual(a.delete(url).status_code, 409)
        self.assertEqual(a.patch(url, json={"content":"stale"}).status_code, 409)
        page = a.get("/api/memos?limit=2").json()
        self.assertEqual([m["content"] for m in page["items"]], ["three","two"])
        last = a.get("/api/memos", params={"cursor":page["nextCursor"]}).json()
        self.assertEqual([m["content"] for m in last["items"]], ["one"])
        self.assertIsNone(last["nextCursor"])
        a.headers["If-Match"] = '"2"'
        self.assertEqual(a.patch(url, json={"state":"ARCHIVED"}).status_code, 200)
        a.headers["If-Match"] = '"3"'
        self.assertEqual(a.patch(url, json={"content":"invalid"}).status_code, 409)
        self.assertEqual(a.delete(url).status_code, 204)
        self.assertEqual(a.get(url).status_code, 404)
        token = a.cookies.get("memos_session")
        a.delete("/api/session")
        a.cookies.set("memos_session", token)
        self.assertEqual(a.get("/api/memos").status_code, 401)


    def test_private_library_metadata(self):
        owner, other = (TestClient(app, headers={"Origin": "http://testserver"}) for _ in range(2))
        for client, username in [(owner, "files"), (other, "visitor")]:
            response = client.post("/api/signup", json={"username": username, "password": "test-password"})
            self.assertEqual(response.status_code, 200)
        memo = owner.post("/api/memos", json={"content": "Files"}).json()
        expected = {
            "trip.JpEg": ("Media", True), "picture.svg": ("Media", False),
            "clip.webm": ("Media", False), "audio.MP3": ("Audio", False),
            "png": ("Documents", False), "draft.png.txt": ("Documents", False),
        }
        for filename in expected:
            upload = owner.post("/api/" + memo["name"] + "/files", files={"file": (filename, b"demo")},
                                headers={"If-Match": f'"{memo["revision"]}"'})
            self.assertEqual(upload.status_code, 200)
            memo = upload.json()
        files = owner.get("/api/attachments").json()["attachments"]
        self.assertEqual({f["filename"]: (f["kind"], f["previewable"]) for f in files}, expected)
        self.assertEqual(other.get("/api/attachments").json()["attachments"], [])
        self.assertEqual(other.get("/api/files/" + files[0]["id"]).status_code, 404)

    def test_views_and_tasks(self):
        client = TestClient(app, headers={"Origin":"http://testserver"})
        self.assertEqual(client.post("/api/signup",json={"username":"tester","password":"test-password"}).status_code,200)
        memo = client.post("/api/memos", json={"content":"- [ ] buy **tea** #shop/list\n\n<script>alert(1)</script>"}).json()
        self.assertIn("shop", memo["tags"])
        self.assertTrue(memo["property"]["hasIncompleteTasks"])
        html = client.post("/api/preview",json={"content":memo["content"]}).json()["html"]
        self.assertNotIn("<script>", html)
        self.assertIn("<strong>tea</strong>", html)
        self.assertIn('data-task="0"', html)
        expr = '"shop" in tags && has_incomplete_tasks && content.contains("TEA")'
        response = client.get("/api/memos",params={"filter":expr})
        self.assertEqual(response.status_code,200,response.text)
        self.assertEqual(len(response.json()["items"]),1)
        views = "/api/users/tester/views"
        result = client.post(views,json={"title":"Shopping","filter":expr})
        self.assertEqual(result.status_code,200,result.text)
        url = "/api/"+result.json()["name"]
        self.assertEqual(client.patch(url,json={"title":"Groceries"}).json()["title"],"Groceries")
        self.assertEqual(client.delete(url).status_code,200)
        tasks = "/api/"+memo["name"]+"/tasks"
        change = dict(json={"index":0,"checked":True},headers={"If-Match":'"1"'})
        self.assertIn("[x]",client.patch(tasks,**change).json()["content"])
        self.assertEqual(client.patch(tasks,**change).status_code,409)
        self.assertEqual(client.get("/api/memos",params={"filter":expr}).json()["items"],[])

    def test_spaces_and_identity(self):
        client = TestClient(app, headers={"Origin":"http://testserver"})
        creds = {"username":"planner","password":"test-password"}
        self.assertEqual(client.post("/api/users",json=creds).status_code,200)
        result = client.post("/api/auth/signin",json={"passwordCredentials":creds})
        self.assertEqual(result.status_code,200,result.text)
        client.headers["Authorization"] = "Bearer " + result.json()["accessToken"]
        self.assertEqual(client.get("/api/users/planner").json()["username"],"planner")
        result = client.post("/api/spaces",json={"title":"Planning"})
        self.assertEqual(result.status_code,200,result.text)
        url = "/api/"+result.json()["name"]
        self.assertEqual(client.get(url).json()["title"],"Planning")
        self.assertEqual(client.patch(url,json={"title":"Work"}).json()["title"],"Work")
        self.assertEqual(TestClient(app).get(url).status_code,401)
