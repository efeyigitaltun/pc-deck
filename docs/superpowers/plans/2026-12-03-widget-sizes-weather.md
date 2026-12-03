# Kart boyutları, hava sahneleri ve bağımsız araçlar

Kullanıcı her widget'ın aynı alanı kaplamamasını, boyut ayarı, koşula uygun yüksek çözünürlüklü fotoğraf/yağış, CPU/RAM halkaları ve Pano/Akıllı Sayfalar/PC Kısayollarının ayrı seçilmesini istedi. Önceki şehir/kapak onay anahtarlarını açıkça kaldırıp bu işlevlerin doğrudan çalışmasını istedi; belirli servisler önceki mesajlarda ipwho.is/iTunes olarak açıklanmıştı. Yeni isteğe göre otomasyon anahtarları kaldırılır. Gerçek IP canlı testi yapılmaz; örnek şehir ile doğrulanır.

Her kartın Küçük/Orta/Geniş/Tam satır genişliği ve Kısa/Normal/Uzun minimum yüksekliği cihazda kalıcıdır. Düzenleme tutamacı ve ayarlardaki sıra listesinde boyut seçilir. Portrede 2, geniş ekranda 6 sütunlu ızgara kullanılır. Satırlar birbirini zorla esnetmez; içerik gerektiğinde seçilen minimum yükseklikten daha uzun olabilir. Küçük telefon kartlarında medya kontrolleri iki sıraya, hava sıcaklığı/ikonu ve CPU/RAM halkaları dikey düzene geçer; dokunma hedefleri korunur.

Hava için yerel 1920px fotoğraflar WMO/gündüz-gece sınıfına göre seçilir. Yağmur ve kar tüm fotoğraf üzerinde Canvas parçacıklarıyla işler; fırtınada hafif ışık efekti. Görünmeyen, kapalı veya reduced-motion sahneleri durur. Fotoğrafların kaynakları kaydedilir ve offline cache'e eklenir.

CPU lavanta/mor, RAM turuncu/şeftali halka göstergelerdir; gerçek değerler ve boş durum korunur. Eski quick grup tercihi yeni power/clipboard/smart/activity/connection tercihlerine bir kez uyarlanır. Bağımsız bayraklar bundan sonra birbirini değiştirmez. Pano düğmesi güç kartından kaldırılır.

- [x] Boyut/tercih geçişi, hava sınıfları ve otomatik servis davranışı testleri.
- [x] Bağımsız widget tercihleri ve kalıcı boyut denetimleri.
- [x] Hava fotoğraf varlıkları, koşul seçimi ve görünürlük kontrollü yağış animasyonu.
- [x] CPU/RAM halkaları ve yeni responsive ızgara.
- [x] Bütün testler, görsel portre/yatay kontroller, Android sync, bağımsız inceleme.

Önbellek v38. Yerel Gradle, commit/push yok; mevcut sürükleme/oynatıcı/parlaklık işlevleri korunur.


Doğrulama 2026-12-04: 272 unittest başarılı; Ruff, JS sözdizimi ve git diff --check temiz; Android sync başarılı (APK derlenmedi). 320/393 px portre, 852×393 yatay Stand ve önceki 1100 px kontrolü tamamlandı. Kayıtlı boyutlar yeniden yüklemede korundu, CPU %27/RAM %44 örnek verisiyle doğrulandı; tarayıcı konsolunda hata yok. Bağımsız incelemedeki iki P2 bulgu giderildi: başarısız şehir değişiminde fotoğraf/gündüz durumu temizleniyor (RED→GREEN testi); küçük kart içerikleri taşmıyor (görsel kontrol). Gerçek IP servisine test isteği gönderilmedi.
