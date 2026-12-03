from __future__ import annotations

import io
import unittest
from unittest.mock import Mock, patch

from backend.widget_services import WidgetServices, clean_media_text, matching_track


class WidgetServiceTests(unittest.TestCase):
    def test_automatic_city_uses_coarse_location_and_caches(self):
        service=WidgetServices()
        service.get_json=Mock(return_value={'success':True,'city':'Van','latitude':38.4938,'longitude':43.3848,'ip':'private'})
        city=service.auto_city()
        self.assertEqual(city['name'],'Van')
        self.assertEqual(city['latitude'],38.49)
        self.assertNotIn('ip',city)
        self.assertEqual(service.auto_city(),city)
        self.assertEqual(service.get_json.call_count,1)
    def test_matching_cover_is_resized_hashed_and_cached(self):
        from PIL import Image
        image = io.BytesIO()
        Image.new('RGB', (600,600), '#40305a').save(image, 'PNG')
        service = WidgetServices()
        service.get_json = Mock(return_value={'results':[{'trackName':'Song','artistName':'Artist','artworkUrl100':'https://is1-ssl.mzstatic.com/image/100x100bb.jpg','trackViewUrl':'https://music.apple.com/us/song/123'}]})
        with patch('backend.widget_services.fetch_bytes', return_value=image.getvalue()) as fetch:
            result = service.artwork('Song (Official Video)', 'Artist - Topic')
            self.assertTrue(result['artwork'].startswith('data:image/jpeg;base64,'))
            self.assertEqual(len(result['artwork_hash']), 16)
            self.assertEqual(service.artwork('Song','Artist'), result)
            fetch.assert_called_once_with('https://is1-ssl.mzstatic.com/image/600x600bb.jpg',5*1024*1024)

    def test_failed_catalog_is_negative_cached(self):
        service = WidgetServices()
        service.get_json = Mock(side_effect=OSError('offline'))
        self.assertEqual(service.artwork('Song','Artist')['artwork'], '')
        service.artwork('Song','Artist')
        self.assertEqual(service.get_json.call_count,1)

    def test_title_cleanup_and_conservative_match(self):
        self.assertEqual(clean_media_text('Şarkı (Official Video) [4K]'), 'şarkı')
        self.assertEqual(clean_media_text('Sanatçı - Topic'), 'sanatçı')
        tracks = [{'trackName': 'Completely Other', 'artistName': 'Other'}, {'trackName': 'Song', 'artistName': 'Artist'}]
        self.assertEqual(matching_track('Song (Official Audio)', 'Artist - Topic', tracks), tracks[1])
        self.assertIsNone(matching_track('Song', 'Missing artist', tracks))
        self.assertIsNone(matching_track('Song', '', tracks))
        collaboration = {'trackName':'Get Lucky','artistName':'Daft Punk, Pharrell Williams & Nile Rodgers'}
        self.assertEqual(matching_track('Get Lucky','Daft Punk',[collaboration]),collaboration)

    def test_artwork_miss_is_cached_and_untrusted_cdn_is_rejected(self):
        service = WidgetServices()
        service.get_json = Mock(return_value={'results': [{'trackName': 'Song', 'artistName': 'Artist', 'artworkUrl100': 'https://evil.example/100x100bb.jpg'}]})
        with patch('backend.widget_services.fetch_bytes') as fetch:
            self.assertEqual(service.artwork('Song', 'Artist')['artwork'], '')
            self.assertEqual(service.artwork('Song', 'Artist')['artwork'], '')
            self.assertEqual(service.get_json.call_count, 1)
            fetch.assert_not_called()

    def test_weather_cache_and_real_metrics(self):
        service = WidgetServices()
        service.get_json = Mock(return_value={'current': {'temperature_2m': 12, 'weather_code': 3}})
        self.assertEqual(service.weather(38.5, 43.3)['current']['temperature_2m'], 12)
        service.weather(38.5, 43.3)
        self.assertEqual(service.get_json.call_count, 1)
        fake = Mock()
        fake.cpu_percent.return_value = 27
        fake.virtual_memory.return_value = Mock(percent=44, used=4 * 1024**3, total=8 * 1024**3)
        with patch.dict('sys.modules', {'psutil': fake}):
            self.assertEqual(service.system()['cpu_percent'], 27)
            self.assertEqual(service.system()['ram_percent'], 44)

    def test_weather_rejects_invalid_coordinates_before_network(self):
        service = WidgetServices()
        service.get_json = Mock()
        for lat, lon in ((91, 0), (0, 181), (float('nan'), 0)):
            with self.assertRaises(ValueError):
                service.weather(lat, lon)
        service.get_json.assert_not_called()
