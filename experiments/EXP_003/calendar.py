"""Reconstruct regular XOSL trading dates for the frozen research window."""

from datetime import date, timedelta

from dateutil.easter import easter


# Oslo Børs migration guidelines and Euronext annual cash-market calendars
# identify these full-day closures. Half sessions are tradable sessions.
CALENDAR_SOURCES = (
    "https://connect2.euronext.com/sites/default/files/it-documentation/Oslo_Bors_Migration%20Guidelines%20-%20v2.4.1_1.pdf",
    "https://www.euronext.com/en/trading/trading-hours-holidays",
    "https://live.euronext.com/en/media/521/download",
    "https://live.euronext.com/en/media/1901/download",
)


def oslo_sessions(start, end):
    """Return ISO dates under documented Oslo weekday and holiday rules."""
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    if first.year < 2017 or last.year > 2026 or first > last:
        raise ValueError("Oslo calendar is scoped to 2017–2026.")
    closed = set()
    for year in range(first.year, last.year + 1):
        closed.update(date(year, month, day) for month, day in (
            (1, 1), (5, 1), (5, 17), (12, 24), (12, 25), (12, 26), (12, 31)
        ))
        closed.update(easter(year) + timedelta(days=offset)
                      for offset in (-3, -2, 1, 39, 50))
    dates = (first + timedelta(days=i) for i in range((last - first).days + 1))
    return [day.isoformat() for day in dates if day.weekday() < 5 and day not in closed]
