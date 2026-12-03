"""Read-only peripheral batteries. A receiver's presence is not a battery reading."""
from __future__ import annotations

import ctypes
import hashlib
import json
import os
import subprocess
import threading
import time

# Windows PowerShell's WinRT projection supplies live AEP connection state;
# PnP adds battery properties exposed by Bluetooth/HID drivers. No pairing/scanning.
POWERSHELL = r"""
$ErrorActionPreference='Stop'
[Console]::OutputEncoding=[System.Text.UTF8Encoding]::new($false)
$live=@{}
try {
 Add-Type -AssemblyName System.Runtime.WindowsRuntime
 $null=[Windows.Devices.Enumeration.DeviceInformation,Windows.Devices.Enumeration,ContentType=WindowsRuntime]
 $null=[Windows.Devices.Enumeration.DeviceInformationCollection,Windows.Devices.Enumeration,ContentType=WindowsRuntime]
 $null=[Windows.Devices.Enumeration.DeviceInformationKind,Windows.Devices.Enumeration,ContentType=WindowsRuntime]
 $null=[Windows.Devices.Bluetooth.BluetoothDevice,Windows.Devices.Bluetooth,ContentType=WindowsRuntime]
 $null=[Windows.Devices.Bluetooth.BluetoothLEDevice,Windows.Devices.Bluetooth,ContentType=WindowsRuntime]
 $selector='('+[Windows.Devices.Bluetooth.BluetoothDevice]::GetDeviceSelectorFromPairingState($true)+') OR ('+[Windows.Devices.Bluetooth.BluetoothLEDevice]::GetDeviceSelectorFromPairingState($true)+')'
 $props=[string[]]@('System.Devices.Aep.IsConnected','System.Devices.Aep.ContainerId','System.Devices.ContainerId','System.Devices.BatteryLife')
 $op=[Windows.Devices.Enumeration.DeviceInformation]::FindAllAsync($selector,$props,[Windows.Devices.Enumeration.DeviceInformationKind]::AssociationEndpoint)
 $method=[System.WindowsRuntimeSystemExtensions].GetMethods() | Where-Object { $_.Name -eq 'AsTask' -and $_.IsGenericMethod -and $_.GetParameters().Count -eq 1 -and $_.GetParameters()[0].ParameterType.Name -eq 'IAsyncOperation`1' } | Select-Object -First 1
 $task=$method.MakeGenericMethod([Windows.Devices.Enumeration.DeviceInformationCollection]).Invoke($null,@($op))
 if($task.Wait(4000)) { foreach($item in $task.Result) { $container=[string]$item.Properties['System.Devices.Aep.ContainerId']; if(!$container) { $container=[string]$item.Properties['System.Devices.ContainerId'] }; $entry=@{connected=$item.Properties['System.Devices.Aep.IsConnected'];percent=$item.Properties['System.Devices.BatteryLife'];name=$item.Name};if($container) { $live[$container]=$entry };if($item.Name) {$live['name:'+$item.Name]=$entry} } } else { $op.Cancel() }
} catch { }
$devices=@(Get-PnpDevice -PresentOnly | Where-Object { $_.Class -in @('Mouse','Keyboard','Bluetooth','AudioEndpoint','MEDIA') -or $_.FriendlyName -match 'headset|headphone|gamepad|controller|wireless|kablosuz|kulak' } | Select-Object -First 96)
$properties=@{}
if($devices.Count) { Get-PnpDeviceProperty -InstanceId $devices.InstanceId -KeyName 'DEVPKEY_Device_ContainerId','DEVPKEY_Device_BusReportedDeviceDesc','{104ea319-6ee2-4701-bd47-8ddbf425bbe5} 2','{49cd1f76-5626-4b17-a4e8-18b4aa1a2213} 10' -ErrorAction SilentlyContinue | ForEach-Object { if(!$properties.ContainsKey($_.InstanceId)) {$properties[$_.InstanceId]=@{}};$properties[$_.InstanceId][$_.KeyName]=$_.Data } }
$rows=@($devices | ForEach-Object {
 $d=$_; $p=$properties[$d.InstanceId];if(!$p) {$p=@{}}
 $container=[string]$p['DEVPKEY_Device_ContainerId'];$name=$d.FriendlyName
 if(!$name) { $name=[string]$p['DEVPKEY_Device_BusReportedDeviceDesc'] }; if(!$name) { return }
 if($name -match 'Bluetooth.*(Adapter|Radio)|Enumerator|RFCOMM|Hands-Free AG|AVRCP|Microsoft Bluetooth') { return }
 $battery=$p['{104ea319-6ee2-4701-bd47-8ddbf425bbe5} 2']
 if($null -eq $battery) { $battery=$p['{49cd1f76-5626-4b17-a4e8-18b4aa1a2213} 10'] }
 $bluetooth=$d.InstanceId -match '^BTH|^SWD\\MMDEVAPI' -and ($d.Class -eq 'Bluetooth' -or $d.InstanceId -match '^BTH')
 $connected=$null; if(!$bluetooth -and $d.Status -eq 'OK' -and $d.InstanceId -match '^USB\\' -and $name -notmatch 'receiver|dongle|alıcı') { $connected=$true }
 $entry=$live[$container];if(!$entry){$entry=$live['name:'+$name]}
 if($entry) { $connected=$entry.connected;if($entry.name){$name=$entry.name};if($null -eq $battery) {$battery=$entry.percent};$bluetooth=$true }
 $kind='device';if($d.Class -eq 'Mouse' -or $name -match 'mouse|fare') {$kind='mouse'} elseif($d.Class -eq 'Keyboard' -or $name -match 'keyboard|klavye') {$kind='keyboard'} elseif($name -match 'headset|headphone|kulak|earbud') {$kind='headphones'} elseif($name -match 'gamepad|controller|xbox|dualsense|dualshock') {$kind='gamepad'}
 if($kind -eq 'device' -and $null -eq $battery -and $d.Class -ne 'Bluetooth') { return }
 @{id=$d.InstanceId;container=$container;name=$name;kind=$kind;percent=$battery;connected=$connected;connection=$(if($bluetooth){'Bluetooth'}else{'USB / dongle'})}
})
ConvertTo-Json -InputObject $rows -Compress -Depth 4
"""


def normalize_devices(rows):
    result = {}
    for row in rows[:128]:
        if not isinstance(row, dict) or row.get('connected') is False:
            continue
        name = str(row.get('name') or 'Cihaz').strip()[:100]
        identity = str(row.get('container') or row.get('id') or name)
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
        rows = raw if isinstance(raw, list) else [raw] if isinstance(raw, dict) else []
    except (OSError, ValueError, subprocess.SubprocessError):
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

    def state(self):
        if not self.lock.acquire(blocking=False):
            return {'available':True, 'loading':True, 'devices':[], 'message':'Windows cihaz bilgileri okunuyor…'}
        try:
            if self.cached is not None and self.clock() < self.expires:
                return self.cached
            try:
                devices = normalize_devices(self.provider())
                payload = {'available':True, 'devices':devices, 'message':'Pil desteği cihazın ve sürücüsünün sunduğu bilgiye bağlıdır.'}
            except (OSError, ValueError, TypeError):
                payload = {'available':False, 'devices':[], 'message':'Cihaz pil bilgisi okunamadı. Windows ve destekli sürücüler gerekir.'}
            self.cached = payload
            self.expires = self.clock()+30
            return payload
        finally:
            self.lock.release()
