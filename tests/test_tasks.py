import unittest

from backend.markdown import metadata, set_all_tasks, toggle_task


class MarkdownTasksTest(unittest.TestCase):
    def assert_task_metadata(self, content, has_tasks, has_incomplete):
        properties = metadata(content)["property"]
        self.assertEqual(properties["hasTaskList"], has_tasks)
        self.assertEqual(properties["hasIncompleteTasks"], has_incomplete)

    def test_bulk_changes_preserve_formatting_and_already_checked_case(self):
        content = "Intro\r\n- [ ] first\r\n* [X] second\r\n  + [ ] nested\r\n1. [ ] ordered\r\nOutro"
        checked = "Intro\r\n- [x] first\r\n* [X] second\r\n  + [x] nested\r\n1. [x] ordered\r\nOutro"
        unchecked = "Intro\r\n- [ ] first\r\n* [ ] second\r\n  + [ ] nested\r\n1. [ ] ordered\r\nOutro"
        self.assertEqual(set_all_tasks(content, True), checked)
        self.assertEqual(set_all_tasks(checked, True), checked)
        self.assertEqual(set_all_tasks(checked, False), unchecked)
        self.assertEqual(set_all_tasks(unchecked, False), unchecked)

    def test_quotes_nested_list_and_code(self):
        content = (
            "> - [x] quoted\n>   - [X] nested\n\n- - [x] inner\n\n"
            "> ```\n> - [x] code\n> ```\n\n"
            "Inline `- [x] not a task` text\n\n    - [x] indented code\n"
        )
        expected = (
            "> - [ ] quoted\n>   - [ ] nested\n\n- - [ ] inner\n\n"
            "> ```\n> - [x] code\n> ```\n\n"
            "Inline `- [x] not a task` text\n\n    - [x] indented code\n"
        )
        self.assertEqual(set_all_tasks(content, False), expected)
        self.assert_task_metadata(content, True, False)
        self.assert_task_metadata(expected, True, True)

    def test_toggle_uses_task_order_ignoring_code_and_non_tasks(self):
        content = "```\n- [ ] code\n```\n\n- ordinary\n- [ ] first\n  - [X] nested\n- [ ] last\n"
        self.assertEqual(toggle_task(content, 1, False), content.replace("[X] nested", "[ ] nested"))
        self.assertEqual(toggle_task(content, 2, True), content.replace("[ ] last", "[x] last"))
        for index in (-1, 3):
            with self.subTest(index=index), self.assertRaises(ValueError):
                toggle_task(content, index, True)

    def test_no_tasks_and_task_like_text(self):
        content = "[ ] paragraph\n\n- [z] invalid\n\n```\n- [ ] code\n```\n\n`- [x] inline`"
        self.assertEqual(set_all_tasks(content, True), content)
        self.assertEqual(set_all_tasks(content, False), content)
        self.assert_task_metadata(content, False, False)
        with self.assertRaises(ValueError):
            toggle_task(content, 0, True)

    def test_metadata_tracks_changes_without_losing_other_properties(self):
        content = "#work\n\n[link](https://example.com)\n\n- [ ] open\n- [X] done"
        checked = set_all_tasks(content, True)
        unchecked = toggle_task(checked, 1, False)
        self.assert_task_metadata(content, True, True)
        self.assert_task_metadata(checked, True, False)
        self.assert_task_metadata(unchecked, True, True)
        for text in (content, checked, unchecked):
            data = metadata(text)
            self.assertEqual(data["tags"], ["work"])
            self.assertTrue(data["property"]["hasLink"])


if __name__ == "__main__":
    unittest.main()
