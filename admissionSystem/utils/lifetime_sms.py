import requests
import os
from microservices.authentication.models import Organization


def send_lifetimesms_message(mobile: str, message: str) -> str:
    """
    Sends an SMS message using LifetimeSMS API.

    :param mobile: Receiver's number in international format (e.g., '923001234567')
    :param message: Message text to send
    :return: Response text or error message
    """

    org = Organization.objects.filter(id=1).first()
    api_token = org.lifetimesms_api_token if org and hasattr(org, "lifetimesms_api_token") else os.getenv("LIFETIMESMS_API_TOKEN", "b6e1159938eb520846fa4f8d72e64aef0bf2a010029")
    api_secret = org.lifetimesms_api_secret if org and hasattr(org, "lifetimesms_api_secret") else os.getenv("LIFETIMESMS_API_SECRET", "admissionfall2025")

    if not api_token or not api_secret:
        return "LifetimeSMS API credentials not found."

    url = "https://lifetimesms.com/plain"

    payload = {
        "api_token": api_token,
        "api_secret": api_secret,
        "to": mobile,
        "from": "Lifetimesms",   # Replace with your approved Sender ID
        "message": message,
    }

    try:
        response = requests.post(url, data=payload, timeout=30, verify=False)
        response.raise_for_status()
        return response.text
    except requests.RequestException as e:
        return f"Request failed: {e}"
