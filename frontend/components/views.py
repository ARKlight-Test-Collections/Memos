# include <stdlib.ARKlight>


def view_templates():
    def row(delete_label):
        return Container(
            Button("", type="button", class_name="view-open"),
            Button(delete_label, type="button", class_name="view-delete"),
            class_name="view-row",
        )

    return Container(
        Container(row("×"), class_name="view-sidebar"),
        Container(row("Delete"), class_name="view-actions"),
        Container(Heading("Manage", level=2), class_name="view-form view-manager"),
        class_name="view-templates",
    )


def view_editor():
    examples = [
        ("Pinned", "pinned"),
        ("Tagged work", '"work" in tags'),
        ("Last 24 hours", 'created_ts >= now - duration("24h")'),
        ("Has tasks", "has_task_list"),
    ]
    return Container(
        Heading("Views"),
        Container(
            Heading("Create view", level=2, id="view-heading"),
            Label("Title", for_="view-title"),
            Input(id="view-title", placeholder="Pinned, Recent memos, Work"),
            Label("Icon", for_="view-icon"),
            Input(id="view-icon", placeholder="Emoji (optional)"),
            Label("Filter", for_="view-filter"),
            Textarea(id="view-filter", bind_value=Bind.model("viewFilter"),
                     placeholder='pinned && tag in ["work"]'),
            Text("", id="view-error", role="status", class_name="form-error"),
            Container(Button("Cancel", id="cancel-view"),
                      Button("Validate", id="validate-view"),
                      Button("Save", id="save-view", class_name="primary"),
                      class_name="form-actions"),
            class_name="view-form",
        ),
        Container(
            Heading("Expression examples", level=2),
            *[Button(name + " · " + code, value=name, class_name="example",
                     on_click=Action.set("viewFilter", code)) for name, code in examples],
            id="view-examples", class_name="view-form",
        ),
        id="view-editor",
    )
