import logging
import requests
from django.conf import settings

logger = logging.getLogger(__name__)


def assign_student_role_to_user(user_id, auth_header=None, base_url=None, timeout=10):
    """Assign the Student role to an existing user in the auth service."""
    if user_id is None:
        raise ValueError("Cannot assign Student role without a user_id")

    # AUTH_BASE_URL is typically "http://<host>:<port>/api/auth".
    # The users endpoint lives at /api/users/..., so we derive the
    # server base by stripping the trailing /api/auth portion.
    auth_base_url = base_url or getattr(settings, "AUTH_BASE_URL", None) or "http://localhost:4000"
    server_base = auth_base_url.rstrip("/")
    # Strip the /api/auth suffix so we get just "http://<host>:<port>"
    for suffix in ("/api/auth", "/api/auth/"):
        if server_base.endswith(suffix.rstrip("/")):
            server_base = server_base[: -len(suffix.rstrip("/"))]
            break

    url = f"{server_base}/api/users/assign-roles/{user_id}"

    headers = {"Content-Type": "application/json"}
    if auth_header:
        headers["Authorization"] = auth_header

    logger.info("Assigning Student role to user %s via %s", user_id, url)

    response = requests.post(
        url,
        json={"role_names": ["Student"]},
        headers=headers,
        timeout=timeout,
    )

    try:
        response_payload = response.json()
    except ValueError:
        response_payload = None

    if response.status_code >= 400 or not response_payload or not response_payload.get("success"):
        detail = response_payload.get("message") if response_payload else response.text[:500]
        logger.error(
            "Failed to assign Student role to user %s — HTTP %s: %s",
            user_id, response.status_code, detail,
        )
        raise RuntimeError(
            f"Failed to assign Student role to user {user_id} "
            f"(HTTP {response.status_code}): {detail}"
        )

    logger.info("Successfully assigned Student role to user %s", user_id)
    return response_payload
