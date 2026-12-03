# Sinematik widget paneli

Kullanıcı mevcut SVG/CSS sahnelerini yetersiz buldu; referanslardaki gerçek şömine/yağmur görüntüleri, modern kartlar, kalıcı widget konumu, monitör parlaklığı, otomatik hava durumu ve kapak yerleşimi istedi.

Gerçek lisanslı stock MP4 klipler uygulamaya dahil edilir; poster ve reduced-motion/düşük veri fallback'i vardır. Görünmeyen videolar durur. CSS ile video taklidi yerine gerçek sahne kullanılır. Kaynak/lisans bilgisi assets/scenes/CREDITS.md içinde tutulur. Ön bellekte v36 kullanılır.

Widget'lar düzenleme modunda mobil Pointer Events ile sürüklenir; klavye/dokunmatik yukarı-aşağı düğmeleri alternatifidir. DOM sırası cihazda saklanır ve portre/Stand görünümüne aynen uygulanır. Ayarlarda kart bazında sıra listesi bulunur; hiçbir kart atlanmaz.

Monitör parlaklığı screen-brightness-control Windows WMI/DDC/CI desteğiyle gerçek monitöre uygulanır. Monitör seçimi, donanım desteği boş durumu, 0–100 tam sayı doğrulaması ve profil/istek sırası koruması vardır. Desteklenmeyen monitör için sahte yazılım karartması kullanılmaz. Yazma sürgü bırakılınca yapılır; testler mock'tur.

Hava widget'ı varsayılan açılır. Kaydedilmiş manuel şehir korunur; yoksa PC'nin çıkış IP'sinden yaklaşık şehir otomatik alınır. Cihaz GPS izni atlanmaz; isteğe bağlı GPS düğmesi mevcut kalır. Yaklaşık şehir kaynağı kartta belirtilir, başarısız tespit tekrar sınırlandırılır ve manuel arama kalır. Kullanıcı otomatik davranışı açıkça istemiştir.

Kapak çerçevesi kare ve kırpmasız contain olur; yumuşak renkli arka plan kareyi doldurur. Boyutlar ve fullscreen stilleri tek kaynaktan belirlenerek uzama/taşma giderilir.

- [x] Video kaynakları/lisans, küçük MP4 ve poster varlıkları.
- [x] Parlaklık ve otomatik şehir backend/API + sınır/destek/önbellek testleri.
- [x] Kalıcı sıra, sürükleme ve erişilebilir taşıma kontrolleri.
- [x] Kartların görsel yenilemesi, video yaşam döngüsü, kapak kare/contain düzeltmesi.
- [x] Birim/Ruff/Node, gerçek servis okumaları ve portre/yatay görsel kontrol, Android sync, bağımsız son inceleme.

Yerel Gradle, commit/push yok. Harici servis tespiti yaklaşık konumdur; GPS doğruluğu vaat edilmez. Donanım parlaklığı DDC/CI/WMI desteğine bağlıdır.

## Doğrulama sonucu

271 birim testi geçti. Ruff backend/tests, app/widgets/desktop-tools/sw Node sözdizimi, video byte-range testleri ve git diff --check başarılı. Android sync tamamlandı; 3 sessiz gerçek MP4 ve posterleri Android varlıklarına eklendi. Toplam MP4 boyutu yaklaşık 5.8 MB. Yerel Gradle, commit/push yok.

Gerçek Windows okumasında iki monitör algılandı ve ikisinin parlaklığı okundu; donanım ayarları testte değiştirilmedi. Yazma API'si mock ile, strict boolean/string/sayı sınırları ve kaldırılmış monitör senaryolarıyla test edildi. Bağımsız incelemenin bulduğu sürgü polling yarışı regresyon testinde RED→GREEN ile giderildi.

Tarayıcıda test servisiyle otomatik şehir, kaynak etiketi, parlaklık seçimi/değişimi, gerçek şömine oynatımı (readyState=4, paused=false, ilerleyen zaman), ekran dışı video duraklatma, 512×384 kapağın 152×152 contain yerleşimi doğrulandı. Sürüklemeyle Ses kartı Medya önüne taşındı; yeniden yüklemede korundu. 620px normal görünüm ve 852×393 yalnız Medya Stand görünümünde görsel sıra ayrıca doğrulandı. 393×852 portre ve konsol kontrolü başarılı. İncelemenin işaret ettiği eski pinned grid sıralaması bu doğrulama öncesinde giderildi.

Yaklaşık şehir servisini gerçek IP ile sınayan komut otomatik onay denetiminde reddedildi: belirli IP/konum verisinin ipwho.is'e aktarılmasına açık izin bulunmadığı belirtildi. Bu canlı çağrı çalıştırılmadı ve alternatif yoldan denenmedi. Şehir endpoint'i ve otomatik frontend akışı yalnız mock/test verisiyle doğrulandı; canlı IP testi için kullanıcı izni bekleniyor. Yeni gerçek servis/Release çalıştırılmadı.

Cihazdaki hareket azaltma tercihi test tarayıcısında açık olduğundan posterin kullanılması doğru davranıştı. Kullanıcının isteği doğrultusunda eklenen Canlı sahneyi oynat düğmesiyle açık seçim yapıldığında video yine başlatılabilir; sonraki duraklatma tercihi cihazda saklanır. Gerçek Android/frozen EXE testi yapılmadı.

## Yayın hazırlığı

Kullanıcının sonraki push isteği, belirli IP aktarım onayını açıkça vermedi. Bu nedenle yayın öncesi otomatik IP tespiti varsayılan kapalı yapıldı; kullanıcı cihazdaki veri aktarımını açıkça belirten seçenekten etkinleştirebilir. Varsayılan durumda IP isteği çıkmadığı regresyon testi RED→GREEN ile doğrulandı. Diğer özellikler v1.12.0 için hazırlanır.
