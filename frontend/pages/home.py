# include <stdlib.ARKlight>

from components.account import account_form
from components.memo import delete_dialog, memo_templates
from components.sidebar import sidebar
from components.timeline import timeline
from content.site_content import TITLE


def home():
    return Page(
        State("searchText", ""),
        State("viewFilter", ""),
        State("guideOpen", False),
        Computed("searchTerm", deps=("searchText",), derive=Derive.trim("searchText")),
        account_form(),
        Container(
            sidebar(),
            timeline(),
            Button("", id="shade", aria_label="Close navigation"),
            id="notebook",
        ),
        delete_dialog(),
        memo_templates(),
        Container(id="notifications", role="status", class_name="memo-toast"),
        title=TITLE,
        links=[{"rel":"icon","href":"/assets/favicon.svg"},
               {"rel":"stylesheet","href":"/assets/memos.css"},
               {"rel":"stylesheet","href":"/assets/calendar.css"},
               {"rel":"stylesheet","href":"/assets/year-picker.css"}],
        scripts=[{"type":"module", "src":"/assets/browser/main.js"}],
    )
