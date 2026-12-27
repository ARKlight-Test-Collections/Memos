# include <stdlib.ARKlight>

from components.activity import activity
from components.account import account_form
from components.memo import delete_dialog, memo_templates
from components.sidebar import sidebar
from components.timeline import timeline
from content.site_content import TITLE


def home():
    return Page(
        State("searchText", ""),
        Computed("searchTerm", deps=("searchText",), derive=Derive.trim("searchText")),
        account_form(),
        Container(
            sidebar(),
            timeline(),
            activity(),
            id="notebook",
        ),
        delete_dialog(),
        memo_templates(),
        Container(id="notifications", role="status", class_name="memo-toast"),
        title=TITLE,
        links=[{"rel":"stylesheet","href":"/assets/memos.css"}],
        scripts=[{"src":"/assets/memos.js"}],
    )
