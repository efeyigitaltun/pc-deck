"""Hardware brightness via WMI/DDC/CI; never simulate monitor dimming."""
from __future__ import annotations

import gc
import hashlib
import threading
from contextlib import contextmanager

from .desktop_services import DesktopError


class BrightnessService:
    def __init__(self):
        self.lock = threading.Lock()

    @staticmethod
    @contextmanager
    def library():
        import pythoncom
        import screen_brightness_control

        pythoncom.CoInitialize()
        try:
            yield screen_brightness_control
        finally:
            # WMI dispatch objects contain cycles; release them inside the COM apartment.
            gc.collect()
            pythoncom.CoUninitialize()

    @staticmethod
    def identifier(info):
        method = getattr(info.get('method'), '__name__', '')
        identity = info.get('edid') or info.get('serial') or f"{info.get('name')}:{info.get('index')}"
        return hashlib.sha256(f'{method}:{identity}'.encode()).hexdigest()[:20]

    def state(self):
        with self.lock:
            try:
                with self.library() as library:
                    monitors = []
                    for info in library.list_monitors_info()[:16]:
                        item = {'id': self.identifier(info), 'name': str(info.get('name') or 'Monitör')[:100], 'available': False, 'brightness': None}
                        try:
                            value = library.Display.from_dict(info).get_brightness()
                            item.update(available=True, brightness=max(0, min(100, int(value))))
                        except Exception:  # noqa: BLE001 - COM/DDC drivers expose heterogeneous exceptions.
                            item['message'] = 'Bu monitör parlaklık kontrolünü desteklemiyor.'
                        monitors.append(item)
                    return {'available': any(item['available'] for item in monitors), 'monitors': monitors, 'message': 'Harici monitörde DDC/CI açık olmalı.'}
            except Exception:  # noqa: BLE001 - Optional native providers must leave a usable dashboard.
                return {'available': False, 'monitors': [], 'message': 'Parlaklık kontrolü kullanılamıyor. WMI/DDC/CI destekli monitör gerekir.'}

    def set(self, monitor_id, value):
        if not isinstance(monitor_id, str) or not monitor_id or type(value) is not int or not 0 <= value <= 100:
            raise DesktopError('Monitör ve 0–100 arasında tam sayı parlaklık belirtin.')
        with self.lock:
            try:
                with self.library() as library:
                    info = next((item for item in library.list_monitors_info()[:16] if self.identifier(item) == monitor_id), None)
                    if info is None:
                        raise DesktopError('Monitör artık bağlı değil; listeyi yenileyin.')
                    display = library.Display.from_dict(info)
                    display.set_brightness(value)
                    actual = display.get_brightness()
                    return {'id': monitor_id, 'brightness': max(0, min(100, int(actual)))}
            except DesktopError:
                raise
            except Exception as exc:
                raise DesktopError('Monitör parlaklığı değiştirilemedi. Monitörde DDC/CI desteğini kontrol edin.') from exc
