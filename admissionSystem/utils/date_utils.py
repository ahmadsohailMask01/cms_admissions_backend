from datetime import datetime, timedelta, timezone, date

def format_date_with_time_utc(date_str: str, hour: int = 19) -> str:
    """
    Converts a date string (YYYY-MM-DD) in Pakistan local time (UTC+5)
    at given hour to UTC ISO datetime string with offset +00:00.
    """
    # Pakistan timezone is UTC+5
    PKT = timezone(timedelta(hours=5))
    
    # Parse date, assign hour, and set PKT timezone
    local_dt = datetime.strptime(date_str, "%Y-%m-%d").replace(hour=hour, tzinfo=PKT)
    
    # Convert to UTC
    utc_dt = local_dt.astimezone(timezone.utc)
    
    # Return ISO format with space separator
    return utc_dt.isoformat(sep=' ')


def convert_model_dict_to_json_serializable(data):
    """
    Recursively converts datetime/date objects in a dictionary to ISO format strings.
    This is necessary for storing model_to_dict() output in JSONField.
    
    Args:
        data: Dictionary (typically from model_to_dict) or any nested structure
        
    Returns:
        Dictionary with all datetime/date objects converted to strings
    """
    if isinstance(data, dict):
        return {key: convert_model_dict_to_json_serializable(value) for key, value in data.items()}
    elif isinstance(data, list):
        return [convert_model_dict_to_json_serializable(item) for item in data]
    elif isinstance(data, datetime):
        return data.isoformat()
    elif isinstance(data, date):
        return data.isoformat()
    else:
        return data