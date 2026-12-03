from __future__ import annotations

import unittest
from unittest.mock import Mock, patch

from backend.display_brightness import BrightnessService


class BrightnessTests(unittest.TestCase):
    def test_supported_monitor_is_read_and_only_selected_monitor_is_written(self):
        screen = Mock()
        screen.get_brightness.return_value = 42
        library = Mock()
        library.list_monitors_info.return_value = [{'name':'Desk','serial':'ABC','index':0,'method':type('WMI',(),{})}]
        library.Display.from_dict.return_value = screen
        with patch.dict('sys.modules', {'screen_brightness_control':library,'pythoncom':Mock()}):
            service = BrightnessService()
            data = service.state()
            self.assertEqual(data['monitors'][0]['brightness'],42)
            monitor_id = data['monitors'][0]['id']
            service.set(monitor_id,65)
            screen.set_brightness.assert_called_once_with(65)
            with self.assertRaises(ValueError):
                service.set('removed-monitor',50)
            self.assertEqual(screen.set_brightness.call_count,1)
            for value in (True,-1,101,3.2):
                with self.assertRaises(ValueError):service.set(monitor_id,value)

    def test_unsupported_screen_returns_honest_state(self):
        library=Mock()
        library.list_monitors_info.side_effect=RuntimeError('DDC unavailable')
        with patch.dict('sys.modules', {'screen_brightness_control':library,'pythoncom':Mock()}):
            self.assertFalse(BrightnessService().state()['available'])
