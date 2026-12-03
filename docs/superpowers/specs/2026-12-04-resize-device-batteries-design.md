# Sürükleyerek boyutlandırma ve cihaz pilleri

Kullanıcı kapak çerçevesindeki boşlukların kalkmasını, isimli boyut seçimlerinin yerine doğrudan çekiştirmeyi ve bağlı mouse/kulaklık/gamepad gibi cihazların pilini modern ikonlarla görmeyi istiyor.

## Yaklaşım

Mevcut FastAPI ve Vanilla JS yapısı korunur. Ayrı bir sürükleme kütüphanesi yerine Pointer Events kullanılır; mevcut taşıma tutamacı ile boyutlandırma tutamacı ayrı kalır. Sabit boyut listesi yerine sağ alt köşeden iki eksende çekiştirme seçilir. Yalnız genişlik değiştiren çözüm kullanıcının yükseklik isteğini karşılamaz. Windows'un bildirdiği pil verisi okunur; marka başına özel dongle protokollerini ilk sürümde tahmin ederek uygulamak güvenilir değildir.

## Davranış

- Kapak merkezden kırpılarak çerçeveyi tamamen doldurur. Görsel esnetilmez; yatay kapağın yanları kırpılabilir. Bu bağımsız hata düzeltmesi uygulanmıştır.
- Düzenleme modunda her kartın sağ alt köşesinde görünür, dokunulabilir boyutlandırma tutamacı bulunur. Çekiştirirken kartın kendisi anında büyür/küçülür. İsimli genişlik/yükseklik seçimleri kaldırılır. Klavye oklarıyla da boyut ayarlanır.
- Genişlik panel alanına göre oransal, yükseklik piksel olarak cihazda saklanır. Ekran değiştiğinde kullanılabilir alana sınırlandırılır; minimum boyut ve gerektiğinde kart içi kaydırma kontrolleri erişilebilir tutar. Eski boyut tercihleri başlangıç ölçülerine dönüştürülür. Taşıma, sayfa kaydırma ve tutamaç hareketleri birbirine karışmaz. İptal hareketi eski ölçüye döner.
- Ayrı açılıp kapatılabilen **Cihaz pilleri** widget'ında ad, cihaz türü ikonu, bağlantı türü ve pil göstergesi bulunur. Mouse, klavye, kulaklık ve gamepad için aynı çizgi kalınlığında yerel SVG ikonlar; düşük pilde sıcak vurgu, normalde mint kullanılır.
- Bluetooth ve Windows'un pil verisini sunduğu USB/dongle cihazları yerel Windows kaynaklarından okunur. XInput uyumlu gamepad'lerde sunulan düşük/orta/dolu bilgisi seviye olarak gösterilir; buradan sahte bir yüzde üretilmez. Dongle'ın bağlı olması arkasındaki kablosuz ürünün bağlı olduğu anlamına gelmez.
- Pil sunmayan cihazlarda **Pil bilgisi sunulmuyor**, bağlantısı doğrulanamayanlarda **Bağlantı doğrulanamadı** yazılır. Yüzde bilinmiyorsa 0% gösterilmez. Yalnız mevcut cihazlar listelenir; aynı cihazın alt arayüzleri mümkün olduğunda birleştirilir. Bluetooth taraması/eşleştirme veya sürücü değişikliği yapılmaz.
- Kimlik doğrulaması gereken salt okunur API, 30 saniye önbellek, zaman aşımı ve arka planda çalışma kullanılır. Widget görünür ve PC bağlıyken yenilenir; PC değişimi/bağlantı kesilmesinde eski cihaz değerleri temizlenir. Cihaz adları HTML olarak işlenmez, üçüncü tarafa gönderilmez.

## Doğrulama

Boyut sürükleme/kaydetme/iptal/yeniden açma; dar portre ve yatay tam ekran; eski tercih geçişi; yüzde 0/100, bilinmeyen pil, kablolu gamepad, alt arayüz tekrarları, zaman aşımı ve bağlantı değişimi test edilir. Gerçek donanım desteği mevcut cihazlara bağlı olarak ayrıca raporlanır. EXE/APK kaynak eşitlemesi yapılır; yayın kullanıcı istediğinde yapılır.


## Onay sonrası eklenen Pomodoro düzeltmesi

Kullanıcı tasarımı onaylarken APK bildirim izninin açılamamasını da düzelttirmeyi istedi. Tarayıcı Notification izni APK için kullanılmaz; resmi Capacitor 7 Local Notifications Android POST_NOTIFICATIONS iznini ister. Engellenmiş izin için yerel uygulama ayarları açılır. Timer başlarken deadline için tek bildirim planlanır; duraklatma/sıfırlama/aşama değişimi iptal eder, doğal bitiş bildirimi silmez. Kesin alarm ayarı ayrı kullanıcı eylemidir. API23–25 kanal desteklemediğinden sessizliği koruyan yerel AlarmManager alıcısı kullanılır. Fiziksel telefonda izin/teslimat doğrulaması için yeni APK gerekir.
