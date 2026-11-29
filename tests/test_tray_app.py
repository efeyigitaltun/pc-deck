from __future__ import annotations

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from backend import tray_app


class TrayAppLoggingTests(unittest.TestCase):
    def test_service_url_uses_shared_local_ipv4_resolver(self) -> None:
        with patch.object(tray_app, "get_local_ipv4", return_value="192.168.1.40"):
            self.assertEqual(tray_app.service_url(), "http://192.168.1.40:8000")

    def test_tailscale_url_and_disconnected_status_are_clear(self) -> None:
        service_url = getattr(tray_app, "tailscale_service_url", None)
        status_text = getattr(tray_app, "tailscale_status_text", None)
        self.assertTrue(callable(service_url), "tailscale_service_url must be provided")
        self.assertTrue(callable(status_text), "tailscale_status_text must be provided")
        if not callable(service_url) or not callable(status_text):
            return
        with patch.object(tray_app, "get_tailscale_ip", return_value="100.100.10.8"):
            self.assertEqual(service_url(), "http://100.100.10.8:8000")
            self.assertEqual(status_text(), "Uzak Ağ (Tailscale): http://100.100.10.8:8000")

        with patch.object(tray_app, "get_tailscale_ip", return_value=None):
            self.assertIsNone(service_url())
            self.assertEqual(status_text(), "Uzak Ağ (Tailscale): Bağlı değil")

    def test_tray_menu_shows_tailscale_status_and_copy_action(self) -> None:
        with patch.object(tray_app, "get_tailscale_ip", return_value="100.100.10.8"):
            menu = tray_app._build_menu("http://192.168.1.40:8000", SimpleNamespace(should_exit=False))
            labels = [getattr(item, "text", "") for item in menu.items]

        self.assertIn("Uzak Ağ (Tailscale): http://100.100.10.8:8000", labels)
        self.assertIn("Tailscale Adresini Kopyala", labels)

    def test_uvicorn_config_binds_all_interfaces(self) -> None:
        config = tray_app.create_uvicorn_config()
        self.assertEqual(config.host, "0.0.0.0")
        self.assertEqual(config.port, 8000)

    def test_uvicorn_config_is_safe_when_standard_streams_are_none(self) -> None:
        redirected_streams = []
        with (
            patch.object(sys, "stdout", None),
            patch.object(sys, "stderr", None),
        ):
            tray_app.configure_standard_streams()
            redirected_streams.extend((sys.stdout, sys.stderr))
            try:
                self.assertIsNotNone(sys.stdout)
                self.assertIsNotNone(sys.stderr)

                config = tray_app.create_uvicorn_config()
                self.assertIsNone(config.log_config)
                config.configure_logging()
            finally:
                for stream in redirected_streams:
                    if stream is not None and not stream.closed:
                        stream.close()


if __name__ == "__main__":
    unittest.main()
