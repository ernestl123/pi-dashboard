"""UI preview test that mocks hardware/Google OAuth and displays the dashboard."""

from __future__ import annotations

import os
import sys
import types
import unittest
from unittest.mock import patch

from pi_dashboard.test_ui import (
    build_mock_config,
    build_mock_store,
    has_gui_runtime,
    render_terminal_preview,
)


def _make_fake_ctk_module() -> types.ModuleType:
    """Create a minimal in-memory CustomTkinter stub for headless widget testing."""
    mod = types.ModuleType("customtkinter")

    class _FakeWidget:
        def __init__(self, master: object = None, **kwargs: object) -> None:
            self.master = master
            self.props: dict[str, object] = dict(kwargs)
            self.children: list[_FakeWidget] = []
            if isinstance(master, _FakeWidget):
                master.children.append(self)

        def configure(self, **kwargs: object) -> None:
            self.props.update(kwargs)

        def grid(self, **_kwargs: object) -> None:
            return

        def grid_columnconfigure(self, *_args: object, **_kwargs: object) -> None:
            return

        def grid_rowconfigure(self, *_args: object, **_kwargs: object) -> None:
            return

        def grid_propagate(self, *_args: object) -> None:
            return

        def winfo_children(self) -> list[_FakeWidget]:
            return list(self.children)

        def destroy(self) -> None:
            self.children.clear()

    class _FakeCTk(_FakeWidget):
        def __init__(self) -> None:
            super().__init__(master=None)
            self.destroyed = False
            self.after_calls: list[tuple[int, object]] = []
            self.protocols: dict[str, object] = {}

        def title(self, value: str) -> None:
            self.props["title"] = value

        def geometry(self, value: str) -> None:
            self.props["geometry"] = value

        def minsize(self, w: int, h: int) -> None:
            self.props["minsize"] = (w, h)

        def attributes(self, *_args: object) -> None:
            return

        def bind(self, *_args: object) -> None:
            return

        def protocol(self, name: str, fn: object) -> None:
            self.protocols[name] = fn

        def after(self, delay_ms: int, fn: object) -> str:
            self.after_calls.append((delay_ms, fn))
            return f"after-{len(self.after_calls)}"

        def after_cancel(self, _after_id: str) -> None:
            return

        def destroy(self) -> None:
            self.destroyed = True

    class _FakeFont:
        def __init__(self, **kwargs: object) -> None:
            self.kwargs = kwargs

    mod.CTk = _FakeCTk
    mod.CTkBaseClass = _FakeWidget
    mod.CTkFrame = _FakeWidget
    mod.CTkScrollableFrame = _FakeWidget
    mod.CTkLabel = _FakeWidget
    mod.CTkButton = _FakeWidget
    mod.CTkFont = _FakeFont
    mod.set_appearance_mode = lambda _mode: None
    mod.set_default_color_theme = lambda _theme: None
    return mod


class UIPreviewTests(unittest.TestCase):
    """Display the mocked dashboard UI and assert rendered climate & calendar state."""

    def test_displays_mocked_dashboard_ui(self) -> None:
        config = build_mock_config()
        store = build_mock_store(config)

        if has_gui_runtime():
            from pi_dashboard.main import _configure_tcl_tk_env
            from pi_dashboard.ui.app import DashboardApp

            _configure_tcl_tk_env()
            hold_seconds = float(os.environ.get("PI_DASHBOARD_UI_HOLD_SECONDS", "2.5"))
            app = DashboardApp(
                config=config,
                store=store,
                auto_close_ms=max(500, int(hold_seconds * 1000)),
            )
            assertions: dict[str, str] = {}

            def _verify_live_widgets() -> None:
                assertions["temp_c"] = str(app._climate_panel._temp_label.cget("text"))
                assertions["humidity"] = str(app._climate_panel._humidity_label.cget("text"))
                assertions["next_title"] = str(app._calendar_panel._highlight_title.cget("text"))
                app._climate_panel._toggle_unit()
                assertions["temp_f"] = str(app._climate_panel._temp_label.cget("text"))

            app.after(300, _verify_live_widgets)
            store.start()
            try:
                app.mainloop()
            finally:
                store.stop()

            self.assertTrue(assertions["temp_c"].endswith("°C"))
            self.assertTrue(assertions["temp_f"].endswith("°F"))
            self.assertTrue(assertions["humidity"].endswith("%"))
            self.assertEqual(assertions["next_title"], "Recycling Pickup")
            return

        fake_ctk = _make_fake_ctk_module()
        with patch.dict(sys.modules, {"customtkinter": fake_ctk}):
            sys.modules.pop("pi_dashboard.ui.app", None)
            sys.modules.pop("pi_dashboard.ui.header", None)
            sys.modules.pop("pi_dashboard.ui.climate_panel", None)
            sys.modules.pop("pi_dashboard.ui.calendar_panel", None)

            from pi_dashboard.ui.app import DashboardApp

            app = DashboardApp(config=config, store=store, auto_close_ms=1000)
            try:
                self.assertEqual(app.props["geometry"], "800x480")
                self.assertTrue(str(app._climate_panel._temp_label.props["text"]).endswith("°C"))
                self.assertTrue(str(app._climate_panel._humidity_label.props["text"]).endswith("%"))
                self.assertEqual(
                    app._calendar_panel._highlight_title.props["text"],
                    "Recycling Pickup",
                )

                app._climate_panel._toggle_unit()
                self.assertTrue(str(app._climate_panel._temp_label.props["text"]).endswith("°F"))

                self.assertEqual(app._header._screen_off_btn.props["text"], "Screen Off")
                with patch("pi_dashboard.ui.app.turn_off_screen") as mock_off:
                    app._header._screen_off_btn.props["command"]()
                    # Wait briefly for daemon thread invocation
                    for _ in range(20):
                        if mock_off.called:
                            break
                        import time

                        time.sleep(0.01)
                    mock_off.assert_called_once()

                print()
                preview = render_terminal_preview(store.snapshot(), config)
                self.assertIn("INDOOR CLIMATE", preview)
                self.assertIn("Recycling Pickup", preview)
                self.assertIn("Screen Off", preview)
            finally:
                app._on_close()
                self.assertTrue(app.destroyed)
