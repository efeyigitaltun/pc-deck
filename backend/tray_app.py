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

from backend.auth import auth_manager
from backend.discovery import get_local_ipv4, get_tailscale_ip
from backend.main import app

HOST = "0.0.0.0"
PORT = 8000
logger = logging.getLogger(__name__)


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
        server.should_exit = True
        icon.stop()

    return pystray.Menu(
        pystray.MenuItem(status_text, lambda *_: None, enabled=False),
        pystray.MenuItem(tailscale_status_text, lambda *_: None, enabled=False),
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
    try:
        icon.run()
    finally:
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
