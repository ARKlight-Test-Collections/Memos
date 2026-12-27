"""Compare memo task updates in the local reference and the FastAPI port."""
import os
import secrets
import socket
import subprocess
import tempfile
import time
from urllib.request import urlopen

from playwright.sync_api import expect
from browser import run

SOURCE = """**Packing** #trip

- [ ] Bag
  - [X] Passport
  - [ ] Charger

```
- [ ] Leave alone
```"""


def exercise(browser, origin, width, upstream):
    page = browser.new_page(base_url=origin, viewport={"width":width, "height":810})
    page.set_default_timeout(7000)
    credentials = {"username":"tasks"+secrets.token_hex(4), "password":secrets.token_hex(16)}
    headers = {"Origin":origin}

    def post(path, body):
        response = page.request.post(origin + path, data=body, headers=headers)
        assert response.ok, (path, response.status, response.text()[:240])
        return response.json()

    try:
        if upstream:
            post("/api/users", credentials)
            token = post("/api/auth/signin", {"passwordCredentials":credentials})
            headers["Authorization"] = "Bearer " + token["accessToken"]
        else:
            post("/api/signup", credentials)
        memo = post("/api/memos", {"content":SOURCE,"visibility":"PRIVATE"} if upstream else {"content":SOURCE})
        url = origin + "/api/" + memo["name"]
        if upstream:
            page.context.clear_cookies()
            page.goto("/auth")
            page.locator("form input:visible").first.fill(credentials["username"])
            page.fill("input[type=password]", credentials["password"])
            page.click("form button[type=submit]")
        else:
            page.goto("/")
        card = page.locator("article").filter(has_text="Packing").first
        boxes = card.get_by_role("checkbox")
        expect(boxes).to_have_count(3)

        def action(label):
            card.get_by_role("button",name="More",exact=True).click()
            page.get_by_role("menuitem",name=label,exact=True).click()

        def persisted(expected):
            for _ in range(50):
                response = page.request.get(url,headers=headers)
                assert response.ok, response.status
                value = response.json()["content"]
                if value == expected:
                    return
                time.sleep(.1)
            raise AssertionError((value,expected))

        boxes.nth(2).click()
        first = SOURCE.replace("[ ] Charger", "[x] Charger")
        persisted(first)
        action("Check all tasks")
        persisted(first.replace("[ ] Bag","[x] Bag"))
        action("Uncheck all tasks")
        persisted(SOURCE.replace("[X]", "[ ]"))
        page.reload()
        expect(boxes).to_have_count(3)
        for box in boxes.all():
            expect(box).not_to_be_checked()
        print("PASS", "reference" if upstream else "port",width,flush=True)
    except Exception:
        print(page.url,page.locator("body").aria_snapshot()[-1400:])
        raise
    finally:
        page.close()


def compare(browser, origin, width, scenario=exercise):
    with tempfile.TemporaryDirectory() as data:
        with socket.socket() as sock:
            sock.bind(("127.0.0.1",0))
            port = sock.getsockname()[1]
        reference = f"http://127.0.0.1:{port}"
        proc = subprocess.Popen([os.environ["MEMOS_REFERENCE"],"--addr","127.0.0.1",
                                 "--port",str(port),"--data",data],stdout=subprocess.DEVNULL)
        try:
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("Reference startup failed")
                try:
                    with urlopen(reference,timeout=1):
                        break
                except OSError:
                    time.sleep(.1)
            else:
                raise TimeoutError("Reference startup")
            expected = scenario(browser,reference,width,True)
            actual = scenario(browser,origin,width,False)
            assert actual == expected, (actual, expected)
        finally:
            proc.terminate()
            proc.wait(timeout=15)


if __name__ == "__main__":
    run(scenario=compare)
