"""Safe Windows DisplayConfig helpers and virtual-display lifecycle controls."""

from __future__ import annotations

import copy
import ctypes
import json
import logging
import os
import threading
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Any

from .paths import data_file_path

logger = logging.getLogger(__name__)

QDC_ALL_PATHS = 0x00000001
DISPLAYCONFIG_PATH_ACTIVE = 0x00000001
DISPLAYCONFIG_PATH_MODE_IDX_INVALID = 0xFFFFFFFF
DISPLAYCONFIG_MODE_INFO_TYPE_SOURCE = 1
DISPLAYCONFIG_MODE_INFO_TYPE_TARGET = 2
DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_NAME = 2
DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_PREFERRED_MODE = 3
DISPLAYCONFIG_DEVICE_INFO_GET_ADAPTER_NAME = 4
SDC_APPLY = 0x00000080
SDC_USE_SUPPLIED_DISPLAY_CONFIG = 0x00000020
SDC_ALLOW_CHANGES = 0x00000400
SDC_SAVE_TO_DATABASE = 0x00000200
SDC_TOPOLOGY_EXTEND = 0x00000002
DISPLAYCONFIG_PIXELFORMAT_32BPP = 4
SET_DISPLAY_CONFIG_FLAGS = (
    SDC_APPLY
    | SDC_USE_SUPPLIED_DISPLAY_CONFIG
    | SDC_ALLOW_CHANGES
    | SDC_SAVE_TO_DATABASE
)
ERROR_INSUFFICIENT_BUFFER = 122
VIRTUAL_DISPLAY_PATTERNS = (
    "virtual",
    "vdd",
    "iddsample",
    "idd",
    "parsec",
    "spacedesk",
    "sudomaker",
    "virtual display",
)
DEFAULT_GRACE_SECONDS = 10.0


class _Luid(ctypes.Structure):
    _fields_ = [("LowPart", ctypes.c_uint32), ("HighPart", ctypes.c_int32)]


class _Rational(ctypes.Structure):
    _fields_ = [("Numerator", ctypes.c_uint32), ("Denominator", ctypes.c_uint32)]


class _PointL(ctypes.Structure):
    _fields_ = [("x", ctypes.c_int32), ("y", ctypes.c_int32)]


class _Size(ctypes.Structure):
    _fields_ = [("cx", ctypes.c_uint32), ("cy", ctypes.c_uint32)]


class _PathSourceInfo(ctypes.Structure):
    _fields_ = [
        ("adapterId", _Luid),
        ("id", ctypes.c_uint32),
        ("modeInfoIdx", ctypes.c_uint32),
        ("statusFlags", ctypes.c_uint32),
    ]


class _PathTargetInfo(ctypes.Structure):
    _fields_ = [
        ("adapterId", _Luid),
        ("id", ctypes.c_uint32),
        ("modeInfoIdx", ctypes.c_uint32),
        ("outputTechnology", ctypes.c_uint32),
        ("rotation", ctypes.c_uint32),
        ("scaling", ctypes.c_uint32),
        ("refreshRate", _Rational),
        ("scanLineOrdering", ctypes.c_uint32),
        ("targetAvailable", ctypes.c_int32),
        ("statusFlags", ctypes.c_uint32),
    ]


class _DisplayConfigPathInfo(ctypes.Structure):
    _fields_ = [
        ("sourceInfo", _PathSourceInfo),
        ("targetInfo", _PathTargetInfo),
        ("flags", ctypes.c_uint32),
    ]


class _DisplayConfigSourceMode(ctypes.Structure):
    _fields_ = [
        ("width", ctypes.c_uint32),
        ("height", ctypes.c_uint32),
        ("pixelFormat", ctypes.c_uint32),
        ("position", _PointL),
    ]


class _VideoSignalInfo(ctypes.Structure):
    _fields_ = [
        ("pixelRate", ctypes.c_uint64),
        ("hSyncFreq", _Rational),
        ("vSyncFreq", _Rational),
        ("activeSize", _Size),
        ("totalSize", _Size),
        ("videoStandard", ctypes.c_uint32),
        ("scanLineOrdering", ctypes.c_uint32),
    ]


class _DisplayConfigTargetMode(ctypes.Structure):
    _fields_ = [("targetVideoSignalInfo", _VideoSignalInfo)]


class _DisplayConfigModeUnion(ctypes.Union):
    _fields_ = [
        ("targetMode", _DisplayConfigTargetMode),
        ("sourceMode", _DisplayConfigSourceMode),
    ]


class _DisplayConfigModeInfo(ctypes.Structure):
    _anonymous_ = ("mode",)
    _fields_ = [
        ("infoType", ctypes.c_uint32),
        ("id", ctypes.c_uint32),
        ("adapterId", _Luid),
        ("mode", _DisplayConfigModeUnion),
    ]


class _DeviceInfoHeader(ctypes.Structure):
    _fields_ = [
        ("type", ctypes.c_uint32),
        ("size", ctypes.c_uint32),
        ("adapterId", _Luid),
        ("id", ctypes.c_uint32),
    ]


class _TargetDeviceName(ctypes.Structure):
    _fields_ = [
        ("header", _DeviceInfoHeader),
        ("flags", ctypes.c_uint32),
        ("outputTechnology", ctypes.c_uint32),
        ("edidManufactureId", ctypes.c_uint16),
        ("edidProductCodeId", ctypes.c_uint16),
        ("connectorInstance", ctypes.c_uint32),
        ("monitorFriendlyDeviceName", ctypes.c_wchar * 64),
        ("monitorDevicePath", ctypes.c_wchar * 128),
    ]


class _AdapterName(ctypes.Structure):
    _fields_ = [
        ("header", _DeviceInfoHeader),
        ("viewGdiDeviceName", ctypes.c_wchar * 32),
    ]


class _TargetPreferredMode(ctypes.Structure):
    _fields_ = [
        ("header", _DeviceInfoHeader),
        ("width", ctypes.c_uint32),
        ("height", ctypes.c_uint32),
        ("pixelRate", ctypes.c_uint64),
        ("hSyncFreq", _Rational),
        ("vSyncFreq", _Rational),
        ("scanLineOrdering", ctypes.c_uint32),
    ]


@dataclass(frozen=True)
class DisplayTarget:
    target_id: str
    name: str
    adapter_name: str
    device_path: str
    is_active: bool
    is_available: bool
    is_primary: bool
    is_virtual: bool


@dataclass
class _DisplayPathRecord:
    target_id: str
    raw: _DisplayConfigPathInfo
    monitor_name: str
    adapter_name: str
    device_path: str
    is_active: bool
    is_available: bool
    is_primary: bool
    source_x: int | None
    source_y: int | None


@dataclass
class _DisplayConfiguration:
    paths: list[_DisplayPathRecord]
    mode_infos: list[_DisplayConfigModeInfo]


@dataclass(frozen=True)
class DisplayOperationResult:
    success: bool
    message: str
    changed: bool = False


class VirtualDisplaySettingsError(ValueError):
    """The local virtual-display settings file is invalid or unavailable."""


class VirtualDisplaySettingsStore:
    """Persist only virtual-display preferences in a small local JSON file."""

    def __init__(self, data_path: Path | None = None) -> None:
        self.data_path = data_path or data_file_path("virtual_display_settings.json")
        self._lock = threading.RLock()

    def load(self) -> dict[str, Any]:
        with self._lock:
            if not self.data_path.exists():
                return {
                    "auto_manage_virtual_display": False,
                    "virtual_display_target_id": None,
                }
            try:
                raw: Any = json.loads(self.data_path.read_text(encoding="utf-8"))
            except (OSError, json.JSONDecodeError) as exc:
                raise VirtualDisplaySettingsError("Sanal ekran ayarları okunamadı.") from exc
            if (
                not isinstance(raw, dict)
                or set(raw) != {"auto_manage_virtual_display", "virtual_display_target_id"}
                or type(raw["auto_manage_virtual_display"]) is not bool
                or (
                    raw["virtual_display_target_id"] is not None
                    and (
                        not isinstance(raw["virtual_display_target_id"], str)
                        or not raw["virtual_display_target_id"].strip()
                        or len(raw["virtual_display_target_id"]) > 512
                    )
                )
            ):
                raise VirtualDisplaySettingsError("Sanal ekran ayarlarının biçimi geçersiz.")
            return {
                "auto_manage_virtual_display": raw["auto_manage_virtual_display"],
                "virtual_display_target_id": raw["virtual_display_target_id"],
            }

    def update(
        self,
        *,
        auto_manage_virtual_display: bool | None = None,
        virtual_display_target_id: str | None | object = ...,
    ) -> dict[str, Any]:
        with self._lock:
            settings = self.load()
            if auto_manage_virtual_display is not None:
                if type(auto_manage_virtual_display) is not bool:
                    raise VirtualDisplaySettingsError("Otomatik sanal ekran ayarı boolean olmalı.")
                settings["auto_manage_virtual_display"] = auto_manage_virtual_display
            if virtual_display_target_id is not ...:
                if virtual_display_target_id is not None and (
                    not isinstance(virtual_display_target_id, str)
                    or not virtual_display_target_id.strip()
                    or len(virtual_display_target_id) > 512
                ):
                    raise VirtualDisplaySettingsError("Sanal ekran hedef kimliği geçersiz.")
                settings["virtual_display_target_id"] = virtual_display_target_id
            self._persist(settings)
            return settings

    def _persist(self, settings: dict[str, Any]) -> None:
        try:
            self.data_path.parent.mkdir(parents=True, exist_ok=True)
            temporary_path = self.data_path.with_suffix(self.data_path.suffix + ".tmp")
            temporary_path.write_text(
                json.dumps(settings, ensure_ascii=False, indent=2) + "\n",
                encoding="utf-8",
            )
            temporary_path.replace(self.data_path)
        except OSError as exc:
            raise VirtualDisplaySettingsError("Sanal ekran ayarları kaydedilemedi.") from exc


def _is_windows() -> bool:
    return os.name == "nt" and hasattr(ctypes, "WinDLL")


def display_config_supported() -> bool:
    return _is_windows()


def _luid_key(luid: _Luid) -> tuple[int, int]:
    return int(luid.HighPart) & 0xFFFFFFFF, int(luid.LowPart)


def _target_id(adapter_id: _Luid, target_id: int) -> str:
    high, low = _luid_key(adapter_id)
    return f"{high:08x}:{low:08x}:{target_id:08x}"


def _is_virtual_name(*names: str) -> bool:
    combined = " ".join(names).casefold()
    return any(pattern.casefold() in combined for pattern in VIRTUAL_DISPLAY_PATTERNS)


def _load_user32() -> Any:
    if not _is_windows():
        raise OSError("Windows DisplayConfig is not available on this platform.")
    return ctypes.WinDLL("user32", use_last_error=True)


def _fill_device_header(header: _DeviceInfoHeader, request_type: int, size: int, adapter_id: _Luid, target_id: int) -> None:
    header.type = request_type
    header.size = size
    header.adapterId = adapter_id
    header.id = target_id


def _device_names(user32: Any, path: _DisplayConfigPathInfo) -> tuple[str, str, str]:
    target_name = _TargetDeviceName()
    _fill_device_header(
        target_name.header,
        DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_NAME,
        ctypes.sizeof(target_name),
        path.targetInfo.adapterId,
        path.targetInfo.id,
    )
    target_info_result = user32.DisplayConfigGetDeviceInfo(ctypes.byref(target_name.header))
    if target_info_result != 0:
        friendly_name = ""
        device_path = ""
    else:
        friendly_name = str(target_name.monitorFriendlyDeviceName).strip()
        device_path = str(target_name.monitorDevicePath).strip()

    adapter_name = _AdapterName()
    _fill_device_header(
        adapter_name.header,
        DISPLAYCONFIG_DEVICE_INFO_GET_ADAPTER_NAME,
        ctypes.sizeof(adapter_name),
        path.targetInfo.adapterId,
        path.targetInfo.id,
    )
    adapter_info_result = user32.DisplayConfigGetDeviceInfo(ctypes.byref(adapter_name.header))
    adapter = str(adapter_name.viewGdiDeviceName).strip() if adapter_info_result == 0 else ""
    return friendly_name, adapter, device_path


def _query_display_configuration() -> _DisplayConfiguration:
    user32 = _load_user32()
    get_sizes = user32.GetDisplayConfigBufferSizes
    get_sizes.argtypes = [ctypes.c_uint32, ctypes.POINTER(ctypes.c_uint32), ctypes.POINTER(ctypes.c_uint32)]
    get_sizes.restype = ctypes.c_long
    query = user32.QueryDisplayConfig
    query.argtypes = [
        ctypes.c_uint32,
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.POINTER(_DisplayConfigPathInfo),
        ctypes.POINTER(ctypes.c_uint32),
        ctypes.POINTER(_DisplayConfigModeInfo),
        ctypes.c_void_p,
    ]
    query.restype = ctypes.c_long
    for _attempt in range(5):
        path_count = ctypes.c_uint32()
        mode_count = ctypes.c_uint32()
        result = get_sizes(QDC_ALL_PATHS, ctypes.byref(path_count), ctypes.byref(mode_count))
        if result != 0:
            raise OSError(f"GetDisplayConfigBufferSizes failed ({result}).")
        path_buffer = (_DisplayConfigPathInfo * max(1, path_count.value))()
        mode_buffer = (_DisplayConfigModeInfo * max(1, mode_count.value))()
        actual_paths = ctypes.c_uint32(path_count.value)
        actual_modes = ctypes.c_uint32(mode_count.value)
        result = query(
            QDC_ALL_PATHS,
            ctypes.byref(actual_paths),
            path_buffer,
            ctypes.byref(actual_modes),
            mode_buffer,
            None,
        )
        if result == ERROR_INSUFFICIENT_BUFFER:
            continue
        if result != 0:
            raise OSError(f"QueryDisplayConfig failed ({result}).")
        mode_infos = [mode_buffer[index] for index in range(actual_modes.value)]
        records: list[_DisplayPathRecord] = []
        for index in range(actual_paths.value):
            path = path_buffer[index]
            source_index = int(path.sourceInfo.modeInfoIdx)
            source_x: int | None = None
            source_y: int | None = None
            if (
                source_index != DISPLAYCONFIG_PATH_MODE_IDX_INVALID
                and source_index < len(mode_infos)
                and mode_infos[source_index].infoType == DISPLAYCONFIG_MODE_INFO_TYPE_SOURCE
            ):
                source_mode = mode_infos[source_index].sourceMode
                source_x = int(source_mode.position.x)
                source_y = int(source_mode.position.y)
            friendly, adapter, device_path = _device_names(user32, path)
            records.append(_DisplayPathRecord(
                target_id=_target_id(path.targetInfo.adapterId, int(path.targetInfo.id)),
                raw=path,
                monitor_name=friendly,
                adapter_name=adapter,
                device_path=device_path,
                is_active=bool(path.flags & DISPLAYCONFIG_PATH_ACTIVE),
                is_available=bool(path.targetInfo.targetAvailable),
                is_primary=source_x == 0 and source_y == 0,
                source_x=source_x,
                source_y=source_y,
            ))
        return _DisplayConfiguration(records, mode_infos)
    raise OSError("QueryDisplayConfig buffer changed repeatedly; retry later.")


def list_display_targets() -> list[DisplayTarget]:
    """List every known display path, including currently inactive targets."""
    if not _is_windows():
        return []
    try:
        configuration = _query_display_configuration()
    except (AttributeError, OSError, TypeError, ValueError):
        logger.warning("Windows display targets could not be enumerated", exc_info=True)
        return []

    targets: dict[str, DisplayTarget] = {}
    for record in configuration.paths:
        name = record.monitor_name or record.device_path or f"Display {record.raw.targetInfo.id}"
        target = DisplayTarget(
            target_id=record.target_id,
            name=name,
            adapter_name=record.adapter_name,
            device_path=record.device_path,
            is_active=record.is_active,
            is_available=record.is_available,
            is_primary=record.is_primary,
            is_virtual=_is_virtual_name(name, record.adapter_name, record.device_path),
        )
        previous = targets.get(target.target_id)
        if previous is None or (target.is_active and not previous.is_active):
            targets[target.target_id] = target
    return sorted(targets.values(), key=lambda target: (not target.is_virtual, target.name.casefold(), target.target_id))


def _target_preferred_mode(user32: Any, path: _DisplayConfigPathInfo) -> _TargetPreferredMode | None:
    preferred = _TargetPreferredMode()
    _fill_device_header(
        preferred.header,
        DISPLAYCONFIG_DEVICE_INFO_GET_TARGET_PREFERRED_MODE,
        ctypes.sizeof(preferred),
        path.targetInfo.adapterId,
        path.targetInfo.id,
    )
    if user32.DisplayConfigGetDeviceInfo(ctypes.byref(preferred.header)) != 0:
        return None
    if preferred.width == 0 or preferred.height == 0:
        return None
    return preferred


def _copy_active_configuration(
    configuration: _DisplayConfiguration,
    active_records: list[_DisplayPathRecord],
) -> tuple[list[_DisplayConfigPathInfo], list[_DisplayConfigModeInfo]]:
    paths: list[_DisplayConfigPathInfo] = []
    modes: list[_DisplayConfigModeInfo] = []
    mode_indices: dict[int, int] = {}

    def remap_mode(old_index: int) -> int:
        if old_index == DISPLAYCONFIG_PATH_MODE_IDX_INVALID:
            return DISPLAYCONFIG_PATH_MODE_IDX_INVALID
        if old_index < 0 or old_index >= len(configuration.mode_infos):
            return DISPLAYCONFIG_PATH_MODE_IDX_INVALID
        if old_index not in mode_indices:
            mode_indices[old_index] = len(modes)
            modes.append(copy.copy(configuration.mode_infos[old_index]))
        return mode_indices[old_index]

    for record in active_records:
        path = copy.copy(record.raw)
        path.flags |= DISPLAYCONFIG_PATH_ACTIVE
        path.sourceInfo.modeInfoIdx = remap_mode(int(path.sourceInfo.modeInfoIdx))
        path.targetInfo.modeInfoIdx = remap_mode(int(path.targetInfo.modeInfoIdx))
        paths.append(path)
    return paths, modes


def _mode_source_geometry(configuration: _DisplayConfiguration, record: _DisplayPathRecord) -> tuple[int, int, int, int] | None:
    mode_index = int(record.raw.sourceInfo.modeInfoIdx)
    if (
        mode_index == DISPLAYCONFIG_PATH_MODE_IDX_INVALID
        or mode_index >= len(configuration.mode_infos)
        or configuration.mode_infos[mode_index].infoType != DISPLAYCONFIG_MODE_INFO_TYPE_SOURCE
    ):
        return None
    mode = configuration.mode_infos[mode_index].sourceMode
    return int(mode.position.x), int(mode.position.y), int(mode.width), int(mode.height)


def _set_display_config(
    paths: list[_DisplayConfigPathInfo] | None,
    modes: list[_DisplayConfigModeInfo] | None,
    flags: int,
) -> int:
    user32 = _load_user32()
    set_config = user32.SetDisplayConfig
    set_config.argtypes = [
        ctypes.c_uint32,
        ctypes.POINTER(_DisplayConfigPathInfo),
        ctypes.c_uint32,
        ctypes.POINTER(_DisplayConfigModeInfo),
        ctypes.c_uint32,
    ]
    set_config.restype = ctypes.c_long

    path_array = None
    if paths:
        path_array = (_DisplayConfigPathInfo * len(paths))(*paths)
    mode_array = None
    if modes:
        mode_array = (_DisplayConfigModeInfo * len(modes))(*modes)
    return int(set_config(
        len(paths) if paths else 0,
        path_array,
        len(modes) if modes else 0,
        mode_array,
        flags,
    ))


def _apply_display_configuration(paths: list[_DisplayConfigPathInfo], modes: list[_DisplayConfigModeInfo]) -> None:
    if not paths:
        raise OSError("The supplied display configuration contains no active display paths.")
    result = _set_display_config(paths, modes, SET_DISPLAY_CONFIG_FLAGS)
    if result != 0:
        raise OSError(result, f"SetDisplayConfig failed ({result}).")


def _failure(message: str) -> DisplayOperationResult:
    return DisplayOperationResult(False, message, False)


def disable_virtual_display(target_id: str) -> DisplayOperationResult:
    """Deactivate one target only when other non-primary displays remain."""
    if not _is_windows():
        return _failure("Sanal ekran yönetimi yalnızca Windows'ta kullanılabilir.")
    if not isinstance(target_id, str) or not target_id.strip():
        return _failure("Sanal ekran hedefi seçilmedi.")
    try:
        configuration = _query_display_configuration()
        record = next((item for item in configuration.paths if item.target_id == target_id), None)
        if record is None:
            return _failure("Sanal ekran hedefi artık bulunamıyor.")
        if not record.is_active:
            return DisplayOperationResult(True, "Sanal ekran zaten kapalı.", False)
        if record.source_x is None or record.source_y is None:
            return _failure("Ekranın birincil konumu doğrulanamadı; güvenlik için işlem iptal edildi.")
        if record.is_primary or (record.source_x == 0 and record.source_y == 0):
            return _failure("Birincil (0,0) ekran güvenlik nedeniyle kapatılamaz.")
        active_records = [item for item in configuration.paths if item.is_active]
        if len(active_records) <= 1:
            return _failure("Son aktif ekran güvenlik nedeniyle kapatılamaz.")
        paths, modes = _copy_active_configuration(
            configuration,
            [item for item in active_records if item.target_id != target_id],
        )
        if not paths:
            return _failure("Son aktif ekran güvenlik nedeniyle kapatılamaz.")
        _apply_display_configuration(paths, modes)
        return DisplayOperationResult(True, "Sanal ekran kapatıldı.", True)
    except (AttributeError, OSError, TypeError, ValueError) as exc:
        logger.warning("Virtual display disable failed safely: %s", exc)
        return _failure(str(exc) or "Sanal ekran kapatılamadı.")


def _error_summary(stage: str, exc: BaseException) -> str:
    error_code = getattr(exc, "winerror", None) or getattr(exc, "errno", None)
    if error_code is not None:
        return f"{stage} (Windows error code {error_code})"
    return f"{stage} ({exc})"


def enable_virtual_display(target_id: str) -> DisplayOperationResult:
    """Activate an available target using automatic and fallback display modes."""
    if not _is_windows():
        return _failure("Sanal ekran yönetimi yalnızca Windows'ta kullanılabilir.")
    if not isinstance(target_id, str) or not target_id.strip():
        return _failure("Sanal ekran hedefi seçilmedi.")

    try:
        configuration = _query_display_configuration()
        candidates = [item for item in configuration.paths if item.target_id == target_id]
        if not candidates:
            return _failure("Sanal ekran hedefi artık bulunamıyor.")
        if any(item.is_active for item in candidates):
            return DisplayOperationResult(True, "Sanal ekran zaten açık.", False)

        available_candidates = [item for item in candidates if item.is_available]
        if not available_candidates:
            return _failure("Sanal ekran şu anda Windows tarafından kullanılamıyor.")

        active_records = [item for item in configuration.paths if item.is_active]
        used_source_ids: dict[tuple[int, int], set[int]] = {}
        for item in active_records:
            adapter_key = _luid_key(item.raw.sourceInfo.adapterId)
            used_source_ids.setdefault(adapter_key, set()).add(int(item.raw.sourceInfo.id))

        record = next((
            item for item in available_candidates
            if int(item.raw.sourceInfo.id) not in used_source_ids.get(
                _luid_key(item.raw.sourceInfo.adapterId), set(),
            )
        ), None)
        if record is None:
            record = available_candidates[0]
            adapter_key = _luid_key(record.raw.sourceInfo.adapterId)
            occupied_ids = used_source_ids.get(adapter_key, set())
            source_id = next((candidate for candidate in range(32) if candidate not in occupied_ids), -1)
            if source_id < 0:
                return _failure("Sanal ekran için aynı bağdaştırıcıda boş görüntü kaynağı bulunamadı.")
        else:
            source_id = int(record.raw.sourceInfo.id)

        base_paths, base_modes = _copy_active_configuration(configuration, active_records)
        target_path = copy.copy(record.raw)
        target_path.sourceInfo.id = source_id
        target_path.sourceInfo.modeInfoIdx = DISPLAYCONFIG_PATH_MODE_IDX_INVALID
        target_path.targetInfo.modeInfoIdx = DISPLAYCONFIG_PATH_MODE_IDX_INVALID
        target_path.flags |= DISPLAYCONFIG_PATH_ACTIVE

        errors: list[str] = []

        automatic_paths = [copy.copy(path) for path in base_paths]
        automatic_paths.append(copy.copy(target_path))
        try:
            _apply_display_configuration(automatic_paths, [copy.copy(mode) for mode in base_modes])
            return DisplayOperationResult(True, "Sanal ekran açıldı ve masaüstüne eklendi.", True)
        except (AttributeError, OSError, TypeError, ValueError) as exc:
            errors.append(_error_summary("Otomatik mod seçimi başarısız", exc))

        geometries = [
            geometry
            for item in active_records
            if (geometry := _mode_source_geometry(configuration, item)) is not None
        ]
        if geometries:
            right_edge = max(x + width for x, _y, width, _height in geometries)
            synthetic_path = copy.copy(target_path)
            synthetic_modes = [copy.copy(mode) for mode in base_modes]
            source_mode = _DisplayConfigModeInfo()
            source_mode.infoType = DISPLAYCONFIG_MODE_INFO_TYPE_SOURCE
            source_mode.id = source_id
            source_mode.adapterId = synthetic_path.sourceInfo.adapterId
            source_mode.sourceMode.position.x = right_edge
            source_mode.sourceMode.position.y = 0
            source_mode.sourceMode.width = 1920
            source_mode.sourceMode.height = 1080
            source_mode.sourceMode.pixelFormat = DISPLAYCONFIG_PIXELFORMAT_32BPP
            synthetic_path.sourceInfo.modeInfoIdx = len(synthetic_modes)
            synthetic_path.targetInfo.modeInfoIdx = DISPLAYCONFIG_PATH_MODE_IDX_INVALID
            synthetic_modes.append(source_mode)
            synthetic_paths = [copy.copy(path) for path in base_paths]
            synthetic_paths.append(synthetic_path)
            try:
                _apply_display_configuration(synthetic_paths, synthetic_modes)
                return DisplayOperationResult(
                    True,
                    "Sanal ekran açıldı; 1920x1080 genişletme modu uygulandı.",
                    True,
                )
            except (AttributeError, OSError, TypeError, ValueError) as exc:
                errors.append(_error_summary("Sentetik source modu başarısız", exc))
        else:
            errors.append("Sentetik source modu için aktif ekran konumu doğrulanamadı")

        try:
            result = _set_display_config(None, None, SDC_TOPOLOGY_EXTEND | SDC_APPLY)
            if result != 0:
                errors.append(f"Genişletme topolojisi başarısız (Windows error code {result})")
            else:
                updated_configuration = _query_display_configuration()
                if any(
                    item.target_id == target_id and item.is_active
                    for item in updated_configuration.paths
                ):
                    return DisplayOperationResult(True, "Sanal ekran Windows genişletme topolojisiyle açıldı.", True)
                errors.append("Genişletme topolojisi uygulandı ancak hedef ekran etkinleşmedi")
        except (AttributeError, OSError, TypeError, ValueError) as exc:
            errors.append(_error_summary("Genişletme topolojisi başarısız", exc))

        message = "Sanal ekran açılamadı. " + "; ".join(errors)
        logger.warning("Virtual display enable failed safely: %s", message)
        return _failure(message)
    except (AttributeError, OSError, TypeError, ValueError) as exc:
        logger.warning("Virtual display enable failed safely: %s", exc)
        return _failure(str(exc) or "Sanal ekran açılamadı.")


TimerFactory = Callable[[float, Callable[..., None], tuple[Any, ...]], Any]


class VirtualDisplayLifecycle:
    """Coordinate auto-management, screen clients, manual actions, and cleanup."""

    def __init__(
        self,
        settings_store: VirtualDisplaySettingsStore | None = None,
        *,
        enable: Callable[[str], DisplayOperationResult] = enable_virtual_display,
        disable: Callable[[str], DisplayOperationResult] = disable_virtual_display,
        targets: Callable[[], list[DisplayTarget]] = list_display_targets,
        timer_factory: TimerFactory = threading.Timer,
        grace_seconds: float = DEFAULT_GRACE_SECONDS,
    ) -> None:
        self.settings_store = settings_store or VirtualDisplaySettingsStore()
        self._enable = enable
        self._disable = disable
        self._targets = targets
        self._timer_factory = timer_factory
        self.grace_seconds = grace_seconds
        self._lock = threading.RLock()
        self._clients: set[int] = set()
        self._disable_timer: Any | None = None
        self._generation = 0
        self._managed_target_ids: set[str] = set()
        self._manually_disabled_targets: set[str] = set()

    def settings(self) -> dict[str, Any]:
        return self.settings_store.load()

    def update_settings(
        self,
        *,
        auto_manage_virtual_display: bool | None = None,
        virtual_display_target_id: str | None | object = ...,
    ) -> dict[str, Any]:
        with self._lock:
            previous = self.settings_store.load()
            settings = self.settings_store.update(
                auto_manage_virtual_display=auto_manage_virtual_display,
                virtual_display_target_id=virtual_display_target_id,
            )
            self._generation += 1
            self._cancel_disable_timer()
            previous_target = previous["virtual_display_target_id"]
            next_target = settings["virtual_display_target_id"]
            target_changed = previous_target != next_target
            if target_changed or auto_manage_virtual_display is not None:
                self._manually_disabled_targets.clear()
            if previous_target and target_changed and previous_target in self._managed_target_ids:
                result = self._disable(previous_target)
                if not result.success:
                    logger.warning("Previous virtual display could not be disabled after target change: %s", result.message)
                self._managed_target_ids.discard(previous_target)
            if (
                settings["auto_manage_virtual_display"]
                and next_target
                and (target_changed or self._clients or self._managed_target_ids)
            ):
                self._ensure_enabled(next_target)
            return settings

    def _cancel_disable_timer(self) -> None:
        timer = self._disable_timer
        self._disable_timer = None
        if timer is not None:
            timer.cancel()

    def _ensure_enabled(self, target_id: str) -> DisplayOperationResult:
        result = self._enable(target_id)
        if result.success:
            self._managed_target_ids.add(target_id)
        else:
            logger.warning("Automatic virtual display enable was skipped: %s", result.message)
        return result

    def prepare_for_screen(self) -> DisplayOperationResult | None:
        with self._lock:
            settings = self.settings_store.load()
            target_id = settings["virtual_display_target_id"]
            if (
                not settings["auto_manage_virtual_display"]
                or not target_id
                or target_id in self._manually_disabled_targets
            ):
                return None
            self._cancel_disable_timer()
            self._generation += 1
            return self._ensure_enabled(target_id)

    def connect_client(self, client: object) -> DisplayOperationResult | None:
        with self._lock:
            client_id = id(client)
            if client_id in self._clients:
                return None
            self._clients.add(client_id)
            self._generation += 1
            self._cancel_disable_timer()
            settings = self.settings_store.load()
            target_id = settings["virtual_display_target_id"]
            if (
                not settings["auto_manage_virtual_display"]
                or not target_id
                or target_id in self._manually_disabled_targets
            ):
                return None
            return self._ensure_enabled(target_id)

    def disconnect_client(self, client: object) -> None:
        with self._lock:
            self._clients.discard(id(client))
            if self._clients:
                return
            settings = self.settings_store.load()
            target_id = settings["virtual_display_target_id"]
            if not settings["auto_manage_virtual_display"] or not target_id:
                return
            self._generation += 1
            generation = self._generation
            self._cancel_disable_timer()
            timer = self._timer_factory(
                self.grace_seconds,
                self._disable_if_idle,
                (generation, target_id),
            )
            timer.daemon = True
            self._disable_timer = timer
            timer.start()

    def _disable_if_idle(self, generation: int, target_id: str) -> None:
        with self._lock:
            if generation != self._generation or self._clients:
                return
            try:
                settings = self.settings_store.load()
            except VirtualDisplaySettingsError:
                logger.exception("Virtual display settings failed to load during delayed cleanup")
                return
            if (
                not settings["auto_manage_virtual_display"]
                or settings["virtual_display_target_id"] != target_id
            ):
                return
            result = self._disable(target_id)
            if not result.success:
                logger.warning("Automatic virtual display disable was skipped: %s", result.message)
            self._managed_target_ids.discard(target_id)
            self._disable_timer = None

    def set_selected_enabled(self, enabled: bool) -> DisplayOperationResult:
        if type(enabled) is not bool:
            return _failure("Sanal ekran durumu boolean olmalı.")
        with self._lock:
            settings = self.settings_store.load()
            target_id = settings["virtual_display_target_id"]
            if not target_id:
                return _failure("Önce tepsi menüsünden sanal ekran hedefi seçin.")
            target = next((item for item in self._targets() if item.target_id == target_id), None)
            if target is None:
                return _failure("Seçili sanal ekran hedefi bulunamadı.")
            if target.is_active == enabled:
                return DisplayOperationResult(True, "Sanal ekran durumu zaten güncel.", False)
            operation = self._enable if enabled else self._disable
            result = operation(target_id)
            if result.success:
                if enabled:
                    self._manually_disabled_targets.discard(target_id)
                    self._managed_target_ids.add(target_id)
                else:
                    self._manually_disabled_targets.add(target_id)
                    self._managed_target_ids.discard(target_id)
            return result

    def toggle_selected(self) -> DisplayOperationResult:
        with self._lock:
            settings = self.settings_store.load()
            target_id = settings["virtual_display_target_id"]
            if not target_id:
                return _failure("Önce tepsi menüsünden sanal ekran hedefi seçin.")
            target = next((item for item in self._targets() if item.target_id == target_id), None)
            if target is None:
                return _failure("Seçili sanal ekran hedefi bulunamadı.")
            return self.set_selected_enabled(not target.is_active)

    def status(self) -> dict[str, Any]:
        with self._lock:
            settings = self.settings_store.load()
            targets = self._targets()
            selected_id = settings["virtual_display_target_id"]
            selected = next((item for item in targets if item.target_id == selected_id), None)
            return {
                "supported": display_config_supported(),
                "auto_manage_virtual_display": settings["auto_manage_virtual_display"],
                "virtual_display_target_id": selected_id,
                "target": asdict(selected) if selected is not None else None,
                "active": bool(selected and selected.is_active),
                "manual_override": bool(selected_id in self._manually_disabled_targets),
                "connected_clients": len(self._clients),
            }

    def shutdown(self) -> None:
        with self._lock:
            self._generation += 1
            self._cancel_disable_timer()
            targets = set(self._managed_target_ids)
            try:
                settings = self.settings_store.load()
            except VirtualDisplaySettingsError:
                logger.exception("Virtual display settings failed to load during shutdown")
            else:
                if settings["auto_manage_virtual_display"] and settings["virtual_display_target_id"]:
                    targets.add(settings["virtual_display_target_id"])
            for target_id in targets:
                result = self._disable(target_id)
                if not result.success:
                    logger.warning("Virtual display shutdown cleanup was skipped: %s", result.message)
            self._managed_target_ids.clear()
            self._clients.clear()
