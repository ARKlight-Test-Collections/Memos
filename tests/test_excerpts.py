import unittest

from backend.markdown import card_content, metadata


class CalendarExcerptTests(unittest.TestCase):
    def check(self, source, text, code=False):
        self.assertEqual(card_content(source)["calendarExcerpt"], {"text": text, "isCode": code})

    def test_prose(self):
        self.check("# Morning\n\nA **quiet** walk with [a friend](/friend).\n"
                   "~~Later~~: `#work`, #tag and @raj.\n\n![caption](/photo)",
                   "Morning\nA quiet walk with a friend.\nLater: #work, #tag and @raj.")

    def test_null_without_prose(self):
        for source in ("", " \n", "---", "[![caption](/photo)](/link)", "<div>hidden</div>",
                       "[^ref]", "[photo]: /photo", "![alt](javascript:example)"):
            with self.subTest(source=source):
                self.assertIsNone(card_content(source)["calendarExcerpt"])

    def test_first_readable_top_level_block_controls_code_flag(self):
        self.check("![alt](/img)\n\n---\n\n```js\nconst a = 1;\n  go();\n```\n\nDone",
                   "const a = 1;\n  go();\nDone", True)
        self.check("    indented code", "indented code", True)
        self.check("> ```\n> x\n> ```", "x")
        self.check("`inline`\n\n    code", "inline\ncode")

    def test_list_and_table(self):
        self.check("- [x] **Ship**\n  - [ ] Verify\n- later\n\n| A | B |\n|---|---|\n| c | d |",
                   "Ship\nVerify\nlater\nA\nB\nc\nd")
        self.check("[x] not a task", "[x] not a task")

    def test_alert_only_at_start_of_quote(self):
        self.check("> [!wArNiNg]\n> Back up.", "Back up.")
        for first in ("[!NOTE] inline", "`[!NOTE]`", "[[!NOTE]](/link)"):
            with self.subTest(first=first):
                self.check("> " + first + "\n> next", ("[!NOTE] inline" if "inline" in first else "[!NOTE]") + "\nnext")

    def test_footnotes_and_reference_links(self):
        self.check("Test[^1]\n\n[^1]: very **important**\n\n    second [paragraph][link] ![alt][link]\n\n[link]: /url",
                   "Test\nvery important\nsecond paragraph")
        self.check("[^short]: one", "one")
        self.check("`[^1]` and \\[^1]", "[^1] and [^1]")

    def test_html_and_math(self):
        self.check("a <b>word</b> <img alt='skip'> here\n\n<div>hidden</div>", "a word  here")
        self.check("`<b>` &lt;i&gt;", "<b> <i>")
        self.check("$$\nx_{a} + y\n$$", "x_{a} + y")
        self.check("Costs $2 and $3.", "Costs $2 and $3.")

    def test_length_limit(self):
        self.check("😀" * 140, "😀" * 140)
        self.check("😀" * 140 + "x", "😀" * 140 + "…")
        self.check("a" * 279 + " next", "a" * 279 + "…")

    def test_excerpt_does_not_change_rendered_card_or_metadata(self):
        card = card_content("- [x] Done\n\n<script>text</script>")
        self.assertEqual(card["calendarExcerpt"]["text"], "Done")
        self.assertIn("data-task", str(card["blocks"]))
        self.assertIn("<script>text</script>", str(card["blocks"]))
        self.assertNotIn("calendarExcerpt", metadata("Done"))
