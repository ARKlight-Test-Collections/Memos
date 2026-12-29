# include <stdlib.ARKlight>


def calendar_day_template():
    # ARKlight buttons accept only text. The browser moves these siblings inside the button.
    return Container(
        Button("", type="button", class_name="cal-cell"),
        Span("", class_name="cal-num"),
        Span("", class_name="cal-preview", aria_hidden="true"),
        Link("", href="/", class_name="cal-month"),
        Strong("", class_name="month-name"),
        Container(class_name="mini-days", aria_hidden="true"),
        Span("", class_name="mini-day"),
        Container(*[Span(name, class_name="cal-weekday") for name in
                    ("Sun", "Mon", "Tue", "Wed", "Thu", "Fri", "Sat")],
                  class_name="cal-weekdays"),
        class_name="cal-template",
    )


def calendar_view():
    return Container(
        Container(
            Button("Previous", id="cal-prev", aria_label="Previous month"),
            Button("Calendar", id="cal-title", aria_label="Select month"),
            Button("Next", id="cal-next", aria_label="Next month"),
            Button("Today", id="cal-today"),
            class_name="cal-header",
        ),
        Dialog(
            Header(
                Heading("", level=2, id="year-title", aria_live="polite"),
                Link("‹", href="/", id="year-prev", aria_label="Previous year"),
                Link("›", href="/", id="year-next", aria_label="Next year"),
                class_name="year-header",
            ),
            Container(id="year-months", role="group"),
            id="cal-picker", aria_label="Select month", tabindex="-1",
        ),
        Container(id="cal-grid"),
        Container(
            Heading("", level=2, id="cal-date"),
            Container(id="cal-memos"),
            id="cal-panel",
        ),
        id="calendar-view",
    )
