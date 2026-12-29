import json
import unittest
from datetime import date, timedelta

from backend.calendar_view import calendar_model


class CalendarViewTests(unittest.TestCase):
    today = date(2026, 8, 7)

    def model(self, period, week_start=0):
        return calendar_model(period, self.today, week_start)

    def test_empty_or_invalid_route_lands_on_current_month(self):
        current = self.model("2026/08")
        self.assertEqual(current["mode"], "month")
        self.assertEqual(current["path"], "/calendar/2026/08")
        self.assertEqual(current["title"], "August 2026")
        self.assertEqual(current["month"], "2026-08")
        self.assertEqual(current["defaultDate"], "2026-08-07")
        self.assertIsNone(current["date"])
        self.assertEqual(current["months"], [])
        for period in ("", "99", "0099", "2026/0", "2026/13", "2025/2/29",
                       "2026//2", "2026/8/000", "2026/8/x", "2026/8/2/1", "２０２６"):
            with self.subTest(period=period):
                self.assertEqual(self.model(period), current)

    def test_day_and_month_navigation(self):
        model = self.model("2024/2/29")
        self.assertEqual(model["mode"], "day")
        self.assertEqual(model["path"], "/calendar/2024/02/29")
        self.assertEqual(model["title"], "Thursday, February 29")
        self.assertEqual(model["date"], "2024-02-29")
        self.assertEqual(model["defaultDate"], "2024-02-01")
        self.assertEqual(model["prev"], "/calendar/2024/01")
        self.assertEqual(model["next"], "/calendar/2024/03")
        self.assertEqual(self.model("2025/12")["next"], "/calendar/2026/01")
        self.assertEqual(self.model("0999/1/1")["prev"], "/calendar/0998/12")
        self.assertEqual(self.model("2026/8/1")["path"], "/calendar/2026/08/01")

    def test_today_returns_then_opens_then_closes(self):
        for period, target in (("2026/7/4", "08"), ("2026/8", "08/07"),
                               ("2026/8/1", "08/07"), ("2026/8/7", "08")):
            with self.subTest(period=period):
                self.assertEqual(self.model(period)["today"], "/calendar/2026/" + target)

    def test_weeks_are_complete_contiguous_and_use_configured_start(self):
        for start, first in ((0, date(2026, 7, 26)), (1, date(2026, 7, 27))):
            with self.subTest(start=start):
                weeks = self.model("2026/8", start)["weeks"]
                self.assertEqual(len(weeks), 6)
                for i, week in enumerate(weeks):
                    self.assertEqual(week, [(first + timedelta(days=i * 7 + j)).isoformat()
                                            for j in range(7)])
        self.assertEqual(len(self.model("2026/2")["weeks"]), 4)

    def test_year_picker(self):
        model = self.model("2026", 1)
        self.assertEqual(json.loads(json.dumps(model)), model)
        self.assertEqual((model["mode"], model["title"], model["path"]), ("year", "2026", "/calendar/2026"))
        self.assertEqual((model["prev"], model["next"]), ("/calendar/2025", "/calendar/2027"))
        self.assertEqual(model["month"], "2026-08")
        self.assertEqual(self.model("2025")["defaultDate"], "2025-01-01")
        self.assertEqual(len(model["months"]), 12)
        for i, item in enumerate(model["months"], 1):
            month = self.model(f"2026/{i}", 1)
            self.assertEqual(item, {"title": month["title"].split()[0], "path": month["path"],
                                    "weeks": month["weeks"]})

    def test_year_preserves_origin_across_years(self):
        model = calendar_model("2025", self.today, 1, origin="2024/02/29")
        self.assertEqual(model["background"], self.model("2024/02/29", 1))
        self.assertEqual(self.model("2026")["background"], self.model("2026/08"))
        self.assertEqual(calendar_model("2025", self.today, origin="2024")["background"],
                         self.model("2025/01"))

    def test_upper_year_grid_can_show_adjacent_january(self):
        self.assertEqual(self.model("9999")["months"][-1]["weeks"][-1][-1], "10000-01-01")


if __name__ == "__main__":
    unittest.main()
