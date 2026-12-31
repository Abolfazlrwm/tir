"""Pages shaped like the pages of time.ir, built from the offline calendar."""

from __future__ import annotations

import datetime
import json
from collections.abc import Sequence
from typing import Any

from tir import jalali
from tir.model import MonthCalendar

TODAY = datetime.date(2026, 12, 31)  # 10 Dey 1405, 21 Rajab 1448
YEAR = 1405
# The official Hijri months of 1405: 1 Farvardin 1405 was 1 Shavval 1447.
HIJRI_START = (1447, 10, 1)
HIJRI_MONTH_LENGTHS = [29, 29, 29, 30, 29, 30, 29, 30, 30, 30, 29, 30, 29]
# Official holidays used in these pages (besides Fridays).
HOLIDAYS: dict[tuple[int, int], str] = {
    (1, 1): "جشن نوروز/جشن سال نو",
    (1, 2): "عیدنوروز",
    (10, 2): "ولادت امام علی (ع) و روز پدر",
    (10, 16): "مبعث رسول اکرم (ص)",
    (12, 29): "روز ملی شدن صنعت نفت ایران",
}


def hijri_dates(year: int = YEAR) -> list[tuple[int, int, int]]:
    """The Hijri date of every day of the Jalali year."""
    hijri_year, hijri_month, hijri_day = HIJRI_START
    lengths = iter(HIJRI_MONTH_LENGTHS)
    length = next(lengths)
    dates = []
    for _ in range(jalali.year_length(year)):
        dates.append((hijri_year, hijri_month, hijri_day))
        hijri_day += 1
        if hijri_day > length:
            hijri_day, length = 1, next(lengths)
            hijri_month, hijri_year = (1, hijri_year + 1) if hijri_month == 12 else (hijri_month + 1, hijri_year)
    return dates


def month_payload(calendar: MonthCalendar, events: Sequence[dict[str, Any]] = ()) -> dict[str, Any]:
    """A month as time.ir describes it ("defaultCalendar")."""
    dates = hijri_dates(calendar.year)
    first = jalali.day_of_year(calendar.month, 1) - 1
    day_list = []
    in_month_index = 0
    for day in calendar.days:
        if day.in_month:
            hijri_day = dates[first + in_month_index][2]
            in_month_index += 1
        else:
            hijri_day = 15
        day_list.append(
            {
                "index_in_base1": day.solar,
                "index_in_base2": day.gregorian,
                "index_in_base3": hijri_day,
                "enabled": day.in_month,
                "is_holiday": day.in_month and (calendar.month, day.solar) in HOLIDAYS,
                "is_weekend": day.is_weekend,
                "is_today": day.is_today,
            }
        )
    hijri_first = dates[first]
    return {
        "year": calendar.year,
        "month": calendar.month,
        "day": 1,
        "base1": 0,
        "base2": 1,
        "base3": 2,
        "calendar_detail_list": [
            {"base": 0, "month_list": [{"month_index": calendar.month, "year": calendar.year}]},
            {"base": 1, "month_list": [{"month_index": m, "year": y} for m, y in calendar.months["gregorian"]]},
            {"base": 2, "month_list": [{"month_index": hijri_first[1], "year": hijri_first[0]}]},
        ],
        "day_list": day_list,
        "event_list": list(events),
    }


def events_of(month: int, year: int = YEAR) -> list[dict[str, Any]]:
    dates = hijri_dates(year)
    events = []
    for (event_month, event_day), title in sorted(HOLIDAYS.items()):
        if event_month == month:
            hijri = dates[jalali.day_of_year(event_month, event_day) - 1]
            events.append(
                {
                    "title": title,
                    "jalali_month": event_month,
                    "jalali_day": event_day,
                    "hijri_year": hijri[0],
                    "hijri_month": hijri[1],
                    "hijri_day": hijri[2],
                    "is_holiday": True,
                    "date_string": "",
                }
            )
    if month == 10:
        events.append({"title": "Event  of 10 Dey", "jalali_month": 10, "jalali_day": 10, "is_holiday": False})
    return events


def make_page(flight: str) -> str:
    """A Next.js page: the payload is pushed in two scripts."""
    middle = len(flight) // 2
    scripts = "".join(
        f"<script>self.__next_f.push({json.dumps([1, part], ensure_ascii=False)})</script>"
        for part in (flight[:middle], flight[middle:])
    )
    return (
        "<!DOCTYPE html><html><body><div>page</div>"
        f"<script>(self.__next_f=self.__next_f||[]).push([0])</script>{scripts}</body></html>"
    )


def home_page(calendar_value: str | None = None, quote: dict[str, Any] | None = None) -> str:
    """The home page; by default the calendar is a "$5a" reference to its own row."""
    calendar = jalali.month_calendar(YEAR, 10, TODAY)
    props = {
        "brainyQuote": quote
        or {"text": "<p>A short</p><p>quote &amp; more.</p>", "author": {"firstname": "First", "lastname": "Last"}},
        "currentDateTime": {
            "gregorian": {"year": 2026, "month": 12, "day": 31},
            "jalali": {"year": 1405, "month": 10, "day": 10},
            "hijri": {"year": 1448, "month": 7, "day": 21},
        },
    }
    lines = [
        '2e:["$","$L32",null,' + json.dumps(props, ensure_ascii=False) + "]",
        '3f:["$","$L33",null,{"defaultCalendar":' + (calendar_value or '"$5a"') + "}]",
        "5a:" + json.dumps(month_payload(calendar, events_of(10)), ensure_ascii=False),
    ]
    return make_page("\n".join(lines) + "\n")


def year_payload(year: int = YEAR) -> list[dict[str, Any]]:
    calendar = jalali.year_calendar(year, TODAY)
    return [month_payload(month, events_of(month.month, year)) for month in calendar.months]


def year_page(months: list[dict[str, Any]] | None = None) -> str:
    months = year_payload() if months is None else months
    flight = (
        '4:["$","$L40",null,{"defaultYear":1405,"defaultYearlyCalendar":'
        + json.dumps(months, ensure_ascii=False)
        + "}]\n"
    )
    return make_page(flight)


def prayer_page(times: dict[str, str] | None = None, date: tuple[int, int, int] = (1405, 10, 10)) -> str:
    values = times or {
        "azan_morning": "05:43",
        "sunrise": "07:14",
        "azan_noon": "12:07",
        "sunset": "17:01",
        "azan_night": "17:20",
        "mid_night": "23:22",
    }
    ephemeris = dict(values, city_id=95, city_title="تهران بزرگ", year=date[0], month=date[1], day=date[2])
    return make_page('7:["$","$L70",null,{"defaultEphemeris":' + json.dumps(ephemeris, ensure_ascii=False) + "}]\n")
