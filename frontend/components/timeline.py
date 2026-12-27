# include <stdlib.ARKlight>

from components.editor import MemoEditor
from content.site_content import SEARCH_HINT


def timeline():
    return Container(
        Container(
            Heading("Home", id="title"),
            Container(
                Input(id="search", type="search", placeholder=SEARCH_HINT,
                      aria_label="Search memos", bind_value=Bind.model("searchText")),
                Show(Predicate.truthy("searchTerm"),
                     Button("×", id="clear-search", aria_label="Clear search",
                            on_click=Action.reset("searchText"))),
                id="search-box",
            ),
            id="top",
        ),
        MemoEditor(),
        Text("", id="status", role="status"),
        Container(id="feed"),
        id="timeline",
    )
