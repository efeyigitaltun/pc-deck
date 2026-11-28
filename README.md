# PC Kontrol Merkezi — Faz 1–6 ve Windows uygulaması

Windows için FastAPI kontrol sunucusu, tek kullanımlık cihaz eşleştirmesi, ayrı yetkili WebSocket kanalları ve mobil öncelikli PWA arayüzü.

## Gereksinimler

- Windows 10/11
- Python 3.11 veya üzeri
- Telefon ve bilgisayar aynı yerel Wi-Fi ağında (LAN üzerinden bağlantı için)

## İlk kurulum (PowerShell)

Proje klasöründe:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Komut isteminde (cmd) sanal ortamı etkinleştirmek için `.venv\Scripts\activate.bat` kullanabilirsiniz.

## Günlük kullanım (Windows)

İlk kurulumdan sonra proje kökündeki `start_pc_control.bat` dosyasına çift tıklayın. Betik `.venv` içindeki Python'u, yoksa PATH'teki `python` komutunu kullanır; etkin yerel IPv4 adresini ve varsa USB ile bağlı Android cihaz için USB-C URL'sini yazdırır, ardından Uvicorn'u başlatır. Sunucu konsolunda tek kullanımlık 6 haneli eşleştirme kodu görünür. Bilgisayarda `http://localhost:8000`, telefonda Wi-Fi için `http://<yerel-ip>:8000` veya USB-C için `http://127.0.0.1:8000` adresini açın. Betik hata halinde kapanmadan önce `pause` ile bekler. Windows Güvenlik Duvarı sorarsa Python/Uvicorn için **Özel ağlar** erişimine izin verin.

### Sanal 3. monitör (Virtual Display Driver)

Kullandığınız Virtual Display Driver'ı kurup etkinleştirin; gerekiyorsa sürücünün istediği yeniden başlatmayı yapın. Windows **Ayarlar → Sistem → Ekran** bölümünde sanal ekranın etkin ve genişletilmiş olduğuna bakın. PC Kontrol Merkezi'nde **Canlı Ekran** sekmesini açıp monitör listesini yenileyin ve sanal ekranı seçin. Monitör kapatılır veya devre dışı bırakılırsa uygulama etkin monitör listesini yenileyip birincil ekrana, yoksa ilk etkin ekrana geçer. Monitör kimlikleri ekranlar değiştiğinde farklılaşabilir.

### USB-C ile Android bağlantısı (ADB reverse)

1. Android Platform Tools'u kurup `adb` komutunu PATH'e ekleyin.
2. Telefonda **Geliştirici seçenekleri → USB hata ayıklama** ayarını açın; veri destekli USB-C kablosuyla PC'ye bağlayıp telefondaki yetkilendirme isteğini onaylayın.
3. `start_pc_control.bat` dosyasını çalıştırın. Bağlı ve yetkili cihaz algılanırsa betik `adb reverse tcp:8000 tcp:8000` ayarını yapar ve `http://127.0.0.1:8000` adresini gösterir.

ADB kurulu değilse veya cihaz bağlı/yetkili değilse başlatıcı hata vermeden Wi-Fi seçeneğiyle devam eder. Wi-Fi için telefon ve PC aynı yerel ağa bağlı olmalıdır.

Telefondaki **Cihaz Eşleştir** ekranına terminalde veya tepsi menüsünde görünen kodu girin. Kod yalnızca bir kez kullanılır; cihaz token'ı tarayıcının `localStorage` alanında tutulur. Token özeti geliştirme modunda `backend/paired_devices.json`, paketlenmiş uygulamada `%APPDATA%\PCKontrolMerkezi\paired_devices.json` dosyasına kaydedilir. Bu dosyalar Git'e eklenmez. Uygulamadaki çıkış düğmesi o cihaza ait yetkiyi sunucudan kaldırır. Yeni bir cihazı eşleştirmek için sunucuyu yeniden başlatıp yeni kodu kullanın.

## Windows masaüstü uygulaması (.exe)

Kaynak koddan tek dosyalık, konsolsuz `dist\PCKontrolMerkezi.exe` üretmek için Windows'ta Python 3.11+ kurulu olmalı ve proje kökünde `build_exe.bat` çalıştırılmalıdır. Betik paketleme bağımlılıklarını kurar ve PyInstaller'ı çalıştırır. Oluşan `.exe`'yi başka bir Windows 10/11 bilgisayarında Python kurmadan çalıştırabilirsiniz. Uygulama sağ alt sistem tepsisinde çalışır; sağ tık menüsünden tarayıcıyı açabilir, eşleştirme kodunu kopyalayabilir veya uygulamadan çıkabilirsiniz. Kullanıcı ayarları `%APPDATA%\PCKontrolMerkezi` altında tutulur.

### Android APK için yerel ağ keşfi

Sunucu UDP `45890` portunda `{"service":"pc-deck","type":"discover"}` isteğine yanıt verir ve aynı porta periyodik JSON duyurusu gönderir. Duyuru/yanıt alanları `service`, bilgisayar `name`, kullanılacak `ip`, HTTP `port` (`8000`) ve `version` değerlerini içerir; eşleştirme kodu yayınlanmaz. Windows Güvenlik Duvarı sorarsa uygulamaya **Özel ağlar** erişimi verin. Telefon ve PC aynı yerel ağda olmalıdır.

## PWA ve güvenli bağlam notu

Manifest `standalone` görünümünü, uygulama kabuğu için Service Worker önbelleğini ve karanlık tema renklerini tanımlar. Chrome'da **Ana ekrana ekle** özelliğinin tam PWA kurulumu ve Ekranı Açık Tut (Wake Lock) için HTTPS gerekir; `localhost` da güvenli bağlam sayılır. Telefonun LAN IP'sine düz `http://` ile bağlanmak kontrol ve ekran bağlantısını çalıştırır, ancak tarayıcı güvenlik kısıtlamaları nedeniyle Wake Lock ve Service Worker/kurulum özelliğini devre dışı bırakabilir. Bu özellikler için telefonda güvenilen bir sertifikayla HTTPS sağlayan bir ters proxy kullanın.

## Özellikler (Faz 1–6 ve Windows uygulaması)

- `/api/pair`, `/api/session`, `/api/unpair` ve eşleştirilmiş `/ws/control`
- 3 saniyelik ping/pong, kopmada exponential backoff ve timer snapshot senkronizasyonu
- Sabit whitelist ile Opera GX, Hesap Makinesi, Not Defteri, Dosya Gezgini; medya/ses tuşları; ekran kilidi ve monitör kapatma
- Deck üzerinde Normal/Zorunlu timer, hazır ve özel dakika süreleri, atomik +5 dk/iptal ve sürüklenebilir geri sayım kapsülü
- Timer durumu geliştirme modunda `backend/timer_state.json`, paketlenmiş uygulamada `%APPDATA%\PCKontrolMerkezi\timer_state.json` içinde atomik olarak saklanır; runtime dosyaları Git'e eklenmez
- Zorunlu mod `/f` ile uygulamaları kapatabilir ve kaydedilmemiş işleri kaybettirebilir. İptal için kullanılan Windows `shutdown /a` komutu başka bir uygulamanın bekleyen sistem kapatmasını da durdurabilir.
- Touchpad: göreli fare hareketi, sol/sağ tık, iki parmak kaydırma, sürükle/tut, mobil klavye ve pencere yönetimi
- Giriş olayları `ctypes`/Windows `SendInput` ile çalışır; Türkçe Unicode ve çok satırlı metin desteklenir. WebSocket kopunca basılı fare/modifier tuşları bırakılır; pencere kapatma `WM_CLOSE` isteği gönderir.
- Canlı Ekran ayrı ve yetkili `/ws/screen` WebSocket kanalında JPEG kareleri, ACK akışı, kalite profilleri ve imleç bindirmesi kullanır; monitör kaybolursa yayın temizce sonlanır ve frontend etkin monitöre döner
- Windows tepsi uygulaması ve PyInstaller tek dosya paketi; `frontend/` bundle içinden sunulur, değiştirilebilir ayarlar `%APPDATA%\PCKontrolMerkezi` altında saklanır
- UDP `45890` yerel ağ keşfi: JSON duyuru ve Android APK için sorgu yanıtı
- `requirements.txt` çalışma zamanı için `pystray`, paketleme için PyInstaller içerir

## Güvenli testler

```powershell
python -m unittest discover -s tests -v
python -m compileall -q backend tests
node --check frontend/app.js
node --check frontend/sw.js
```

Testler Windows kapatma/uygulama/tuş eylemlerini mock'lar; gerçek sistem eylemi çalıştırmaz.
