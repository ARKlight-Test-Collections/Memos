# include <stdlib.ARKlight>

from pages.home import home

site = Site(name="Memos", max_width="100%", bg="#f7f8fa", button_text="#263530")


@site.page("/")
def home_page():
    return home()
