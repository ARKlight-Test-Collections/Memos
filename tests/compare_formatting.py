"""Compare persisted Markdown after keyboard formatting on both servers."""
import secrets
from urllib.parse import urlsplit

from browser import run
from compare_tasks import compare


KEYS = ("Control+b", "Control+i", "Control+e", "Control+Shift+x", "Control+Shift+s", "Control+k")
CASES = (*KEYS, "partial", "paragraphs", "linebreak", "undo", "redo")


def format_text(page, case, word):
    key = case if case in KEYS else "Control+b"
    if case == "partial":
        page.keyboard.insert_text("before " + word + " after")
        for _ in " after":
            page.keyboard.press("ArrowLeft")
        for _ in word:
            page.keyboard.press("Shift+ArrowLeft")
    else:
        page.keyboard.insert_text(word)
        if case in ("paragraphs", "linebreak"):
            page.keyboard.press("Enter" if case == "paragraphs" else "Shift+Enter")
            page.keyboard.insert_text("second")
        page.keyboard.press("Control+a")
    page.keyboard.press(key)
    if case in ("undo", "redo"):
        page.keyboard.press("Control+z")
        if case == "redo":
            page.keyboard.press("Control+Shift+z")
    if key == "Control+k":
        link = page.locator('input[type="url"]:visible')
        link.fill("https://example.org/notes?a=1&b=2")
        link.press("Enter")


def exercise(browser, origin, width, upstream, cases=CASES, enter_text=format_text):
    page = browser.new_page(base_url=origin, viewport={"width": width, "height": 810})
    page.set_default_timeout(8000)
    try:
        credentials = dict(username="format" + secrets.token_hex(4), password=secrets.token_hex(16))
        headers = {"Origin": origin}
        if upstream:
            page.request.post("/api/users", data=credentials, headers=headers)
            token = page.request.post("/api/auth/signin", data={"passwordCredentials":credentials},
                                      headers=headers).json()
            headers["Authorization"] = "Bearer " + token["accessToken"]
            page.context.clear_cookies()
        page.goto("/auth" if upstream else "/")
        page.locator("form input:visible" if upstream else "#username").first.fill(credentials["username"])
        page.fill("input[type=password]", credentials["password"])
        page.click("button[type=submit]" if upstream else "#signup")
        editor = page.locator(
            "textarea:visible, [contenteditable=true]:visible" if upstream else "#editor"
        ).first
        results = {}
        for case in cases:
            word = f"sample{len(results):02d}"
            editor.wait_for()
            editor.focus()
            enter_text(page, case, word)
            with page.expect_response(lambda r: r.request.method == "POST"
                                      and urlsplit(r.url).path.endswith(("/api/memos", "/CreateMemo"))) as saved:
                page.keyboard.press("Control+Enter")
            assert saved.value.ok, saved.value.status
            page.locator("article").filter(has_text=word).first.wait_for()
            records = page.request.get("/api/memos", headers=headers).json()["memos" if upstream else "items"]
            results[case] = next(row["content"] for row in records if word in row["content"])
        print("reference" if upstream else "port", width, results, flush=True)
        return results
    finally:
        page.close()


def formatting(browser, origin, width):
    compare(browser, origin, width, scenario=exercise)


if __name__ == "__main__":
    run(scenario=formatting)
