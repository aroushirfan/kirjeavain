"""Finnish dates and deadline arithmetic. No guessing: every rule used is returned with its source."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta

MONTHS = {
    "tammikuu": 1, "helmikuu": 2, "maaliskuu": 3, "huhtikuu": 4, "toukokuu": 5, "kesäkuu": 6,
    "heinäkuu": 7, "elokuu": 8, "syyskuu": 9, "lokakuu": 10, "marraskuu": 11, "joulukuu": 12,
}
_NUMERIC = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})\.(\d{4})(?!\d)")
_WORDED = re.compile(r"(?<!\d)(\d{1,2})\.\s*(?:päivänä\s+|päivään\s+)?(" + "|".join(MONTHS) + r")(?:ta|n|ssa)?\s+(\d{4})", re.I)

RULES = {
    "service": {
        "url": "https://www.suomi.fi/citizen/rights-and-participation-in-society/legal-and-consumer-protection/guide/appealing-a-decision-made-by-an-authority/making-an-appeal-to-the-administrative-court",
        "name": "Suomi.fi: making an appeal to the administrative court",
        "checked": "2026-12-24",
    },
    "kela37": {
        "url": "https://www.kela.fi/appeal-procedure",
        "name": "Kela: appeal procedure (37 days from mailing)",
        "checked": "2026-12-24",
    },
    "holidays": {
        "url": "https://e-justice.europa.eu/pdf-export/1742_en",
        "name": "European e-Justice Portal: time limits in Finland",
        "checked": "2026-12-24",
    },
}


_NO_YEAR = re.compile(r"(?<![\d.])(\d{1,2})\.(\d{1,2})\.(?!\d)")


@dataclass
class FoundDate:
    value: date
    start: int
    end: int
    year_guessed: bool = False


def find_dates(text: str, near: date | None = None) -> list[FoundDate]:
    """All dates in the text. `near` (the letter date) lets "20.1." become the next 20 January after it."""
    out = []
    if near:
        for m in _NO_YEAR.finditer(text):
            for year in (near.year, near.year + 1):
                try:
                    d = date(year, int(m[2]), int(m[1]))
                except ValueError:
                    break
                if d >= near:
                    out.append(FoundDate(d, m.start(), m.end(), True))
                    break
    for m in _NUMERIC.finditer(text):
        try:
            out.append(FoundDate(date(int(m[3]), int(m[2]), int(m[1])), m.start(), m.end()))
        except ValueError:
            continue  # 31.2.2027 is not a date, so we do not pretend it is
    for m in _WORDED.finditer(text):
        try:
            out.append(FoundDate(date(int(m[3]), MONTHS[m[2].lower()], int(m[1])), m.start(), m.end()))
        except ValueError:
            continue
    return sorted(out, key=lambda d: d.start)


def easter(year: int) -> date:
    a, b, c = year % 19, year // 100, year % 100
    d, e = divmod(b, 4)
    g = (8 * b + 13) // 25
    h = (19 * a + b - d - g + 15) % 30
    i, k = divmod(c, 4)
    l = (32 + 2 * e + 2 * i - h - k) % 7
    m = (a + 11 * h + 22 * l) // 451
    month, day = divmod(h + l - 7 * m + 114, 31)
    return date(year, month, day + 1)


def holidays(year: int) -> set[date]:
    e = easter(year)
    midsummer = next(date(year, 6, d) for d in range(20, 27) if date(year, 6, d).weekday() == 5)
    return {
        date(year, 1, 1), date(year, 1, 6), e - timedelta(2), e, e + timedelta(1), date(year, 5, 1),
        e + timedelta(39), e + timedelta(49), midsummer - timedelta(1), midsummer,
        date(year, 12, 6), date(year, 12, 25), date(year, 12, 26),
    }


def next_working_day(d: date) -> date:
    while d.weekday() >= 5 or d in holidays(d.year):
        d += timedelta(1)
    return d


def add_period(start: date, amount: int, unit: str) -> date:
    if unit == "day":
        return start + timedelta(days=amount)
    if unit == "week":
        return start + timedelta(weeks=amount)
    y, m0 = divmod(start.year * 12 + start.month - 1 + amount, 12)
    day = start.day
    while True:  # 31 January + 1 month = last day of February
        try:
            return date(y, m0 + 1, day)
        except ValueError:
            day -= 1


@dataclass
class Computed:
    due: date
    safe: date
    steps: list[dict] = field(default_factory=list)
    sources: list[str] = field(default_factory=list)


def compute(sent: date, amount: int, unit: str, anchor: str, delivery: str) -> Computed:
    """anchor: 'letter' (date on the letter), 'posted' (mailing date) or 'service' (when you count as informed).

    `safe` never relies on postal delay or on the weekend rule, so it is always the earlier, safer date.
    """
    steps: list[dict] = [{"k": "sent", "date": sent}]
    sources: list[str] = []
    start = sent
    if anchor == "service":
        days = 3 if delivery == "electronic" else 7
        start = sent + timedelta(days)
        steps.append({"k": "informed", "days": days, "delivery": delivery, "date": start})
        sources.append("service")
    raw = add_period(start, amount, unit)
    steps.append({"k": "period", "amount": amount, "unit": unit, "date": raw})
    due = next_working_day(raw)
    if due != raw:
        steps.append({"k": "rolled", "date": due})
        sources.append("holidays")
    safe = add_period(sent + timedelta(3), amount, unit) if anchor == "service" else raw
    return Computed(due, min(safe, raw), steps, sources)
