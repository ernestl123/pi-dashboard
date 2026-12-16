"""Backlight power control for the Official 7-inch Raspberry Pi touchscreen."""

from __future__ import annotations

import logging
import subprocess
from collections.abc import Callable
from typing import Any

logger = logging.getLogger(__name__)

SCREEN_OFF_COMMAND: tuple[str, ...] = (
    "sudo",
    "sh",
    "-c",
    "sleep 0.3 && echo 1 > /sys/class/backlight/10-0045/bl_power",
)


def turn_off_screen(
    runner: Callable[..., Any] = subprocess.run,
) -> bool:
    """Turn off the display backlight via the sysfs bl_power command.

    Returns True if the command succeeded, False otherwise.
    """
    try:
        runner(
            list(SCREEN_OFF_COMMAND),
            check=True,
            capture_output=True,
            text=True,
            timeout=5,
        )
        return True
    except (OSError, subprocess.SubprocessError) as exc:
        logger.warning("Failed to turn off screen: %s", exc)
        return False
