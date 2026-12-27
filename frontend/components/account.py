# include <stdlib.ARKlight>

from content.site_content import TITLE


def account_form():
    return Form(
        Heading(TITLE), Heading("Sign in", level=2),
        Span("Username"),
        Input(id="username", name="username",
              aria_label="Username", autocomplete="username", required=True),
        Span("Password"),
        Container(Input(id="password", name="password", type="password",
              aria_label="Password", autocomplete="current-password", required=True),
              Button("", type="button", id="reveal", aria_label="Show password"), class_name="password"),
        Button("Sign in", id="login", type="submit"),
        Container(Span("Don't have an account? "), Button("Sign up", id="signup", type="submit"),
                  class_name="signup-line"),
        Text("", id="auth-message", role="status"),
        Footer(Span("English", class_name="language"),
               Container(Button("", type="button", id="system", aria_label="System theme"),
                         Button("", type="button", id="light", aria_label="Light theme"),
                         Button("", type="button", id="dark", aria_label="Dark theme"),
                         class_name="themes")),
        method="post", id="auth",
    )
