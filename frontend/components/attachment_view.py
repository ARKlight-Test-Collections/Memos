# include <stdlib.ARKlight>


def attachment_template():
    return Container(
        Container(
            Text("Attachments", class_name="rail-label"),
            Button("☰ All", value="All"),
            Button("🖼 Media", value="Media"),
            Button("🎵 Audio", value="Audio"),
            Button("📄 Documents", value="Documents"),
            class_name="attachment-filters",
        ),
        Text("No attachments yet", class_name="page-empty"),
        Container(
            Heading("", level=2, class_name="month-title"),
            Container(class_name="attachment-grid"),
            class_name="attachment-month",
        ),
        Link("", href="/", class_name="attachment-row"),
        Image(src="", alt="", class_name="attachment-preview"),
        Span("", class_name="file-icon"),
        Span("", class_name="attachment-name"),
        class_name="attachment-template",
    )
