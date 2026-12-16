"""OAuth 2.0 credential loading and refresh for read-only Google Calendar access."""

from __future__ import annotations

from pathlib import Path
from typing import Any

READONLY_SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


class CalendarAuthError(RuntimeError):
    """Raised when Google Calendar OAuth credentials are missing or invalid."""


def load_calendar_credentials(
    credentials_path: Path,
    token_path: Path,
    scopes: list[str] | None = None,
) -> Any:
    """Load cached OAuth credentials, refreshing or running local auth flow if needed."""
    from google.auth.transport.requests import Request
    from google.oauth2.credentials import Credentials
    from google_auth_oauthlib.flow import InstalledAppFlow

    requested_scopes = scopes or READONLY_SCOPES
    creds: Any | None = None

    if token_path.is_file():
        creds = Credentials.from_authorized_user_file(str(token_path), requested_scopes)

    if creds and creds.valid:
        return creds

    if creds and creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
        except Exception as exc:
            raise CalendarAuthError(f"Failed to refresh Google Calendar token: {exc}") from exc
    else:
        if not credentials_path.is_file():
            raise CalendarAuthError(
                f"Google OAuth credentials not found at {credentials_path}. "
                "Download Desktop App OAuth client JSON from Google Cloud Console."
            )
        flow = InstalledAppFlow.from_client_secrets_file(str(credentials_path), requested_scopes)
        creds = flow.run_local_server(port=0)

    token_path.parent.mkdir(parents=True, exist_ok=True)
    token_path.write_text(creds.to_json(), encoding="utf-8")
    return creds
