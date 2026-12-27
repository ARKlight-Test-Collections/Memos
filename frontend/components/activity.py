# include <stdlib.ARKlight>


def activity():
    return Container(
        Container(Span("", id="activity-title"),
                  Button("", id="prev", aria_label="Previous month"),
                  Button("", id="next", aria_label="Next month"), class_name="month"),
        Container(*[Span(letter) for letter in "SMTWTFS"], class_name="week"),
        Container(id="activity"),
        id="insights",
    )
