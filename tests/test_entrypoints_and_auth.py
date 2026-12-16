"""Tests for CLI entrypoints and Google Calendar OAuth credential loading."""

from __future__ import annotations

import sys
import tempfile
import types
import unittest
from pathlib import Path
from unittest.mock import patch

from pi_dashboard.calendar_sync.auth import CalendarAuthError, load_calendar_credentials
from pi_dashboard.main import main as app_main
from pi_dashboard.test_ui import run_test_ui


def _make_fake_google_auth_modules(
    *,
    valid: bool = True,
    expired: bool = False,
    refresh_token: str | None = "refresh-123",
    refresh_error: Exception | None = None,
) -> dict[str, types.ModuleType]:
    """Build minimal google.* stub modules so OAuth flow logic runs offline."""
    google_pkg = types.ModuleType("google")
    auth_pkg = types.ModuleType("google.auth")
    transport_pkg = types.ModuleType("google.auth.transport")
    requests_mod = types.ModuleType("google.auth.transport.requests")
    oauth2_pkg = types.ModuleType("google.oauth2")
    creds_mod = types.ModuleType("google.oauth2.credentials")
    flow_pkg = types.ModuleType("google_auth_oauthlib")
    flow_mod = types.ModuleType("google_auth_oauthlib.flow")

    class _FakeRequest:
        pass

    class _FakeCredentials:
        def __init__(self) -> None:
            self.valid = valid
            self.expired = expired
            self.refresh_token = refresh_token
            self.refreshed = False

        @classmethod
        def from_authorized_user_file(cls, _path: str, _scopes: list[str]) -> _FakeCredentials:
            return cls()

        def refresh(self, _req: object) -> None:
            if refresh_error is not None:
                raise refresh_error
            self.refreshed = True
            self.valid = True
            self.expired = False

        def to_json(self) -> str:
            return '{"token": "updated"}'

    class _FakeInstalledAppFlow:
        @classmethod
        def from_client_secrets_file(cls, _path: str, _scopes: list[str]) -> _FakeInstalledAppFlow:
            return cls()

        def run_local_server(self, port: int = 0) -> _FakeCredentials:
            _ = port
            return _FakeCredentials()

    requests_mod.Request = _FakeRequest
    creds_mod.Credentials = _FakeCredentials
    flow_mod.InstalledAppFlow = _FakeInstalledAppFlow

    return {
        "google": google_pkg,
        "google.auth": auth_pkg,
        "google.auth.transport": transport_pkg,
        "google.auth.transport.requests": requests_mod,
        "google.oauth2": oauth2_pkg,
        "google.oauth2.credentials": creds_mod,
        "google_auth_oauthlib": flow_pkg,
        "google_auth_oauthlib.flow": flow_mod,
    }


class EntrypointsAndAuthTests(unittest.TestCase):
    """Verify CLI mock mode and OAuth credential handling in this environment."""

    def test_main_mock_windowed_runs_terminal_fallback_when_headless(self) -> None:
        with patch("pi_dashboard.test_ui.has_gui_runtime", return_value=False):
            app_main(["--mock", "--windowed"])

    def test_run_test_ui_terminal_mode_returns_rendered_text(self) -> None:
        output = run_test_ui(force_terminal=True)
        self.assertIn("INDOOR CLIMATE", output)
        self.assertIn("CALENDAR AGENDA", output)

    def test_missing_credentials_raises_calendar_auth_error(self) -> None:
        fake_mods = _make_fake_google_auth_modules(valid=False, expired=False, refresh_token=None)
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            with patch.dict(sys.modules, fake_mods):
                with self.assertRaises(CalendarAuthError):
                    load_calendar_credentials(
                        credentials_path=root / "missing.json",
                        token_path=root / "token.json",
                    )

    def test_expired_token_refreshes_and_saves_token_file(self) -> None:
        fake_mods = _make_fake_google_auth_modules(
            valid=False,
            expired=True,
            refresh_token="refresh-abc",
        )
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            token_path = root / "secrets" / "token.json"
            token_path.parent.mkdir(parents=True)
            token_path.write_text('{"token": "old"}', encoding="utf-8")

            with patch.dict(sys.modules, fake_mods):
                creds = load_calendar_credentials(
                    credentials_path=root / "credentials.json",
                    token_path=token_path,
                )
            self.assertTrue(creds.refreshed)
            self.assertEqual(token_path.read_text(encoding="utf-8"), '{"token": "updated"}')
