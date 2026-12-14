import requests
from django.conf import settings

def validate_user_session(session_key):
    BASE_URL = settings.AUTH_BASE_URL
    """
    Calls an external API to register a user.

    :param session_key: str - Session of the user
    """
    api_url = BASE_URL + '/validate-session'
    print("PCSIR AUTH Validate Session URL: ", api_url)

    if not api_url:
        raise ValueError("USER_REGISTRATION_API_URL is not set in settings.")

    headers = {
        "Content-Type": "application/json",
    }
    payload = {
        "session_key": session_key
    }
    print(payload)

    try:
        response = requests.post(api_url, json=payload, headers=headers)
        response.raise_for_status()  # Raise HTTPError for bad responses (4xx and 5xx)
        # print(response.json())
        return response.json()  # Return the API response as JSON
    except requests.exceptions.RequestException as e:
        # Log the error or handle it appropriately
        return {"error": str(e)}