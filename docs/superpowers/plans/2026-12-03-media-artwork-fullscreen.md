# Medya kapağı ve yatay masaüstü modu

Kullanıcının istediği mevcut medya tasarımının geliştirilmesi, gerçek kapak görseli ve telefonu yan koyarak kullanılabilen tam ekran modudur. Mevcut Vanilla JS, SMTC ve Android orientation/immersive köprüsü kullanılır.

Kapak Windows medya oturumundan alınır; dış arama hizmeti gerekmez. En fazla 5 MB girdi, en fazla 512 px JPEG çıktı ve bellek önbelleği kullanılır. Kapak hatası parça bilgisini engellemez; kaynak kapak sağlamıyorsa müzik simgesi kalır. Frontend yalnız sınırlı JPEG data URL kabul eder ve parça/bağlantı değişiminde eski kapağı temizler.

Yatay tam ekran mevcut Deck/Canlı Ekran yaşam döngüsüne üçüncü mod olarak eklenir. Android yönü kilitler ve sistem çubuklarını gizler; tarayıcı Fullscreen API ve desteklenirse orientation lock kullanır. Çıkış düğmesi, Escape/geri ve bağlantı temizleme mevcut mekanizmayı kullanır. Yatay modda kapak/parça/oynatıcı ve ses tek ekrana sığar; ikincil kartlar gizlenir, küçük ekranlarda içerik erişilebilir kalır.

- [x] Kapak okuma/boyut/hata ve frontend eski kapak temizleme testleri.
- [x] SMTC kapak okuma, güvenli küçültme ve bellek önbelleği.
- [x] Kapak odaklı tasarım, tam ekran giriş/çıkış ve v34 önbellek.
- [x] Birim/Node/Ruff, portre/yatay görsel kontrol, Android sync ve bağımsız son inceleme.

Yerel Gradle çalıştırılmaz. Bu istekte yayınlama talebi yok; commit/push yapılmaz.

## Sonuç ve doğrulama

259 birim testi geçti. Node sözdizimi, Ruff ve git diff kontrolleri başarılı; npm run sync:android tamamlandı. Gerçek WinRT InMemoryRandomAccessStream/DataWriter ile test kapağının JPEG dönüşümü doğrulandı. 852×393 tam ekran, 740×360 tarayıcı odak modu ve 393×852 portre görünümü test verisiyle incelendi. Yatay modda kapak, parça, oynatıcı ve ses kontrolleri ekrana sığdı; çıkış menüleri geri getirdi, konsol hatası görülmedi. Bağımsız incelemede işlem gerektiren bulgu yok. Gerçek Android cihazı ve frozen EXE testi yapılmadı.

Uygulama kararı: Tarayıcı Fullscreen API isteğini reddederse Medya için menüsüz odak görünümü kullanılır; kullanıcıya cihazı yana çevirebileceği söylenir. Android immersive/yön kilidi yolu korunur. Bozuk görsel aynı snapshot her geldiğinde yeniden gösterilmez; simgeye dönülür.
