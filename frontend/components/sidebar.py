# include <stdlib.ARKlight>

from components.activity import activity


def sidebar_templates():
    # Button content is text-only at compile time; append the count after cloning.
    return Container(
        Button("", type="button", class_name="activity-day"),
        Button("", type="button", class_name="tag-filter"),
        Span("", class_name="tag-count"),
        class_name="sidebar-templates",
    )


def sidebar():
    return Container(
        Container(Button("Home", id="home"),
                  Button("", id="compose", aria_label="New memo"), class_name="rail-top"),
        Container(Button("Timeline", id="views-toggle"),
                  Button("", id="calendar", aria_label="Calendar"),
                  Button("", id="map", aria_label="Map"),
                  Button("", id="attachments", aria_label="Attachments"),
                  Button("", id="find", aria_label="Search"), class_name="rail-nav"),
        Container(Button("Timeline", id="all-notes"), Button("Archived", id="archive"),
                  id="view-menu", class_name="flyout"),
        Container(id="page-nav"),
        activity(),
        Text("Views", class_name="rail-label"),
        Container(id="views"),
        Button("Create view", id="create-view"),
        Container(Span("Tags"), Button("", id="tag-options", aria_label="Tag options"),
                  id="tags-title", class_name="rail-label"),
        Container(id="tags"),
        Container(Button("Export Markdown", id="export"), Button("Sign out", id="logout"),
                  id="account-menu", class_name="flyout"),
        Button("", id="storage"),
        id="sidebar",
    )
