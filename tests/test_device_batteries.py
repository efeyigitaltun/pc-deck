import unittest
from unittest.mock import Mock, patch

from backend.device_batteries import (
    BatteryService,
    connected_devices,
    normalize_devices,
    xinput_devices,
)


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
        self.assertEqual(len(devices),1)
        self.assertEqual(devices[0]['percent'],0)

    def test_only_explicitly_connected_devices_are_visible(self):
        devices=normalize_devices([{'id':'on','connected':True}, {'id':'off','connected':False},
                                   {'id':'unknown','connected':None}, {'id':'boxed','connected':{}},
                                   {'id':'truthy','connected':1}, {'id':'missing'}])
        self.assertEqual(len(devices),1)

    def test_connected_bluetooth_headset_uses_audio_child_metadata(self):
        endpoints=[{'id':'Bluetooth#Bluetooth11:22:33:44:55:66-aa:bb:cc:dd:ee:ff','name':'Brand R50i','connected':True}]
        nodes=[{'id':r'BTHENUM\DEV_AABBCCDDEEFF\root','name':'Brand R50i','container':'{physical}', 'class':'Bluetooth'},
               {'id':'audio','name':'Kulaklık (Brand R50i Hands-Free)','container':'physical','class':'AudioEndpoint'},
               {'id':'battery','container':'physical','percent':74},
               {'id':'old','name':'Old headphones','container':'old','class':'AudioEndpoint'}]
        result=normalize_devices(connected_devices(endpoints,nodes))
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['name'],'Brand R50i')
        self.assertEqual(result[0]['kind'],'headphones')
        self.assertEqual(result[0]['percent'],74)

    def test_connected_headset_does_not_require_a_pnp_name_match_or_battery(self):
        result=normalize_devices(connected_devices([{'id':'Bluetooth#Bluetooth11:22:33:44:55:66-aa:bb:cc:dd:ee:ff','name':'Headphones','connected':True}],[]))
        self.assertEqual(len(result),1)
        self.assertIsNone(result[0]['percent'])

    def test_cache_refresh_removes_disconnected_device(self):
        provider=Mock(side_effect=[[{'id':'one','connected':True}],[]])
        service=BatteryService(provider=provider,clock=lambda:100)
        self.assertEqual(len(service.state()['devices']),1)
        self.assertEqual(service.state(force=True)['devices'],[])

    def test_unplugged_receiver_and_system_controllers_are_not_peripherals(self):
        nodes=[{'id':r'USB\VID_1111','class':'MEDIA','name':'Wireless audio bridge','connected':True},
               {'id':r'PCI\controller','class':'System','name':'USB Host Controller','connected':True},
               {'id':r'USB\VID_2222','class':'Mouse','name':'Mouse receiver','connected':True}]
        self.assertEqual(connected_devices([],nodes),[])

    def test_connection_cache_expires_after_five_seconds(self):
        now=[100]
        provider=Mock(side_effect=[[{'id':'one','connected':True}],[]])
        service=BatteryService(provider=provider,clock=lambda:now[0])
        self.assertEqual(len(service.state()['devices']),1)
        now[0]+=5.1
        self.assertEqual(service.state()['devices'],[])

    def test_matching_uses_identity_instead_of_shared_product_name(self):
        endpoints=[{'id':'Bluetooth#11:22:33:44:55:66-aa:bb:cc:dd:ee:ff','name':'Same product','connected':True}]
        nodes=[{'id':r'BTHENUM\DEV_AABBCCDDEEFF\root','container':'active','percent':20},
               {'id':r'BTHENUM\DEV_001122334455\root','container':'old','name':'Same product','percent':90}]
        result=connected_devices(endpoints,nodes)
        self.assertEqual(len(result),1)
        self.assertEqual(result[0]['percent'],20)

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
