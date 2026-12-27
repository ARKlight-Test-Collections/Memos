# include <stdlib.ARKlight>

from content.site_content import STORAGE_NOTICE, TITLE


def sidebar():
    return Container(
        Heading(TITLE, id="brand"),
        Button("Home", id="home"),
        Button("Archived", id="archive"),
        Button("Export Markdown", id="export"),
        Text("Tags", id="tags-title"),
        Container(id="tags"),
        Text(STORAGE_NOTICE, id="storage"),
        Button("Sign out", id="logout"),
        id="sidebar",
    )
