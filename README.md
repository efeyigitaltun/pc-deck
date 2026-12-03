# PC Kontrol Merkezi

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi&logoColor=white)
![Android](https://img.shields.io/badge/Android-Capacitor%207-3DDC84?logo=android&logoColor=white)
![Windows](https://img.shields.io/badge/Windows-System%20Tray%20%7C%20EXE-0078D4?logo=windows&logoColor=white)
[![Android APK](https://github.com/efeyigitaltun/pc-deck/actions/workflows/build-apk.yml/badge.svg)](https://github.com/efeyigitaltun/pc-deck/actions/workflows/build-apk.yml)

Windows bilgisayarınızı Android telefon veya mobil tarayıcı üzerinden kontrol edin. PC tarafındaki FastAPI servisi uygulama başlatma, medya ve sistem tuşları, touchpad, canlı ekran aktarımı ve zamanlayıcı özelliklerini sunar. Android uygulaması Capacitor tabanlıdır; web arayüzü ayrıca PWA olarak kullanılabilir.

## Özellikler

### Stream Deck

- Uygulamaları, medya kontrollerini ve özel eylemleri hızlı tuşlarla çalıştırın.
- Dikey görünümü ve beş sütunlu **Yatay Tam Ekran (Hardware Deck)** modunu kullanın. Tam ekranda satır sayısı tuş sayısına göre ayarlanır; boş satır bırakılmaz.
- Marka logoları ve ses/oynatma simgeleri kutu içinde ölçeklenip ortalanır.
- Android'de tam ekran geçişi ekran yönünü yataya alır ve sistem çubuklarını gizler. Sistem çubukları kenardan kaydırmayla geçici olarak gösterilebilir.
- Uygun kullanım sırasında Android ekranının kapanmaması için native eklenti `FLAG_KEEP_SCREEN_ON` bayrağını yönetir.

### Canlı Ekran ve uzaktan kontrol

- Windows monitörünü ayrı, yetkilendirilmiş WebSocket kanalı üzerinden JPEG kareleriyle aktarır. `simplejpeg` ve NumPy kullanılabiliyorsa hızlı JPEG kodlama yolu, aksi durumda Pillow yedeği kullanılır.
- Kalite profilleri, kare onayı (ACK), imleç bindirmesi ve monitör seçimi bulunur. Yatay tam ekran görünümünde dokunma koordinatları seçili monitöre eşlenir.
- Canlı Ekran klavye paneli metin, özel tuş ve `Ctrl+C` / `Ctrl+V` kısayolları gönderir. Windows `SendInput` ve UTF-16 Unicode girişi Türkçe karakterleri destekler.
- Hızlı tuşlar Android ekran klavyesinin odağını değiştirmez. `Backspace` ve yön tuşlarını basılı tutunca ilk gönderimden yaklaşık 400 ms sonra, yaklaşık 75 ms aralıklarla tekrar gönderir; bırakma veya iptal olaylarında tekrar durur.

### Bağlantı ve masaüstü deneyimi

- PC keşfi UDP `45890` üzerinden yayın ve sorgu/yanıt kullanır. WSL/Hyper-V ağı olarak sık görülen `172.16.0.0/12` aralığı, normal LAN adreslerine göre daha düşük önceliklidir.
- Windows tarafında konsol penceresi açmadan çalışan System Tray uygulaması `PCKontrolMerkezi.exe` üretilebilir. Tepsi menüsü PC adresini gösterir, eşleştirme kodunu kopyalar, tarayıcıyı açar veya uygulamadan çıkar.
- Cihaz eşleştirmesi tek kullanımlık 6 haneli kodla yapılır; sonraki bağlantılarda cihaza özel token kullanılır.
- Manifest ve Service Worker ile PWA kurulumu desteklenir. Telefonda LAN IP'sine düz HTTP bağlantısı çalışır; tarayıcı güvenlik kuralları nedeniyle PWA kurulumu, Service Worker ve Wake Lock için HTTPS gerekir (`localhost` güvenli bağlam sayılır).

## Hızlı Kurulum (Son Kullanıcı)

Yayımlanmış en güncel sürümün Windows ve Android kurulum dosyalarını [Releases](https://github.com/efeyigitaltun/pc-deck/releases/latest) sayfasından doğrudan indirebilirsiniz.

### Windows PC

1. Releases sayfasından `PCKontrolMerkezi.exe` dosyasını indirin ve çalıştırın. Kaynak koddan üretmek için [Windows derleme](#windows-exe-derlemesi) bölümüne bakın.
2. Windows Güvenlik Duvarı izin isterse **Özel ağlar** için erişime izin verin. Telefon ve PC aynı yerel ağa bağlanacaksa TCP `8000` ve UDP `45890` trafiği açık olmalıdır.
3. Sistem tepsisindeki PC Kontrol Merkezi simgesinden eşleştirme kodunu görüntüleyin veya **Eşleştirme Kodunu Kopyala** seçeneğini kullanın.

### Android telefon

1. Releases sayfasından `PCKontrolMerkezi-debug.apk` dosyasını doğrudan indirin; APK'yı ZIP içinden çıkarmanız gerekmez.
2. APK'yı telefona aktarın, istenirse bu kaynaktan uygulama yükleme izni verin ve APK'yı kurun.
3. Uygulamayı açıp aynı ağdaki PC'yi seçin. Tepsi menüsündeki tek kullanımlık 6 haneli kodu girerek eşleştirin.

## Proje Yapısı

```text
pc-deck/
├── backend/
│   ├── auth.py                 # Eşleştirme ve cihaz yetkilendirmesi
│   ├── deck_config.py          # Deck yapılandırması
│   ├── discovery.py            # UDP ağ keşfi
│   ├── input_control.py        # Windows SendInput ve klavye/fare
│   ├── main.py                 # FastAPI, HTTP ve WebSocket uçları
│   ├── paths.py                # Kaynak/paket çalışma yolları
│   ├── screen_stream.py        # Monitör yakalama ve JPEG akışı
│   ├── system_control.py       # Windows uygulama ve sistem eylemleri
│   ├── timer_manager.py        # Kapatma zamanlayıcısı
│   └── tray_app.py             # Konsolsuz Windows tepsi uygulaması
├── frontend/
│   ├── assets/icons/           # Yerel marka ve uygulama SVG'leri
│   ├── app.js                  # PWA arayüzü ve etkileşimler
│   ├── index.html
│   ├── manifest.json
│   ├── style.css
│   └── sw.js                  # Service Worker / uygulama kabuğu önbelleği
├── mobile/
│   ├── android/
│   │   ├── app/src/main/AndroidManifest.xml
│   │   └── app/src/main/java/com/pcdeck/kontrol/
│   │       ├── MainActivity.java
│   │       └── PcDeckNativePlugin.java
│   ├── scripts/sync-web.mjs    # Frontend'i Capacitor web dizinine eşitler
│   ├── src/capacitor-bridge.js
│   └── package.json
├── tests/
│   ├── test_deck_api.py
│   ├── test_deck_config.py
│   ├── test_discovery.py
│   ├── test_frontend_contract.py
│   ├── test_input_control.py
│   ├── test_paths.py
│   ├── test_screen_api.py
│   ├── test_screen_geometry.js
│   ├── test_screen_stream.py
│   ├── test_system_control.py
│   ├── test_timer_manager.py
│   ├── test_tray_app.py
│   └── test_ws_protocol.py
├── .github/workflows/build-apk.yml
├── build_exe.bat
├── pc_kontrol.spec
├── requirements.txt
└── start_pc_control.bat
```

## Geliştirici Kurulumu ve Derleme

### Gereksinimler

- Windows 10/11 ve Python 3.11+
- Node.js/npm (APK iş akışı Node.js 24 kullanır)
- Ruff, test ve lint komutları için
- Android derlemesi GitHub Actions'ta Java 21 ve Android API 35 / Build Tools 35.0.0 ile yapılır.

### Python kurulumu ve yerel sunucu

PowerShell'de proje kökünden:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pip install ruff
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Komut İstemi kullanıyorsanız sanal ortamı `.venv\Scripts\activate.bat` ile etkinleştirin. Sunucu başladıktan sonra masaüstünde `http://localhost:8000`, aynı ağdaki telefonda `http://<PC-IP>:8000` adresini açın.

### Test ve statik kontroller

```powershell
python -m unittest discover -s tests
ruff check backend tests
node --check frontend/app.js
node --check frontend/sw.js
```

Mevcut depoda `python -m unittest discover -s tests` **140 test** çalıştırır. Windows sistem eylemlerine yönelik testler gerçek kapatma veya tuş eylemi yerine güvenli test düzenekleri kullanır.

### Windows EXE derlemesi

Proje kökünde:

```powershell
.\build_exe.bat
```

Betik `.venv` içindeki Python'u, yoksa PATH'teki Python'u kullanır; `requirements.txt` bağımlılıklarını kurar ve `pc_kontrol.spec` ile PyInstaller'ı çalıştırır. Konsolsuz tek dosyalık çıktı `dist\PCKontrolMerkezi.exe` konumundadır.

### Android eşitleme ve APK

Capacitor web dosyalarını eşitlemek için:

```powershell
cd mobile
npm ci
npm run sync:android
```

`sync:android`, önce `frontend/` ve Capacitor köprüsünü `mobile/www/` içine eşitler, ardından Android projesiyle senkronize eder. Bu adım APK derlemesi yapmaz.

Android ve Windows derlemeleri `.github/workflows/build-apk.yml` üzerinden yürütülür:

- `main` dalındaki ilgili kaynak değişiklikleri iki derlemeyi de başlatır; workflow GitHub Actions arayüzünden elle de çalıştırılabilir.
- Android işi Java 21, Node.js 24, Android API 35 ve Build Tools 35.0.0 kullanır. Windows işi Python 3.11 ile `pc_kontrol.spec` dosyasını paketler.
- Normal workflow çalıştırmalarında `PCKontrolMerkezi-debug.apk` ve `PCKontrolMerkezi.exe` dosyaları 14 gün saklanan Actions Artifact'leri olarak yüklenir.
- `v*` biçimindeki bir sürüm etiketi pushlandığında iki derleme tamamlanır ve her iki dosya otomatik sürüm notlarıyla aynı GitHub Release'e doğrudan eklenir. Örnek etiket: `v1.0.0`.

## Sorun Giderme

### Deck ikonları, sıralama ve profil yedekleme

#### v40: Bağlı cihaz filtresi ve Bluetooth kulaklık düzeltmesi

- Cihaz pilleri yalnız Windows'un bağlantısını doğruladığı cihazları gösterir. Eski eşleşmeler, bağlantısı belirsiz kayıtlar, Bluetooth hizmetleri ve USB host controller kayıtları listelenmez. USB alıcısının takılı olması kablosuz ürünün açık olduğu şeklinde yorumlanmaz.
- Bluetooth kulaklıklar adlarında “headset” geçmese de bağlı uç nokta kimliği ve aynı fiziksel cihazın ses arayüzleriyle tanınır. Pil yüzdesi, Hands-Free AG dahil aynı cihazın Windows pil özelliği sunan arayüzünden alınır; destek yoksa yüzde uydurulmaz.
- Bağlantı listesi görünürken 5 saniye arayla kontrol edilir; **Yenile** düğmesi bağlantı önbelleğini atlar. Kopan cihaz yeni sorguda listeden çıkarılır.

#### v39: Doğrudan boyutlandırma, cihaz pilleri ve Android bildirimleri

- **Düzeni değiştir** modunda kartın sağ altındaki ↘ tutamacını çekerek genişlik ve yüksekliği ayarlayın. Tutamaç odaktayken ok tuşları da çalışır; Shift daha büyük adım atar. İptal hareketi eski ölçüye döner, tutamaca çift tıklama varsayılan ölçüyü geri getirir. Ölçüler cihazda saklanır; küçük kartın içeriği gerektiğinde kaydırılır.
- Kapak çerçevesi artık görselle tamamen dolar. Oran korunur; yatay veya dikey kapak merkezden kırpılır.
- **Cihaz pilleri** ayrı bir widget’tır. Mouse, klavye, kulaklık ve gamepad yerel SVG ikonlarıyla gösterilir. Windows’un sağladığı gerçek yüzde veya XInput düşük/orta/dolu seviyesi kullanılır; bilinmeyen pil 0% olarak gösterilmez. Bluetooth bağlantısı doğrulanamıyorsa ayrıca belirtilir. Her dongle ürünü standart pil verisi sunmaz; özel üretici protokolü gerektiren cihazlarda **Pil bilgisi sunulmuyor** yazabilir. Okuma yereldir, 30 saniye önbelleklenir ve PC değişince eski liste temizlenir.
- Pomodoro APK’de resmi Capacitor **Local Notifications** eklentisini kullanır. **Sistem bildirimine izin ver** Android iznini ister; engellenmişse uygulamanın bildirim ayarları açılır. Süre başlarken yerel uyarı planlanır, duraklatma/sıfırlama/aşama değiştirme iptal eder. **Zamanında uyarı ayarı** Android’in kesin alarm ayarını açar; izin yoksa modern Android uyarıyı geciktirebilir. Android 6–7 için sessizlik ayarını koruyan yerel alarm desteği bulunur. OS zorla durdurma/pil kısıtları teslimatı etkileyebilir; uygulama yeniden açılınca süre kontrol edilir. Yeni yerel izinler ve eklenti için güncel APK gerekir.

#### v38: Kart boyutları, hava fotoğrafları ve bağımsız araçlar

- **Düzeni değiştir** veya **Widget’ları yönet → Kart sırasını ayarla** üzerinden her kartın genişliğini Küçük/Orta/Geniş/Tam satır, yüksekliğini Kısa/Normal/Uzun seçebilirsiniz. İçeriğin gerektirdiği alan korunur; boyutlar ve sıra cihazda kaydedilir. Portre ve yatay Stand aynı seçimleri kullanır.
- Hava kartı koşula uygun uygulamaya dahil **1920 px fotoğraf** gösterir; yağmur, kar ve fırtına fotoğraf üzerinde hareket eder. Görünmeyen sahneler durur, hareket azaltma tercihinde sabit görüntü kullanılır. [Fotoğraf kaynakları ve lisansları](frontend/assets/weather/CREDITS.md).
- Canlı CPU **lavanta**, RAM **şeftali** halka göstergeleridir. PC Kısayolları, Pano, Akıllı Sayfalar, Aktif Uygulama ve Bağlantı ayrı ayrı açılıp kapatılır; eski grup tercihleri taşınır.
- Kayıtlı şehir yoksa yaklaşık şehir PC'nin çıkış IP'siyle **ipwho.is** üzerinden otomatik bulunur. VPN farklı şehir gösterebilir; manuel şehir korunur. GPS izni yalnız **Konumumu kullan** düğmesine basıldığında istenir.
- Yerel medya kapağı eksikse başlık ve sanatçı **iTunes Search** ile otomatik aranır. Şehir ve kapak için ayrı etkinleştirme anahtarları kaldırılmıştır; kullanılan servisler widget ayarlarında belirtilir.

#### v36: Gerçek hareketli sahneler, kart sırası ve monitör parlaklığı

- Pomodoro sahneleri artık uygulamaya dahil edilen **gerçek, sessiz 720p MP4** döngüleridir. Şömine, yağmurlu orman ve kamp ateşi ağsız da çalışır. Kart görünmüyorsa video durur; hareket azaltma/veri tasarrufu açıkken poster gösterilir. **Canlı sahneyi oynat** düğmesiyle sahneyi isteğe bağlı başlatabilir veya durdurabilirsiniz. Kaynak ve lisanslar: [sahne kredileri](frontend/assets/scenes/CREDITS.md).
- **Düzeni değiştir** ile kartları taşıma tutamacından sürükleyin veya ↑/↓ düğmelerini kullanın. Tutamaç odaktayken klavye okları da çalışır. Widget ayarlarında **Kart sırasını ayarla** listesi vardır. Sıra cihazda kaydedilir; portre ve Stand aynı sırayı kullanır.
- **Monitör parlaklığı** kartı WMI/DDC/CI ile gerçek monitörü yönetir. Monitörü seçip sürgüyü bırakınca değer gönderilir; destek yoksa kontrol devre dışı kalır. Harici monitörün fiziksel ayarlarında DDC/CI açık olmalıdır. Yeni Windows bağımlılığı screen-brightness-control, PyInstaller paketine de eklenmiştir.
- Yeni cihazlarda Hava Durumu varsayılan açıktır. IP ile otomatik şehir varsayılan kapalıdır; Widget ayarlarında **IP adresimi ipwho.is üzerinden kullanarak şehri bul** seçeneğini açıkça etkinleştirirseniz kayıtlı şehir yokken yaklaşık şehir bulunur; en fazla 6 saat önbellekler. GPS izin penceresi açılmaz; IP tespiti GPS doğruluğunda değildir, VPN/USB/Tailscale kullanımında PC'nin çıkış şehrini gösterebilir. Manuel seçilmiş şehir korunur; otomatik seçenek kapatılabilir. Ayrı **Konumumu kullan** düğmesi cihazın normal GPS iznini kullanmaya devam eder.
- Kapaklar kare çerçevede kırpılmadan gösterilir; geniş/dikey kapak boşluklarını bulanık kapak zemini doldurur. Kart yüzeyleri, hava çizimleri ve tipografi yenilenmiştir.

#### v35: Modüler widget ve Stand paneli

- **Medya → Widget’ları yönet** ile Şu An Çalan, Hava Durumu, Pomodoro, CPU/RAM, Saat ve Hızlı Araçlar gruplarını açıp kapatın. Tercihler cihazda saklanır; yatay tam ekranda yalnız seçtiğiniz gruplar görünür. Çok kart seçerseniz içerik kaydırılabilir. Ses kartı medya veya sistem grubu açıkken görünür.
- **Eksik kapakları çevrimiçi ara** varsayılan kapalıdır. Açınca yalnız yerel kapak eksik olduğunda başlık ve sanatçı iTunes Search'e gönderilir; eşleşen kapak ve iTunes bağlantısı gösterilir. Yanlış/eksik eşleşme veya internet yoksa müzik simgesi kalır. Sonuçlar en fazla 64 öğelik, 10 dakikalık bellek önbelleğindedir; disk geçmişi tutulmaz. API bilgisi: [Apple Search API](https://developer.apple.com/library/archive/documentation/AudioVideo/Conceptual/iTuneSearchAPI/).
- Hava kartında **Şehir seç / değiştir** ile şehir arayın veya **Konumumu kullan** düğmesine basın. Konum izni yalnız bu eylemde istenir; yaklaşık koordinat PC üzerinden Open-Meteo'ya iletilir. Şehir ve son hava cihazda, sunucu yanıtları 20 dakika önbellekte saklanır. Eski/çevrimdışı veri işaretlenir; şehir değişince eski sıcaklık temizlenir. Veriler [Open-Meteo](https://open-meteo.com/en/docs) (CC BY 4.0).
- Pomodoro odak/kısa mola/uzun mola süreleri **1–120 dakika**, uzun mola döngüsü **1–12** arasında ayarlanabilir. Başlat/duraklat/sıfırla/atla kontrolleri vardır; zaman damgası ve cihaz kaydı yeniden yüklemede süreyi korur. Aşama bitince tek uyarı ve **Molaya geç / Odaklanmaya başla** kartı gösterilir; sonraki aşama otomatik başlamaz. Zil/titreşim kapatılabilir, sistem bildirimi izin düğmesiyle açılır. OS uygulamayı durdurursa bitiş açılışta yakalanır; arka plan OS alarmı kurulmaz.
- Şömine, kamp ateşi ve yağmurlu orman sahneleri uygulamaya dahil edilen 1920×1080 SVG ve CSS atmosferiyle USB/ağsız çalışır. İsteğe bağlı HTTPS arka plan görseli kullanılabilir; video indirmesi gerekmez. Hareket azaltma tercihine uyulur.
- CPU/RAM değerleri PC'de psutil'den gelir; kaynaktan çalıştırırken güncel `requirements.txt` kurulmalıdır. Kilitle/uyku/ekran kapat düğmeleri onaydan sonra mevcut yetkili kontrol kanalını kullanır. Yeni HTTP uçları da Bearer cihaz yetkisi ister. Yerel Gradle çalıştırılmaz; `sync:android` APK üretmez.

#### Medya merkezi, akıllı sayfalar ve pano

- Ayrı **Medya** sekmesi saat/tarih, büyük oynatıcı, dairesel ses göstergesi, aktif uygulama ve bağlantı kartlarını bir araya getirir. Deck'teki **Medya ve hızlı araçlar** düğmesi bu sayfayı açar. Dar ekranlarda kartlar alt alta, geniş ekranlarda yan yana yerleşir.
- Ses kartı Windows'un varsayılan ses çıkışını 0–100 kaydırıcıyla yönetir. Kaydırıcı sessizlik durumunu değiştirmez; **Sessize al / Sesi aç** ayrı düğmedir. Önceki, oynat/duraklat ve sonraki komutları mevcut WebSocket kanalından gönderilir. Parça/sanatçı ve salt okunur süre/ilerleme bilgisi Windows SMTC'ye bilgi veren uygulamalardan gelir; süre bilinmiyorsa **—:—** gösterilir. Kapak görseli Windows medya oturumundan alınır; kaynak görsel sağlamıyorsa müzik simgesi gösterilir. Görseller en fazla 512 piksele küçültülür ve yalnız bellekte tutulur.
- **Yatay tam ekran** düğmesi, telefonu yan koyarak kullanılabilen kapak/oynatıcı/ses düzenini açar. Android yönü yataya kilitler ve sistem çubuklarını gizler. Tarayıcı tam ekrana izin vermiyorsa menüler gizlenerek odak modu açılır; telefonu elle yana çevirebilirsiniz. **Tam ekrandan çık**, Android geri tuşu veya Escape normal görünüme döndürür.
- **Akıllı sayfalar** penceresinde `Code.exe`, `obs64.exe` gibi yalnız dosya adını bir Deck sayfasıyla eşleştirin ve otomatik geçişi etkinleştirip kaydedin. En fazla 32 kural desteklenir. Düzenleme, sürükleme, kayıt ve açık pencereler sırasında geçiş ertelenir. Elle seçtiğiniz sayfa PC'deki aktif uygulama değişene kadar korunur. Kurallar PC'nin kullanıcı veri klasöründeki `smart_profiles.json` içinde tutulur; pencere başlıkları, tam dosya yolları ve geçmiş saklanmaz.
- **Pano paylaş** penceresinde önce **Cihaz panosundan al** veya **PC panosundan al** ile metni önizleyin; sonra **PC panosuna gönder** veya **Cihaz panosuna kopyala** düğmesine basın. Alana elle metin/link de yapıştırabilirsiniz. En fazla 32768 Unicode karakter kabul edilir; dosya/resim aktarılmaz. Pano arka planda okunmaz, snapshot'a girmez, diske/loga yazılmaz; pencere kapanınca veya PC profili değişince önizleme temizlenir. Panoya yazma mevcut içeriği değiştirir.
- Android'de pano native ClipboardManager köprüsünü kullanır ve güncel APK gerektirir. Tarayıcı pano okumasını engelliyorsa elle yapıştırın; güvenli bağlam gerektiren tarayıcı izinleri sistem tarafından yönetilir.
- Durum yalnız görünür Deck veya Medya sekmesinde 1,5 saniyede yenilenir; sunucu 1 saniye önbellekler. Ses aygıtı veya medya bilgisi yoksa durum açıklanır. Yeni HTTP uçları da mevcut Bearer cihaz yetkisini ister ve `Cache-Control: no-store` döndürür; USB/Tailscale aynı API'leri kullanır.
- Kaynaktan çalıştırırken güncel `requirements.txt` kurulmalıdır. Ücretsiz Windows bağımlılıkları pycaw/Core Audio ve PyWinRT 3.2'dir; Linux'ta kurulum atlanır. PyInstaller spec, WinRT'nin dinamik namespace'lerini ve DLL'ini içerir. Bu görevde Windows ses/medya/aktif uygulama okuması doğrulandı; gerçek pano test amacıyla okunmadı veya değiştirilmedi. Frozen EXE ve gerçek Android pano çalışması ayrıca derleme/cihaz doğrulaması gerektirir.

#### v29: Sayfalar ve çoklu aksiyon

- **+ Sayfa** ile Genel, Yayın / Medya veya Kodlama gibi en fazla 8 sayfa oluşturun; her sayfada 15 tuş bulunabilir. Sekmeye dokunarak geçin; son sayfa seçimi PC adresine göre hatırlanır. Sayfalar adlandırılabilir ve son sayfa dışında onayla silinebilir.
- Yeni butonun **+** penceresinde, şablon veya özel eylem eklemeden önce PNG/WebP/JPG seçip önizleyebilirsiniz. Ekleme ve düzenleme aynı ikon bileşenini kullanır; varsayılan ikona dönüş ve devam eden seçimlerin iptali her ikisinde de çalışır.
- **Tuş davranışı → Çoklu aksiyon** ile 2–8 sıralı adım ekleyin: hazır uygulama/medya eylemi, yerel `.exe`, HTTP/HTTPS bağlantısı veya bekleme. Adımlar oklarla sıralanabilir ve silinebilir. Her bekleme en fazla 2000 ms, toplam bekleme en fazla 5000 ms'dir. İç içe makro ve shell komutları kabul edilmez. İlk hata kalan adımları durdurur; önceki adımlar geri alınmaz. Düzenleme modunda makro tuşuna dokunup **Çoklu aksiyonu düzenle** ile tekrar açabilirsiniz.
- Yeni JSON dışa aktarma bütün sayfaları, ikonları ve makroları sürüm 2 olarak içerir (en fazla 9 MB). Eski sürüm 1 dosyaları Genel sayfasına aktarılır. İçe aktarma tüm Deck'i onayla değiştirir. Eski istemciler `/api/deck` üzerinden ilk sayfayı kullanır ve diğer sayfaları silmez; yeni istemciler `GET /api/deck?pages=true` kullanır.
- Android resim seçimi `ACTION_OPEN_DOCUMENT` ve `CATEGORY_OPENABLE` ile sistemin belge sağlayıcılarını açar; PNG/WebP/JPEG filtrelenir. Dosyalar, yerel sağlayıcılar ve Google Fotoğraflar cihazda kurulu/etkin oldukları ölçüde sunulur. Ek geniş depolama izni gerekmez. Bu native değişiklik yeni APK derlemesi gerektirir; fiziksel Redmi/MIUI testi henüz yapılmadı.
- `v29` arayüzü bütün ekranlarda ortak koyu mavi palet, daha büyük dokunma hedefleri, isimli tuşlar ve özel ikonlar için açık renk zemin kullanır. Safe-area, yatay tam ekran, USB ve e-posta akışları korunur.

- Deck'te **Düzenle** düğmesini açın. Tuşları parmağınızla veya fareyle sürükleyip başka bir tuşun üzerinde bırakarak sıralayın. Sıra bilgisayarda kalıcı kaydedilir; normal kullanım modunda kaydırma ve komut gönderme devam eder.
- Düzenleme modunda tuşa dokunarak PNG/WebP seçin, önizleyin ve **İkonu kaydet** düğmesine basın. **Varsayılan ikon** seçimi de kaydetmeyle uygulanır. Aynı pencerede silme ve klavyeyle kullanılabilen önceki/sonraki sıralama düğmeleri bulunur.
- En fazla 4 MB ve 16 megapiksel giriş görseli kabul edilir; istemci görseli oranını koruyarak 128×128 PNG'ye dönüştürür. Sunucu yalnız doğrulanmış, hareketsiz, en fazla 48 KiB PNG kabul eder. İkonlar `deck_config.json` içinde saklanır; ikonlar için `localStorage` kullanılmaz ve bağlı cihazlar aynı Deck'i görür.
- **Profili dışa aktar** ikonları, tuşları ve sıralamayı JSON olarak yedekler. Android APK, sistemin dosya kaydetme penceresini açar; tarayıcı paylaşma veya indirmeyi kullanır. **Profil içe aktar** mevcut Deck'i onayınızla değiştirir; bozuk veya güvenli olmayan eylemler sunucu tarafından reddedilir. Eşleştirme tokenları dışa aktarılmaz. `.exe` yolları hedef bilgisayarda bulunmalıdır.
- Frontend önbellek sürümü `v40`'dir. Native dosya seçme/kaydetme desteği için güncel kaynaklardan APK derlenmelidir; `sync:android` APK üretmez.

### USB bağlantısında ekran yönetimi

USB Kablo (Ağsız), `http://127.0.0.1:8000` üzerinden aynı yetkili ekran API'lerini kullanır; ekran yayını `local` kalitesindedir. İnternet bağlantısı veya `navigator.onLine` şartı yoktur. Ekran yönetimi için yalnız bilgisayarın Windows desteği ve tepsi menüsünde seçilmiş sanal ekran hedefi gerekir.

Ekran topolojisi değiştirme ve monitör listeleme isteklerinin zaman aşımı 15 saniyedir. Genel bağlantı sorguları 3,5 saniye olarak kalır. Önceki 3,5 saniyelik ortak sınır, backend'in 3 saniyeye kadar monitör beklemesine eklenen Windows işlem süresini karşılamayabiliyordu. Durum sorgusu hataları artık arayüzde açıklamasıyla gösterilir; **Monitörleri yenile** tekrar sorgular. Bu kusur otomatik olarak doğrulanmıştır; belirli bir telefondaki USB arızasının tek nedeni olduğunu göstermek için fiziksel cihaz testi gerekir.

### PC bulunamıyor veya bağlantı kurulamıyor

- Telefon ve PC'nin aynı yerel ağa bağlı olduğunu doğrulayın.
- Windows Güvenlik Duvarı'nda **Özel ağlar** için TCP `8000` (HTTP/WebSocket) ve UDP `45890` (keşif) erişimine izin verin.
- Keşif yanıt vermiyorsa uygulamada PC'nin yerel IPv4 adresini elle girin: `http://<PC-IP>:8000`. WSL/Hyper-V sanal ağ adresleri normal LAN adreslerinden daha düşük öncelikle değerlendirilir.
- PC'de `8000` portunu kullanan başka bir servis olmadığını kontrol edin.

### Kısıtlı Wi-Fi yerine USB (ADB) kullanma

Android Platform Tools'u kurun, telefonda USB hata ayıklamayı etkinleştirip cihaz yetkilendirmesini onaylayın. `start_pc_control.bat`, yetkili ADB cihazı bulursa aşağıdaki yönlendirmeyi otomatik kurar:

```powershell
adb reverse tcp:8000 tcp:8000
```

Ardından uygulamada PC adresini elle `http://127.0.0.1:8000` olarak girin. USB yönlendirmesi HTTP bağlantısını taşır; UDP keşfinin çalışması için Wi-Fi yerine bu adresi elle seçin.

### Sürüm dosyalarını indirme

`PCKontrolMerkezi.exe` ve `PCKontrolMerkezi-debug.apk` dosyaları yayımlanmış sürümlerin [Releases](https://github.com/efeyigitaltun/pc-deck/releases/latest) sayfasındaki varlıklar bölümünden doğrudan indirilir; APK'yı ZIP'ten çıkarmak gerekmez. Yeni bir sürüm henüz yayımlanmadıysa GitHub Actions çalıştırmasının Artifact'leri geçici alternatif olabilir; bunlar ZIP olarak indirilir ve 14 gün sonra silinir.

### PWA kurulumu ve ekranı açık tutma

Telefon tarayıcısında LAN IP'sine düz HTTP ile bağlanmak arayüzü kullanmak için yeterlidir. Ana ekrana kurulum, Service Worker ve tarayıcı Wake Lock özellikleri güvenli bağlam gerektirir; HTTPS kullanın veya PC'de `localhost` üzerinden açın. Capacitor Android uygulamasında ekranı açık tutma native eklentiyle yönetilir.
