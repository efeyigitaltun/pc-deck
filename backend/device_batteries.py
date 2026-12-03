"""Read-only peripheral batteries. A receiver's presence is not a battery reading."""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import re
import subprocess
import threading
import time

# Windows PowerShell's WinRT projection supplies live AEP connection state;
# PnP adds battery properties exposed by Bluetooth/HID drivers. No pairing/scanning.
POWERSHELL = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
Add-Type -AssemblyName System.Runtime.WindowsRuntime
$null=[Windows.Devices.Enumeration.DeviceInformation,Windows.Devices.Enumeration,ContentType=WindowsRuntime]
$null=[Windows.Devices.Enumeration.DeviceInformationCollection,Windows.Devices.Enumeration,ContentType=WindowsRuntime]
$null=[Windows.Devices.Enumeration.DeviceInformationKind,Windows.Devices.Enumeration,ContentType=WindowsRuntime]
$null=[Windows.Devices.Bluetooth.BluetoothDevice,Windows.Devices.Bluetooth,ContentType=WindowsRuntime]
$null=[Windows.Devices.Bluetooth.BluetoothLEDevice,Windows.Devices.Bluetooth,ContentType=WindowsRuntime]
$selector='(('+[Windows.Devices.Bluetooth.BluetoothDevice]::GetDeviceSelectorFromPairingState($true)+') OR ('+[Windows.Devices.Bluetooth.BluetoothLEDevice]::GetDeviceSelectorFromPairingState($true)+')) AND System.Devices.Aep.IsConnected:=System.StructuredQueryType.Boolean#True'
$op=[Windows.Devices.Enumeration.DeviceInformation]::FindAllAsync($selector,[string[]]@(),[Windows.Devices.Enumeration.DeviceInformationKind]::AssociationEndpoint)
$method=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
$task=$method.MakeGenericMethod([Windows.Devices.Enumeration.DeviceInformationCollection]).Invoke($null,@($op))
if(!$task.Wait(4000)) {$op.Cancel();throw 'Bluetooth bağlantı sorgusu zaman aşımına uğradı.'}
# Query filtering establishes connection; do not JSON-serialize boxed WinRT properties.
$endpoints=@($task.Result | ForEach-Object { @{id=$_.Id;name=$_.Name;connected=$true} })
$devices=@(Get-PnpDevice -PresentOnly | Where-Object { $_.Class -in @('Mouse','Keyboard','Bluetooth','AudioEndpoint','MEDIA','HIDClass') -or ($_.Class -eq 'System' -and $_.InstanceId -match '^BTH' -and $_.FriendlyName -match 'Hands-Free|kulak') } | Select-Object -First 512)
$properties=@{}
if($devices.Count) { Get-PnpDeviceProperty -InstanceId $devices.InstanceId -KeyName 'DEVPKEY_Device_ContainerId','DEVPKEY_Device_BusReportedDeviceDesc','{104ea319-6ee2-4701-bd47-8ddbf425bbe5} 2','{49cd1f76-5626-4b17-a4e8-18b4aa1a2213} 10' -ErrorAction SilentlyContinue | ForEach-Object { if(!$properties.ContainsKey($_.InstanceId)) {$properties[$_.InstanceId]=@{}};$properties[$_.InstanceId][$_.KeyName]=$_.Data } }
$rows=@($devices | ForEach-Object {
 $d=$_;$p=$properties[$d.InstanceId];if(!$p){$p=@{}}
 $name=$d.FriendlyName;if(!$name){$name=[string]$p['DEVPKEY_Device_BusReportedDeviceDesc']}
 $battery=$p['{104ea319-6ee2-4701-bd47-8ddbf425bbe5} 2'];if($null -eq $battery){$battery=$p['{49cd1f76-5626-4b17-a4e8-18b4aa1a2213} 10']}
 # A USB receiver proves only its own presence, not that a wireless peripheral is on.
 $connected=$d.Status -eq 'OK' -and $d.InstanceId -match '^USB\\' -and $d.Class -in @('Mouse','Keyboard') -and $name -notmatch 'receiver|dongle|alıcı'
 @{id=$d.InstanceId;name=$name;container=[string]$p['DEVPKEY_Device_ContainerId'];class=$d.Class;percent=$battery;connected=$connected;connection='USB'}
})
ConvertTo-Json -InputObject @{bluetooth=$endpoints;pnp=$rows} -Compress -Depth 4
"""


def device_address(identity):
    value = str(identity or '')
    colon = re.findall(r'(?:[0-9a-f]{2}:){5}[0-9a-f]{2}', value, flags=re.IGNORECASE)
    if colon:
        return colon[-1].replace(':', '').lower()
    root = re.search(r'^BTH(?:ENUM|LE)\\DEV_([0-9A-F]{12})(?:\\|$)', value, flags=re.IGNORECASE)
    return root.group(1).lower() if root else ''


def container_key(value):
    key = str(value or '').strip('{}').lower()
    return '' if key in ('', '00000000-0000-0000-0000-000000000000', '00000000-0000-0000-ffff-ffffffffffff') else key


def device_kind(node):
    name = str(node.get('name') or '').casefold()
    category = node.get('class')
    if category == 'Mouse' or 'mouse' in name or 'fare' in name:
        return 'mouse'
    if category == 'Keyboard' or 'keyboard' in name or 'klavye' in name:
        return 'keyboard'
    if any(word in name for word in ('headphone', 'headset', 'kulak', 'earbud')):
        return 'headphones'
    if any(word in name for word in ('gamepad', 'dualsense', 'dualshock', 'xbox', 'wireless controller')):
        return 'gamepad'
    return 'device'


def connected_devices(endpoints, nodes):
    """Anchor Bluetooth rows in a live endpoint, then enrich from its physical container."""
    nodes = [row for row in nodes[:512] if isinstance(row, dict)]
    result = []
    bluetooth_containers = set()
    for endpoint in endpoints[:128]:
        if not isinstance(endpoint, dict) or endpoint.get('connected') is not True:
            continue
        address = device_address(endpoint.get('id'))
        roots = [row for row in nodes if address and device_address(row.get('id')) == address]
        containers = {container_key(row.get('container')) for row in roots} - {''}
        bluetooth_containers.update(containers)
        related = roots + [row for row in nodes if container_key(row.get('container')) in containers]
        priority = {'device':0, 'keyboard':1, 'mouse':2, 'gamepad':3, 'headphones':4}
        kinds = [device_kind(endpoint)] + [device_kind(row) for row in related if row.get('class') in ('Mouse', 'Keyboard', 'AudioEndpoint', 'MEDIA', 'HIDClass')]
        kind = max(kinds, key=priority.get)
        battery = next((row['percent'] for row in related if type(row.get('percent')) in (int, float) and 0 <= row['percent'] <= 100), None)
        result.append({'id':address or endpoint.get('id'), 'container':min(containers) if containers else '',
                       'name':endpoint.get('name') or 'Bluetooth cihazı', 'kind':kind, 'connected':True,
                       'percent':battery, 'connection':'Bluetooth'})
    # Only directly confirmed USB peripherals; omit unresolved receiver/HID interfaces.
    for row in nodes:
        if row.get('connected') is not True or container_key(row.get('container')) in bluetooth_containers:
            continue
        if not str(row.get('id') or '').upper().startswith('USB\\') or row.get('class') not in ('Mouse', 'Keyboard'):
            continue
        if re.search(r'receiver|dongle|alıcı', str(row.get('name') or ''), re.IGNORECASE):
            continue
        result.append({**row, 'kind':device_kind(row), 'connection':'USB'})
    return result


def normalize_devices(rows):
    result = {}
    for row in rows[:128]:
        if not isinstance(row, dict) or row.get('connected') is not True:
            continue
        name = str(row.get('name') or 'Cihaz').strip()[:100]
        identity = str(container_key(row.get('container')) or row.get('id') or name)
        # The all-zero GUID does not identify a physical device.
        if identity.strip('{}0-') == '':
            identity = str(row.get('id') or name)
        key = hashlib.sha256(identity.casefold().encode()).hexdigest()[:20]
        value = row.get('percent')
        percent = int(value) if type(value) in (int, float) and 0 <= value <= 100 else None
        item = {'id': key, 'name': name, 'kind': row.get('kind') if row.get('kind') in ('mouse', 'keyboard', 'headphones', 'gamepad') else 'device',
                'percent': percent, 'level': row.get('level') if row.get('level') in ('empty', 'low', 'medium', 'full', 'wired') else None,
                'connected': row.get('connected') if type(row.get('connected')) is bool else None,
                'connection': str(row.get('connection') or 'Bilinmiyor')[:32]}
        old = result.get(key)
        if old:
            if old['percent'] is not None and percent is None:
                continue
            if item['kind'] == 'device':
                item['kind'] = old['kind']
            if item['connected'] is None:
                item['connected'] = old['connected']
        result[key] = item
    return list(result.values())[:48]


def xinput_devices():
    class Battery(ctypes.Structure):
        _fields_ = [('type', ctypes.c_ubyte), ('level', ctypes.c_ubyte)]
    library = ctypes.WinDLL('xinput1_4.dll')
    get = library.XInputGetBatteryInformation
    get.argtypes = [ctypes.c_uint, ctypes.c_ubyte, ctypes.POINTER(Battery)]
    get.restype = ctypes.c_uint
    rows = []
    for index in range(4):
        battery = Battery()
        if get(index, 0, ctypes.byref(battery)) != 0 or battery.type == 0:
            continue
        level = 'wired' if battery.type == 1 else {0:'empty', 1:'low', 2:'medium', 3:'full'}.get(battery.level) if battery.type in (2, 3) else None
        rows.append({'id':f'xinput-{index}', 'name':f'Xbox uyumlu gamepad · {index+1}', 'kind':'gamepad', 'percent':None, 'level':level, 'connected':True, 'connection':'XInput'})
    return rows


def windows_devices():
    if os.name != 'nt':
        raise OSError('Windows gerekir')
    rows, failures = [], 0
    try:
        completed = subprocess.run(['powershell.exe', '-NoProfile', '-NonInteractive', '-Command', POWERSHELL],
                                   capture_output=True, encoding='utf-8', errors='replace', timeout=18,
                                   creationflags=getattr(subprocess, 'CREATE_NO_WINDOW', 0), check=True)
        raw = json.loads(completed.stdout.lstrip('\ufeff'))
        if not isinstance(raw, dict):
            raise TypeError('Invalid device snapshot')
        rows = connected_devices(raw.get('bluetooth', []), raw.get('pnp', []))
    except (OSError, ValueError, TypeError, subprocess.SubprocessError):
        failures += 1
    try:
        pads = xinput_devices()
        # XInput's live reading supersedes unknown PnP interfaces of Xbox pads.
        if pads:
            rows = [r for r in rows if not (r.get('kind') == 'gamepad' and 'xbox' in str(r.get('name')).lower() and r.get('percent') is None)]
        rows.extend(pads)
    except (OSError, AttributeError):
        failures += 1
    if failures == 2 or failures and not rows:
        raise OSError('Windows cihaz sağlayıcıları kullanılamıyor')
    return rows


class BatteryService:
    def __init__(self, provider=None, clock=time.monotonic):
        self.provider = provider or windows_devices
        self.clock = clock
        self.lock = threading.Lock()
        self.cached = None
        self.expires = 0

    def state(self, force=False):
        if not self.lock.acquire(blocking=False):
            return {'available':True, 'loading':True, 'devices':[], 'message':'Windows cihaz bilgileri okunuyor…'}
        try:
            if not force and self.cached is not None and self.clock() < self.expires:
                return self.cached
            try:
                devices = normalize_devices(self.provider())
                payload = {'available':True, 'devices':devices, 'message':'Pil desteği cihazın ve sürücüsünün sunduğu bilgiye bağlıdır.'}
            except (OSError, ValueError, TypeError):
                payload = {'available':False, 'devices':[], 'message':'Cihaz pil bilgisi okunamadı. Windows ve destekli sürücüler gerekir.'}
            self.cached = payload
            self.expires = self.clock()+5
            return payload
        finally:
            self.lock.release()
