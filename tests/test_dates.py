from datetime import date

import pytest

from app.dates import add_period, compute, easter, find_dates, next_working_day


@pytest.mark.parametrize("year,expected", [(2024, date(2024, 3, 31)), (2025, date(2025, 4, 20)), (2026, date(2026, 4, 5)), (2027, date(2027, 3, 28))])
def test_easter(year, expected):
    assert easter(year) == expected


def test_reads_numeric_and_written_dates():
    assert [d.value for d in find_dates("Kela 4.1.2027, toimita 18. tammikuuta 2027 mennessä")] == [date(2027, 1, 4), date(2027, 1, 18)]


def test_impossible_date_is_not_a_date():
    assert find_dates("viimeistään 31.2.2027") == []


def test_date_without_year_goes_forward_over_new_year():
    found = find_dates("viimeistään 5.1.", near=date(2026, 12, 20))
    assert found[0].value == date(2027, 1, 5) and found[0].year_guessed


@pytest.mark.parametrize("day,moved", [
    (date(2027, 2, 13), date(2027, 2, 15)),  # Saturday
    (date(2027, 1, 6), date(2027, 1, 7)),    # Epiphany
    (date(2027, 3, 26), date(2027, 3, 30)),  # Good Friday to the Tuesday after Easter
    (date(2027, 6, 25), date(2027, 6, 28)),  # Midsummer Eve
    (date(2027, 2, 16), date(2027, 2, 16)),
])
def test_weekends_and_holidays(day, moved):
    assert next_working_day(day) == moved


def test_month_end():
    assert add_period(date(2027, 1, 31), 1, "month") == date(2027, 2, 28)


def test_post_and_electronic_service():
    assert compute(date(2027, 1, 11), 30, "day", "service", "post").due == date(2027, 2, 17)
    assert compute(date(2027, 1, 18), 30, "day", "service", "electronic").due == date(2027, 2, 22)


def test_safe_date_is_never_later_than_the_due_date():
    for day in range(1, 29):
        for anchor in ("letter", "posted", "service"):
            for how in ("post", "electronic"):
                c = compute(date(2027, 3, day), 30, "day", anchor, how)
                assert c.safe <= c.due
