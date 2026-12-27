"""Compile Memos' memo-specific CEL subset into predicates over REST Memo dicts.

Pass the full memo before redacting its space for display, with createTime and
updateTime as ISO dates, creator as a username or users/{username}, tags as
stored (including implied ancestors), property, and bound attachments with type.
Proto snake_case keys are also accepted. The only extra field is the integer
creatorId (or creator_id) for creator_id queries; it isn't a username.

The caller skips an absent filter, enforces read access, and checks membership
for every name in predicate.space_names (including negated/discarded branches).
Compile once per request: now is fixed at compilation, not at memo evaluation.
"""

from __future__ import annotations

import math
import operator
import re
import string
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from time import time


_MAX_LENGTH = 8192  # Code points, as in filter/engine.go.
_MAX_DEPTH = 128
_MIN_INT = -(1 << 63)
_MAX_INT = (1 << 63) - 1
_COMPARE = {
    "==": operator.eq, "!=": operator.ne, "<": operator.lt,
    "<=": operator.le, ">": operator.gt, ">=": operator.ge,
}
_PRECEDENCE = {
    "||": 1, "&&": 2, **dict.fromkeys(_COMPARE, 3), "in": 3,
    "+": 4, "-": 4, "*": 5, "/": 5, "%": 5,
}
_RESERVED = frozenset(
    "as break const continue else false for function if import in let loop "
    "package namespace null return true var void while".split()
)
_TOKEN = re.compile(
    r"(?P<skip>[ \t\r\n\f]+|//[^\n]*)"
    r"""|(?P<quote>[rR]?(?:'{3}|"{3}|['"]))"""
    r"|(?P<id>[A-Za-z_][A-Za-z_0-9]*)"
    r"|(?P<double>(?:[0-9]*\.[0-9]+(?:[Ee][+-]?[0-9]+)?|[0-9]+[Ee][+-]?[0-9]+))"
    r"|(?P<number>(?:0x[0-9a-fA-F]+|[0-9]+)[uU]?)"
    r"|(?P<op>==|!=|>=|<=|&&|\|\||[()!\[\],.<>+*/%-])"
)
_ESCAPES = {
    "a": "\a", "b": "\b", "f": "\f", "n": "\n", "r": "\r", "t": "\t",
    "v": "\v", "\\": "\\", "'": "'", '"': '"', "?": "?", "\x60": "\x60",
}


def _string(source: str, start: int, quote: str) -> tuple[str, int]:
    """Read a CEL string, including raw, triple-quoted and Unicode escapes."""
    raw = quote[0] in "rR"
    pos = start + len(quote)
    delimiter = quote[int(raw):]
    chars = []
    while pos < len(source):
        if source.startswith(delimiter, pos):
            return "".join(chars), pos + len(delimiter)
        c = source[pos]
        pos += 1
        if c in "\r\n" and len(delimiter) == 1:
            raise ValueError(f"newline in string at {start}")
        if c != "\\" or raw:
            chars.append(c)
            continue
        if pos == len(source):
            break
        esc = source[pos]
        pos += 1
        if esc in _ESCAPES:
            chars.append(_ESCAPES[esc])
            continue
        if esc in "0123":
            pos -= 1
            width, base, alphabet = 3, 8, string.octdigits
        elif esc in "xXuU":
            width, base, alphabet = {"u": 4, "U": 8}.get(esc, 2), 16, string.hexdigits
        else:
            raise ValueError(f"invalid string escape at {pos - 2}")
        digits = source[pos:pos + width]
        if len(digits) != width or not all(d in alphabet for d in digits):
            raise ValueError(f"invalid escape digits at {pos}")
        code = int(digits, base)
        if code > 0x10FFFF or 0xD800 <= code <= 0xDFFF:
            raise ValueError(f"invalid Unicode code point at {pos}")
        chars.append(chr(code))
        pos += width
    raise ValueError(f"unterminated string at {start}")


def _tokens(source: str) -> Iterator[tuple[str, str, int]]:
    pos = 0
    while pos < len(source):
        start = pos
        match = _TOKEN.match(source, pos)
        if not match:
            raise ValueError(f"unexpected character at {pos}")
        kind, value, pos = match.lastgroup, match[0], match.end()
        if kind == "skip":
            continue
        if kind == "quote":
            value, pos = _string(source, start, value)
            kind = "string"
        elif kind == "op" or value == "in":
            kind = value
        yield kind, value, start
    yield "end", "", pos


def _int64(n: int) -> int:
    if not _MIN_INT <= n <= _MAX_INT:
        raise ValueError("integer overflow")
    return n


@dataclass(slots=True)
class _Node:
    op: str
    value: object = None
    args: tuple[_Node, ...] = ()


class _Parser:
    """Precedence parser. No Python syntax, attributes or callables are resolved."""

    def __init__(self, text: str):
        self.tokens = _tokens(text)
        self._advance()

    def _advance(self):
        self.kind, self.text, self.pos = next(self.tokens)

    def _take(self, kind: str) -> bool:
        if self.kind != kind:
            return False
        self._advance()
        return True

    def _need(self, kind: str) -> str:
        value = self.text
        if not self._take(kind):
            raise ValueError(f"expected {kind} at {self.pos}")
        return value

    def parse(self) -> _Node:
        node = self._expression(0)
        if self.kind != "end":
            raise ValueError(f"unexpected token at {self.pos}")
        return node

    def _expression(self, depth: int, minimum: int = 1) -> _Node:
        if depth > _MAX_DEPTH:
            raise ValueError("filter nesting limit exceeded")
        left = self._unary(depth)
        operations = 0
        while (precedence := _PRECEDENCE.get(self.kind, 0)) >= minimum:
            op = self.kind
            self._advance()
            args = [left, self._expression(depth + 1, precedence + 1)]
            # Keep long AND/OR chains flat both here and at evaluation time.
            if op in ("&&", "||"):
                while self._take(op):
                    args.append(self._expression(depth + 1, precedence + 1))
            operations += 1
            if operations > _MAX_DEPTH:
                raise ValueError("too many nested operations")
            left = _Node(op, args=tuple(args))
        return left

    def _args(self, depth: int, end: str = ")") -> tuple[_Node, ...]:
        args = []
        if not self._take(end):
            while True:
                args.append(self._expression(depth + 1))
                if self._take(end):
                    break
                self._need(",")
                if end == "]" and self._take("]"):
                    break
        return tuple(args)

    def _unary(self, depth: int) -> _Node:
        prefix = self.kind
        negate = False
        if prefix in ("!", "-"):
            while self._take(prefix):
                negate = not negate
        negative = prefix == "-" and negate
        kind, text = self.kind, self.text
        if negative and kind not in ("double", "number"):
            raise ValueError("minus requires a numeric literal")
        if self._take("("):
            node = self._expression(depth + 1)
            self._need(")")
        elif self._take("["):
            node = _Node("list", args=self._args(depth, "]"))
        elif self._take("string"):
            node = _Node("string", text)
        elif self._take("number"):
            unsigned = text[-1] in "uU"
            if unsigned and negative:
                raise ValueError("negative unsigned integer")
            n = int(text.rstrip("uU"), 16 if text.startswith("0x") else 10)
            node = _Node("uint" if unsigned else "int", _int64(-n if negative else n))
        elif self._take("double"):
            n = float(text)
            if not math.isfinite(n):
                raise ValueError("double overflow")
            node = _Node("double", -n if negative else n)
        else:
            self._take(".")  # CEL's absolute name prefix.
            name = self._need("id")
            if name in ("true", "false"):
                node = _Node("bool", name == "true")
            elif name == "null":
                node = _Node("null")
            elif name in _RESERVED:
                raise ValueError(f"reserved identifier {name!r}")
            elif self._take("("):
                node = _Node("call", name, self._args(depth))
            else:
                node = _Node("id", name)
        while self._take("."):
            depth += 1
            if depth > _MAX_DEPTH:
                raise ValueError("too many chained calls")
            method = self._need("id")
            self._need("(")
            node = _Node("method", method, (node, *self._args(depth)))
        if prefix == "!" and negate:
            return _Node("!", args=(node,))
        return node


# Field names here are CEL identifiers, not names of arbitrary memo keys.
_PROPERTIES = {
    "has_task_list": "hasTaskList",
    "has_incomplete_tasks": "hasIncompleteTasks",
    "has_link": "hasLink",
    "has_code": "hasCode",
}
_FLAGS = {"pinned", "has_location", "has_attachments", "has_image", *_PROPERTIES}
_STRINGS = {"name", "creator", "content", "visibility", "space", "parent"}
_DATES = {"created_ts": ("createTime", "create_time"), "updated_ts": ("updateTime", "update_time")}
_ACCESSORS = {
    "getFullYear": lambda d: d.year,
    "getMonth": lambda d: d.month - 1,
    "getDate": lambda d: d.day,
    "getDayOfMonth": lambda d: d.day - 1,
    "getDayOfWeek": lambda d: d.isoweekday() % 7,
    "getDayOfYear": lambda d: d.timetuple().tm_yday - 1,
    "getHours": lambda d: d.hour,
    "getMinutes": lambda d: d.minute,
    "getSeconds": lambda d: d.second,
}
_EPOCH = datetime(1970, 1, 1, tzinfo=UTC)
_RFC3339 = re.compile(
    r"[0-9]{4}-[0-9]{2}-[0-9]{2}T[0-9]{2}:[0-9]{2}:[0-9]{2}"
    r"(?:[.,][0-9]+)?(?:Z|[+-][0-9]{2}:[0-5][0-9])"
)


def _timestamp(text: str, *, literal: bool = False) -> int:
    if literal and not _RFC3339.fullmatch(text):
        raise ValueError("invalid timestamp literal")
    try:
        dt = datetime.fromisoformat(text)
        if dt.tzinfo is None:
            dt = dt.replace(tzinfo=UTC)
        return (dt - _EPOCH) // timedelta(seconds=1)
    except (ValueError, OverflowError) as exc:
        raise ValueError("invalid timestamp") from exc


_DURATION_UNIT = {
    "ns": 1, "us": 1000, "µs": 1000, "μs": 1000, "ms": 10**6,
    "s": 10**9, "m": 60 * 10**9, "h": 3600 * 10**9,
}
_DURATION_PART = re.compile(r"([0-9]*)(?:\.([0-9]*))?(ns|us|µs|μs|ms|s|m|h)")


def _duration(text: str) -> int:
    """Go time.ParseDuration units and signs; fold to seconds toward zero."""
    sign = -1 if text.startswith("-") else 1
    pos = int(text.startswith(("+", "-")))
    if text[pos:] == "0":
        return 0
    if pos == len(text):
        raise ValueError("invalid duration literal")
    ns = 0
    while pos < len(text):
        part = _DURATION_PART.match(text, pos)
        if not part or not (part[1] or part[2]):
            raise ValueError("invalid duration literal")
        unit = _DURATION_UNIT[part[3]]
        whole = part[1].lstrip("0")
        if len(whole) > 19:
            raise ValueError("duration overflow")
        ns += int(whole or "0") * unit
        if part[2]:
            fraction = part[2][:19]
            ns += int(fraction) * unit // 10**len(fraction)
        _int64(ns * sign)
        pos = part.end()
    return sign * (ns // 10**9)


def _date_part(seconds: int | None, accessor: str) -> int | None:
    if seconds is None:
        return None
    try:
        return _ACCESSORS[accessor](_EPOCH + timedelta(seconds=seconds))
    except OverflowError:
        return None


class _Memo(dict):
    """Resolve only referenced fields. Cache conversions for this invocation only."""

    def __init__(self, memo: dict):
        self.memo = memo

    def __missing__(self, key: str):
        value = self._read(key)
        self[key] = value
        return value

    def _read(self, key: str):
        m = self.memo
        if key == "creator":
            name = m.get("creator") or ""
            return name if name.startswith("users/") or not name else "users/" + name
        if key == "creator_id":
            return m.get("creatorId", m.get("creator_id"))
        if key in ("space", "parent"):
            return m.get(key) or None
        if key == "tags":
            return m.get("tags") or ()
        if key == "pinned":
            return bool(m.get("pinned"))
        if key in _DATES:
            camel, snake = _DATES[key]
            iso = m.get(camel, m.get(snake))
            if isinstance(iso, str):
                try:
                    return _timestamp(iso)
                except ValueError:
                    pass
            return None
        if key == "has_location":
            return m.get("location") is not None
        if key == "has_attachments":
            return bool(m.get("attachments"))
        props = m.get("property") or {}
        if key == "has_image":
            return bool(props.get("hasInlineImage", props.get("has_inline_image"))) or any(
                (a.get("type") or "").lower().startswith("image/")
                for a in m.get("attachments") or ()
            )
        if key in _PROPERTIES:
            return bool(props.get(_PROPERTIES[key], props.get(key)))
        if key == "folded":
            return self["content"].casefold()
        if key == "unescaped":
            return self["folded"].replace("\\", "")
        return m.get(key) or ""


_Predicate = Callable[[_Memo], bool]
_TEXT_OPS = {"contains": operator.contains, "startsWith": str.startswith, "endsWith": str.endswith}



@dataclass(frozen=True, slots=True)
class _Value:
    """A typed constant, or a field/size/date accessor for the current memo."""

    kind: str
    literal: object = None
    read: Callable[[_Memo], object] | None = None
    field: str = ""


def _arithmetic(op: str, left: _Value, right: _Value) -> _Value:
    if left.read or right.read:
        raise ValueError("arithmetic requires constants")
    kinds = left.kind, right.kind
    if left.kind == right.kind and left.kind in ("int", "uint", "double"):
        kind = left.kind
        if kind == "double" and op == "%":
            raise ValueError("modulo requires integers")
    elif op in ("+", "-") and kinds == ("duration", "duration"):
        kind = "duration"
    elif op == "-" and kinds == ("timestamp", "timestamp"):
        kind = "duration"
    elif (op in ("+", "-") and kinds == ("timestamp", "duration")) or (
        op == "+" and kinds == ("duration", "timestamp")
    ):
        kind = "timestamp"
    else:
        raise ValueError("incompatible operands for arithmetic")

    # The Go filter folds arithmetic (even on double literals) as signed
    # integer seconds. Python // rounds down, Go truncates toward zero.
    a, b = _int64(int(left.literal)), _int64(int(right.literal))
    if op == "+":
        result = a + b
    elif op == "-":
        result = a - b
    elif op == "*":
        result = a * b
    else:
        if b == 0:
            raise ValueError("division or modulo by zero")
        quotient = abs(a) // abs(b)
        if (a < 0) != (b < 0):
            quotient = -quotient
        _int64(quotient)
        result = quotient if op == "/" else a - quotient * b
    return _Value(kind, _int64(result))


def _identifier(node: _Node) -> str:
    if node.op != "id":
        raise ValueError("expected a field identifier")
    return node.value


def _literal_string(node: _Node) -> str:
    if node.op != "string":
        raise ValueError("expected a literal string")
    return node.value


def _size(field: str) -> _Value:
    if field not in _STRINGS | {"tag", "tags"} or field == "space":
        raise ValueError(f"size() not supported on {field!r}")
    key = "tags" if field == "tag" else field

    def read(memo):
        v = memo[key]
        return None if v is None else len(v)

    return _Value("int", read=read)


def _field(name: str) -> _Value:
    if name in _FLAGS:
        kind = "bool"
    elif name in _STRINGS:
        kind = "string"
    elif name in _DATES:
        kind = "timestamp"
    elif name == "creator_id":
        kind = "int"
    else:
        raise ValueError(f"unsupported scalar field {name!r}")
    return _Value(kind, read=operator.itemgetter(name), field=name)


def _value(node: _Node, now: int) -> _Value:
    op, name, args = node.op, node.value, node.args
    if op in ("int", "uint", "double", "string", "bool", "null"):
        return _Value(op, name)
    if op == "id":
        if name == "now":
            return _Value("timestamp", now)
        return _field(name)
    if op == "!":
        value = _value(args[0], now)
        if value.kind == "bool" and not value.read:
            return _Value("bool", not value.literal)
    if op in ("+", "-", "*", "/", "%"):
        return _arithmetic(op, _value(args[0], now), _value(args[1], now))
    if op in ("method", "call") and name == "size" and len(args) == 1:
        return _size(_identifier(args[0]))
    if op == "call" and len(args) == 1:
        arg = args[0]
        if name == "timestamp":
            if arg.op == "int":
                return _Value("timestamp", arg.value)
            return _Value("timestamp", _timestamp(_literal_string(arg), literal=True))
        if name == "duration":
            return _Value("duration", _duration(_literal_string(arg)))
    if op == "method" and name in _ACCESSORS and len(args) == 1:
        target = _identifier(args[0])
        if target == "now":
            return _Value("int", _date_part(now, name))
        if target in _DATES:
            return _Value("int", read=lambda m: _date_part(m[target], name))
    raise ValueError("unsupported value expression")


def _comparison(node: _Node, now: int, spaces: set[str]) -> _Predicate:
    left, right = (_value(arg, now) for arg in node.args)
    op = node.op
    if not left.read and right.read:
        left, right = right, left
        op = {"<": ">", ">": "<", "<=": ">=", ">=": "<="}.get(op, op)
    if right.read:
        raise ValueError("comparisons require a literal on one side")

    field, target = left.field, right.literal
    nullable = field in ("space", "parent")
    if left.kind != right.kind and not (nullable and target is None):
        raise ValueError(f"cannot compare {left.kind} with {right.kind}")
    if op not in ("==", "!=") and (
        left.kind in ("bool", "null") or (field and field not in _DATES and field != "content")
    ):
        raise ValueError(f"ordering not allowed for {field or left.kind}")
    if field == "parent" and op == "!=" and target is not None:
        raise ValueError("parent only supports ==, in and != null")
    if field == "space" and target is not None:
        spaces.add(target)

    compare = _COMPARE[op]
    if not left.read:
        result = compare(left.literal, target)
        return lambda m: result

    def test(memo):
        value = left.read(memo)
        if value is None and not nullable:
            return False
        return compare(value, target)

    return test


def compile_filter(expression: str) -> Callable[[dict], bool]:
    """Compile once per request. Call only on records accessible to the viewer."""
    spaces = set()
    now = int(time())

    def compile_node(node):
        op, args = node.op, node.args
        if op in ("&&", "||"):
            checks = [compile_node(child) for child in args]
            combine = all if op == "&&" else any
            return lambda m: combine(check(m) for check in checks)
        if op == "!":
            child = compile_node(args[0])
            return lambda m: not child(m)
        if op in _COMPARE:
            return _comparison(node, now, spaces)
        if op == "in":
            left, right = args
            if right.op == "id" and right.value in ("tag", "tags"):
                tag = _literal_string(left)
                return lambda m: tag in m["tags"]
            if right.op == "list":
                if left.op == "id" and left.value == "tag":
                    tags = frozenset(_literal_string(arg) for arg in right.args)
                    return lambda m: not tags.isdisjoint(m["tags"])
                field = _field(_identifier(left))
                if any(arg.op != field.kind for arg in right.args):
                    raise ValueError("Mismatched list type")
                allowed = frozenset(arg.value for arg in right.args)
                if field.field == "space":
                    spaces.update(allowed)
                return lambda m: field.read(m) in allowed
        if op == "method" and node.value in _TEXT_OPS and len(args) == 2:
            field = _identifier(args[0])
            target = _literal_string(args[1])
            match = _TEXT_OPS[node.value]
            if field == "content":
                folded = target.casefold()
                return lambda m: match(m["folded"], folded)
            if field in ("tag", "tags"):
                return lambda m: any(match(tag, target) for tag in m["tags"])
        value = _value(node, now)
        if value.kind != "bool":
            raise ValueError("Expected a boolean filter")
        return value.read or (lambda m: value.literal)

    if len(expression) > 16384:
        raise ValueError("Filter is too long")
    try:
        check = compile_node(_Parser(expression).parse())
    except RecursionError as exc:
        raise ValueError("Filter is too deeply nested") from exc

    def predicate(memo):
        return check(_Memo(memo))

    predicate.space_names = frozenset(spaces)
    return predicate
