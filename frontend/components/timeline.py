# include <stdlib.ARKlight>

from components.editor import MemoEditor
from components.calendar_view import calendar_view
from content.site_content import SEARCH_HINT


def timeline():
    return Container(
        Container(
            Button("", id="drawer", aria_label="Open navigation"),
            Button("Home", id="title"),
            id="top",
        ),
        Container(
            Input(id="search", type="search", placeholder=SEARCH_HINT,
                  aria_label="Search memos", bind_value=Bind.model("searchText")),
            Show(Predicate.truthy("searchTerm"),
                 Button("×", id="clear-search", aria_label="Clear search",
                        on_click=Action.reset("searchText"))),
            id="search-box",
        ),
        MemoEditor(),
        Text("", id="status", role="status"),
        calendar_view(),
        Container(id="feed"),
        id="timeline",
    )
