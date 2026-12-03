# Referans medya paneli tasarım ve uygulama planı

Kullanıcı mevcut medya işlevlerini beğendi ve gönderdiği kartlı kontrol paneline benzeyen, gerekirse ayrı sayfalı bir tasarım istedi. Medya dördüncü ana sekmeye taşınır; Deck üzerinde hızlı erişim düğmesi kalır.

## Tasarım

Referanstaki koyu cam yüzeyler, sıcak pembe/kırmızı oynatıcı ve yeşil dairesel gösterge kullanılır. Saat/tarih, büyük oynatıcı, ses kartı, aktif uygulama, bağlantı, akıllı sayfa ve pano kartları gerçek verileri gösterir. Desteklenmeyen CPU/GPU/hava durumu eklenmez. Albüm resmi yerine uygulamanın yerel müzik simgesi kullanılacak; gerçek kapak desteği bu değişikliğin kapsamında değildir. Windows SMTC sağlarsa salt okunur parça süresi/ilerlemesi eklenir; bilinmiyorsa açık boş durum gösterilir.

## Uygulama

- [x] Eski özellik testlerini koruyarak dört sekme, tekil kontrol ID'leri, medya/Deck görünürlüğünde polling ve süre biçimleme testleri ekle.
- [x] index.html: yeni Medya sekmesi; saat, player, ses halkası ve durum/araç kartları. Deck'ten eski şeridi kaldır ve Medya kısayolu ekle.
- [x] desktop-tools.js: saat/durum/halkayı mevcut snapshot ile güncelle; süre biçimleme; bilinmeyen süre durumu. app.js: tab entegrasyonu ve görünür Deck/Medya sorgulaması.
- [x] windows_desktop.py: SMTC timeline'dan sınırlı, negatif olmayan göreli konum ve süre; hata varsa mevcut medya meta verisini koru.
- [x] style.css: responsive kart düzeni; 44px dokunma hedefleri, safe-area ve içerik kaydırmasını koru. Önbellek v32.
- [x] Mobil/yatay görsel kontrol, birim testleri, Ruff/Node/diff kontrolleri, npm run sync:android. Yerel Gradle, commit/push yok.

## Doğrulama odağı

Medya sekmesinde veri yenilenmesi; akıllı sayfa işlevinin Deck'te devam etmesi; başka sekmede ekran yayınının durması; sıfır/eksik/negatif süre; kapanan pano modalının temizlenmesi; uzun parça/sanatçı adları; dar/yatay ekran ve alttaki kontrollerin erişimi.

## Sonuç

256 birim testi, Desktop Tools JavaScript senaryoları, Node sözdizimi, Ruff ve Android varlık eşitlemesi geçti. Tarayıcıda 393×852, 1100×700 ve 852×393 görünümleri test verisiyle incelendi; alt kartlara kaydırarak erişildi ve konsol hatası görülmedi. Bağımsız son incelemede işlem gerektiren bulgu yok. Gerçek Android cihazı ve frozen EXE bu görevde test edilmedi. Commit/push yapılmadı.

