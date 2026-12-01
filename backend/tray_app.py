"""Windows system-tray entry point for the packaged desktop application."""

from __future__ import annotations

import ctypes
import logging
import os
import sys
import threading
import time
import webbrowser
from ctypes import wintypes
from typing import Any

import pystray
import uvicorn
from PIL import Image, ImageDraw

from backend.auth import auth_manager, regenerate_pairing_code
from backend.discovery import get_local_ipv4, get_tailscale_ip
from backend.email_notifier import (
    EmailDeliveryError,
    EmailNotConfigured,
    EmailRateLimited,
    EmailSettingsError,
    email_notifier,
    email_settings_store,
)
from backend.main import (
    active_device_registry,
    app,
    shutdown_virtual_display,
    virtual_display_manager,
)
from backend.virtual_display import DisplayTarget, list_display_targets

HOST = "0.0.0.0"
PORT = 8000
logger = logging.getLogger(__name__)
_active_tray_icon: pystray.Icon | None = None


def configure_standard_streams() -> None:
    """Replace missing console streams with writable null-device streams."""
    if sys.stdout is None:
        sys.stdout = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115
    if sys.stderr is None:
        sys.stderr = open(os.devnull, "w", encoding="utf-8")  # noqa: SIM115


def create_uvicorn_config() -> uvicorn.Config:
    """Create the console-free server config used by the tray launcher."""
    return uvicorn.Config(
        app,
        host=HOST,
        port=PORT,
        log_level="warning",
        access_log=False,
        log_config=None,
    )


def service_url() -> str:
    """Return the shared local IPv4 URL used by LAN discovery."""
    return f"http://{get_local_ipv4()}:{PORT}"


def tailscale_service_url() -> str | None:
    """Return the remote service URL when a Tailscale IPv4 address is active."""
    address = get_tailscale_ip()
    return f"http://{address}:{PORT}" if address else None


def tailscale_status_text(_: Any | None = None) -> str:
    """Build the tray's current Tailscale status label."""
    url = tailscale_service_url()
    return f"Uzak Ağ (Tailscale): {url or 'Bağlı değil'}"


def create_tray_image() -> Image.Image:
    """Create a small, dependency-free monitor icon for the notification area."""
    image = Image.new("RGBA", (64, 64), (16, 22, 34, 255))
    draw = ImageDraw.Draw(image)
    draw.rounded_rectangle((8, 9, 56, 43), radius=6, fill=(36, 48, 68, 255))
    draw.rounded_rectangle((13, 14, 51, 38), radius=3, fill=(12, 19, 30, 255))
    draw.line((32, 43, 32, 51), fill=(91, 192, 235, 255), width=4)
    draw.line((22, 52, 42, 52), fill=(91, 192, 235, 255), width=4)
    draw.ellipse((43, 30, 52, 39), fill=(74, 222, 128, 255))
    return image


def copy_to_windows_clipboard(text: str) -> None:
    """Copy Unicode text with the native Windows clipboard API."""
    if os.name != "nt":
        raise OSError("Windows clipboard is only available on Windows.")

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.GlobalAlloc.argtypes = (wintypes.UINT, ctypes.c_size_t)
    kernel32.GlobalAlloc.restype = ctypes.c_void_p
    kernel32.GlobalLock.argtypes = (ctypes.c_void_p,)
    kernel32.GlobalLock.restype = ctypes.c_void_p
    kernel32.GlobalUnlock.argtypes = (ctypes.c_void_p,)
    kernel32.GlobalUnlock.restype = wintypes.BOOL
    kernel32.GlobalFree.argtypes = (ctypes.c_void_p,)
    kernel32.GlobalFree.restype = ctypes.c_void_p
    user32.OpenClipboard.argtypes = (ctypes.c_void_p,)
    user32.OpenClipboard.restype = wintypes.BOOL
    user32.EmptyClipboard.argtypes = ()
    user32.EmptyClipboard.restype = wintypes.BOOL
    user32.SetClipboardData.argtypes = (wintypes.UINT, ctypes.c_void_p)
    user32.SetClipboardData.restype = ctypes.c_void_p
    user32.CloseClipboard.argtypes = ()
    user32.CloseClipboard.restype = wintypes.BOOL

    text_buffer = ctypes.create_unicode_buffer(text)
    memory = kernel32.GlobalAlloc(0x0002, ctypes.sizeof(text_buffer))
    if not memory:
        raise ctypes.WinError(ctypes.get_last_error())

    clipboard_open = False
    memory_transferred = False
    try:
        pointer = kernel32.GlobalLock(memory)
        if not pointer:
            raise ctypes.WinError(ctypes.get_last_error())
        ctypes.memmove(pointer, ctypes.addressof(text_buffer), ctypes.sizeof(text_buffer))
        kernel32.GlobalUnlock(memory)

        if not user32.OpenClipboard(None):
            raise ctypes.WinError(ctypes.get_last_error())
        clipboard_open = True
        if not user32.EmptyClipboard():
            raise ctypes.WinError(ctypes.get_last_error())
        if not user32.SetClipboardData(13, memory):
            raise ctypes.WinError(ctypes.get_last_error())
        memory_transferred = True
    finally:
        if clipboard_open:
            user32.CloseClipboard()
        if not memory_transferred:
            kernel32.GlobalFree(memory)


def _virtual_display_auto_checked(_: Any) -> bool:
    try:
        return virtual_display_manager.settings()["auto_manage_virtual_display"]
    except Exception:
        logger.exception("Sanal ekran otomatik yönetim ayarı okunamadı")
        return False


def _virtual_display_is_active(_: Any | None = None) -> bool:
    try:
        return bool(virtual_display_manager.status()["active"])
    except Exception:
        logger.exception("Sanal ekran durumu okunamadı")
        return False


def _virtual_display_has_target(_: Any | None = None) -> bool:
    try:
        return bool(virtual_display_manager.settings()["virtual_display_target_id"])
    except Exception:
        logger.exception("Sanal ekran hedef kimliği okunamadı")
        return False


def _virtual_display_target_checked(target_id: str):
    def checked(_: Any) -> bool:
        try:
            return virtual_display_manager.settings()["virtual_display_target_id"] == target_id
        except Exception:
            logger.exception("Sanal ekran hedefi okunamadı")
            return False
    return checked


def _virtual_display_target_item(target: DisplayTarget) -> pystray.MenuItem:
    label = target.name
    if target.adapter_name:
        label = f"{label} · {target.adapter_name}"

    def select_target(icon: pystray.Icon, _: pystray.MenuItem) -> None:
        try:
            virtual_display_manager.update_settings(virtual_display_target_id=target.target_id)
        except Exception as exc:
            logger.exception("Sanal ekran hedefi kaydedilemedi")
            icon.notify(str(exc), "PC Kontrol Merkezi")
            return
        icon.notify(f"Sanal ekran hedefi seçildi: {target.name}", "PC Kontrol Merkezi")

    return pystray.MenuItem(
        label,
        select_target,
        checked=_virtual_display_target_checked(target.target_id),
        radio=True,
    )


def _build_virtual_display_menu() -> pystray.Menu:
    try:
        settings = virtual_display_manager.settings()
        targets = list_display_targets()
        selected_id = settings["virtual_display_target_id"]
        candidates = [target for target in targets if target.is_virtual or target.target_id == selected_id]
    except Exception:
        logger.exception("Sanal ekran menüsü hazırlanamadı")
        candidates = []

    def toggle_auto_manage(icon: pystray.Icon, _: pystray.MenuItem) -> None:
        try:
            current = virtual_display_manager.settings()["auto_manage_virtual_display"]
            virtual_display_manager.update_settings(auto_manage_virtual_display=not current)
        except Exception:
            logger.exception("Sanal ekran otomatik yönetimi değiştirilemedi")
            icon.notify("Sanal ekran ayarı kaydedilemedi.", "PC Kontrol Merkezi")

    def toggle_now(icon: pystray.Icon, _: pystray.MenuItem) -> None:
        try:
            result = virtual_display_manager.toggle_selected()
        except Exception:
            logger.exception("Sanal ekran elle değiştirilemedi")
            icon.notify("Sanal ekran işlemi tamamlanamadı.", "PC Kontrol Merkezi")
            return
        icon.notify(result.message, "PC Kontrol Merkezi")

    target_items: list[pystray.MenuItem] = (
        [_virtual_display_target_item(target) for target in candidates]
        if candidates
        else [pystray.MenuItem("Sanal ekran bulunamadı", None, enabled=False)]
    )
    return pystray.Menu(
        pystray.MenuItem(
            "Otomatik Aç/Kapa",
            toggle_auto_manage,
            checked=_virtual_display_auto_checked,
        ),
        pystray.MenuItem(
            "Sanal Ekranı Şimdi Aç / Kapat",
            toggle_now,
            checked=_virtual_display_is_active,
            enabled=_virtual_display_has_target,
        ),
        pystray.MenuItem("Hedef sanal ekran", pystray.Menu(*target_items)),
    )


def _send_pairing_code_email(icon: pystray.Icon) -> None:
    pairing_code = auth_manager.pairing_code
    if pairing_code is None:
        icon.notify("Bu oturumun eşleştirme kodu kullanıldı. Önce kodu yenileyin.", "PC Kontrol Merkezi")
        return
    try:
        email_notifier.send_pairing_code(pairing_code, get_tailscale_ip())
    except EmailRateLimited as exc:
        icon.notify(f"E-posta için {exc.retry_after} saniye bekleyin.", "PC Kontrol Merkezi")
    except EmailNotConfigured:
        icon.notify("SMTP ayarlarını yapılandırmak için E-posta Ayarlarını Aç'ı seçin.", "PC Kontrol Merkezi")
    except EmailDeliveryError:
        icon.notify("E-posta gönderilemedi. SMTP ayarlarını kontrol edin.", "PC Kontrol Merkezi")
    except (OSError, RuntimeError, ValueError, TypeError):
        logger.warning("Eşleştirme e-postası gönderimi beklenmeyen bir nedenle başarısız oldu.")
        icon.notify("E-posta gönderimi tamamlanamadı.", "PC Kontrol Merkezi")
    else:
        icon.notify("Eşleştirme kodu e-postaya gönderildi.", "PC Kontrol Merkezi")


def send_pairing_code_email_in_background(icon: pystray.Icon) -> None:
    threading.Thread(
        target=_send_pairing_code_email,
        args=(icon,),
        name="pc-deck-email-notifier",
        daemon=True,
    ).start()


def open_email_settings(icon: pystray.Icon, _: pystray.MenuItem | None = None) -> None:
    try:
        settings_path = email_settings_store.ensure_file()
        if os.name == "nt":
            startfile = getattr(os, "startfile", None)
            if not callable(startfile):
                raise OSError("Default JSON editor is unavailable.")
            startfile(str(settings_path))
        else:
            webbrowser.open(settings_path.resolve().as_uri())
    except (EmailSettingsError, OSError, webbrowser.Error):
        logger.warning("E-posta ayar dosyası açılamadı.")
        icon.notify("E-posta ayar dosyası açılamadı.", "PC Kontrol Merkezi")
        return
    icon.notify("E-posta ayarlarını düzenleyip kaydedin.", "PC Kontrol Merkezi")


def _connected_device_menu_items() -> list[pystray.MenuItem]:
    devices = active_device_registry.snapshot()
    if not devices:
        return [pystray.MenuItem("Bağlı cihaz yok", None, enabled=False)]
    return [
        pystray.MenuItem(f"{device.name} ({device.address})", None, enabled=False)
        for device in devices
    ]


def _refresh_device_tray() -> None:
    icon = _active_tray_icon
    if icon is None:
        return
    device_count = len(active_device_registry.snapshot())
    icon.title = f"PC Kontrol Merkezi · {device_count} bağlı cihaz"
    try:
        icon.update_menu()
    except Exception:
        logger.exception("Bağlı cihaz değişikliği tepsi menüsüne uygulanamadı")


def _build_menu(url: str, server: uvicorn.Server) -> pystray.Menu:
    def status_text(_: Any) -> str:
        code = auth_manager.pairing_code or "kullanıldı"
        return f"{url} | Eşleştirme kodu: {code}"

    def open_browser(_: pystray.Icon, __: pystray.MenuItem) -> None:
        webbrowser.open(url)

    def copy_tailscale_address(icon: pystray.Icon, _: pystray.MenuItem) -> None:
        target = tailscale_service_url()
        if target is None:
            icon.notify("Tailscale bağlı değil.", "PC Kontrol Merkezi")
            return
        try:
            copy_to_windows_clipboard(target)
        except OSError:
            logger.exception("Tailscale adresi panoya kopyalanamadı")
            icon.notify("Tailscale adresi panoya kopyalanamadı.", "PC Kontrol Merkezi")
            return
        icon.notify("Tailscale adresi panoya kopyalandı.", "PC Kontrol Merkezi")

    def renew_pairing_code(icon: pystray.Icon, _: pystray.MenuItem) -> None:
        code = regenerate_pairing_code()
        try:
            copy_to_windows_clipboard(code)
        except OSError:
            logger.exception("Yeni eşleştirme kodu panoya kopyalanamadı")
            icon.notify(f"Yeni eşleştirme kodu: {code}", "PC Kontrol Merkezi")
        else:
            icon.notify("Yeni eşleştirme kodu panoya kopyalandı.", "PC Kontrol Merkezi")
        icon.update_menu()

    def copy_pairing_code(icon: pystray.Icon, _: pystray.MenuItem) -> None:
        code = auth_manager.pairing_code
        if code is None:
            icon.notify("Bu oturumun eşleştirme kodu kullanıldı.", "PC Kontrol Merkezi")
            return
        try:
            copy_to_windows_clipboard(code)
        except OSError:
            logger.exception("Eşleştirme kodu panoya kopyalanamadı")
            icon.notify("Eşleştirme kodu panoya kopyalanamadı.", "PC Kontrol Merkezi")
            return
        icon.notify("Eşleştirme kodu panoya kopyalandı.", "PC Kontrol Merkezi")

    def exit_application(icon: pystray.Icon, _: pystray.MenuItem) -> None:
        try:
            shutdown_virtual_display()
        except Exception:
            logger.exception("Sanal ekran uygulama çıkışında kapatılamadı")
        finally:
            server.should_exit = True
            icon.stop()

    return pystray.Menu(
        pystray.MenuItem(status_text, lambda *_: None, enabled=False),
        pystray.MenuItem("Kodu Yenile", renew_pairing_code),
        pystray.MenuItem(tailscale_status_text, lambda *_: None, enabled=False),
        pystray.MenuItem(
            lambda _: f"Bağlı Cihazlar ({len(active_device_registry.snapshot())})",
            pystray.Menu(lambda: _connected_device_menu_items()),
        ),
        pystray.MenuItem("3. Sanal Ekran", _build_virtual_display_menu()),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Kodu E-postaya Gönder", lambda icon, _: send_pairing_code_email_in_background(icon)),
        pystray.MenuItem("E-posta Ayarlarını Aç", open_email_settings),
        pystray.Menu.SEPARATOR,
        pystray.MenuItem("Tarayıcıda Aç", open_browser),
        pystray.MenuItem(
            "Eşleştirme Kodunu Kopyala",
            copy_pairing_code,
            enabled=lambda _: auth_manager.pairing_code is not None,
        ),
        pystray.MenuItem(
            "Tailscale Adresini Kopyala",
            copy_tailscale_address,
            enabled=lambda _: tailscale_service_url() is not None,
        ),
        pystray.MenuItem("Çıkış", exit_application),
    )


def _wait_for_server(server: uvicorn.Server, thread: threading.Thread, timeout: float = 15.0) -> bool:
    deadline = time.monotonic() + timeout
    while thread.is_alive() and not server.started and time.monotonic() < deadline:
        time.sleep(0.05)
    return server.started


def run_tray_app() -> None:
    url = service_url()
    server = uvicorn.Server(create_uvicorn_config())
    server_thread = threading.Thread(
        target=server.run,
        name="pc-deck-uvicorn",
        daemon=True,
    )
    server_thread.start()
    if not _wait_for_server(server, server_thread):
        server.should_exit = True
        server_thread.join(timeout=5.0)
        raise RuntimeError("PC Kontrol Merkezi sunucusu başlatılamadı.")

    icon = pystray.Icon(
        "pc-deck",
        create_tray_image(),
        "PC Kontrol Merkezi",
        menu=_build_menu(url, server),
    )
    global _active_tray_icon
    _active_tray_icon = icon
    active_device_registry.set_change_callback(_refresh_device_tray)
    _refresh_device_tray()
    try:
        icon.run()
    finally:
        active_device_registry.set_change_callback(None)
        _active_tray_icon = None
        try:
            shutdown_virtual_display()
        except Exception:
            logger.exception("Sanal ekran uygulama kapanırken kapatılamadı")
        server.should_exit = True
        server_thread.join(timeout=15.0)
        if server_thread.is_alive():
            server.force_exit = True
            server_thread.join(timeout=3.0)


def main() -> None:
    configure_standard_streams()
    logging.basicConfig(level=logging.WARNING)
    try:
        run_tray_app()
    except Exception as exc:
        logger.exception("PC Kontrol Merkezi tepsi uygulaması başlatılamadı")
        if os.name == "nt":
            message_box = ctypes.windll.user32.MessageBoxW
            message_box.argtypes = (
                wintypes.HWND,
                wintypes.LPCWSTR,
                wintypes.LPCWSTR,
                wintypes.UINT,
            )
            message_box.restype = ctypes.c_int
            message_box(None, str(exc), "PC Kontrol Merkezi", 0x10)


if __name__ == "__main__":
    main()
