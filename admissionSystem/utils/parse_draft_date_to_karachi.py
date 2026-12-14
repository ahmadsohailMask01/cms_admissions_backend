from datetime import datetime
import pytz  # Import pytz as a module, not timezone directly

def parse_draft_date_to_karachi(date_str: str) -> datetime:
    """
    Parses date strings like "YYYY-MM-DD" or "YYYY-MM-DD HH:MM:SS" into
    timezone-aware datetime objects localized to Asia/Karachi.
    """
    karachi_tz = pytz.timezone("Asia/Karachi")

    try:
        naive_dt = datetime.strptime(date_str, "%Y-%m-%d %H:%M:%S")
    except ValueError:
        naive_dt = datetime.strptime(date_str, "%Y-%m-%d")

    return karachi_tz.localize(naive_dt)
