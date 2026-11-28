# PC Kontrol Merkezi — Faz 1, 2 ve 3

FastAPI sunucusu, tek kullanımlık cihaz eşleştirmesi, yetkili WebSocket bağlantısı, Windows Deck/medya/giriş kontrolleri ve mobil öncelikli PWA arayüzü.

## Gereksinimler

- Windows 10/11
- Python 3.11 veya üzeri
- Telefon ve bilgisayar aynı yerel Wi-Fi ağında (LAN üzerinden bağlantı için)

## Kurulum ve çalıştırma (PowerShell)

Proje klasöründe:

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m uvicorn backend.main:app --host 0.0.0.0 --port 8000
```

Komut isteminde (cmd) sanal ortamı etkinleştirmek için `.venv\Scripts\activate.bat` kullanabilirsiniz.

Sunucu başladığında terminalde tek kullanımlık 6 haneli eşleştirme kodu ve algılanan yerel IP adresleri yazdırılır. Bilgisayar tarayıcısında `http://localhost:8000`, telefonda ise terminalde gösterilen `http://<yerel-ip>:8000` adresini açın. Windows Güvenlik Duvarı sorarsa Python/Uvicorn için **Özel ağlar** erişimine izin verin.

Telefondaki **Cihaz Eşleştir** ekranına terminal kodunu girin. Kod yalnızca bir kez kullanılır; başarılı eşleştirmeden sonra cihaz token'ı tarayıcının `localStorage` alanında, token özeti ise `backend/paired_devices.json` dosyasında tutulur. Bu JSON dosyası Git'e eklenmez. Uygulamadaki çıkış düğmesi o cihaza ait yetkiyi sunucudan kaldırır. Yeni bir cihazı eşleştirmek için sunucuyu yeniden başlatıp yeni kodu kullanın.

## PWA ve güvenli bağlam notu

Manifest `standalone` görünümünü, uygulama kabuğu için Service Worker önbelleğini ve karanlık tema renklerini tanımlar. Chrome'da **Ana ekrana ekle** özelliğinin tam PWA kurulumu ve Ekranı Açık Tut (Wake Lock) için HTTPS gerekir; `localhost` da güvenli bağlam sayılır. Telefonun LAN IP'sine düz `http://` ile bağlanmak Faz 1'in kontrol bağlantısını çalıştırır, ancak tarayıcı güvenlik kısıtlamaları nedeniyle Wake Lock ve Service Worker/kurulum özelliğini devre dışı bırakabilir. Bu özellikler için telefonda güvenilen bir sertifikayla HTTPS sağlayan bir ters proxy kullanın.

## Faz 1–3 kapsamı

- `/api/pair`, `/api/session`, `/api/unpair` ve eşleştirilmiş `/ws/control`
- 3 saniyelik ping/pong, kopmada exponential backoff ve timer snapshot senkronizasyonu
- Sabit whitelist ile Opera GX, Hesap Makinesi, Not Defteri, Dosya Gezgini; medya/ses tuşları; ekran kilidi ve monitör kapatma
- Deck üzerinde Normal/Zorunlu timer, hazır ve özel dakika süreleri, atomik +5 dk/iptal ve sürüklenebilir geri sayım kapsülü
- Timer durumu `backend/timer_state.json` içinde atomik olarak saklanır; bu runtime dosyası Git'e eklenmez
- Zorunlu mod `/f` ile uygulamaları kapatabilir ve kaydedilmemiş işleri kaybettirebilir. İptal için kullanılan Windows `shutdown /a` komutu başka bir uygulamanın bekleyen sistem kapatmasını da durdurabilir.
- Touchpad: göreli fare hareketi, sol/sağ tık, iki parmak kaydırma, sürükle/tut, mobil klavye ve pencere yönetimi
- Giriş olayları `ctypes`/Windows `SendInput` ile çalışır; Türkçe Unicode ve çok satırlı metin desteklenir. WebSocket kopunca basılı fare/modifier tuşları bırakılır; pencere kapatma `WM_CLOSE` isteği gönderir.
- Canlı Ekran ve Yan Ekran Faz 1 yer tutucuları olarak kalır
- Yeni Python paketi eklenmedi; `requirements.txt` değişmedi

## Güvenli testler

```powershell
python -m unittest discover -s tests -v
python -m compileall -q backend tests
node --check frontend/app.js
node --check frontend/sw.js
```

Testler Windows kapatma/uygulama/tuş eylemlerini mock'lar; gerçek sistem eylemi çalıştırmaz.
