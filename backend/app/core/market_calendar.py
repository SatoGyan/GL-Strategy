from datetime import date, datetime, time
from zoneinfo import ZoneInfo

MARKET_TZ = ZoneInfo("Asia/Kolkata")


def is_trading_day(day: date, holidays: set[date] | None = None) -> bool:
    holidays = holidays or set()
    return day.weekday() < 5 and day not in holidays


def market_phase(now: datetime, holidays: set[date] | None = None) -> str:
    """Return market phase in IST; holiday calendar must be supplied by an exchange source."""
    local = now.astimezone(MARKET_TZ)
    if not is_trading_day(local.date(), holidays):
        return "CLOSED"
    current = local.time().replace(tzinfo=None)
    if current < time(9, 0):
        return "PREPARATION_PENDING"
    if current < time(9, 15):
        return "PRE_OPEN"
    if current < time(15, 15):
        return "REGULAR"
    if current < time(15, 30):
        return "SQUARE_OFF"
    return "CLOSED"
