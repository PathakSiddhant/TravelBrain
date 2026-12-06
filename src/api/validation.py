"""
Cheap liveness check for the Gemini key typed into the settings panel.

The check is free and fast: it lists models rather than running a
completion. The point is to fail in the settings dialog rather than 40
seconds into a trip request.
"""

import requests

GEMINI_MODELS_URL = "https://generativelanguage.googleapis.com/v1beta/models"


def check_gemini_api_key(api_key: str) -> tuple[bool, str]:
    try:
        # The key goes in a header, not the query string, so it never lands
        # in a proxy or access log.
        response = requests.get(
            GEMINI_MODELS_URL,
            headers={"x-goog-api-key": api_key},
            params={"pageSize": 1},
            timeout=10,
        )
    except requests.RequestException as error:
        return False, f"Could not reach Google: {error}"

    if response.status_code in (400, 401, 403):
        return False, f"Google rejected this key (HTTP {response.status_code})."

    if not response.ok:
        return False, f"Google returned HTTP {response.status_code}."

    return True, "Key accepted by Google."
