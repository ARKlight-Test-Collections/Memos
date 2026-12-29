# include <stdlib.ARKlight>


def calendar_view():
    return Container(
        Container(
            Button("Previous", id="cal-prev", aria_label="Previous month"),
            Button("Calendar", id="cal-title", aria_label="Select month"),
            Button("Next", id="cal-next", aria_label="Next month"),
            Button("Today", id="cal-today"),
            class_name="cal-header",
        ),
        Container(id="cal-grid"),
        Container(
            Heading("", level=2, id="cal-date"),
            Container(id="cal-memos"),
            id="cal-panel",
        ),
        id="calendar-view",
    )
