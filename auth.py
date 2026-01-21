"""Authentication and session management for Honk Mobile API."""

import uuid
import logging
import requests
from typing import Tuple, Optional

from config import GRAPHQL_URL, APP_VERSION, REQUEST_TIMEOUT

logger = logging.getLogger(__name__)


def generate_honk_guid() -> str:
    """Generate a new honkGUID for API requests."""
    return str(uuid.uuid4())


def get_common_headers(honk_guid: str, oa_tag: Optional[str] = None) -> dict:
    """Get common headers for API requests."""
    headers = {
        "Content-Type": "application/json",
        "Accept": "application/json",
        "honkGUID": honk_guid,
        "appVersion": str(APP_VERSION),
        "User-Agent": "Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X) AppleWebKit/605.1.15",
    }
    if oa_tag:
        headers["oaTag"] = oa_tag
    return headers


def login(email: str, password: str) -> Tuple[str, str]:
    """
    Login to Honk Mobile and return session credentials.

    Args:
        email: User email address
        password: User password

    Returns:
        Tuple of (oa_tag, honk_guid) for authenticated requests

    Raises:
        Exception: If login fails
    """
    honk_guid = generate_honk_guid()

    mutation = """
    mutation Login($input: LoginInput!) {
        login(input: $input) {
            userSession {
                oaTag
            }
            errors
        }
    }
    """

    payload = {
        "operationName": "Login",
        "query": mutation,
        "variables": {
            "input": {
                "emailAddress": email,
                "password": password
            }
        }
    }

    headers = get_common_headers(honk_guid)

    logger.info(f"Attempting login for {email}")

    response = requests.post(
        GRAPHQL_URL,
        json=payload,
        headers=headers,
        timeout=REQUEST_TIMEOUT
    )
    response.raise_for_status()

    data = response.json()

    if "errors" in data:
        error_msg = data["errors"][0].get("message", "Unknown error")
        logger.error(f"Login failed: {error_msg}")
        raise Exception(f"Login failed: {error_msg}")

    login_data = data.get("data", {}).get("login", {})

    # Check for login errors
    errors = login_data.get("errors")
    if errors:
        raise Exception(f"Login failed: {errors}")

    user_session = login_data.get("userSession", {})
    oa_tag = user_session.get("oaTag")

    if not oa_tag:
        raise Exception("Login failed: No oaTag received")

    logger.info(f"Login successful")

    return oa_tag, honk_guid


class Session:
    """Manages an authenticated session with the Honk Mobile API."""

    def __init__(self, email: str, password: str):
        self.email = email
        self.password = password
        self.oa_tag: Optional[str] = None
        self.honk_guid: Optional[str] = None
        self._session = requests.Session()

    def login(self) -> None:
        """Authenticate and store session credentials."""
        self.oa_tag, self.honk_guid = login(self.email, self.password)
        self._session.headers.update(get_common_headers(self.honk_guid, self.oa_tag))

    def is_authenticated(self) -> bool:
        """Check if session is authenticated."""
        return self.oa_tag is not None

    def get_headers(self) -> dict:
        """Get headers for authenticated requests."""
        if not self.is_authenticated():
            raise Exception("Not authenticated. Call login() first.")
        return get_common_headers(self.honk_guid, self.oa_tag)

    def graphql(self, query: str, variables: dict = None, operation_name: str = None) -> dict:
        """Execute a GraphQL query/mutation."""
        if not self.is_authenticated():
            raise Exception("Not authenticated. Call login() first.")

        payload = {"query": query}
        if variables:
            payload["variables"] = variables
        if operation_name:
            payload["operationName"] = operation_name

        response = self._session.post(
            GRAPHQL_URL,
            json=payload,
            headers=self.get_headers(),
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        return response.json()

    def rest_get(self, endpoint: str) -> dict:
        """Execute a REST GET request."""
        from config import REST_BASE_URL

        if not self.is_authenticated():
            raise Exception("Not authenticated. Call login() first.")

        url = f"{REST_BASE_URL}{endpoint}"
        response = self._session.get(
            url,
            headers=self.get_headers(),
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        return response.json()

    def rest_post(self, endpoint: str, data: dict = None) -> dict:
        """Execute a REST POST request."""
        from config import REST_BASE_URL

        if not self.is_authenticated():
            raise Exception("Not authenticated. Call login() first.")

        url = f"{REST_BASE_URL}{endpoint}"
        response = self._session.post(
            url,
            json=data,
            headers=self.get_headers(),
            timeout=REQUEST_TIMEOUT
        )

        # Log error details before raising
        if not response.ok:
            logger.error(f"REST POST failed: {response.status_code}")
            logger.error(f"Response: {response.text}")

        response.raise_for_status()
        return response.json()

    def rest_patch(self, endpoint: str, data: dict = None) -> dict:
        """Execute a REST PATCH request."""
        from config import REST_BASE_URL

        if not self.is_authenticated():
            raise Exception("Not authenticated. Call login() first.")

        url = f"{REST_BASE_URL}{endpoint}"
        response = self._session.patch(
            url,
            json=data,
            headers=self.get_headers(),
            timeout=REQUEST_TIMEOUT
        )
        response.raise_for_status()
        return response.json()
