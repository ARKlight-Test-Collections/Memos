# include <stdlib.ARKlight>

from content.site_content import TITLE


def account_form():
    return Form(
        Heading(TITLE),
        Input(id="username", name="username", placeholder="Username",
              aria_label="Username", autocomplete="username", required=True),
        Input(id="password", name="password", type="password", placeholder="Password",
              aria_label="Password", autocomplete="current-password", required=True),
        Button("Sign in", id="login", type="submit"),
        Button("Sign up", id="signup", type="submit"),
        Text("", id="auth-message", role="status"),
        method="post", id="auth",
    )
