# Modüler Medya / Stand paneli

Kullanıcı ekli dört geliştirmeyi değerlendirme ve daha iyi uygulama kararlarını devretmiştir. Mevcut v34 üzerine v35 uygulanır; yerel Gradle, commit veya push yoktur.

## Tasarım ve kararlar

Mevcut Medya sekmesi korunur. Widget çekmecesi medya, hava, Pomodoro, gerçek CPU/RAM/ses, saat ve hızlı araçları cihazda kalıcı olarak açıp kapatır. Yatay tam ekran bir Stand modu olur; seçilen kartlar güvenli alanlarla ızgaraya yerleşir. Varsayılan mevcut medya düzenidir; yeni hava ve Pomodoro kartları seçilerek açılır.

Kapak Windows SMTC'den önceliklidir. İsteğe bağlı çevrimiçi kapak araması temizlenmiş başlık/sanatçıyı iTunes'a gönderir; eşleşme puanı düşükse sonuç gösterilmez. Görsel yalnız izin verilen Apple CDN alanından alınır, küçültülür ve sınırlı bellek önbelleğinde tutulur; satın alma/sağlayıcı bağlantısı gösterilir. Yanlış kapağı ilk sonuçtan seçmek ve kesinlik sözü vermek yerine doğrulanan eşleşme ve açık boş durum seçilmiştir.

Open-Meteo şehir araması ve hava verisi mevcut yetkilendirilmiş backend üzerinden gider; konum yalnız düğmeye basılınca istenir. Şehir/son hava cihazda saklanır, 20 dakika önbelleklenir; eski veri ve bağlantı hataları açıkça belirtilir. CSS/SVG animasyonları reduced-motion tercihine uyar.

Pomodoro 1–120 dakika aşamalar ve 1–12 odak döngüsü, zaman damgasına dayalı duraklatma/devam/atlama/sıfırlama içerir. Aşama bittiğinde sonraki aşama kullanıcının başlatması için bekler; arka planda sessizce bütün döngüleri tüketmez. Yerel 1920×1080 SVG sahneleri ve CSS atmosferi ağsız çalışır; isteğe bağlı HTTPS görseli desteklenir. Ses Web Audio, izin isteyen bildirim düğmesi, titreşim ve kalıcı uygulama içi bitiş kartı kullanılır. Arka planda OS uygulamayı durdurursa bildirim açılışta yakalanır, tam zamanlı OS alarmı vaat edilmez.

## Uygulama

- [x] Backend: güvenli/sınırlı dış servis istemcileri, başlık/eşleşme/önbellek, hava, sistem istatistikleri; mevcut Bearer yetkisi.
- [x] Frontend: bağımsız widgets.js; ayarlar, hava durumu, zaman damgalı Pomodoro, sistem, onaylı güç kısayolları.
- [x] Medya kapağı fallback entegrasyonu, renkli bulanık arka plan, yerel sahneler; portre/yatay Stand düzeni.
- [x] Mock servis ve zamanlayıcı davranış testleri, bütün birim testleri/Ruff/Node/diff, Android sync ve bağımsız son inceleme.

## Doğrulama odağı

Yanlış/eksik sanatçı eşleşmesi, dış servis timeout ve negatif cache, yetkisiz API istekleri, URL/koordinat sınırları, bozuk yerel tercihler, gizli widget'larda gereksiz sorgu, aşama bitişinin tek sefer bildirilmesi, yeniden yüklemede zamanın korunması, dar/yatay kontrol erişimi, sistem verisi yokken dürüst boş durum, eski profil yanıtlarının yeni cihaza karışmaması.

## Sonuç

268 birim testi geçti. Ruff backend/tests, app/widgets/desktop-tools/sw Node sözdizimi ve git diff --check başarılı. npm run sync:android tamamlandı; yeni JS/CSS ve üç yerel SVG sahne Android varlıklarına eşitlendi. Yerel Gradle, commit ve push çalıştırılmadı.

Gerçek Open-Meteo şehir araması ve güncel hava sorgusu, genel Get Lucky / Daft Punk örneğiyle gerçek iTunes eşleştirmesi ve Apple CDN kapağının JPEG normalizasyonu doğrulandı. psutil yalnız tmp/widget-deps içine kurularak gerçek CPU/RAM okuması sınandı. Kullanıcının gerçek medya/pano/konumu testte okunmadı. Güç komutları yalnız mock ile sınandı.

Tarayıcıda 393×852 portre ve 852×393 yatay Stand düzeni test verisiyle incelendi. Widget aç/kapa, yeniden yüklemede tercih ve şehir korunması, bir dakikalık Pomodoro'nun gerçek bitişi, tek bitiş kartı ve molaya geçiş, sayfa yeniden yüklenirken çalışan sürenin devamı doğrulandı. Widget ayarları Stand modunda açıldı; iki seçili hava/Pomodoro kartının bütün kontrolleri son yatay görünümde erişilebilir, konsol hatası yok.

Bağımsız incelemede bulunan iki P2 (şehir değişiminde eski sıcaklık kalması, çevrimdışı kaydın güncel etiketinin yaşlanmaması) davranış testinde RED→GREEN ile giderildi; ardından 268/268 test geçti. Ortak sanatçılı şarkı eşleştirmesi de gerçek servis bulgusuna göre sanatçı kredilerini ayrı eşleştirerek düzeltildi ve regresyon testi eklendi.

Gerçek Android cihazı/frozen EXE ve sistem bildirimi izin akışı bu görevde cihaz üzerinde sınanmadı. Arka plan OS alarmı ve video indirmesi yerine zaman damgası telafisi, uygulama içi bitiş kartı ve ağsız yerel SVG/CSS sahneleri seçildi; kullanıcıya ilk tasarım açıklamasında belirtildi.
