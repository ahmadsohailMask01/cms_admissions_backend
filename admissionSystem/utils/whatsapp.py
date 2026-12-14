import urllib.parse
import requests
import os
from microservices.authentication.models import Organization
def send_whatsapp_message(mobile: str, message: str) -> str:
    """
    Sends a WhatsApp message using myapi.pk.

    :param mobile: Receiver's number in international format (e.g., '923001234567')
    :param message: Message text to send
    :return: Response text or error message
    """
    # api_key = '923339052222-e7f9d9e0-da4f-402d-83e0-4af072ca78b7'
    api_key = Organization.objects.filter(id=1).first().whatsapp_api_key if Organization.objects.filter(id=1).exists() else '923339052222-e7f9d9e0-da4f-402d-83e0-4af072ca78b7'
    if not api_key:
        return "API key not found. Set WHATSAPP_API_KEY in your environment variables."

    base_url = "http://myapi.pk/api/send.php"
    encoded_message = urllib.parse.quote(message)

    url = f"{base_url}?api_key={api_key}&mobile={mobile}&message={encoded_message}"

    try:
        response = requests.get(url, timeout=10)
        response.raise_for_status()
        return response.text  # use response.json() if you expect a JSON response
    except requests.RequestException as e:
        return f"Request failed: {e}"
