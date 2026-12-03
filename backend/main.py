"""FastAPI application for the PC Kontrol Merkezi connection foundation."""

from __future__ import annotations

import asyncio
import atexit
import ipaddress
import json
import logging
import socket
import time
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager, suppress
from datetime import UTC, datetime
from typing import Any, Protocol

from fastapi import (
    FastAPI,
    Header,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
)
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from .auth import PairingRateLimited, auth_manager
from .deck_config import DeckConfigError, DeckConfigStore
from .desktop_services import (
    DesktopError,
    DesktopService,
    SmartProfileStore,
    validate_audio,
    validate_clipboard,
)
from .device_batteries import BatteryService
from .device_registry import ActiveDeviceRegistry
from .discovery import DiscoveryService, get_tailscale_ip
from .display_brightness import BrightnessService
from .email_notifier import (
    EmailDeliveryError,
    EmailNotConfigured,
    EmailRateLimited,
    EmailSettingsError,
    email_notifier,
)
from .input_control import InputControlError, InputController
from .paths import resource_path
from .screen_stream import (
    PROFILES,
    FrameChangeTracker,
    LatestFrameSlot,
    MonitorUnavailableError,
    ScreenCapture,
    ScreenFrame,
    ScreenStreamError,
)
from .system_control import SystemControlError, SystemController
from .timer_manager import TimerManager, TimerOperationError
from .usb_bridge import UsbBridgeManager
from .virtual_display import (
    DisplayOperationResult,
    VirtualDisplayLifecycle,
    VirtualDisplaySettingsError,
)
from .widget_services import WidgetServices
from .windows_desktop import WindowsDesktop

FRONTEND_DIR = resource_path("frontend")
WS_SUBPROTOCOL = "pc-control.v1"
SCREEN_WS_SUBPROTOCOL = "pc-screen.v1"
MAX_CONTROL_MESSAGE_LENGTH = 32_768
MAX_SCREEN_CONFIG_LENGTH = 2_048
SCREEN_ACK_TIMEOUT = 5.0
VIRTUAL_MONITOR_ENUMERATION_TIMEOUT = 3.0
VIRTUAL_MONITOR_POLL_INTERVAL = 0.25
active_websockets: dict[WebSocket, str] = {}
active_screen_websockets: dict[WebSocket, str] = {}
logger = logging.getLogger(__name__)
_pairing_code_menu_refresh: Callable[[], None] | None = None


def set_pairing_code_menu_refresh(callback: Callable[[], None] | None) -> None:
    global _pairing_code_menu_refresh
    _pairing_code_menu_refresh = callback


def refresh_pairing_code_menu() -> None:
    callback = _pairing_code_menu_refresh
    if callback is None:
        return
    try:
        callback()
    except Exception:
        logger.exception("Eşleştirme kodu değişikliği tepsi menüsüne uygulanamadı")


system_controller = SystemController()
deck_config_store = DeckConfigStore()
desktop_service = DesktopService(WindowsDesktop())
smart_profile_store = SmartProfileStore()
screen_capture = ScreenCapture()
virtual_display_manager = VirtualDisplayLifecycle()
usb_bridge_manager = UsbBridgeManager(port=8000)
active_device_registry = ActiveDeviceRegistry()
input_controller_factory = InputController

def shutdown_virtual_display() -> None:
    virtual_display_manager.shutdown()


atexit.register(shutdown_virtual_display)
_INPUT_EVENT_TYPES = frozenset({
    "mouse_move", "mouse_button", "mouse_scroll", "key_text", "key_special",
    "window_action", "screen_click",
})
_HIGH_VOLUME_INPUT_TYPES = frozenset({"mouse_move", "mouse_scroll"})
_MOUSE_MOVE_LOG_INTERVAL_SECONDS = 1.0
_last_mouse_move_log_at: float | None = None
_suppressed_mouse_move_logs = 0
_INPUT_ALLOWED_FIELDS = {
    "mouse_move": frozenset({"type", "dx", "dy", "request_id"}),
    "mouse_button": frozenset({"type", "button", "action", "request_id"}),
    "mouse_scroll": frozenset({"type", "dx", "dy", "request_id"}),
    "key_text": frozenset({"type", "text", "request_id"}),
    "key_special": frozenset({"type", "key", "request_id"}),
    "window_action": frozenset({"type", "action", "request_id"}),
    "screen_click": frozenset({
        "type", "monitor_id", "x_ratio", "y_ratio", "button", "request_id",
    }),
}


async def broadcast_timer_state(message: dict[str, object]) -> None:
    for websocket in list(active_websockets):
        try:
            await websocket.send_json(message)
        except (WebSocketDisconnect, RuntimeError, OSError):
            logger.debug("Dropping a closed WebSocket during timer broadcast", exc_info=True)
            active_websockets.pop(websocket, None)


timer_manager = TimerManager(system_controller, broadcast=broadcast_timer_state)
discovery_service = DiscoveryService()


class PairRequest(BaseModel):
    code: str
    device_name: str | None = None


class DeckSaveRequest(BaseModel):
    buttons: list[dict[str, Any]]
    pages: list[dict[str, Any]] | None = None


class AudioUpdateRequest(BaseModel):
    volume: Any = None
    muted: Any = None


class ClipboardWriteRequest(BaseModel):
    text: Any


class SmartProfilesRequest(BaseModel):
    enabled: Any
    rules: Any


class VirtualDisplayToggleRequest(BaseModel):
    enabled: bool


class EmailSettingsUpdateRequest(BaseModel):
    smtp_enabled: bool
    smtp_host: str
    smtp_port: int
    smtp_username: str
    smtp_app_password: str = ""
    recipient_email: str = ""


def get_local_ips() -> list[str]:
    """Return available non-loopback IPv4 addresses without sending traffic."""
    addresses: set[str] = set()
    try:
        for result in socket.getaddrinfo(socket.gethostname(), None, socket.AF_INET):
            address = result[4][0]
            if isinstance(address, str):
                addresses.add(address)
    except OSError:
        pass

    # A UDP connect only asks Windows which local interface it would use.
    probe = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        probe.connect(("192.0.2.1", 80))
        addresses.add(probe.getsockname()[0])
    except OSError:
        pass
    finally:
        probe.close()

    return sorted(
        address
        for address in addresses
        if not ipaddress.ip_address(address).is_loopback
        and not ipaddress.ip_address(address).is_unspecified
    )


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    await timer_manager.restore()
    usb_bridge_manager.start()
    try:
        try:
            discovery_service.start()
        except OSError:
            logger.warning("LAN keşif servisi başlatılamadı; HTTP sunucusu çalışmaya devam edecek.", exc_info=True)
        print("\n=== PC Kontrol Merkezi ===")
        print(f"Tek kullanımlık eşleştirme kodu: {auth_manager.pairing_code}")
        local_ips = get_local_ips()
        if local_ips:
            print("Yerel ağ adresleri (telefon aynı Wi-Fi ağında olmalı):")
            for address in local_ips:
                print(f"  http://{address}:8000")
        else:
            print("Yerel IP adresi bulunamadı; bu bilgisayarda http://localhost:8000 kullanın.")
        print("Sunucuyu yalnızca güvendiğiniz yerel ağlarda kullanın.\n")
        yield
    finally:
        try:
            await asyncio.to_thread(shutdown_virtual_display)
        finally:
            try:
                await asyncio.to_thread(usb_bridge_manager.stop)
            finally:
                try:
                    discovery_service.stop()
                finally:
                    await timer_manager.close()


app = FastAPI(
    title="PC Kontrol Merkezi",
    docs_url=None,
    redoc_url=None,
    openapi_url=None,
    lifespan=lifespan,
)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost", "https://localhost", "capacitor://localhost", "ionic://localhost"],
    allow_origin_regex=(
        r"^https?://(?:localhost|127(?:\.\d{1,3}){3}|10(?:\.\d{1,3}){3}|"
        r"192\.168(?:\.\d{1,3}){2}|172\.(?:1[6-9]|2\d|3[01])(?:\.\d{1,3}){2}|"
        r"100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])(?:\.\d{1,3}){2}|"
        r"(?:[A-Za-z0-9](?:[A-Za-z0-9-]{0,61}[A-Za-z0-9])?\.)*ts\.net)(?::\d+)?$"
    ),
    allow_methods=["GET", "POST", "PUT", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


def _terminal_control_log(
    level: str,
    message_type: object,
    action: object,
    request_id: object,
    detail: object | None = None,
) -> None:
    type_label = message_type[:40] if isinstance(message_type, str) else type(message_type).__name__
    action_label = (
        action
        if isinstance(action, str) and action in SystemController.ALLOWED_ACTIONS
        else "<invalid>" if action is not None else "-"
    )
    request_label = request_id[:64] if isinstance(request_id, str) else "-"
    parts = [
        f"[WS CONTROL] {level}",
        f"type={type_label!r}",
        f"action={action_label!r}",
        f"request_id={request_label!r}",
    ]
    if detail is not None:
        parts.append(f"detail={str(detail)[:300]!r}")
    print(" ".join(parts), flush=True)


def _log_mouse_move_sample(message: dict[str, Any], request_id: str | None) -> None:
    global _last_mouse_move_log_at, _suppressed_mouse_move_logs
    now = time.monotonic()
    if (
        _last_mouse_move_log_at is not None
        and now - _last_mouse_move_log_at < _MOUSE_MOVE_LOG_INTERVAL_SECONDS
    ):
        _suppressed_mouse_move_logs += 1
        return
    detail = f"dx={message.get('dx')!r}, dy={message.get('dy')!r}"
    if _suppressed_mouse_move_logs:
        detail += f", suppressed={_suppressed_mouse_move_logs} similar events"
    _terminal_control_log("IN", "mouse_move", None, request_id, detail)
    _last_mouse_move_log_at = now
    _suppressed_mouse_move_logs = 0


def bearer_token(authorization: str | None) -> str | None:
    if not authorization:
        return None
    scheme, separator, token = authorization.partition(" ")
    if not separator or scheme.lower() != "bearer" or not token.strip():
        return None
    return token.strip()


@app.get("/api/auth/email-status")
async def get_email_status() -> dict[str, Any]:
    return email_notifier.status()


def _require_email_settings_session(authorization: str | None) -> None:
    if not auth_manager.is_valid(bearer_token(authorization)):
        raise HTTPException(status_code=401, detail="Geçersiz veya kaldırılmış cihaz yetkisi.")


def _email_settings_response(settings: dict[str, Any]) -> dict[str, Any]:
    return {
        "smtp_enabled": settings["smtp_enabled"],
        "smtp_host": settings["smtp_host"],
        "smtp_port": settings["smtp_port"],
        "smtp_username": settings["smtp_username"],
        "recipient_email": settings["recipient_email"],
        "has_password": bool(settings["smtp_app_password"]),
    }


@app.get("/api/settings/email")
async def get_email_settings(
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _require_email_settings_session(authorization)
    try:
        settings = email_notifier.settings_store.load()
    except EmailSettingsError as exc:
        logger.warning("E-posta ayarları okunamadı: %s", exc)
        raise HTTPException(status_code=500, detail="E-posta ayarları okunamadı.") from exc
    return _email_settings_response(settings)


@app.put("/api/settings/email")
async def save_email_settings(
    request: Request,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _require_email_settings_session(authorization)
    try:
        payload = EmailSettingsUpdateRequest(**await request.json())
    except (TypeError, ValueError) as exc:
        raise HTTPException(status_code=422, detail="E-posta ayarları geçersiz.") from exc

    store = email_notifier.settings_store
    try:
        existing = store.load()
    except EmailSettingsError as exc:
        logger.warning("Mevcut e-posta ayarları okunamadı: %s", exc)
        raise HTTPException(status_code=500, detail="Mevcut e-posta ayarları okunamadı.") from exc

    settings = {
        "smtp_enabled": payload.smtp_enabled,
        "smtp_host": payload.smtp_host,
        "smtp_port": payload.smtp_port,
        "smtp_username": payload.smtp_username,
        "smtp_app_password": payload.smtp_app_password.strip() or existing["smtp_app_password"],
        "recipient_email": payload.recipient_email,
    }
    try:
        saved = store.save(settings)
    except EmailSettingsError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    return _email_settings_response(saved)


@app.post("/api/settings/email/test")
async def send_email_settings_test(
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    _require_email_settings_session(authorization)
    try:
        recipient_masked = await asyncio.to_thread(email_notifier.send_test_email)
    except EmailNotConfigured as exc:
        raise HTTPException(status_code=503, detail="Önce e-posta ayarlarını tamamlayın.") from exc
    except EmailDeliveryError as exc:
        raise HTTPException(status_code=502, detail=str(exc)) from exc
    return {"sent": True, "recipient_masked": recipient_masked}


@app.post("/api/auth/send-code-email")
async def send_pairing_code_email() -> dict[str, Any]:
    pairing_code = auth_manager.ensure_pairing_code()
    refresh_pairing_code_menu()
    try:
        cooldown = await asyncio.to_thread(
            email_notifier.send_pairing_code,
            pairing_code,
            get_tailscale_ip(),
            sent_at=datetime.now(UTC),
        )
    except EmailRateLimited as exc:
        raise HTTPException(
            status_code=429,
            detail="E-posta yeniden gönderilmeden önce bekleyin.",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc
    except EmailNotConfigured as exc:
        raise HTTPException(
            status_code=503,
            detail="E-posta gönderimi yapılandırılmamış.",
        ) from exc
    except EmailDeliveryError as exc:
        raise HTTPException(
            status_code=502,
            detail="E-posta gönderilemedi. SMTP ayarlarını kontrol edin.",
        ) from exc
    return {"sent": True, "cooldown_seconds": cooldown}


@app.get("/api/session")
async def validate_session(authorization: str | None = Header(default=None)) -> dict[str, bool]:
    if not auth_manager.is_valid(bearer_token(authorization)):
        raise HTTPException(status_code=401, detail="Geçersiz veya kaldırılmış cihaz yetkisi.")
    return {"valid": True}


@app.get("/api/monitors")
async def list_monitors(authorization: str | None = Header(default=None)) -> list[Any]:
    if not auth_manager.is_valid(bearer_token(authorization)):
        raise HTTPException(status_code=401, detail="Geçersiz veya kaldırılmış cihaz yetkisi.")
    try:
        result = await asyncio.to_thread(virtual_display_manager.prepare_for_screen)
        if result is not None and not result.success:
            logger.warning("Sanal ekran otomatik açılamadı: %s", result.message)
    except VirtualDisplaySettingsError:
        logger.warning("Sanal ekran ayarları okunamadı; mevcut monitör listesi kullanılacak.", exc_info=True)
    except Exception:
        logger.exception("Sanal ekran hazırlığı başarısız; mevcut monitör listesi kullanılacak.")
    try:
        return await asyncio.to_thread(screen_capture.list_monitors)
    except ScreenStreamError as exc:
        logger.exception("Aktif monitörler okunamadı")
        raise HTTPException(status_code=503, detail=str(exc)) from exc


@app.post("/api/pair")
async def pair_device(payload: PairRequest, request: Request) -> dict[str, str]:
    client_key = request.client.host if request.client else "unknown"
    try:
        token = auth_manager.pair(payload.code, client_key)
    except PairingRateLimited as exc:
        raise HTTPException(
            status_code=429,
            detail="Çok fazla hatalı kod denemesi. Bir süre sonra tekrar deneyin.",
            headers={"Retry-After": str(exc.retry_after)},
        ) from exc

    if token is None:
        raise HTTPException(
            status_code=401,
            detail=(
                "Kod geçersiz veya daha önce kullanılmış. "
                "Yeni kodu PC'den görebilir veya e-posta ile isteyebilirsiniz."
            ),
        )
    active_device_registry.set_identity(
        token,
        payload.device_name,
        request.client.host if request.client else "Bilinmiyor",
    )
    refresh_pairing_code_menu()
    return {"device_token": token}


@app.get("/api/virtual-display")
async def get_virtual_display_status(
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    if not auth_manager.is_valid(bearer_token(authorization)):
        raise HTTPException(status_code=401, detail="Geçersiz veya kaldırılmış cihaz yetkisi.")
    try:
        return await asyncio.to_thread(virtual_display_manager.status)
    except VirtualDisplaySettingsError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.post("/api/virtual-display")
async def set_virtual_display_state(
    payload: VirtualDisplayToggleRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    if not auth_manager.is_valid(bearer_token(authorization)):
        raise HTTPException(status_code=401, detail="Geçersiz veya kaldırılmış cihaz yetkisi.")
    try:
        previous_monitors = await asyncio.to_thread(screen_capture.list_monitors)
    except ScreenStreamError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc
    try:
        result: DisplayOperationResult = await asyncio.to_thread(
            virtual_display_manager.set_selected_enabled,
            payload.enabled,
        )
    except VirtualDisplaySettingsError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    if not result.success:
        raise HTTPException(status_code=409, detail=result.message)

    new_monitor_id: int | None = None
    try:
        deadline = time.monotonic() + VIRTUAL_MONITOR_ENUMERATION_TIMEOUT
        while True:
            monitors = await asyncio.to_thread(screen_capture.list_monitors)
            previous_ids = {monitor["id"] for monitor in previous_monitors}
            current_ids = {monitor["id"] for monitor in monitors}
            added = [monitor for monitor in monitors if monitor["id"] not in previous_ids]
            removed = bool(previous_ids - current_ids)
            if payload.enabled and added:
                new_monitor_id = added[-1]["id"]
            if (
                not result.changed
                or (payload.enabled and new_monitor_id is not None)
                or (not payload.enabled and removed)
            ):
                break
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                break
            await asyncio.sleep(min(VIRTUAL_MONITOR_POLL_INTERVAL, remaining))
    except ScreenStreamError as exc:
        raise HTTPException(status_code=503, detail=str(exc)) from exc

    try:
        status = await asyncio.to_thread(virtual_display_manager.status)
    except VirtualDisplaySettingsError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc
    return {
        **status,
        "operation_message": result.message,
        "monitors": monitors,
        "new_monitor_id": new_monitor_id,
    }


@app.get("/api/deck")
async def get_deck_config(
    authorization: str | None = Header(default=None),
    pages: bool = Query(default=False),
) -> dict[str, Any]:
    if not auth_manager.is_valid(bearer_token(authorization)):
        raise HTTPException(status_code=401, detail="Geçersiz veya kaldırılmış cihaz yetkisi.")
    try:
        loader = deck_config_store.load_pages if pages is True else deck_config_store.load
        return await asyncio.to_thread(loader)
    except DeckConfigError as exc:
        logger.error("Deck ayarları okunamadı: %s", exc)
        raise HTTPException(status_code=500, detail="Deck ayar dosyası okunamadı.") from exc


@app.put("/api/deck")
async def save_deck_config(
    payload: DeckSaveRequest,
    authorization: str | None = Header(default=None),
) -> dict[str, Any]:
    if not auth_manager.is_valid(bearer_token(authorization)):
        raise HTTPException(status_code=401, detail="Geçersiz veya kaldırılmış cihaz yetkisi.")
    try:
        if payload.pages is not None:
            return await asyncio.to_thread(deck_config_store.replace_pages, payload.pages)
        return await asyncio.to_thread(deck_config_store.replace, payload.buttons)
    except DeckConfigError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OSError as exc:
        logger.exception("Deck ayarları kaydedilemedi")
        raise HTTPException(status_code=500, detail="Deck ayarları kaydedilemedi.") from exc


def require_desktop_auth(authorization: str | None) -> None:
    if not auth_manager.is_valid(bearer_token(authorization)):
        raise HTTPException(status_code=401, detail="Geçersiz veya kaldırılmış cihaz yetkisi.")


def private_response(payload) -> JSONResponse:
    return JSONResponse(payload, headers={"Cache-Control": "no-store"})


widget_services = WidgetServices()
brightness_service = BrightnessService()
battery_service = BatteryService()


@app.get('/api/widgets/batteries')
async def widget_batteries(refresh: bool = False, authorization: str | None = Header(default=None)):
    require_desktop_auth(authorization)
    try:
        payload = await asyncio.wait_for(asyncio.to_thread(battery_service.state, force=refresh), timeout=2.4)
    except TimeoutError:
        payload = {'available':True, 'loading':True, 'devices':[], 'message':'Windows cihaz bilgileri okunuyor…'}
    return private_response(payload)


class BrightnessRequest(BaseModel):
    monitor_id: str = Field(min_length=1, max_length=80, strict=True)
    value: int = Field(ge=0, le=100, strict=True)


@app.get('/api/widgets/brightness')
async def widget_brightness(authorization: str | None = Header(default=None)):
    require_desktop_auth(authorization)
    return private_response(await asyncio.to_thread(brightness_service.state))


@app.post('/api/widgets/brightness')
async def set_widget_brightness(payload: BrightnessRequest, authorization: str | None = Header(default=None)):
    require_desktop_auth(authorization)
    try:
        return private_response(await asyncio.to_thread(brightness_service.set, payload.monitor_id, payload.value))
    except DesktopError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get('/api/widgets/auto-city')
async def widget_auto_city(authorization: str | None = Header(default=None)):
    require_desktop_auth(authorization)
    try:
        return private_response(await asyncio.to_thread(widget_services.auto_city))
    except (OSError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=503, detail='Yaklaşık şehir bulunamadı; şehir aramasını kullanabilirsiniz.') from exc


@app.get("/api/widgets/system")
async def widget_system(authorization: str | None = Header(default=None)):
    require_desktop_auth(authorization)
    return private_response(await asyncio.to_thread(widget_services.system))


@app.get("/api/media/artwork")
async def widget_artwork(title: str = Query(min_length=1, max_length=256), artist: str = Query(min_length=1, max_length=256), authorization: str | None = Header(default=None)):
    require_desktop_auth(authorization)
    return private_response(await asyncio.to_thread(widget_services.artwork, title, artist))


@app.get("/api/widgets/cities")
async def widget_cities(name: str = Query(min_length=2, max_length=80), authorization: str | None = Header(default=None)):
    require_desktop_auth(authorization)
    try:
        return private_response(await asyncio.to_thread(widget_services.search_cities, name))
    except (OSError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=503, detail="Şehir araması kullanılamıyor. İnternet bağlantısını kontrol edin.") from exc


@app.get("/api/widgets/weather")
async def widget_weather(latitude: float = Query(ge=-90, le=90), longitude: float = Query(ge=-180, le=180), authorization: str | None = Header(default=None)):
    require_desktop_auth(authorization)
    try:
        return private_response(await asyncio.to_thread(widget_services.weather, latitude, longitude))
    except (OSError, ValueError, TypeError) as exc:
        raise HTTPException(status_code=503, detail="Hava durumu alınamadı. Son kayıt varsa gösteriliyor.") from exc


@app.get("/api/desktop/state")
async def desktop_state(authorization: str | None = Header(default=None)) -> JSONResponse:
    require_desktop_auth(authorization)
    return private_response(await desktop_service.snapshot())


@app.post("/api/desktop/audio")
async def update_desktop_audio(payload: AudioUpdateRequest, authorization: str | None = Header(default=None)) -> JSONResponse:
    require_desktop_auth(authorization)
    try:
        validate_audio(payload.volume, payload.muted)
    except DesktopError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        return private_response(await desktop_service.set_audio(payload.volume, payload.muted))
    except DesktopError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.get("/api/desktop/smart-profiles")
async def get_smart_profiles(authorization: str | None = Header(default=None)) -> JSONResponse:
    require_desktop_auth(authorization)
    try:
        return private_response(await asyncio.to_thread(smart_profile_store.load))
    except DesktopError as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


@app.put("/api/desktop/smart-profiles")
async def save_smart_profiles(payload: SmartProfilesRequest, authorization: str | None = Header(default=None)) -> JSONResponse:
    require_desktop_auth(authorization)
    try:
        config = await asyncio.to_thread(deck_config_store.load_pages)
        page_ids = {page["id"] for page in config["pages"]}
        saved = await asyncio.to_thread(smart_profile_store.replace, payload.enabled, payload.rules, page_ids)
        return private_response(saved)
    except (DesktopError, DeckConfigError) as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Akıllı sayfa ayarları kaydedilemedi.") from exc


@app.get("/api/clipboard")
async def read_pc_clipboard(authorization: str | None = Header(default=None)) -> JSONResponse:
    require_desktop_auth(authorization)
    try:
        return private_response({"text": await desktop_service.read_clipboard()})
    except DesktopError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/clipboard")
async def write_pc_clipboard(payload: ClipboardWriteRequest, authorization: str | None = Header(default=None)) -> JSONResponse:
    require_desktop_auth(authorization)
    try:
        validate_clipboard(payload.text)
    except DesktopError as exc:
        raise HTTPException(status_code=422, detail=str(exc)) from exc
    try:
        await desktop_service.write_clipboard(payload.text)
        return private_response({"saved": True})
    except DesktopError as exc:
        raise HTTPException(status_code=409, detail=str(exc)) from exc


@app.post("/api/unpair")
async def unpair_device(authorization: str | None = Header(default=None)) -> JSONResponse:
    token = bearer_token(authorization)
    if not auth_manager.is_valid(token):
        raise HTTPException(status_code=401, detail="Cihaz yetkisi zaten geçersiz.")

    try:
        revoked = auth_manager.revoke(token)
    except OSError as exc:
        raise HTTPException(status_code=500, detail="Yetki dosyaya kaydedilemedi.") from exc
    if not revoked:
        raise HTTPException(status_code=401, detail="Cihaz yetkisi zaten geçersiz.")

    for connections in (active_websockets, active_screen_websockets):
        for websocket, active_token in list(connections.items()):
            if active_token == token:
                connections.pop(websocket, None)
                active_device_registry.disconnect(websocket)
                try:
                    await websocket.close(code=1008, reason="Device authorization revoked")
                except RuntimeError:
                    pass

    return JSONResponse({"revoked": True})


def register_device_connection(websocket: WebSocket, token: str) -> None:
    """Track a WebSocket under its paired device identity."""
    query_params = getattr(websocket, "query_params", None)
    device_name = query_params.get("device_name") if query_params is not None else None
    client = getattr(websocket, "client", None)
    address = getattr(client, "host", "Bilinmiyor")
    active_device_registry.connect(token, websocket, device_name, address)


def token_from_subprotocols(header: str | None) -> str | None:
    if not header:
        return None
    for protocol in header.split(","):
        protocol = protocol.strip()
        if protocol.startswith("auth.") and len(protocol) > len("auth."):
            return protocol[len("auth."):]
    return None


class _ActionExecutor(Protocol):
    def execute(self, action: str) -> None: ...

    def execute_deck_action(self, button: dict[str, Any]) -> None: ...


def _dispatch_input_message(input_controller: InputController, message: dict[str, Any]) -> None:
    """Route only the fixed, explicitly supported input event types."""
    message_type = message.get("type")
    allowed_fields = _INPUT_ALLOWED_FIELDS.get(message_type) if isinstance(message_type, str) else None
    if allowed_fields is None or not set(message).issubset(allowed_fields):
        raise ValueError("Giriş mesajı alanları geçersiz veya desteklenmiyor.")
    if message_type == "mouse_move":
        input_controller.mouse_move(message.get("dx"), message.get("dy"))
    elif message_type == "mouse_button":
        input_controller.mouse_button(message.get("button"), message.get("action"))
    elif message_type == "mouse_scroll":
        input_controller.mouse_scroll(message.get("dx"), message.get("dy"))
    elif message_type == "key_text":
        input_controller.key_text(message.get("text"))
    elif message_type == "key_special":
        input_controller.key_special(message.get("key"))
    elif message_type == "window_action":
        input_controller.window_action(message.get("action"))
    else:
        raise ValueError("Giriş eylemi izin listesinde değil.")


async def dispatch_control_message(
    websocket: WebSocket,
    message: object,
    *,
    controller: _ActionExecutor | None = None,
    timers: TimerManager | None = None,
    input_controller: InputController | None = None,
    capture_service: ScreenCapture | None = None,
) -> None:
    """Dispatch one authenticated WS message without accepting shell input."""
    if not isinstance(message, dict):
        _terminal_control_log("ERROR", "invalid", None, None, "Invalid control message")
        await websocket.send_json({
            "type": "command_result",
            "request_id": None,
            "ok": False,
            "message": "Geçersiz komut mesajı.",
        })
        return

    message_type = message.get("type")
    if message_type == "ping":
        ping_id = message.get("id")
        if isinstance(ping_id, (str, int)) and len(str(ping_id)) <= 64:
            await websocket.send_json({"type": "pong", "id": ping_id})
        return

    request_id = message.get("request_id")
    if not isinstance(request_id, str) or len(request_id) > 64:
        request_id = None
    raw_action = message.get("action")
    raw_button_id = message.get("button_id")
    if message_type == "deck_action":
        _terminal_control_log(
            "IN", message_type, None, request_id, f"button_id={raw_button_id!r}"
        )
    elif message_type == "mouse_move" and isinstance(message, dict):
        _log_mouse_move_sample(message, request_id)
    elif message_type != "ping" and not (
        isinstance(message_type, str) and message_type in _HIGH_VOLUME_INPUT_TYPES
    ):
        action_to_log = raw_action if message_type == "action" else None
        _terminal_control_log("IN", message_type, action_to_log, request_id)
    controller = controller or system_controller
    timers = timers or timer_manager
    deck_store = deck_config_store
    action: str | None = None
    button_id: str | None = None

    try:
        if message_type == "action":
            action = message.get("action")
            if not isinstance(action, str) or action not in SystemController.ALLOWED_ACTIONS:
                raise ValueError("İzin verilmeyen sistem eylemi.")
            await asyncio.to_thread(controller.execute, action)
        elif message_type == "deck_action":
            candidate_button_id = message.get("button_id")
            if not isinstance(candidate_button_id, str) or len(candidate_button_id) > 40:
                raise ValueError("Deck tuş kimliği geçersiz.")
            button_id = candidate_button_id
            button = await asyncio.to_thread(deck_store.get_button, button_id)
            if button is None:
                raise ValueError("Bu Deck tuşu yapılandırılmamış.")
            await asyncio.to_thread(controller.execute_deck_action, button)
        elif message_type == "timer_start":
            mode = message.get("mode")
            minutes = message.get("minutes")
            if not isinstance(mode, str) or isinstance(minutes, bool) or not isinstance(minutes, int):
                raise ValueError("Timer kipi veya dakika değeri geçersiz.")
            await timers.start(mode, minutes)
        elif message_type == "timer_extend":
            await timers.extend()
        elif message_type == "timer_cancel":
            await timers.cancel()
        elif message_type == "shutdown_now":
            mode = message.get("mode")
            if not isinstance(mode, str):
                raise ValueError("Kapatma kipi geçersiz.")
            await timers.shutdown_now(mode)
        elif message_type in _INPUT_EVENT_TYPES:
            if input_controller is None:
                input_controller = input_controller_factory()
            if message_type == "screen_click":
                allowed_fields = _INPUT_ALLOWED_FIELDS["screen_click"]
                if not set(message).issubset(allowed_fields):
                    raise ValueError("Ekran tıklaması alanları geçersiz veya desteklenmiyor.")
                monitor_id = message.get("monitor_id")
                if isinstance(monitor_id, bool) or not isinstance(monitor_id, int):
                    raise ValueError("Monitör kimliği geçersiz.")
                capture = capture_service or screen_capture
                monitor = await asyncio.to_thread(capture.get_monitor, monitor_id)
                await asyncio.to_thread(
                    input_controller.screen_click,
                    monitor,
                    message.get("x_ratio"),
                    message.get("y_ratio"),
                    message.get("button"),
                )
            else:
                await asyncio.to_thread(_dispatch_input_message, input_controller, message)
        else:
            raise ValueError("Bilinmeyen komut türü.")

        if message_type in _INPUT_EVENT_TYPES and request_id is None:
            if message_type not in _HIGH_VOLUME_INPUT_TYPES:
                _terminal_control_log("OK", message_type, None, request_id)
            return

        result: dict[str, object] = {
            "type": "command_result",
            "request_id": request_id,
            "ok": True,
        }
        if action is not None:
            result["action"] = action
        if message_type == "deck_action":
            result["button_id"] = button_id
        await websocket.send_json(result)
        detail = f"button_id={button_id!r}" if message_type == "deck_action" else None
        _terminal_control_log("OK", message_type, action, request_id, detail)
    except (
        ValueError,
        DeckConfigError,
        TimerOperationError,
        SystemControlError,
        InputControlError,
        ScreenStreamError,
    ) as exc:
        detail = str(exc)
        if message_type == "deck_action":
            detail = f"button_id={raw_button_id!r}; {detail}"
        _terminal_control_log("ERROR", message_type, raw_action, request_id, detail)
        result = {
            "type": "command_result",
            "request_id": request_id,
            "ok": False,
            "message": str(exc),
        }
        if message_type == "deck_action" and isinstance(raw_button_id, str):
            result["button_id"] = raw_button_id
        await websocket.send_json(result)
    except Exception as exc:
        detail = str(exc)
        if message_type == "deck_action":
            detail = f"button_id={raw_button_id!r}; {detail}"
        _terminal_control_log("ERROR", message_type, raw_action, request_id, detail)
        logger.exception("Failed to dispatch an authenticated control message")
        result = {
            "type": "command_result",
            "request_id": request_id,
            "ok": False,
            "message": "Komut çalıştırılamadı.",
        }
        if message_type == "deck_action" and isinstance(raw_button_id, str):
            result["button_id"] = raw_button_id
        await websocket.send_json(result)


def parse_screen_start(message: object) -> tuple[int, str, bool]:
    required_fields = {"type", "monitor_id", "profile"}
    allowed_fields = required_fields | {"show_cursor"}
    if (
        not isinstance(message, dict)
        or not required_fields.issubset(message)
        or not set(message).issubset(allowed_fields)
    ):
        raise ScreenStreamError("Ekran yayını başlatma mesajı geçersiz.")
    monitor_id = message.get("monitor_id")
    profile = message.get("profile")
    show_cursor = message.get("show_cursor", True)
    if message.get("type") != "start":
        raise ScreenStreamError("Ekran yayını başlatma mesajı geçersiz.")
    if isinstance(monitor_id, bool) or not isinstance(monitor_id, int) or monitor_id < 1:
        raise ScreenStreamError("Monitör kimliği geçersiz.")
    if not isinstance(profile, str) or profile not in PROFILES:
        raise ScreenStreamError("Ekran kalite profili geçersiz.")
    if not isinstance(show_cursor, bool):
        raise ScreenStreamError("İmleç tercihi geçersiz.")
    return monitor_id, profile, show_cursor


def parse_screen_ack(message: object, expected_frame_id: int) -> int:
    if (
        not isinstance(message, dict)
        or set(message) != {"type", "frame_id"}
        or message.get("type") != "ack"
    ):
        raise ScreenStreamError("Ekran karesi onayı geçersiz.")
    frame_id = message.get("frame_id")
    if (
        isinstance(frame_id, bool)
        or not isinstance(frame_id, int)
        or frame_id < 1
        or frame_id != expected_frame_id
    ):
        raise ScreenStreamError("Ekran karesi onayı eşleşmiyor.")
    return frame_id


@app.websocket("/ws/screen")
async def screen_socket(websocket: WebSocket) -> None:
    protocols = {
        protocol.strip()
        for protocol in (websocket.headers.get("sec-websocket-protocol") or "").split(",")
        if protocol.strip()
    }
    token = token_from_subprotocols(websocket.headers.get("sec-websocket-protocol"))
    if (
        SCREEN_WS_SUBPROTOCOL not in protocols
        or not isinstance(token, str)
        or not auth_manager.is_valid(token)
    ):
        await websocket.close(code=1008, reason="Unauthorized")
        return

    await websocket.accept(subprotocol=SCREEN_WS_SUBPROTOCOL)
    active_screen_websockets[websocket] = token
    register_device_connection(websocket, token)
    try:
        result = await asyncio.to_thread(virtual_display_manager.connect_client, websocket)
        if result is not None and not result.success:
            logger.warning("Sanal ekran ekran istemcisi bağlanırken açılamadı: %s", result.message)
    except VirtualDisplaySettingsError:
        logger.warning("Sanal ekran ayarları okunamadı; ekran akışı devam edecek.", exc_info=True)
    except Exception:
        logger.exception("Sanal ekran istemcisi kaydedilemedi; ekran akışı devam edecek.")
    capture = screen_capture
    frame_slot: LatestFrameSlot | None = None
    capture_task: asyncio.Task[None] | None = None

    async def close_for_capture_error(error: ScreenStreamError) -> None:
        if isinstance(error, MonitorUnavailableError):
            logger.info("Seçili monitör etkin değil; ekran yayını sonlandırılıyor")
            await websocket.send_json({
                "type": "screen_error",
                "code": "monitor_unavailable",
                "message": "Seçilen monitör artık etkin değil.",
            })
            await websocket.close(code=1000, reason="Selected monitor unavailable")
            return
        logger.error(
            "Ekran akışı üreticisi başarısız oldu: %s",
            error,
            exc_info=(type(error), error, error.__traceback__),
        )
        await websocket.close(code=1011, reason="Screen capture failed")

    try:
        if not auth_manager.is_valid(token):
            await websocket.close(code=1008, reason="Authorization revoked")
            return
        try:
            config_text = await asyncio.wait_for(
                websocket.receive_text(), timeout=10.0
            )
        except TimeoutError:
            await websocket.close(code=1008, reason="Screen start configuration timed out")
            return
        if len(config_text) > MAX_SCREEN_CONFIG_LENGTH:
            await websocket.close(code=1009, reason="Screen configuration too large")
            return
        try:
            config = json.loads(config_text)
            monitor_id, profile_name, show_cursor = parse_screen_start(config)
        except (json.JSONDecodeError, ScreenStreamError) as exc:
            logger.info("Ekran yayını başlatma isteği reddedildi: %s", exc)
            await websocket.close(code=1008, reason="Invalid screen configuration")
            return
        try:
            monitor = await asyncio.to_thread(capture.get_monitor, monitor_id)
        except MonitorUnavailableError as exc:
            await close_for_capture_error(exc)
            return
        except ScreenStreamError as exc:
            logger.info("Ekran yayını başlatma isteği reddedildi: %s", exc)
            await websocket.close(code=1008, reason="Invalid screen configuration")
            return

        profile = PROFILES[profile_name]
        await websocket.send_json({
            "type": "screen_ready",
            "monitor": monitor,
            "profile": profile_name,
            "fps": profile.fps,
            "jpeg_quality": profile.jpeg_quality,
            "show_cursor": show_cursor,
        })
        loop = asyncio.get_running_loop()
        frame_interval = 1.0 / profile.fps
        frame_slot = LatestFrameSlot()

        async def capture_latest_frames() -> None:
            frame_id = 0
            tracker = FrameChangeTracker()
            next_capture_at = loop.time()
            try:
                while auth_manager.is_valid(token):
                    jpeg = await asyncio.to_thread(
                        capture.capture_jpeg,
                        monitor_id,
                        profile_name,
                        show_cursor,
                    )
                    captured_at = loop.time()
                    if not auth_manager.is_valid(token):
                        break
                    should_publish = await asyncio.to_thread(
                        tracker.should_publish, jpeg, captured_at
                    )
                    if should_publish:
                        frame_id += 1
                        frame_slot.publish(ScreenFrame(frame_id, jpeg, captured_at))
                    next_capture_at += frame_interval
                    delay = next_capture_at - loop.time()
                    if delay > 0:
                        await asyncio.sleep(delay)
                    else:
                        next_capture_at = loop.time()
            except asyncio.CancelledError:
                raise
            except Exception as exc:
                if isinstance(exc, MonitorUnavailableError):
                    stream_error = exc
                else:
                    logger.exception("Ekran görüntüsü yakalama başarısız")
                    stream_error = exc if isinstance(exc, ScreenStreamError) else ScreenStreamError(
                        "Ekran görüntüsü yakalanamadı."
                    )
                frame_slot.close(stream_error)
            else:
                frame_slot.close()

        capture_task = asyncio.create_task(capture_latest_frames())
        while True:
            if not auth_manager.is_valid(token):
                await websocket.close(code=1008, reason="Authorization revoked")
                return
            try:
                frame = await frame_slot.take()
            except ScreenStreamError as exc:
                await close_for_capture_error(exc)
                return
            if frame is None:
                code = 1008 if not auth_manager.is_valid(token) else 1011
                reason = "Authorization revoked" if code == 1008 else "Screen capture stopped"
                await websocket.close(code=code, reason=reason)
                return
            if not auth_manager.is_valid(token):
                await websocket.close(code=1008, reason="Authorization revoked")
                return

            await websocket.send_json({"type": "screen_frame", "frame_id": frame.frame_id})
            await websocket.send_bytes(frame.jpeg)
            receive_task = asyncio.create_task(websocket.receive())
            done, _pending = await asyncio.wait(
                {receive_task, capture_task},
                timeout=SCREEN_ACK_TIMEOUT,
                return_when=asyncio.FIRST_COMPLETED,
            )
            if receive_task not in done:
                receive_task.cancel()
                with suppress(asyncio.CancelledError):
                    await receive_task
                if capture_task in done:
                    if not auth_manager.is_valid(token):
                        await websocket.close(code=1008, reason="Authorization revoked")
                    else:
                        try:
                            await frame_slot.take()
                        except ScreenStreamError as exc:
                            await close_for_capture_error(exc)
                        else:
                            await websocket.close(code=1011, reason="Screen capture stopped")
                else:
                    await websocket.close(code=1008, reason="Frame acknowledgment timed out")
                return

            incoming = receive_task.result()
            if incoming.get("type") == "websocket.disconnect":
                return
            if incoming.get("type") != "websocket.receive" or not isinstance(incoming.get("text"), str):
                await websocket.close(code=1008, reason="Unexpected screen channel message")
                return
            try:
                acknowledgement = json.loads(incoming["text"])
                parse_screen_ack(acknowledgement, frame.frame_id)
            except (json.JSONDecodeError, ScreenStreamError) as exc:
                logger.info("Geçersiz ekran karesi onayı: %s", exc)
                await websocket.close(code=1008, reason="Invalid frame acknowledgment")
                return
            latency_ms = max(0.0, (loop.time() - frame.captured_at) * 1000)
            await websocket.send_json({
                "type": "screen_metrics",
                "frame_id": frame.frame_id,
                "latency_ms": round(latency_ms, 1),
            })
    except WebSocketDisconnect:
        return
    except (RuntimeError, OSError):
        logger.exception("Ekran WebSocket bağlantısı beklenmedik şekilde kapandı")
        return
    finally:
        if frame_slot is not None:
            frame_slot.close()
        if capture_task is not None:
            capture_task.cancel()
            with suppress(asyncio.CancelledError):
                await capture_task
        active_screen_websockets.pop(websocket, None)
        active_device_registry.disconnect(websocket)
        try:
            await asyncio.to_thread(virtual_display_manager.disconnect_client, websocket)
        except Exception:
            logger.exception("Sanal ekran istemcisi kapatılırken yaşam döngüsü güncellenemedi.")


@app.websocket("/ws/control")
async def control_socket(websocket: WebSocket) -> None:
    token = token_from_subprotocols(websocket.headers.get("sec-websocket-protocol"))
    if not isinstance(token, str) or not auth_manager.is_valid(token):
        # Reject before accepting the WebSocket session.
        await websocket.close(code=1008, reason="Unauthorized")
        return

    input_controller = input_controller_factory()
    await websocket.accept(subprotocol=WS_SUBPROTOCOL)
    active_websockets[websocket] = token
    register_device_connection(websocket, token)
    try:
        await websocket.send_json(await timer_manager.snapshot())
        while True:
            try:
                message_text = await asyncio.wait_for(websocket.receive_text(), timeout=15)
            except TimeoutError:
                if not auth_manager.is_valid(token):
                    await websocket.close(code=1008, reason="Authorization revoked")
                    return
                continue

            if not auth_manager.is_valid(token):
                await websocket.close(code=1008, reason="Authorization revoked")
                return

            if len(message_text) > MAX_CONTROL_MESSAGE_LENGTH:
                _terminal_control_log(
                    "ERROR", "oversized", None, None,
                    f"Control frame exceeds {MAX_CONTROL_MESSAGE_LENGTH} characters",
                )
                await websocket.send_json({
                    "type": "command_result",
                    "request_id": None,
                    "ok": False,
                    "message": "Kontrol mesajı boyut sınırını aşıyor; bağlantı kapatılıyor.",
                })
                await websocket.close(code=1009, reason="Control message too large")
                return

            try:
                message = json.loads(message_text)
            except json.JSONDecodeError:
                await dispatch_control_message(websocket, None)
                continue

            await dispatch_control_message(websocket, message, input_controller=input_controller)
    except WebSocketDisconnect:
        pass
    finally:
        active_websockets.pop(websocket, None)
        active_device_registry.disconnect(websocket)
        try:
            await asyncio.to_thread(input_controller.release_all)
        except Exception:
            logger.exception("Failed to release held inputs after WebSocket disconnect")


app.mount("/", StaticFiles(directory=str(FRONTEND_DIR), html=True), name="frontend")
