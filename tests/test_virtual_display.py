from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
from unittest.mock import Mock, patch

from backend import virtual_display as virtual


def make_path_record(
    target_id: str,
    *,
    active: bool,
    source_id: int,
    target_index: int,
    x: int | None = None,
    y: int | None = None,
    available: bool = True,
    mode_offset: int = 0,
) -> tuple[virtual._DisplayPathRecord, list[virtual._DisplayConfigModeInfo]]:
    path = virtual._DisplayConfigPathInfo()
    path.sourceInfo.adapterId.LowPart = 1
    path.sourceInfo.adapterId.HighPart = 0
    path.sourceInfo.id = source_id
    path.sourceInfo.modeInfoIdx = virtual.DISPLAYCONFIG_PATH_MODE_IDX_INVALID
    path.targetInfo.adapterId.LowPart = 2
    path.targetInfo.adapterId.HighPart = 0
    path.targetInfo.id = target_index
    path.targetInfo.modeInfoIdx = virtual.DISPLAYCONFIG_PATH_MODE_IDX_INVALID
    path.targetInfo.targetAvailable = available
    path.flags = virtual.DISPLAYCONFIG_PATH_ACTIVE if active else 0
    modes: list[virtual._DisplayConfigModeInfo] = []

    if active:
        source_mode = virtual._DisplayConfigModeInfo()
        source_mode.infoType = virtual.DISPLAYCONFIG_MODE_INFO_TYPE_SOURCE
        source_mode.id = source_id
        source_mode.adapterId = path.sourceInfo.adapterId
        source_mode.sourceMode.position.x = x or 0
        source_mode.sourceMode.position.y = y or 0
        source_mode.sourceMode.width = 1920
        source_mode.sourceMode.height = 1080
        path.sourceInfo.modeInfoIdx = mode_offset + len(modes)
        modes.append(source_mode)

        target_mode = virtual._DisplayConfigModeInfo()
        target_mode.infoType = virtual.DISPLAYCONFIG_MODE_INFO_TYPE_TARGET
        target_mode.id = target_index
        target_mode.adapterId = path.targetInfo.adapterId
        target_mode.targetMode.targetVideoSignalInfo.activeSize = virtual._Size(1920, 1080)
        path.targetInfo.modeInfoIdx = mode_offset + len(modes)
        modes.append(target_mode)

    record = virtual._DisplayPathRecord(
        target_id=target_id,
        raw=path,
        monitor_name=target_id,
        adapter_name="Virtual Display Adapter" if "virtual" in target_id else "GPU",
        device_path="",
        is_active=active,
        is_available=available,
        is_primary=active and x == 0 and y == 0,
        source_x=x if active else None,
        source_y=y if active else None,
    )
    return record, modes


class FakeTimer:
    def __init__(self, interval, function, args) -> None:
        self.interval = interval
        self.function = function
        self.args = args
        self.daemon = False
        self.started = False
        self.cancelled = False

    def start(self) -> None:
        self.started = True

    def cancel(self) -> None:
        self.cancelled = True

    def fire(self) -> None:
        if self.started and not self.cancelled:
            self.function(*self.args)


class VirtualDisplayTests(unittest.TestCase):
    def test_non_windows_operations_are_safe_noops(self) -> None:
        with patch.object(virtual, "_is_windows", return_value=False):
            self.assertEqual(virtual.list_display_targets(), [])
            self.assertFalse(virtual.enable_virtual_display("target").success)
            self.assertFalse(virtual.disable_virtual_display("target").success)

    def test_settings_default_to_disabled_and_persist_target(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            store = virtual.VirtualDisplaySettingsStore(Path(temporary_directory) / "settings.json")
            self.assertEqual(store.load(), {
                "auto_manage_virtual_display": False,
                "virtual_display_target_id": None,
            })
            saved = store.update(
                auto_manage_virtual_display=True,
                virtual_display_target_id="adapter:target",
            )
            self.assertTrue(saved["auto_manage_virtual_display"])
            self.assertEqual(store.load(), saved)

    def test_virtual_target_patterns_are_recognized(self) -> None:
        for name in ("Virtual Display", "IddSampleDriver", "IDD Adapter", "Parsec", "spacedesk", "SudoMaker"):
            with self.subTest(name=name):
                self.assertTrue(virtual._is_virtual_name(name))
        self.assertFalse(virtual._is_virtual_name("Dell U2720Q", "NVIDIA GPU"))

    def test_list_targets_includes_inactive_paths_and_classifies_virtual_displays(self) -> None:
        active, active_modes = make_path_record("active", active=True, source_id=0, target_index=0, x=0, y=0)
        inactive, inactive_modes = make_path_record(
            "Virtual Display", active=False, source_id=1, target_index=1,
        )
        config = virtual._DisplayConfiguration([active, inactive], active_modes + inactive_modes)
        with patch.object(virtual, "_is_windows", return_value=True), patch.object(
            virtual, "_query_display_configuration", return_value=config,
        ):
            targets = virtual.list_display_targets()
        self.assertEqual(len(targets), 2)
        target = next(item for item in targets if item.target_id == "Virtual Display")
        self.assertFalse(target.is_active)
        self.assertTrue(target.is_virtual)

    def test_primary_display_is_never_disabled(self) -> None:
        primary, primary_modes = make_path_record(
            "primary", active=True, source_id=0, target_index=0, x=0, y=0,
        )
        secondary, secondary_modes = make_path_record(
            "secondary", active=True, source_id=1, target_index=1, x=1920, y=0,
            mode_offset=len(primary_modes),
        )
        configuration = virtual._DisplayConfiguration(
            [primary, secondary], primary_modes + secondary_modes,
        )
        apply = Mock()
        with patch.object(virtual, "_is_windows", return_value=True), patch.object(
            virtual, "_query_display_configuration", return_value=configuration,
        ), patch.object(virtual, "_apply_display_configuration", apply):
            result = virtual.disable_virtual_display("primary")
        self.assertFalse(result.success)
        self.assertIn("Birincil", result.message)
        apply.assert_not_called()

    def test_last_active_display_is_never_disabled(self) -> None:
        only, modes = make_path_record(
            "virtual-only", active=True, source_id=1, target_index=1, x=1920, y=0,
        )
        configuration = virtual._DisplayConfiguration([only], modes)
        apply = Mock()
        with patch.object(virtual, "_is_windows", return_value=True), patch.object(
            virtual, "_query_display_configuration", return_value=configuration,
        ), patch.object(virtual, "_apply_display_configuration", apply):
            result = virtual.disable_virtual_display("virtual-only")
        self.assertFalse(result.success)
        self.assertIn("Son aktif ekran", result.message)
        apply.assert_not_called()

    def test_disable_applies_only_the_remaining_active_paths(self) -> None:
        primary, primary_modes = make_path_record(
            "primary", active=True, source_id=0, target_index=0, x=0, y=0,
        )
        virtual_path, virtual_modes = make_path_record(
            "virtual", active=True, source_id=1, target_index=1, x=1920, y=0,
            mode_offset=len(primary_modes),
        )
        configuration = virtual._DisplayConfiguration(
            [primary, virtual_path], primary_modes + virtual_modes,
        )
        applied = Mock()
        with patch.object(virtual, "_is_windows", return_value=True), patch.object(
            virtual, "_query_display_configuration", return_value=configuration,
        ), patch.object(virtual, "_apply_display_configuration", applied):
            result = virtual.disable_virtual_display("virtual")
        self.assertTrue(result.success)
        self.assertTrue(result.changed)
        paths, _modes = applied.call_args.args
        self.assertEqual(len(paths), 1)
        self.assertEqual(paths[0].targetInfo.id, 0)
        self.assertTrue(paths[0].flags & virtual.DISPLAYCONFIG_PATH_ACTIVE)

    def test_enable_adds_available_target_to_right_of_current_desktop(self) -> None:
        primary, modes = make_path_record(
            "primary", active=True, source_id=0, target_index=0, x=0, y=0,
        )
        inactive, _inactive_modes = make_path_record(
            "virtual", active=False, source_id=1, target_index=1,
        )
        configuration = virtual._DisplayConfiguration([primary, inactive], modes)
        preferred = virtual._TargetPreferredMode()
        preferred.width = 1280
        preferred.height = 720
        applied = Mock()
        with patch.object(virtual, "_is_windows", return_value=True), patch.object(
            virtual, "_query_display_configuration", return_value=configuration,
        ), patch.object(virtual, "_load_user32", return_value=object()), patch.object(
            virtual, "_target_preferred_mode", return_value=preferred,
        ), patch.object(virtual, "_apply_display_configuration", applied):
            result = virtual.enable_virtual_display("virtual")
        self.assertTrue(result.success, result.message)
        paths, _modes = applied.call_args.args
        self.assertEqual(len(paths), 2)
        new_path = next(path for path in paths if path.targetInfo.id == 1)
        source = _modes[new_path.sourceInfo.modeInfoIdx].sourceMode
        self.assertEqual((source.position.x, source.position.y), (1920, 0))
        self.assertEqual((source.width, source.height), (1280, 720))
        self.assertTrue(new_path.flags & virtual.DISPLAYCONFIG_PATH_ACTIVE)

    def test_reconnect_cancels_ten_second_grace_disable(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            store = virtual.VirtualDisplaySettingsStore(Path(temporary_directory) / "settings.json")
            store.update(auto_manage_virtual_display=True, virtual_display_target_id="virtual")
            timers: list[FakeTimer] = []

            def timer_factory(interval, function, args):
                timer = FakeTimer(interval, function, args)
                timers.append(timer)
                return timer

            manager = virtual.VirtualDisplayLifecycle(
                store,
                enable=Mock(return_value=virtual.DisplayOperationResult(True, "open", True)),
                disable=Mock(return_value=virtual.DisplayOperationResult(True, "closed", True)),
                timer_factory=timer_factory,
            )
            first_client = object()
            next_client = object()
            manager.connect_client(first_client)
            manager.disconnect_client(first_client)
            self.assertEqual(timers[0].interval, 10.0)
            manager.connect_client(next_client)
            self.assertTrue(timers[0].cancelled)
            timers[0].fire()
            manager._disable.assert_not_called()

    def test_shutdown_immediately_disables_managed_target(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            store = virtual.VirtualDisplaySettingsStore(Path(temporary_directory) / "settings.json")
            store.update(auto_manage_virtual_display=True, virtual_display_target_id="virtual")
            disable = Mock(return_value=virtual.DisplayOperationResult(True, "closed", True))
            manager = virtual.VirtualDisplayLifecycle(
                store,
                enable=Mock(return_value=virtual.DisplayOperationResult(True, "open", True)),
                disable=disable,
            )
            manager.connect_client(object())
            manager.shutdown()
        disable.assert_called_once_with("virtual")

    def test_grace_expiry_disables_target_after_all_clients_disconnect(self) -> None:
        with tempfile.TemporaryDirectory() as temporary_directory:
            store = virtual.VirtualDisplaySettingsStore(Path(temporary_directory) / "settings.json")
            store.update(auto_manage_virtual_display=True, virtual_display_target_id="virtual")
            timers: list[FakeTimer] = []

            def timer_factory(interval, function, args):
                timer = FakeTimer(interval, function, args)
                timers.append(timer)
                return timer

            disable = Mock(return_value=virtual.DisplayOperationResult(True, "closed", True))
            manager = virtual.VirtualDisplayLifecycle(
                store,
                enable=Mock(return_value=virtual.DisplayOperationResult(True, "open", True)),
                disable=disable,
                timer_factory=timer_factory,
            )
            client = object()
            manager.connect_client(client)
            manager.disconnect_client(client)
            timers[0].fire()
            disable.assert_called_once_with("virtual")


if __name__ == "__main__":
    unittest.main()
