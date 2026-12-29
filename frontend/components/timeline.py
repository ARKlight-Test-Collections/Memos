# include <stdlib.ARKlight>

from components.editor import MemoEditor
from components.calendar_view import calendar_view
from components.views import view_editor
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
        view_editor(),
        Button("Clear filters", id="clear-filters", class_name="chip",
               on_click=Action.reset("searchText")),
        Container(id="feed"),
        Container(
            Container(
                Show(Predicate.falsy("guideOpen"), Span("No memos yet · "),
                     Button("Welcome guide", id="open-guide", on_click=Action.set("guideOpen", True))),
                Show(Predicate.truthy("guideOpen"),
                     Span("Write your first memo above. Press Ctrl or ⌘ + Enter to save.")),
                id="empty-home"),
            Container(Strong("No matching memos"), Text("Try clearing your filters."), id="empty-filter"),
            Container(Strong("Nothing archived"), Text("Archived memos will appear here."), id="empty-archive"),
            id="empty", class_name="empty",
        ),
        id="timeline",
    )
