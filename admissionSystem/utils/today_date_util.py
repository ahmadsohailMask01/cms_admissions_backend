from datetime import datetime, timedelta, timezone

def get_today_utc_datetime(hour: int = 19) -> str:
    """
    Gets today's date in Pakistan time (UTC+5) at the given hour,
    converts it to UTC, and returns the ISO datetime string with offset +00:00.
    """
    # Pakistan timezone is UTC+5
    PKT = timezone(timedelta(hours=5))

    # Get current date in Pakistan timezone
    now_pkt = datetime.now(PKT)

    # Set specified hour, with 0 minutes and seconds
    local_dt = now_pkt.replace(hour=hour, minute=0, second=0, microsecond=0)

    # Convert to UTC
    utc_dt = local_dt.astimezone(timezone.utc)

    # Return ISO format with space separator
    return utc_dt.isoformat(sep=' ')