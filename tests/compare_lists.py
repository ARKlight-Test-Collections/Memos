"""Compare continuation and exit using typed Markdown list markers."""
from functools import partial

from browser import run
from compare_formatting import exercise
from compare_tasks import compare


MARKERS = {"bullet":"- ", "number":"1. ", "task":"- [ ] ", "checked":"- [x] ",
           "exit":"- ", "orderedExit":"1. ", "taskExit":"- [ ] ", "soft":"- ",
           "star":"* ", "plus":"+ ", "start":"3. ",
           "nested":"- ", "nestedOrdered":"1. ", "nestedTask":"- [ ] ",
           "outdent":"- ", "outdentOrdered":"1. ", "outdentTask":"- [ ] ",
           "emptyChild":"- ", "softContinue":"- "}


def type_list(page, case, word):
    page.keyboard.type(MARKERS[case])
    page.keyboard.insert_text(word)
    if case.startswith(("nested", "outdent")) or case == "emptyChild":
        page.keyboard.press("Enter")
        page.keyboard.press("Tab")
        page.keyboard.insert_text("child")
        page.keyboard.press("Enter")
        if case.startswith("outdent"):
            page.keyboard.press("Shift+Tab")
        elif case == "emptyChild":
            page.keyboard.press("Enter")
        page.keyboard.insert_text("sibling")
        return
    if case == "softContinue":
        page.keyboard.press("Shift+Enter")
        page.keyboard.insert_text("continued")
    page.keyboard.press("Shift+Enter" if case == "soft" else "Enter")
    if case.lower().endswith("exit"):
        page.keyboard.press("Enter")
    page.keyboard.insert_text("second")


def lists(browser, origin, width):
    compare(browser, origin, width, scenario=partial(exercise, cases=MARKERS, enter_text=type_list))


if __name__ == "__main__":
    run(scenario=lists)
