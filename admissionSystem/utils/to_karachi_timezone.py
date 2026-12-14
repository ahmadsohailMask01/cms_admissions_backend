from datetime import datetime
import pytz

def to_karachi_timezone(dt: datetime) -> datetime:
    """
    Convert a datetime object to Asia/Karachi timezone.
    If dt is naive, assume it's UTC before conversion.
    """
    karachi_tz = pytz.timezone("Asia/Karachi")

    if dt.tzinfo is None:
        # Assume naive datetime is UTC
        dt = pytz.utc.localize(dt)

    return dt.astimezone(karachi_tz)
