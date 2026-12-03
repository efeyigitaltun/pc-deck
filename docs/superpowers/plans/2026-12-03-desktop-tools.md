# Medya, akıllı sayfa ve pano uygulama planı

**Amaç:** Kullanıcının onayladığı üç özelliği mevcut Deck, WebSocket, FastAPI ve Capacitor akışına eklemek. Yereldeki alt düğme düzeltmesi korunur.

**Mimari:** Windows okumaları `windows_desktop.py`, platformdan bağımsız doğrulama ve önbellek `desktop_services.py`; yetkili HTTP uçları `main.py` içinde. Medya komutları mevcut WebSocket eylemlerini kullanır. UI ayrı `desktop-tools.js` içinde, ana uygulamaya küçük bir bağımlılık arayüzüyle bağlanır. Snapshot 1 saniye önbelleklenir; istemci yalnız görünür Deck'te 1,5 saniyede sorgular. Pano snapshot'a dahil edilmez.

## Tasarım kararları

- Varsayılan ses çıkışı 0–100 seviye + kesin mute durumu; oynat/duraklat/önceki/sonraki mevcut allowlist.
- Çalan parça adı/sanatçı Windows SMTC sağlayan uygulamalardan gelir. Bilgi yoksa açıkça gösterilir; medya düğmeleri yine kullanılabilir. pycaw ve PyWinRT ücretsiz, yalnız Windows bağımlılıklarıdır; PyInstaller toplaması güncellenir.
- Akıllı geçiş varsayılan kapalı. En fazla 32 benzersiz exe-basename → mevcut sayfa eşlemesi backend'de atomik kaydedilir. Pencere başlığı/tam yol/uygulama geçmişi saklanmaz. Düzenleme, sürükleme, dialog veya kayıt sırasında geçiş ertelenir. Elle seçilen sayfa aktif uygulama değişene kadar korunur.
- Pano: en fazla 32768 karakter, yalnız Unicode metin. Kullanıcı açıkça cihazdan okur, PC'den getirir, PC'ye gönderir veya cihaza kopyalar. Önizleme alanı geçicidir, profil değişiminde temizlenir. Android ClipboardManager ile HTTP/WebView'de çalışır. Tarayıcı erişimi yoksa elle metin girişine açık geri bildirim verilir. Dosya/resim/arka plan pano izleme yok.
- Cache v31; yerel Gradle, commit, push ve kurulum yapılmaz. Gerçek kullanıcı panosu test amacıyla okunmaz/değiştirilmez.

## Görevler

- [x] Saf servis testleri: ayar sınırları, izinli sayfa kimlikleri, kötü exe isimleri, hacim tür/sınırları, pano uzunluk/NUL, snapshot'ta pano olmaması ve hata izolasyonu.
- [x] Windows sağlayıcı: Core Audio, SMTC, ön plandaki exe adı, güvenli ve sınırlı Unicode pano. Mock WinAPI testleri + yalnız ses/medya okuma smoke testi.
- [x] Yetkili HTTP snapshot/ses/akıllı ayar/pano API testleri. Native bağımlılık ve PyInstaller desteği.
- [x] Responsive medya şeridi; pano ve akıllı sayfa dialogları; iptal/profil değişimi yarışlarını yöneten ayrı JS modülü. Saf akıllı geçiş ve async davranış Node testleri.
- [x] Android readClipboard/writeClipboard köprüleri; kaynak sözleşme testleri. Yerel Gradle yok.
- [x] Görsel kontrol, bağımsız son inceleme, bütün unittest/Ruff/Node/diff kontrolleri ve npm run sync:android.

## Kritik doğrulamalar

Eski profil cevabının yeni PC'ye uygulanmaması; aygıt yokken slider'ın devre dışı olması; sessizliği kaldırmadan ses değiştirme; açık modal/edit sırasında akıllı geçişin ertelenmesi; silinmiş sayfa eşlemesinin atlanması; iptal edilmiş pano yanıtının metni geri getirmemesi; pano metninin günlüklerde/kalıcı ayarlarda bulunmaması.


## Son doğrulama

- 254/254 unittest geçti. Ruff, app/desktop-tools/sw Node sözdizimi ve git diff --check geçti. npm run sync:android başarılı.
- Windows sağlayıcıda gerçek varsayılan ses çıkışı, medya oturumu ve ön plandaki exe okunabildi. Ses/medya bağımlılıkları yalnız tmp/desktop-deps içine kuruldu; gerçek ses ayarı veya kullanıcı panosu değiştirilmedi. Kullanıcı panosu test amacıyla okunmadı.
- PyWinRT 3.2.1 ve pycaw 20260927 ile okuma smoke testi geçti. Foundation/Collections/Storage.Streams bağımlılıkları açıkça eklendi. PyInstaller'ın WinRT namespace kökünde collect_submodules çağrısı projeksiyon modüllerini atladığı için açık namespace hiddenimport'ları ve msvcp140 DLL toplaması eklendi. Frozen EXE ayrıca doğrulanmalı.
- Geçici, sahte sağlayıcılı tarayıcı sunucusunda 393px mobil görünüm, ses slider/mute, code.exe → Kodlama eşleşmesini kaydetme ve otomatik geçiş, test panosundan okuma/yazma/geri okuma, modal kapanışı kontrol edildi. Tarayıcı hata günlüğü boştu. Test sunucusu kapatıldı.
- Bağımsız incelemedeki P2: ilk snapshot sürerken elle seçilen sayfanın otomatik geçişle ezilmesi; önce başarısız olan Node regresyonu manualRevision ve başlangıç baseline'ıyla düzeltildi. Son suite 254/254.
- İstemci testleri ayrıca açık edit/dialog, silinmiş sayfa, profil değişimi, pano alanına yeniden yazma, kapanıştan sonra gelen yanıt, okunamayan ses aygıtı ve hiçbir poll içinde pano erişilmemesi durumlarını kapsıyor.
- Android gerçek cihaz pano erişimi, native APK derlemesi ve frozen EXE çalışması bu görevde yapılmadı. Yerel Gradle, commit ve push çalıştırılmadı. Cache v31.
