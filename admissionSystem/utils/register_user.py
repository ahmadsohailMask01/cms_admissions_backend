import requests
from django.conf import settings

def register_user(name, email, password, role_id, microservice_id):

    BASE_URL = settings.AUTH_BASE_URL
    api_url = BASE_URL + '/register'

    if not api_url:
        raise ValueError("USER_REGISTRATION_API_URL is not set in settings.")

    headers = {
        "Content-Type": "application/json",
    }

    payload = {
        "email": email,
        "password": password,
        "fullName": name,
    }

    try:
        response = requests.post(api_url, json=payload, headers=headers)

        print("Status Code:", response.status_code)
        print("Raw Response:", response.text)

        # Safely parse JSON
        try:
            response_data = response.json()
        except ValueError:
            return {
                "success": False,
                "error": f"Invalid JSON returned from auth service: {response.text}"
            }

        # Success case
        if response.status_code == 201:
            return {
                "success": True,
                "data": response_data
            }

        # Bad request
        elif response.status_code == 400:

            if "error" in response_data and response_data["error"] == "Email already exists":
                return {
                    "success": False,
                    "error": "Email already exists. Please use a different email."
                }

            return {
                "success": False,
                "error": response_data.get("error", "Bad request")
            }

        else:
            return {
                "success": False,
                "error": f"Auth service error: {response.status_code}"
            }

    except requests.exceptions.RequestException as e:
        return {
            "success": False,
            "error": f"Connection error: {str(e)}"
        }
