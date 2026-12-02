from __future__ import annotations

import sys
import unittest
from types import SimpleNamespace
from unittest.mock import Mock, patch

from backend import main, tray_app
from backend.device_registry import ConnectedDevice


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

    def test_tray_menu_renews_pairing_code_and_copies_it(self) -> None:
        with patch.object(tray_app, "list_display_targets", return_value=[]):
            menu = tray_app._build_menu("http://192.168.1.40:8000", SimpleNamespace(should_exit=False))
        renew_item = next(item for item in menu.items if item.text == "Kodu Yenile")
        icon = SimpleNamespace(update_menu=Mock(), notify=Mock())
        with (
            patch.object(tray_app, "regenerate_pairing_code", return_value="123456") as regenerate,
            patch.object(tray_app, "copy_to_windows_clipboard") as copy_code,
        ):
            renew_item._action(icon, renew_item)
        regenerate.assert_called_once_with()
        copy_code.assert_called_once_with("123456")
        icon.update_menu.assert_called_once_with()
        icon.notify.assert_called_once_with("Yeni eşleştirme kodu panoya kopyalandı.", "PC Kontrol Merkezi")

    def test_tray_menu_shows_tailscale_status_and_copy_action(self) -> None:
        with patch.object(tray_app, "get_tailscale_ip", return_value="100.100.10.8"):
            menu = tray_app._build_menu("http://192.168.1.40:8000", SimpleNamespace(should_exit=False))
            labels = [getattr(item, "text", "") for item in menu.items]

        self.assertIn("Uzak Ağ (Tailscale): http://100.100.10.8:8000", labels)
        self.assertIn("Tailscale Adresini Kopyala", labels)

    def test_tray_menu_exposes_usb_status_and_refresh_action(self) -> None:
        with patch.object(tray_app, "list_display_targets", return_value=[]):
            menu = tray_app._build_menu("http://192.168.1.40:8000", SimpleNamespace(should_exit=False))
        status_item = next(item for item in menu.items if item.text == tray_app.usb_bridge_manager.tray_status)
        refresh_item = next(item for item in menu.items if item.text == "USB Tünelini Yenile")
        icon = SimpleNamespace(notify=Mock())

        self.assertEqual(status_item.text, tray_app.usb_bridge_manager.tray_status)
        with patch.object(tray_app.usb_bridge_manager, "refresh") as refresh:
            refresh_item._action(icon, refresh_item)
        refresh.assert_called_once_with()
        icon.notify.assert_called_once_with("USB tüneli yenileniyor.", "PC Kontrol Merkezi")

    def test_usb_status_changes_refresh_the_tray_menu(self) -> None:
        icon = SimpleNamespace(update_menu=Mock())
        with patch.object(tray_app, "_active_tray_icon", icon):
            tray_app._refresh_usb_tray()
        icon.update_menu.assert_called_once_with()

    def test_tray_menu_exposes_email_send_and_settings_actions(self) -> None:
        icon = SimpleNamespace(notify=Mock())
        with (
            patch.object(tray_app, "list_display_targets", return_value=[]),
            patch.object(tray_app, "send_pairing_code_email_in_background") as send_email,
            patch.object(tray_app, "open_email_settings") as open_settings,
        ):
            menu = tray_app._build_menu("http://192.168.1.40:8000", SimpleNamespace(should_exit=False))
            send_item = next(item for item in menu.items if item.text == "Kodu E-postaya Gönder")
            settings_item = next(item for item in menu.items if item.text == "E-posta Ayarlarını Aç")
            send_item._action(icon, send_item)
            settings_item._action(icon, settings_item)

        send_email.assert_called_once_with(icon)
        open_settings.assert_called_once_with(icon, settings_item)

    def test_tray_email_send_uses_a_valid_active_code(self) -> None:
        icon = SimpleNamespace(update_menu=Mock(), notify=Mock())
        with (
            patch.object(tray_app.auth_manager, "ensure_pairing_code", return_value="123456") as ensure_code,
            patch.object(tray_app.email_notifier, "send_pairing_code") as send_email,
            patch.object(tray_app, "get_tailscale_ip", return_value="100.64.0.8"),
        ):
            tray_app._send_pairing_code_email(icon)

        ensure_code.assert_called_once_with()
        send_email.assert_called_once_with("123456", "100.64.0.8")
        icon.update_menu.assert_called_once_with()
        icon.notify.assert_called_once_with("Eşleştirme kodu e-postaya gönderildi.", "PC Kontrol Merkezi")

    def test_pairing_code_refresh_callback_updates_active_tray_menu(self) -> None:
        icon = SimpleNamespace(update_menu=Mock())
        with patch.object(tray_app, "_active_tray_icon", icon):
            tray_app.set_pairing_code_menu_refresh(tray_app._refresh_pairing_code_tray)
            try:
                main.refresh_pairing_code_menu()
            finally:
                tray_app.set_pairing_code_menu_refresh(None)

        icon.update_menu.assert_called_once_with()

    def test_tray_menu_lists_connected_device_names_and_addresses(self) -> None:
        with (
            patch.object(
                tray_app.active_device_registry,
                "snapshot",
                return_value=[ConnectedDevice("Redmi Note 9", "192.168.1.42")],
            ),
            patch.object(tray_app, "list_display_targets", return_value=[]),
        ):
            menu = tray_app._build_menu("http://192.168.1.40:8000", SimpleNamespace(should_exit=False))
            devices_item = next(item for item in menu.items if item.text == "Bağlı Cihazlar (1)")
            device_items = devices_item.submenu.items
        self.assertEqual(device_items[0].text, "Redmi Note 9 (192.168.1.42)")

    def test_device_registry_change_updates_tray_title_and_menu(self) -> None:
        icon = SimpleNamespace(title="", update_menu=Mock())
        with (
            patch.object(tray_app, "_active_tray_icon", icon),
            patch.object(
                tray_app.active_device_registry,
                "snapshot",
                return_value=[ConnectedDevice("Android · Chrome", "192.168.1.42")],
            ),
        ):
            tray_app._refresh_device_tray()
        self.assertEqual(icon.title, "PC Kontrol Merkezi · 1 bağlı cihaz")
        icon.update_menu.assert_called_once_with()

    def test_tray_menu_has_virtual_display_submenu(self) -> None:
        target = tray_app.DisplayTarget(
            target_id="virtual-target",
            name="Virtual Display",
            adapter_name="Virtual Adapter",
            device_path="",
            is_active=False,
            is_available=True,
            is_primary=False,
            is_virtual=True,
        )
        with (
            patch.object(tray_app, "list_display_targets", return_value=[target]),
            patch.object(tray_app.virtual_display_manager, "settings", return_value={
                "auto_manage_virtual_display": False,
                "virtual_display_target_id": target.target_id,
            }),
        ):
            menu = tray_app._build_menu("http://192.168.1.40:8000", SimpleNamespace(should_exit=False))

        virtual_item = next(item for item in menu.items if item.text == "3. Sanal Ekran")
        labels = [item.text for item in virtual_item.submenu.items]
        self.assertIn("Otomatik Aç/Kapa", labels)
        self.assertIn("Sanal Ekranı Şimdi Aç / Kapat", labels)
        self.assertIn("Hedef sanal ekran", labels)
        target_menu = next(item for item in virtual_item.submenu.items if item.text == "Hedef sanal ekran")
        self.assertTrue(any(item.text.startswith("Virtual Display") for item in target_menu.submenu.items))

    def test_tray_exit_immediately_shuts_down_virtual_display(self) -> None:
        server = SimpleNamespace(should_exit=False)
        with patch.object(tray_app, "list_display_targets", return_value=[]):
            menu = tray_app._build_menu("http://192.168.1.40:8000", server)
        exit_item = next(item for item in menu.items if item.text == "Çıkış")
        icon = SimpleNamespace(stop=Mock())
        with patch.object(tray_app.virtual_display_manager, "shutdown") as shutdown:
            exit_item._action(icon, exit_item)
        shutdown.assert_called_once_with()
        self.assertTrue(server.should_exit)
        icon.stop.assert_called_once_with()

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
