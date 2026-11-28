# Canlı Ekran Klavyesi ve Hardware Deck Tasarım Notu

## Amaç

Yatay tam ekran Stream Deck'te 15 tuşa kadar olan ızgara, kullanılabilir yüksekliği tam doldursun; ikonlar kırpılmasın ve çıkış kontrolü tuşların üzerine binmesin. Canlı Ekran'da kullanıcı, Android klavyesini açıp metni ve sık kullanılan tuşları hem normal hem yatay tam ekran görünümde PC'ye gönderebilsin.

## Kapsam ve kısıtlar

- Mevcut normal Deck, canlı görüntü akışı ve `/ws/control` protokolü korunur.
- Metin Windows'ta mevcut UTF-16 `KEYEVENTF_UNICODE` yoluyla yazılır; Türkçe karakter davranışı değiştirilmez.
- Yalnızca `Ctrl+C` ve `Ctrl+V` sabit izinli modifier chord'ları olarak eklenir.
- Android yazılım klavyesi açıldığında `adjustResize`, `visualViewport` ve mevcut boyut gözlemcileri ekran geometrisini yeniler.
- Frontend servis-worker ve kaynak sürümü `v16` olur; yeni bağımlılık eklenmez.

## Yaklaşımlar

1. **Mevcut kontrol hattını genişlet (seçilen):** Klavye metni `key_text`, hızlı tuşlar `key_special` olarak mevcut kontrol WebSocket'inden gider. Windows Unicode enjeksiyonu yeniden kullanılabilir; ayrı kanal veya metin/pano bağımlılığı gerekmez.
2. **Ayrı klavye/pano kanalı:** Ek protokol ve pano yaşam döngüsü gerektirir; mevcut Unicode `SendInput` yolu zaten Türkçe metni desteklediğinden gereksiz karmaşıklıktır.

Deck yerleşiminde çıkış düğmesini sabit overlay olarak tutmak yerine flex sütununun alt kontrol çubuğuna ayırmak seçilmiştir. Bu, tüm ızgara alanını net biçimde tanımlar ve tuşların üzerini kapatmaz.

## Uygulama notları

Deck tam ekran paneli güvenli alan paylarını koruyan `100vw × 100dvh` flex sütun olur; 5×3 grid kalan yüksekliği paylaşır. Tuş içeriği boyut sınırlı ve `contain` ile ölçeklenir. Canlı ekran klavye overlay'i ekranı tamamen kapatmadan yarı saydam yazma satırı ve hızlı tuş şeridi sunar; normal ve tam ekran için ayrı açma düğmeleri aynı overlay'i kontrol eder.
