# include <stdlib.ARKlight>
# define FORMAT_BUTTON -> {"type": "button", "aria_controls": prefix + "editor"}

from content.site_content import EDITOR_HINT


@component(mode="macro", props={"inline": Prop(default=False)})
def MemoEditor(inline=False):
    """One checked ARKlight template for independent create and edit sessions."""
    prefix = "edit-" if inline else ""
    controls = [
        Button("B", class_name="bold", title="Bold", aria_label="Bold", value="**",
               aria_keyshortcuts="Control+B Meta+B", **FORMAT_BUTTON),
        Button("I", class_name="italic", title="Italic", aria_label="Italic", value="*",
               aria_keyshortcuts="Control+I Meta+I", **FORMAT_BUTTON),
        Button("<>", title="Inline code", aria_label="Inline code", value="`",
               aria_keyshortcuts="Control+E Meta+E", **FORMAT_BUTTON),
        Button("S", class_name="strike", title="Strikethrough", aria_label="Strikethrough",
               value="~~", aria_keyshortcuts="Control+Shift+X Meta+Shift+X Control+Shift+S Meta+Shift+S",
               **FORMAT_BUTTON),
        Button("Link", class_name="link-tool", title="Link", aria_keyshortcuts="Control+K Meta+K",
               aria_haspopup="dialog", **FORMAT_BUTTON),
        Button("#", class_name="tag", title="Tag", aria_label="Tag", **FORMAT_BUTTON),
    ]
    notices = []
    if inline:
        controls.append(Button("Cancel", id="cancel-edit"))
        notices.append(Container(
            Span("This memo changed since you started this draft."),
            Button("Keep my draft", id="keep-draft"),
            Button("Use the current memo", id="use-current"),
            id="draft-conflict", role="status",
        ))
    controls.append(Button("Save", id=prefix + "save", class_name="save"))
    return Container(
        *notices,
        Textarea(id=prefix + "editor", class_name="memo-input", rows=1,
                 aria_label="Edit memo" if inline else "Memo content",
                 placeholder=EDITOR_HINT),
        Container(
            Input(type="url", aria_label="Link", placeholder="Paste or type a link…"),
            Button("Remove link", type="button"),
            class_name="link-panel", role="dialog", aria_label="Link", aria_hidden="true",
        ),
        Container(Button("", class_name="add-tool", aria_label="Formatting"),
                  Button("Only me", class_name="privacy", title="Private notebook", disabled=True),
                  Container(*controls[:6], class_name="format-tools"),
                  *controls[6:], class_name="memo-tools"),
        id="inline-editor" if inline else "composer",
    )
