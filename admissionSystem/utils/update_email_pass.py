import requests
from django.conf import settings

def update_email_pass(performed_by, email, newEmail, password):
    BASE_URL = settings.AUTH_BASE_URL
    """
    Calls an external API to register a user.

    :param name: str - Name of the user
    :param email: str - Email of the user
    :param password: str - Password of the user
    :param role_id: int - Role ID for the user
    :param microservice_id: int - ID of the microservice the user belongs to
    :return: dict - JSON response indicating success or failure
    """
    api_url = BASE_URL + '/user/applicant-change-email-password'

    if not api_url:
        raise ValueError("USER_REGISTRATION_API_URL is not set in settings.")

    headers = {
        "Content-Type": "application/json",
    }
    payload = {
        "performed_by": performed_by,
        "email": email,
        "newEmail":newEmail,
        "password": password,
    }

    try:
        response = requests.post(api_url, json=payload, headers=headers)
        
        # Check for HTTP status and API-specific errors
        if response.status_code == 200:
            return {"success": True, "data": response.json()}  # Return success response
        elif response.status_code == 400:
            # Handle specific error messages from the API
            error_response = response.json()
            if "error" in error_response and error_response["error"] == "New Email already exists":
                return {"success": False, "error": "Email already exists. Please use a different email."}
            return {"success": False, "error": error_response.get("error", "Bad request")}
        else:
            response.raise_for_status()  # Raise exception for other HTTP errors

    except requests.exceptions.RequestException as e:
        # Log the error or handle it appropriately
        return {"success": False, "error": f"An error occurred: {str(e)}"}
