# Canlı Ekran ve Tepsi İyileştirmeleri Tasarımı

## Amaç

Canlı Ekrandan sanal 3. ekranı güvenle açıp kapatmayı ve açıldığında yeni ekranı otomatik yayına almayı sağlamak; tepside bağlı cihazları anlaşılır göstermek ve eşleştirme kodunu sunucu yeniden başlamadan yenilemek.

## Kapsam ve sınırlar

- Açma sonrası monitör listesi en fazla 3 saniye, 250 ms aralıklarla yenilenir; yeni monitör kimliği UI'ya döndürülür.
- Kapatma anında yayın hedef sanal ekransa önce ana ekrana geçilir ve yayının hazır olduğu doğrulanır. Ana ekran/yayın hazır değilse kapatma isteği gönderilmez.
- Cihaz bağlantıları eşleştirme token'ına göre tekilleştirilir. Control ve screen WebSocket'leri aynı token'ı kullandığında bir cihaz sayılır.
- Cihaz etiketi kullanıcı aracısından oluşturulup localStorage'da tutulur ve eşleştirme/WebSocket ile gönderilir; backend etiketi ve IP'yi sınırlar/temizler.
- Yenilenen eşleştirme kodu yalnızca bekleyen kodu değiştirir; daha önce verilmiş cihaz token'ları kalır.
- Yerel Gradle, commit ve push kapsam dışıdır.

## Yaklaşımlar

1. Monitör aç/kapa için yeni endpoint eklemek yerine mevcut `POST /api/virtual-display` yanıtını monitör listesi ve yeni monitör kimliğiyle genişletmek: var olan kimlik doğrulama ve UI akışı korunur; seçilen yaklaşım.
2. Bağlantıları IP+cihaz adına göre birleştirmek yerine token'a göre tekilleştirmek: NAT/proxy ve benzer cihaz adlarının çakışmasını önler; aynı eşleştirilmiş cihazın tüm WebSocket kanalları tek kayıttır; seçilen yaklaşım.
3. Kod yenilemede tüm oturumları iptal etmek yerine `PairingAuth` kilidi altında sadece 6 haneli bekleyen kodu üretmek: etkin yetkileri kesintiye uğratmaz; seçilen yaklaşım.

## Uygulama kararları

- Yeni `backend/device_registry.py`, token başına aktif bağlantı seti, ad/IP snapshot'ı ve değişiklik callback'i sağlayacak.
- `/api/pair` ve iki WebSocket bağlantısı `device_name` alacak; tarayıcı `localStorage` içinde kısa, okunabilir adı saklayacak.
- Tepsi menüsü dinamik üretilecek; cihaz bağlantı değişikliklerinde `icon.update_menu()` ve `icon.title` yenilenecek.
- Canlı Ekran monitör yenileme fonksiyonu sunucunun toggle yanıtındaki monitör listesini de işleyebilecek; ekran açılınca eklenen kimliği seçip akışı başlatacak.

## Başarı ölçütleri

Açma API'si yeni monitörü döndürür ve istemci seçer; sanal monitördeki yayın kapatmadan önce ana monitörde hazır olur; aynı token'ın iki WebSocket'i bir cihaz, son bağlantının kopması sıfır cihaz üretir; kod yenileme yeni ve farklı kod verirken eski token geçerli kalır; tüm istenen test, lint, JS sözdizimi, diff ve Android sync kontrolleri geçer.
