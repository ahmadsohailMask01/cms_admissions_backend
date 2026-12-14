import requests
from django.conf import settings

def login_user( email, password, microservice_id):
    BASE_URL = settings.AUTH_BASE_URL
    """
    Calls an external API to register a user.

    :param name: str - Name of the user
    :param email: str - Email of the user
    :param password: str - Password of the user
    :param role_id: int - Role ID for the user
    :param microservice_id: int - ID of the microservice the user belongs to
    :return: dict - API response
    """
    api_url = BASE_URL + '/login'
    print("PCSIR AUTH Login URL: ", api_url)

    if not api_url:
        raise ValueError("USER_REGISTRATION_API_URL is not set in settings.")

    headers = {
        "Content-Type": "application/json",
    }
    payload = {
        "email": email,
        "password": password,
        "microservice_id": microservice_id,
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