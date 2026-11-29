from __future__ import annotations

import unittest
from unittest.mock import Mock

from backend.device_registry import ActiveDeviceRegistry


class ActiveDeviceRegistryTests(unittest.TestCase):
    def test_control_and_screen_connections_for_one_token_count_as_one_device(self) -> None:
        registry = ActiveDeviceRegistry()
        registry.set_identity("device-token", "Redmi Note 9", "192.168.1.42")
        control_socket = object()
        screen_socket = object()
        changed = Mock()
        registry.set_change_callback(changed)

        registry.connect("device-token", control_socket, "Redmi Note 9", "192.168.1.42")
        registry.connect("device-token", screen_socket, "Redmi Note 9", "192.168.1.42")

        self.assertEqual(len(registry.snapshot()), 1)
        self.assertEqual(registry.snapshot()[0].name, "Redmi Note 9")
        self.assertEqual(registry.snapshot()[0].address, "192.168.1.42")
        self.assertEqual(changed.call_count, 2)

        registry.disconnect(control_socket)
        self.assertEqual(len(registry.snapshot()), 1)
        registry.disconnect(screen_socket)
        self.assertEqual(registry.snapshot(), [])
        self.assertEqual(changed.call_count, 4)

    def test_device_labels_are_cleaned_and_bounded(self) -> None:
        registry = ActiveDeviceRegistry()
        registry.connect("token", object(), "  Tablet\n\u0000Name  " + "x" * 80, "10.0.0.5")
        device = registry.snapshot()[0]
        self.assertEqual(device.name, ("Tablet Name " + "x" * 80)[:48])
        self.assertLessEqual(len(device.name), 48)

    def test_disconnect_for_unknown_socket_is_noop(self) -> None:
        registry = ActiveDeviceRegistry()
        registry.disconnect(object())
        self.assertEqual(registry.snapshot(), [])


if __name__ == "__main__":
    unittest.main()
