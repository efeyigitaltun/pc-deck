import unittest
from unittest.mock import Mock, patch

from backend.device_batteries import BatteryService, normalize_devices, xinput_devices


class BatteryTests(unittest.TestCase):
    def test_unknown_xinput_battery_is_not_reported_as_empty(self):
        def get(index, kind, pointer):
            pointer._obj.type=255
            pointer._obj.level=0
            return 0 if index==0 else 1167
        library=Mock()
        library.XInputGetBatteryInformation.side_effect=get
        with patch('backend.device_batteries.ctypes.WinDLL',return_value=library,create=True):
            self.assertIsNone(xinput_devices()[0]['level'])

    def test_concurrent_read_reports_loading_without_blocking(self):
        service=BatteryService(provider=list)
        service.lock.acquire()
        try:
            self.assertTrue(service.state()['loading'])
        finally:
            service.lock.release()

    def test_percent_zero_unknown_and_duplicate_interfaces(self):
        rows=[{'id':'one','container':'same','name':'Mouse','kind':'mouse','percent':0,'connected':True},
              {'id':'two','container':'same','name':'HID','percent':None,'connected':True},
              {'id':'three','name':'Headset','percent':101,'connected':None},
              {'id':'off','name':'Old','percent':55,'connected':False}]
        devices=normalize_devices(rows)
        self.assertEqual(len(devices),2)
        self.assertEqual(devices[0]['percent'],0)
        self.assertIsNone(devices[1]['percent'])
        self.assertIsNone(devices[1]['connected'])

    def test_cache_and_failure_do_not_fabricate_battery(self):
        provider=Mock(return_value=[{'id':'pad','name':'Pad','kind':'gamepad','level':'low','percent':None,'connected':True}])
        service=BatteryService(provider=provider,clock=lambda:100)
        self.assertEqual(service.state()['devices'][0]['level'],'low')
        self.assertIsNone(service.state()['devices'][0]['percent'])
        self.assertEqual(provider.call_count,1)
        failed=BatteryService(provider=Mock(side_effect=OSError('no provider')))
        self.assertFalse(failed.state()['available'])
        self.assertEqual(failed.state()['devices'],[])

    def test_invalid_percent_and_name_are_bounded(self):
        device=normalize_devices([{'id':'x','name':'a'*500,'percent':True,'kind':'evil','connected':True}])[0]
        self.assertIsNone(device['percent'])
        self.assertEqual(len(device['name']),100)
        self.assertEqual(device['kind'],'device')
