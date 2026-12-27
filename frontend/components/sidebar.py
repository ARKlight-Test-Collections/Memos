# include <stdlib.ARKlight>

from components.activity import activity


def sidebar():
    return Container(
        Container(Button("Home", id="home"),
                  Button("", id="compose", aria_label="New memo"), class_name="rail-top"),
        Container(Button("Timeline", id="views-toggle"),
                  Button("", id="calendar", aria_label="Calendar"),
                  Button("", id="map", aria_label="Map", disabled=True),
                  Button("", id="attachments", aria_label="Attachments", disabled=True),
                  Button("", id="find", aria_label="Search"), class_name="rail-nav"),
        Container(Button("Timeline", id="all-notes"), Button("Archived", id="archive"),
                  id="view-menu", class_name="flyout"),
        activity(),
        Text("Views", class_name="rail-label"),
        Button("Create view", id="create-view", disabled=True),
        Container(Span("Tags"), Button("", id="tag-options", aria_label="Tag options", disabled=True),
                  id="tags-title", class_name="rail-label"),
        Container(id="tags"),
        Container(Button("Export Markdown", id="export"), Button("Sign out", id="logout"),
                  id="account-menu", class_name="flyout"),
        Button("", id="storage"),
        id="sidebar",
    )
