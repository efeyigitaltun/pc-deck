# Stream Deck Görünümü ve Dinamik Deck Tasarımı

## Amaç

PC Kontrol Merkezi’nin Deck sekmesini Redmi Note 9’da fiziksel Stream Deck hissi veren, ikon odaklı bir 15 tuş gridine dönüştürmek; tuşları sunucuda saklanan JSON config’inden üretmek ve mobil arayüzden güvenli biçimde düzenlemeyi sağlamak.

## Kapsam ve mevcut durum

Mevcut Deck HTML’i statik uygulama/medya/güç kartlarından oluşuyor. Eylemler token doğrulamalı `/ws/control` içindeki sabit `action` mesajlarıyla çalışıyor. Bu değişiklik statik Deck’i, config API’si ve editörle değiştirir; diğer sekmeler, eşleştirme ve timer protokolü korunur.

## Yaklaşımlar

1. **Dosya tabanlı sunucu config’i + kısıtlı eylem türleri (seçildi):** `backend/deck_config.json` tek kaynak olur; token korumalı GET/PUT API config’i doğrular ve atomik kaydeder. WS yalnız button ID’si taşır; sunucu config’teki eylem türünü çözüp whitelist başlatıcıya verir. Yeni veritabanı/dependency gerekmez ve kullanıcı isteğindeki yerel JSON kalıcılığını sağlar.
2. **Tarayıcı `localStorage` config’i:** Sunucu API’si gerekmez ama cihazlar arası senkronizasyon ve talep edilen backend dosya kalıcılığı olmaz.
3. **İstemciden doğrudan exe/komut/URI göndermek:** Daha az server config kodu gerektirir fakat eylem yüzeyini genişletir; reddedildi. WS yalnız kayıtlı button ID’si alacak, shell komutu hiçbir zaman kabul edilmeyecek.

## Tasarım kararları

- Dosya şeması: `{"version":1,"buttons":[...]}`; her tuş `id`, görünür metin taşımayan `name` (yalnız aria label), `icon`, `color` ve `action` içerir. Maksimum 15 tuş, benzersiz ID, sabit logo anahtarı ve `#RRGGBB` renk doğrulanır.
- Eylemler yalnız üç şekildedir: allowlist’teki `builtin`, mutlak yerel `.exe` `executable`, `http`/`https` `url`. Builtin app/protokol bağları sunucuda sabittir. Custom exe shell ve argüman kullanmadan başlatılır; URL ve bilinen Steam/Epic/Spotify protokolleri `os.startfile` ile açılır.
- Varsayılan 10 tuş: Discord, Steam, Epic Games, Spotify, YouTube, Chrome, Ses Kıs, Ses Aç, Sessize Al, Oynat/Duraklat. Şablonlar Twitch, OBS, VS Code, CapCut ve WhatsApp’tır. Twitch/CapCut/WhatsApp HTTPS sayfaları açar; OBS ve VS Code sabit bilinen kurulum yollarını arar ve bulunamazsa açık hata verir.
- Config kullanıcı SVG’si/HTML’i içermez. Ön yüz sabit inline-SVG registry’sinden logo seçer; tuşlarda görünen başlık olmaz. Erişilebilir ad `aria-label`/`title` ile korunur.
- `/api/deck` GET ve PUT geçerli cihaz bearer token’ı ister. PUT doğrulama sonrası temp dosyaya yazıp atomik replace eder. Eksik config ilk kullanımda varsayılan listeye döner; bozuk config fail-closed olur ve kullanıcıya dosyayı düzeltme yönlendirmesi gösterilir. Add/delete işlemleri hemen kaydedilir; sıralama JSON dizisi sırasıdır, drag-reorder bu fazda yoktur.
- `/ws/control` mevcut token/subprotocol kapısını korur. Yeni komut `{"type":"deck_action","button_id":"...","request_id":"..."}` biçimindedir; sunucu ID’yi güncel config’te bulmadan eylem çalıştırmaz. Eski action dispatcher ve timer mesajları geriye uyum için kalır.
- Portrede 3 sütun × en çok 5 satır; yatayda 5 sütun × en çok 3 satır; tuşlar kare, 16px radius, marka rengi ışık/bevel ve basılma içeri çökme efekti taşır. `+` tuşu ve düzenleme kontrolü görünür metin kullanmaz. Silme yalnız düzenleme modunda yapılır.
- Timer kontrolleri `dialog` tabanlı alt çekmeceye taşınır. Ekleyici dialog’u hazır şablonları ve özel ad/exe veya URL/renk/logo formunu sunar.
- CSS/JS kaynak URL’leri `?v=3` olur; Service Worker shell cache adı v3’e yükseltilip eski cache silinir.

## Başlatıcı ve editör davranışı

- Discord önce `%LOCALAPPDATA%\\Discord\\Update.exe --processStart Discord.exe`, sonra bilinen Discord Start Menu kısayolunu dener. Steam `steam://open/main`, Epic `com.epicgames.launcher://apps/` ile açılır. Spotify `spotify:` ile açılır; protokol kayıtlı değilse `https://open.spotify.com/` denenir. YouTube Chrome değil, varsayılan tarayıcıdaki sabit HTTPS URL ile açılır.
- Edit modunda key silinir; ekleme tuşu tek seferlik add dialog’u açar. Hazır template seçimi anında kaydeder. Custom entry formu ad, tek hedef (`.exe` veya HTTPS/HTTP URL), renk ve sabit logo registry’sinden ikon seçer. Başarısız PUT config’i ve görünen grid’i önceki durumda tutar.

## Güvenlik ve hata davranışı

- API’ler token olmadan erişilemez; WS command yalnız authorize edilmiş socket’ten kabul edilir.
- ID/path/action serbest komut veya shell metnine aktarılmaz. Custom executable mutlak yerel `.exe` olmalı; UNC, relative, başka uzantı ve `file:`/başka URL şemaları reddedilir.
- Renk ve ikon registry anahtarı doğrulanır; istemci config’inden SVG, HTML, process argümanı veya shell string’i kabul edilmez.
- Sistem başlatıcısı hatası `command_result` ile UI toast’ına döner ve sunucu loguna yazılır. Kaydetme başarısızlığı mevcut config’i korur.

## Test sınırları

Config validation/persistence, API auth, WS ID dispatch, URI/exe allowlist ve frontend grid/cache kontratları stdlib unittest ile test edilir. Gerçek uygulama başlatma ve URL açma testlerde mock edilir; görsel doğrulama fiziksel cihazda ayrıca yapılmalıdır.
