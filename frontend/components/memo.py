# include <stdlib.ARKlight>
# define MENU_ITEM -> {"role": "menuitem", "tabindex": "-1"}


from components.editor import MemoEditor
from components.calendar_view import calendar_day_template
from components.attachment_view import attachment_template
from components.map_view import map_template
from components.sidebar import sidebar_templates
from components.views import view_templates


def delete_dialog():
    return Dialog(
        Heading("Delete this memo?", level=2, id="delete-title"),
        Text("This also removes its attachments, links, and references. This can't be undone.",
             id="delete-description"),
        Footer(
            Button("Cancel", id="cancel-delete", autofocus=True),
            Button("Delete", id="confirm-delete", class_name="danger"),
        ),
        id="delete-dialog", class_name="delete-dialog", role="alertdialog",
        aria_labelledby="delete-title", aria_describedby="delete-description",
    )


def action_menu():
    return Container(
        Button("•••", class_name="more", aria_label="More",
               aria_haspopup="menu", aria_expanded="false"),
        Container(
            Button("Edit", class_name="edit", **MENU_ITEM),
            Button("Check all tasks", class_name="check-all", **MENU_ITEM),
            Button("Uncheck all tasks", class_name="uncheck-all", **MENU_ITEM),
            HorizontalRule(class_name="edit-divider"),
            Button("Pin", class_name="pin", **MENU_ITEM),
            Button("Set location", class_name="locate", **MENU_ITEM),
            Button("Unpin", class_name="unpin", **MENU_ITEM),
            Button("Archive", class_name="archive", **MENU_ITEM),
            Button("Restore", class_name="restore", **MENU_ITEM),
            HorizontalRule(),
            Button("Delete", class_name="danger", **MENU_ITEM),
            class_name="memo-menu", role="menu", aria_label="More",
        ),
    )


def memo_templates():
    # The client detaches this container before loading private records.
    # Descendants use classes so copies never duplicate a document ID.
    return Container(
        MemoEditor(inline=True),
        calendar_day_template(),
        attachment_template(),
        map_template(),
        view_templates(),
        sidebar_templates(),
        Text("Memo not found", class_name="missing-memo"),
        Article(
            Span("", class_name="pinned-mark", role="img", aria_label="Pinned"),
            Header(Link("", href="/", class_name="timestamp"),
                   Span("New", class_name="new-badge"), action_menu()),
            Container(class_name="body"),
            Container(class_name="files"),
            Container(
                Button("Attach file"),
                Input(type="file", aria_label="Attach file"),
                class_name="upload",
            ),
        ),
        id="memo-templates",
    )
