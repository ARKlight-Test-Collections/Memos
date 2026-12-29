"""Build the calendar route's display data without a database or a system clock."""

import calendar
import re
from datetime import date


_PERIOD = re.compile(r"([0-9]{4})(?:/([0-9]{1,2})(?:/([0-9]{1,2}))?)?")
_MONTHS = ("", "January", "February", "March", "April", "May", "June",
           "July", "August", "September", "October", "November", "December")
_WEEKDAYS = ("Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday")


def _resolve(period, today):
    match = _PERIOD.fullmatch(period.rstrip("/"))
    if match:
        year, month, day = match.groups()
        if int(year) >= 100:
            try:
                value = date(int(year), int(month or 1), int(day or 1))
            except ValueError:
                pass  # Invalid routes, including impossible dates, land on this month.
            else:
                if month is None:
                    return "year", today if today.year == value.year else value
                return ("day" if day else "month"), value
    return "month", today


def _path(year, month=None, day=None):
    path = f"/calendar/{year:04d}"
    if month is not None:
        path += f"/{month:02d}"
    if day is not None:
        path += f"/{day:02d}"
    return path


def _weeks(grid, year, month):
    # Numeric triples also cover the spillover week after December 9999.
    days = [f"{y:04d}-{m:02d}-{d:02d}" for y, m, d in grid.itermonthdays3(year, month)]
    return [days[i:i + 7] for i in range(0, len(days), 7)]


def _adjacent(mode, year, month, step):
    if mode == "year":
        return _path(max(100, min(9999, year + step)))
    # The header moves by month even when a day panel is open.
    y, m = divmod(year * 12 + month - 1 + step, 12)
    return _path(y, m + 1) if 100 <= y <= 9999 else _path(year, month)


def calendar_model(period: str, today: date, week_start: int = 0, *, origin: str = "") -> dict:
    """Resolve a route suffix using the closable day panel's navigation rules."""
    mode, value = _resolve(period, today)
    year, month = value.year, value.month
    current_month = (year, month) == (today.year, today.month)
    selected = value if mode == "day" else None
    default = today if current_month else value.replace(day=1)
    grid = calendar.Calendar(firstweekday=(week_start - 1) % 7)

    months = []
    if mode == "year":
        path, title = _path(year), f"{year:04d}"
        months = [
            {"title": _MONTHS[m], "path": _path(year, m), "weeks": _weeks(grid, year, m)}
            for m in range(1, 13)
        ]
    elif mode == "day":
        path = _path(year, month, value.day)
        title = f"{_WEEKDAYS[value.weekday()]}, {_MONTHS[month]} {value.day}"
    else:
        path, title = _path(year, month), f"{_MONTHS[month]} {year}"

    model = {
        "path": path,
        "mode": mode,
        "title": title,
        "prev": _adjacent(mode, year, month, -1),
        "next": _adjacent(mode, year, month, 1),
        "today": _path(today.year, today.month, today.day if current_month and selected != today else None),
        "month": f"{year:04d}-{month:02d}",
        "date": selected.isoformat() if selected else None,
        "defaultDate": default.isoformat(),
        "weeks": months[month - 1]["weeks"] if months else _weeks(grid, year, month),
        "months": months,
    }
    if mode == "year":
        # A year is an overlay, even on a direct visit with no history entry.
        background = origin if origin and _resolve(origin, today)[0] != "year" else f"{year:04d}/{month:02d}"
        model["background"] = calendar_model(background, today, week_start)
    return model
