"""Tests for touchscreen backlight power-off helper."""

from __future__ import annotations

import subprocess
import unittest

from pi_dashboard.display_power import SCREEN_OFF_COMMAND, turn_off_screen


class DisplayPowerTests(unittest.TestCase):
    """Verify the exact backlight sysfs command and failure handling."""

    def test_turn_off_screen_runs_exact_command(self) -> None:
        captured: list[tuple[list[str], dict[str, object]]] = []

        def fake_runner(cmd: list[str], **kwargs: object) -> subprocess.CompletedProcess[str]:
            captured.append((cmd, kwargs))
            return subprocess.CompletedProcess(cmd, 0, "", "")

        ok = turn_off_screen(runner=fake_runner)
        self.assertTrue(ok)
        self.assertEqual(len(captured), 1)
        cmd, kwargs = captured[0]
        self.assertEqual(
            cmd,
            ["sudo", "sh", "-c", "sleep 0.3 && echo 1 > /sys/class/backlight/10-0045/bl_power"],
        )
        self.assertEqual(tuple(cmd), SCREEN_OFF_COMMAND)
        self.assertTrue(kwargs["check"])

    def test_turn_off_screen_returns_false_on_subprocess_error(self) -> None:
        def failing_runner(*_args: object, **_kwargs: object) -> None:
            raise subprocess.CalledProcessError(1, "sudo", stderr="permission denied")

        self.assertFalse(turn_off_screen(runner=failing_runner))

    def test_turn_off_screen_returns_false_on_os_error(self) -> None:
        def missing_sudo(*_args: object, **_kwargs: object) -> None:
            raise FileNotFoundError("sudo not found")

        self.assertFalse(turn_off_screen(runner=missing_sudo))
