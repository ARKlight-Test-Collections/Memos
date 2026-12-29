"""Memos Markdown: safe HTML fragments, API metadata and source-preserving tasks."""

from __future__ import annotations

import re
import unicodedata
from html import escape
from html.parser import HTMLParser
from urllib.parse import quote, urlencode

from markdown_it import MarkdownIt
from markdown_it.renderer import RendererHTML
from markdown_it.rules_block.fence import make_fence_rule
from markdown_it.rules_core import StateCore
from markdown_it.token import Token
from markdown_it.tree import SyntaxTreeNode


# Generated from markdown/parser/tag_unicode_tables.go (Memos d45e355df).
# Unicode 17 additions to Python 3.12's XID_Continue and mark sets, plus
# Default_Ignorable and a prefix trie of all 3,944 fully qualified emoji.
# Match the longest sequence first, so embedded joiners survive as tag data.
_IGNORABLE = re.compile(
    r"[\xad\u034f\u061c\u115f\u1160\u17b4\u17b5\u180b-\u180f\u200b-\u200f\u202a-\u202e\u2060-\u206f"
    r"\u3164\ufe00-\ufe0f\ufeff\uffa0\ufff0-\ufff8\U0001bca0-\U0001bca3\U0001d173-\U0001d17a"
    r"\U000e0000-\U000e0fff]"
)
_NEW_XID = re.compile(
    r"[\u088f\u0897\u0c5c\u0cdc\u1acf-\u1add\u1ae0-\u1aeb\u1c89\u1c8a\u200c\u200d・\ua7cb-"
    r"\ua7cf\ua7d2\ua7d4\ua7da-\ua7dc\ua7f1･\U000105c0-\U000105f3\U00010940-\U00010959"
    r"\U00010d40-\U00010d65\U00010d69-\U00010d6d\U00010d6f-\U00010d85\U00010ec2-\U00010ec7"
    r"\U00010efa-\U00010efc\U00011380-\U00011389\U0001138b\U0001138e\U00011390-\U000113b5"
    r"\U000113b7-\U000113c0\U000113c2\U000113c5\U000113c7-\U000113ca\U000113cc-\U000113d3"
    r"\U000113e1\U000113e2\U000116d0-\U000116e3\U00011b60-\U00011b67\U00011bc0-\U00011be0"
    r"\U00011bf0-\U00011bf9\U00011db0-\U00011ddb\U00011de0-\U00011de9\U00011f5a\U00013460-"
    r"\U000143fa\U00016100-\U00016139\U00016d40-\U00016d6c\U00016d70-\U00016d79\U00016ea0-"
    r"\U00016eb8\U00016ebb-\U00016ed3\U00016ff2-\U00016ff6\U000187f8-\U000187ff\U00018cff"
    r"\U00018d09-\U00018d1e\U00018d80-\U00018df2\U0001ccf0-\U0001ccf9\U0001e5d0-\U0001e5fa"
    r"\U0001e6c0-\U0001e6de\U0001e6e0-\U0001e6f5\U0001e6fe\U0001e6ff\U0002b73a-\U0002b73f"
    r"\U0002cea2-\U0002cead\U0002ebf0-\U0002ee5d\U000323b0-\U00033479]"
)
_NEW_MARK = re.compile(
    r"[\u0897\u1acf-\u1add\u1ae0-\u1aeb\U00010d69-\U00010d6d\U00010efa-\U00010efc\U000113b8-"
    r"\U000113c0\U000113c2\U000113c5\U000113c7-\U000113ca\U000113cc-\U000113d0\U000113d2"
    r"\U000113e1\U000113e2\U00011b60-\U00011b67\U00011f5a\U0001611e-\U0001612f\U0001e5ee"
    r"\U0001e5ef\U0001e6e3\U0001e6e6\U0001e6ee\U0001e6ef\U0001e6f5]"
)
_EMOJI = re.compile(
    r"(?:[⌚⌛⏩-⏬⏰⏳◽◾☔☕♈-♓♿⚓⚡⚪⚫⚽⚾⛄⛅⛎⛔⛪⛲⛳⛵⛺⛽✅✨❌❎❓-❕❗➕-➗➰➿⬛⬜⭐⭕🀄🃏🆎🆑-🆚🈁🈚🈯🈲-🈶🈸-🈺🉐🉑🌀-🌠🌭-🌵🌷-🍃🍅-🍊🍌-🍼🍾-🎄🎆"
    r"-🎓🎠-🏁🏅🏆🏈🏉🏏-🏓🏠-🏰🏸-🏺🐀-🐇🐉-🐔🐖-🐥🐧-🐺🐼-🐾👀👄👅👑-👥👪👹-👻👽-💀💄💈-💎💐💒-💩💫-📼📿-🔽🕋-🕎🕐-🕧🖤🗻-😭😯-😴😷-🙁🙃🙄🙈-🙊🚀-🚢🚤-🚳🚷"
    r"-🚿🛁-🛅🛐-🛒🛕-\U0001f6d8🛜-🛟🛫🛬🛴-🛼🟠-🟫🟰🤍🤎🤐-🤗🤠-🤥🤧-🤯🤺🤿-🥅🥇-🥶🥸-🦯🦴🦷🦺🦼-🧌🧐🧠-🧿🩰-🩼🪀-\U0001fa8a\U0001fa8e"
    r"-🫂\U0001fac6\U0001fac8\U0001facd-\U0001fadc\U0001fadf-\U0001faea\U0001faef]|[🏃🚶🧎](?:[🏻-🏿"
    r"](?:\u200d(?:➡\ufe0f|[♀♂]\ufe0f(?:\u200d➡\ufe0f)?))?|\u200d(?:➡\ufe0f|[♀♂]\ufe0f(?:"
    r"\u200d➡\ufe0f)?))?|[🏄🏊👮-👱👳👷💁💂💆💇🙅-🙇🙋🙍🙎🚣🚴🚵🤦🤵🤷-🤹🤼-🤾🦸🦹🧍🧏🧔🧖-🧝](?:[🏻-🏿](?:\u200d[♀♂]\ufe0f)?|"
    r"\u200d[♀♂]\ufe0f)?|[✊✋🎅🏂🏇👂👃👆-👐👦👧👫-👭👲👴-👶👸👼💃💅💏💑💪🕺🖕🖖🙌🙏🛀🛌🤌🤏🤘-🤟🤰-🤴🤶🥷🦵🦶🦻🧒🧓🧕🫃-🫅🫰🫲-🫸](?:[🏻-🏿])?|"
    r"🏴(?:\U000e0067\U000e0062(?:\U000e0073\U000e0063\U000e0074\U000e007f|\U000e0077\U000e006c"
    r"\U000e0073\U000e007f|\U000e0065\U000e006e\U000e0067\U000e007f)|\u200d☠\ufe0f)?|🧑(?:"
    r"\u200d(?:[🌾🍳🍼🎄🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳🩰]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|🧒(?:\u200d🧒)?|🤝\u200d🧑|🧑\u200d🧒(?"
    r":\u200d🧒)?|[⚕⚖✈]\ufe0f)|🏾(?:\u200d(?:[🌾🍳🍼🎄🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳🩰]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|[🐰"
    r"\U0001faef]\u200d🧑[🏻-🏽🏿]|🤝\u200d🧑[🏻-🏿]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:🧑[🏻-🏽🏿]|💋\u200d🧑[🏻-🏽🏿"
    r"])))?|🏿(?:\u200d(?:[🌾🍳🍼🎄🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳🩰]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|[🐰\U0001faef]\u200d🧑[🏻-"
    r"🏾]|🤝\u200d🧑[🏻-🏿]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:🧑[🏻-🏾]|💋\u200d🧑[🏻-🏾])))?|🏽(?:\u200d(?:[🌾🍳🍼🎄"
    r"🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳🩰]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|🤝\u200d🧑[🏻-🏿]|[🐰\U0001faef]\u200d🧑[🏻🏼🏾🏿]|[⚕⚖✈]"
    r"\ufe0f|❤\ufe0f\u200d(?:🧑[🏻🏼🏾🏿]|💋\u200d🧑[🏻🏼🏾🏿])))?|🏼(?:\u200d(?:[🌾🍳🍼🎄🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳🩰]|[🦯🦼"
    r"🦽](?:\u200d➡\ufe0f)?|🤝\u200d🧑[🏻-🏿]|[🐰\U0001faef]\u200d🧑[🏻🏽-🏿]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d("
    r"?:🧑[🏻🏽-🏿]|💋\u200d🧑[🏻🏽-🏿])))?|🏻(?:\u200d(?:[🌾🍳🍼🎄🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳🩰]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|"
    r"🤝\u200d🧑[🏻-🏿]|[🐰\U0001faef]\u200d🧑[🏼-🏿]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:🧑[🏼-🏿]|💋\u200d🧑[🏼-🏿]"
    r")))?)?|👨(?:\u200d(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳]|👧(?:\u200d[👦👧])?|[🦯🦼🦽](?:\u200d➡\ufe0f)?|👦(?:"
    r"\u200d👦)?|[👨👩]\u200d(?:👧(?:\u200d[👦👧])?|👦(?:\u200d👦)?)|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:👨|💋"
    r"\u200d👨))|🏾(?:\u200d(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|[🐰🤝\U0001faef]\u200d👨"
    r"[🏻-🏽🏿]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:👨[🏻-🏿]|💋\u200d👨[🏻-🏿])))?|🏿(?:\u200d(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒"
    r"🦰-🦳]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|[🐰🤝\U0001faef]\u200d👨[🏻-🏾]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:👨[🏻-"
    r"🏿]|💋\u200d👨[🏻-🏿])))?|🏽(?:\u200d(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|[🐰🤝"
    r"\U0001faef]\u200d👨[🏻🏼🏾🏿]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:👨[🏻-🏿]|💋\u200d👨[🏻-🏿])))?|🏼(?:\u200d"
    r"(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|[🐰🤝\U0001faef]\u200d👨[🏻🏽-🏿]|[⚕⚖✈]\ufe0f|❤"
    r"\ufe0f\u200d(?:👨[🏻-🏿]|💋\u200d👨[🏻-🏿])))?|🏻(?:\u200d(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳]|[🦯🦼🦽](?:\u200d➡"
    r"\ufe0f)?|[🐰🤝\U0001faef]\u200d👨[🏼-🏿]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:👨[🏻-🏿]|💋\u200d👨[🏻-🏿])))?"
    r")?|👩(?:\u200d(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳]|👧(?:\u200d[👦👧])?|[🦯🦼🦽](?:\u200d➡\ufe0f)?|👦(?:\u200d👦"
    r")?|👩\u200d(?:👧(?:\u200d[👦👧])?|👦(?:\u200d👦)?)|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:[👨👩]|💋\u200d[👨👩"
    r"]))|🏾(?:\u200d(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|🤝\u200d[👨👩][🏻-🏽🏿]|[🐰"
    r"\U0001faef]\u200d👩[🏻-🏽🏿]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:[👨👩][🏻-🏿]|💋\u200d[👨👩][🏻-🏿])))?|🏿(?:"
    r"\u200d(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|🤝\u200d[👨👩][🏻-🏾]|[🐰\U0001faef]"
    r"\u200d👩[🏻-🏾]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:[👨👩][🏻-🏿]|💋\u200d[👨👩][🏻-🏿])))?|🏽(?:\u200d(?:[🌾🍳"
    r"🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|🤝\u200d[👨👩][🏻🏼🏾🏿]|[🐰\U0001faef]\u200d👩[🏻🏼🏾🏿]|[⚕"
    r"⚖✈]\ufe0f|❤\ufe0f\u200d(?:[👨👩][🏻-🏿]|💋\u200d[👨👩][🏻-🏿])))?|🏼(?:\u200d(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳"
    r"]|[🦯🦼🦽](?:\u200d➡\ufe0f)?|🤝\u200d[👨👩][🏻🏽-🏿]|[🐰\U0001faef]\u200d👩[🏻🏽-🏿]|[⚕⚖✈]\ufe0f|❤"
    r"\ufe0f\u200d(?:[👨👩][🏻-🏿]|💋\u200d[👨👩][🏻-🏿])))?|🏻(?:\u200d(?:[🌾🍳🍼🎓🎤🎨🏫🏭💻💼🔧🔬🚀🚒🦰-🦳]|[🦯🦼🦽](?:"
    r"\u200d➡\ufe0f)?|🤝\u200d[👨👩][🏼-🏿]|[🐰\U0001faef]\u200d👩[🏼-🏿]|[⚕⚖✈]\ufe0f|❤\ufe0f\u200d(?:["
    r"👨👩][🏻-🏿]|💋\u200d[👨👩][🏻-🏿])))?)?|🙂(?:\u200d[↔↕]\ufe0f)?|[🧞🧟](?:\u200d[♀♂]\ufe0f)?|🐦(?:"
    r"\u200d[⬛🔥])?|🐻(?:\u200d❄\ufe0f)?|🐈(?:\u200d⬛)?|😶(?:\u200d🌫\ufe0f)?|😮(?:\u200d💨)?|😵(?:"
    r"\u200d💫)?|🍋(?:\u200d🟩)?|🍄(?:\u200d🟫)?|🐕(?:\u200d🦺)?|🫱(?:🏾(?:\u200d🫲[🏻-🏽🏿])?|🏿(?:\u200d🫲["
    r"🏻-🏾])?|🏽(?:\u200d🫲[🏻🏼🏾🏿])?|🏼(?:\u200d🫲[🏻🏽-🏿])?|🏻(?:\u200d🫲[🏼-🏿])?)?|[☝✌✍🕴🖐][\ufe0f🏻-🏿]|["
    r"⛹🏋🏌🕵][\ufe0f🏻-🏿](?:\u200d[♀♂]\ufe0f)?|🇱[🇦-🇨🇮🇰🇷-🇻🇾]|🇸[🇦-🇪🇬-🇴🇷-🇹🇻🇽-🇿]|🇬[🇦🇧🇩-🇮🇱-🇳🇵-🇺🇼🇾]|🇧[🇦"
    r"🇧🇩-🇯🇱-🇴🇶-🇹🇻🇼🇾🇿]|🇲[🇦🇨-🇭🇰-🇿]|🇹[🇦🇨🇩🇫-🇭🇯-🇴🇷🇹🇻🇼🇿]|🇨[🇦🇨🇩🇫-🇮🇰-🇷🇺-🇿]|🇳[🇦🇨🇪-🇬🇮🇱🇴🇵🇷🇺🇿]|🇪[🇦🇨🇪🇬🇭🇷-🇺]"
    r"|🇻[🇦🇨🇪🇬🇮🇳🇺]|🇵[🇦🇪-🇭🇰-🇳🇷-🇹🇼🇾]|🇺[🇦🇬🇲🇳🇸🇾🇿]|🇿[🇦🇲🇼]|🇮[🇨-🇪🇱-🇴🇶-🇹]|🇦[🇨-🇬🇮🇱🇲🇴🇶-🇺🇼🇽🇿]|🇰[🇪🇬-🇮🇲🇳🇵🇷🇼🇾"
    r"🇿]|🇩[🇪🇬🇯🇰🇲🇴🇿]|🇯[🇪🇲🇴🇵]|🇷[🇪🇴🇸🇺🇼]|🇾[🇪🇹]|🇼[🇫🇸]|🇫[🇮-🇰🇲🇴🇷]|🇭[🇰🇲🇳🇷🇹🇺]|[©®‼⁉™ℹ↔-↙↩↪⌨⏏⏭-⏯⏱⏲⏸-⏺Ⓜ▪▫"
    r"▶◀◻◼☀-☄☎☑☘☠☢☣☦☪☮☯☸-☺♀♂♟♠♣♥♦♨♻♾⚒⚔-⚗⚙⚛⚜⚠⚧⚰⚱⛈⛏⛑⛩⛰⛱⛴⛷⛸✂✈✉✏✒✔✖✝✡✳✴❄❇❣➡⤴⤵⬅-⬇〰〽㊗㊙🅰🅱🅾🅿🈂🈷🌡🌤-🌬🌶🍽🎖🎗"
    r"🎙-🎛🎞🎟🏍🏎🏔-🏟🏵🏷🐿📽🕉🕊🕯🕰🕳🕶-🕹🖇🖊-🖍🖥🖨🖱🖲🖼🗂-🗄🗑-🗓🗜-🗞🗡🗣🗨🗯🗳🗺🛋🛍-🛏🛠-🛥🛩🛰🛳]\ufe0f|🏳\ufe0f(?:\u200d(?:🌈|⚧"
    r"\ufe0f))?|❤\ufe0f(?:\u200d[🔥🩹])?|⛓\ufe0f(?:\u200d💥)?|👁\ufe0f(?:\u200d🗨\ufe0f)?|[\#\*0-9]"
    r"\ufe0f\u20e3|🇶🇦|🇽🇰|🇴🇲)"
)


def _xid(c: str) -> bool:
    return ("a" + c).isidentifier() or bool(_NEW_XID.fullmatch(c))


def _mark(c: str) -> bool:
    return unicodedata.category(c).startswith("M") or bool(_NEW_MARK.fullmatch(c))


def _tag_at(text: str, start: int, limit: int) -> tuple[int, str]:
    """Return the source end and the tag key, which may omit invisible characters."""
    pos = start + 1
    end = start
    segments = []
    while pos < limit:
        segment = []
        previous_xid = False
        while pos < limit:
            c = text[pos]
            if emoji := _EMOJI.match(text, pos, limit):
                segment.append(emoji[0])
                pos = emoji.end()
                previous_xid = False
                continue
            if _IGNORABLE.fullmatch(c):
                previous_xid = False
            elif _xid(c):
                if segment or not _mark(c):
                    segment.append(c)
                    previous_xid = True
            elif c in "-+&":
                segment.append(c)
                previous_xid = False
            elif c in "'’" and previous_xid and pos + 1 < limit:
                following = text[pos + 1]
                if (not _xid(following) or _mark(following) or _IGNORABLE.fullmatch(following)
                        or _EMOJI.match(text, pos + 1, limit)):
                    break
                segment.append(c)
                previous_xid = False
            else:
                break
            pos += 1
        if not segment:
            break
        segments.append("".join(segment))
        end = pos
        if pos == limit or text[pos] != "/":
            break
        pos += 1
    return end, "/".join(segments)


# Literal GFM URLs have narrower boundaries than explicit <autolinks>. The
# final two domain labels may not contain underscores. Email is recognized
# after escapes/entities are decoded, before tags can consume its local part.
_URL = re.compile(
    r"(?:^|(?<=[ \t-\r*_~(]))(?:https?://|www\.)([\w-]+(?:\.[\w-]+)+)"
    r"(?:[^\s<]|\x85)*"
)
_EMAIL_DOMAIN = re.compile(r"@(?:[A-Za-z0-9_-]+\.)+[A-Za-z0-9_-]*[A-Za-z0-9]")
_EMAIL_LOCAL = frozenset("abcdefghijklmnopqrstuvwxyzABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789._+-")
_MENTION = re.compile(r"(?<![A-Za-z0-9-])@([A-Za-z0-9][A-Za-z0-9-]{0,35})(?![A-Za-z0-9-])")
_TRIGGER = re.compile(r"#(?!\ufe0f\u20e3)|@")


def _emails(text: str, start: int, end: int):
    pos = start
    while (at := text.find("@", pos, end)) != -1:
        domain = _EMAIL_DOMAIN.match(text, at, end)
        if domain and (domain.end() == end or text[domain.end()] not in "-_"):
            left = at
            while left > pos and text[left - 1] in _EMAIL_LOCAL:
                left -= 1
            if left < at:
                pos = domain.end()
                yield left, pos, "mailto:" + text[left:pos]
                continue
        pos = at + 1


def _links(text: str):
    cursor = 0
    for match in _URL.finditer(text):
        if any("_" in part for part in match[1].rsplit(".", 2)[-2:]):
            continue
        yield from _emails(text, cursor, match.start())
        url = match[0]
        excess = url.count(")") - url.count("(")
        end = match.end()
        while end > match.start():
            c = text[end - 1]
            if c == ")" and excess > 0:
                excess -= 1
            elif c == ";":
                pos = end - 1
                while pos > match.start() and text[pos - 1].isascii() and text[pos - 1].isalnum():
                    pos -= 1
                if pos == end - 1 or text[pos - 1] != "&":
                    break
                end = pos
            elif c not in "?!.,:*_~":
                break
            end -= 1
        url = text[match.start():end]
        yield match.start(), end, ("http://" if url.startswith("www.") else "") + url
        cursor = end
    yield from _emails(text, cursor, len(text))


def _decorations(text: str, literal: str, start: int, end: int):
    """Only literal source characters can form a tag or mention."""
    cursor = pos = start
    while found := _TRIGGER.search(literal, pos, end):
        i = found.start()
        pos = i + 1
        if literal[i] == "#":
            stop, tag = _tag_at(literal, i, end)
            if not tag:
                continue
            node = Token("memo_tag", "a", 0, content=text[i:stop], meta={"tag": tag})
        else:
            name = _MENTION.match(literal, i, end)
            if not name or name[1].endswith("-"):
                continue
            stop = name.end()
            node = Token("mention", "span", 0, content=name[0])
        if cursor < i:
            yield Token("text", "", 0, content=text[cursor:i])
        yield node
        cursor = pos = stop
    if cursor < end:
        yield Token("text", "", 0, content=text[cursor:end])


def _literal_run(tokens: list[Token], md: MarkdownIt):
    # markdown-it keeps escaped punctuation and character references in
    # text_special nodes until text_join. Mask them without changing offsets.
    text = "".join(t.content for t in tokens)
    literal = "".join(t.content if t.type == "text" else "\0" * len(t.content) for t in tokens)
    cursor = 0
    for start, end, href in _links(text):
        yield from _decorations(text, literal, cursor, start)
        yield Token("link_open", "a", 1, attrs={"href": md.normalizeLink(href)})
        yield Token("text", "", 0, content=text[start:end])
        yield Token("link_close", "a", -1)
        cursor = end
    yield from _decorations(text, literal, cursor, len(text))


def _decorate(state: StateCore) -> None:
    for block in state.tokens:
        if block.type != "inline":
            continue
        children = block.children or []
        output = []
        inside_link = 0
        i = 0
        while i < len(children):
            token = children[i]
            if not inside_link and token.type in ("text", "text_special"):
                start = i
                while i < len(children) and children[i].type in ("text", "text_special"):
                    i += 1
                output.extend(_literal_run(children[start:i], state.md))
                continue
            if token.type in ("link_open", "link_close"):
                inside_link += token.nesting
            output.append(token)
            i += 1
        block.children = output


class _Renderer(RendererHTML):
    def memo_tag(self, tokens, idx, options, env):
        token = tokens[idx]
        url = urlencode({"tag": token.meta["tag"]})
        return f'<a class="chip" href="/?{url}">{escape(token.content)}</a>'

    def mention(self, tokens, idx, options, env):
        name = tokens[idx].content
        return f'<a href="/u/{quote(name[1:])}">{escape(name)}</a>'


_md = MarkdownIt("commonmark", {"html": False, "breaks": True}, renderer_cls=_Renderer)
_md.enable(["table", "strikethrough"])
_md.core.ruler.before("text_join", "memo_tokens", _decorate)
_task = re.compile(r"^\[( |x|X)\](?:\s|$)")
_marker = re.compile(r"(?:[-*+]|\d+[.)])\s+\[([ xX])\]")


def _tasks(tokens):
    for i, block in enumerate(tokens):
        if (block.type == "inline" and i >= 2 and tokens[i-2].type == "list_item_open"
                and block.map and _task.match(block.content)):
            yield block


def _metadata(tokens):
    inline = [child for token in tokens for child in token.children or ()]
    tags = {}
    for child in inline:
        if child.type == "memo_tag":
            parts = child.meta["tag"].split("/")
            for end in range(1, len(parts)+1):
                tags["/".join(parts[:end])] = None
    tasks = list(_tasks(tokens))
    return {"tags": list(tags), "property": {
        "hasTaskList": bool(tasks),
        "hasIncompleteTasks": any(t.content.startswith("[ ]") for t in tasks),
        "hasInlineImage": any(t.type == "image" for t in inline),
        "hasCode": any(t.type in ("fence", "code_block", "code_inline") for t in tokens + inline),
        "hasLink": any(t.type == "link_open" for t in inline),
    }}


def _html(tokens):
    for index, task in enumerate(_tasks(tokens)):
        checked = "" if task.content.startswith("[ ]") else " checked"
        task.children[0].content = task.children[0].content[3:]
        checkbox = f'<input type="checkbox" data-task="{index}"{checked}>'
        task.children.insert(0, Token("html_inline", "", 0, content=checkbox))
    return _md.renderer.render(tokens, _md.options, {})


def _change_tasks(content, checked, index):
    lines = re.split(r"(?<=\n)|(?<=\r)(?!\n)", content)
    found = False
    for i, task in enumerate(_tasks(_md.parse(content))):
        if index is not None and i != index:
            continue
        row = task.map[0]
        match = _marker.search(lines[row])
        if not match:
            raise ValueError("Unsupported task marker")
        found = True
        pos = match.start(1)
        if (lines[row][pos] != " ") == checked:
            continue
        lines[row] = lines[row][:pos] + ("x" if checked else " ") + lines[row][pos+1:]
    if index is not None and not found:
        raise ValueError("Task not found")
    return "".join(lines)


def toggle_task(content, index, checked):
    return _change_tasks(content, checked, index)


def set_all_tasks(content, checked):
    return _change_tasks(content, checked, None)


def metadata(content):
    return _metadata(_md.parse(content))


def render(content):
    return _html(_md.parse(content))


class _CardTree(HTMLParser):
    """Pass only Markdown elements to the client under ARKlight's strict CSP."""
    elements = frozenset("a blockquote br code em h1 h2 h3 h4 h5 h6 hr img input li ol p pre s strong table tbody td th thead tr ul".split())
    attributes = {
        "a": {"href", "title", "class"},
        "img": {"src", "alt", "title"},
        "ol": {"start"},
        "code": {"class"},
        "input": {"type", "checked", "data-task"},
    }

    def __init__(self):
        super().__init__()
        self.root = []
        self.stack = [self.root]

    def handle_starttag(self, tag, attrs):
        if tag not in self.elements:
            return
        allowed = self.attributes.get(tag, ())
        props = {k: v or "" for k, v in attrs if k in allowed}
        if tag == "img":
            props.update(loading="lazy", referrerpolicy="no-referrer")
        children = []
        self.stack[-1].append([tag, props, children])
        if tag not in {"input", "hr", "img", "br"}:
            self.stack.append(children)

    def handle_endtag(self, tag):
        if tag in self.elements and tag not in {"input", "hr", "img", "br"}:
            self.stack.pop()

    def handle_data(self, text):
        self.stack[-1].append(text)


_note_label = re.compile(r"\[\^(?:[^\]\s\\]|\\.)+\]")
_note_definition = re.compile(_note_label.pattern + r":[ \t]?")
_alert_line = re.compile(r"^\[!(?:note|tip|important|warning|caution)\][ \t]*(?:\n|$)", re.I)


def _excerpt_note(state, start, end, silent):
    if state.is_code_block(start):
        return False
    first = state.getLines(start, start + 1, state.blkIndent, False)
    label = _note_definition.match(first.lstrip(" "))
    if not label:
        return False
    if silent:
        return True
    last = start + 1
    for row in range(last, end):
        if state.isEmpty(row):
            continue
        if state.sCount[row] <= state.blkIndent:
            break
        last = row + 1
    body = state.getLines(start + 1, last, state.blkIndent, False)
    token = state.push("excerpt_note", "", 0)
    token.content = first.lstrip(" ")[label.end():] + "\n" + re.sub(r"^(?: {1,4}|\t)", "", body, flags=re.M)
    state.line = last
    return True


def _excerpt_inline(state, silent):
    start = state.pos
    if state.src[start] == "[":
        match = _note_label.match(state.src, start, state.posMax)
        if not match:
            return False
        state.pos = match.end()  # The label itself is never prose.
        return True
    if state.src[start] != "$":
        return False
    match = re.match(r"(\$+)(?!\$)(.+?)(?<!\$)\1(?!\$)", state.src[start:state.posMax], re.S)
    if not match:
        return False
    stop = start + match.end()
    if match[1] == "$" and (match[2][0].isspace() or match[2][-1].isspace()
                             or state.src[stop:stop+1] in tuple("0123456789")):
        return False
    if not silent:
        state.push("excerpt_math", "", 0).content = match[2]
    state.pos = stop
    return True


# Only for syntax where the calendar and safe HTML renderer need different
# tokens. This parser never renders, so even an unsafe link can yield its label.
_excerpt_md = MarkdownIt("commonmark", {"html": True}).enable(["table", "strikethrough"]).disable("lheading")
_excerpt_md.validateLink = lambda url: True
_excerpt_md.block.ruler.before("reference", "excerpt_note", _excerpt_note, {"alt": ["paragraph", "reference"]})
_excerpt_md.block.ruler.before("fence", "excerpt_math", make_fence_rule(
    markers=("$",), min_markers=2, token_type="excerpt_math", disallow_marker_in_info=("$",),
), {"alt": ["paragraph", "reference", "blockquote", "list"]})
_excerpt_md.inline.add_terminator_char("$")
_excerpt_md.inline.ruler.before("link", "excerpt_inline", _excerpt_inline)


def _excerpt_text(node, env, note_depth=0):
    kind = node.type
    if kind in ("text", "code_inline", "memo_tag", "mention", "excerpt_math"):
        return node.content
    if kind in ("fence", "code_block"):
        return node.content.removesuffix("\n")
    if kind in ("softbreak", "hardbreak"):
        return "\n"
    if kind in ("image", "html_inline", "html_block", "hr"):
        return ""
    if kind == "excerpt_note":
        if note_depth >= _excerpt_md.options["maxNesting"]:
            return ""
        body = _excerpt_md.parse(node.content, env.copy())
        return _excerpt_text(SyntaxTreeNode(body), env, note_depth + 1)

    separator = "" if kind in ("inline", "strong", "em", "s", "link") else "\n"
    text = separator.join(_excerpt_text(child, env, note_depth) for child in node.children)
    if kind == "list_item" and node.children and node[0].type == "paragraph" and _task.match(node[0][0].content):
        return _task.sub("", text, count=1)
    if kind == "blockquote" and node.children and node[0].type == "paragraph":
        inline = node[0][0]
        if inline.children and inline[0].type == "text" and _alert_line.match(inline[0].content):
            return _alert_line.sub("", text, count=1)
    return text


def _calendar_excerpt(content, tokens):
    env = {}
    if (any(trigger in content for trigger in ("<", "[^", "$", "](" , "]:"))
            or any(t.type == "heading_open" and t.markup in ("=", "-") for t in tokens)):
        tokens = _excerpt_md.parse(content, env)
    parts = []
    is_code = False
    for block in SyntaxTreeNode(tokens).children:
        if text := _excerpt_text(block, env).strip():
            if not parts:
                is_code = block.type in ("fence", "code_block")
            parts.append(text)
    if not parts:
        return None
    text = "\n".join(parts)
    # JS measures the cap in UTF-16 units; don't emit a lone surrogate in JSON.
    units = text.encode("utf-16-le")
    if len(units) > 560:
        text = units[:560].decode("utf-16-le", errors="ignore").rstrip() + "…"
    return {"text": text, "isCode": is_code}


def card_content(content):
    tokens = _md.parse(content)
    result = _metadata(tokens)
    result["calendarExcerpt"] = _calendar_excerpt(content, tokens)
    tree = _CardTree()
    tree.feed(_html(tokens))
    tree.close()
    result["blocks"] = tree.root
    return result
