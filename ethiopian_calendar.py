from datetime import date, timedelta
import calendar


def ethiopian_new_year(ethiopian_year: int) -> date:
    """Return the Gregorian date of Ethiopian New Year."""
    gregorian_year = ethiopian_year + 7

    if calendar.isleap(gregorian_year + 1):
        return date(gregorian_year, 9, 12)

    return date(gregorian_year, 9, 11)


def ethiopian_to_gregorian(
    year: int,
    month: int,
    day: int,
) -> date:
    """Convert an Ethiopian calendar date to Gregorian."""
    if year < 1:
        raise ValueError("Invalid Ethiopian year.")

    if month < 1 or month > 13:
        raise ValueError("Ethiopian month must be between 1 and 13.")

    if month == 13:
        max_day = 6 if year % 4 == 3 else 5
    else:
        max_day = 30

    if day < 1 or day > max_day:
        raise ValueError("Invalid Ethiopian day.")

    return ethiopian_new_year(year) + timedelta(
        days=(month - 1) * 30 + day - 1
    )


def gregorian_to_ethiopian(value: date) -> tuple[int, int, int]:
    """Convert a Gregorian date to Ethiopian calendar."""
    year = value.year - 7

    if value < ethiopian_new_year(year):
        year -= 1

    days = (value - ethiopian_new_year(year)).days

    month = days // 30 + 1
    day = days % 30 + 1

    return year, month, day


def parse_ethiopian_date(value: str) -> date:
    """Parse DD/MM/YYYY Ethiopian date and return Gregorian date."""
    try:
        day_text, month_text, year_text = value.strip().split("/")
        day = int(day_text)
        month = int(month_text)
        year = int(year_text)
    except (ValueError, AttributeError):
        raise ValueError(
            "Enter the date as DD/MM/YYYY in the Ethiopian calendar."
        )

    return ethiopian_to_gregorian(year, month, day)

def calculate_ethiopian_age(date_of_birth: date) -> int:
    """Calculate age using the Ethiopian calendar."""
    from datetime import datetime
    from zoneinfo import ZoneInfo

    today_gregorian = datetime.now(
        ZoneInfo("Africa/Addis_Ababa")
    ).date()

    if date_of_birth > today_gregorian:
        raise ValueError("Date of birth cannot be in the future.")

    birth_year, birth_month, birth_day = gregorian_to_ethiopian(
        date_of_birth
    )

    today_year, today_month, today_day = gregorian_to_ethiopian(
        today_gregorian
    )

    return (
        today_year
        - birth_year
        - (
            (today_month, today_day)
            < (birth_month, birth_day)
        )
    )