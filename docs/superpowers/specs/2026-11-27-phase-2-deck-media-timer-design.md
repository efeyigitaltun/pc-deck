# Faz 2 — Deck, Medya ve Kapatma Zamanlayıcısı Tasarımı

## Amaç

Eşleştirilmiş telefondan bilgisayardaki sabit uygulama, medya/ses ve güç eylemlerini çalıştırmak; normal ve zorunlu kapatma zamanlayıcısını WebSocket üzerinden güvenli biçimde yönetip yeniden bağlanan istemciyle eşitlemek.

## Mevcut durum ve kapsam

`backend/main.py` `/ws/control` üzerinde token doğrulaması ve ping/pong sağlıyor. `frontend/index.html` Deck'i yer tutucu olarak gösteriyor; dört sekme ve karanlık mobil kabuk hazır. Mevcut eşleştirme verisi korunacak.

Faz 2; Chrome, Hesap Makinesi, Not Defteri, Dosya Gezgini, ses/medya tuşları, ekran kilidi, monitör kapatma, iki kipli zamanlayıcı, atomik +5 dk/iptal, WS senkronizasyonu ve Deck arayüzünü kapsar. Serbest shell/PowerShell çalıştırma, ekran akışı ve diğer sekmelerin gerçek kontrolleri kapsam dışıdır.

## Yaklaşımlar ve karar

1. **Sabit Windows API/işlem çağrıları + Python zamanlayıcı yöneticisi (seçildi):** Eylemler sunucu tarafında whitelist'tir; Windows tuşları/güç API'leri sabit parametrelerle, uygulamalar sabit executable listeleriyle çalışır. Normal kapatma Python görevinde tutulur; zorunlu kapatma Windows zamanlayıcısı ve Python durum aynasıyla yürütülür. Ek Python paketi gerekmez.
2. **PyAutoGUI/PyCAW gibi genel masaüstü kütüphaneleri:** Ek bağımlılık ve daha geniş otomasyon yüzeyi getirir; bu sabit eylem listesi için gerekli değildir.
3. **Her iki kip için yalnız Windows kapatma zamanlayıcısı:** Normal kipin Python sunucusunda sayım tutması şartını karşılamaz.

Zorunlu kipte `shutdown.exe /s /f /t <saniye>` kullanılacaktır: Windows'ta `/f` uygulamaları zorla kapatma bayrağıdır. Normal kip `shutdown.exe /s /t 0` çağırır ve `/f` kullanmaz. Zorunlu kipte arayüz açık belgelerin kaybolabileceği uyarısını sürekli gösterir.

## Davranış ve arabirimler

- `backend/system_control.py`: sabit action ID whitelist'i, Windows uygulama açma, media/volume key'leri, lock, monitor-off ve shutdown/abort primitive'leri. İstemci executable, argüman veya komut satırı gönderemez; subprocess `shell=False` ve yalnız sabit argümanlarla çalışır.
- `backend/timer_manager.py`: tek aktif timer, `asyncio.Lock`, timer task'ı, UUID `timer_id`, monoton artan `state_version`, `start(mode, minutes)`, `extend()` (+300 sn), `cancel()`, `shutdown_now(mode)` ve `snapshot()`. Timer metadata'sı atomik olarak `backend/timer_state.json` dosyasına yazılır ve sunucu başlangıcında okunur.
- Timer süreleri 1–1440 dakika; +5 dk geçerli hedef zamana 300 saniye ekler. Gelecekteki normal timer sunucu yeniden başlayınca devam eder; süresi geçmiş kayıt otomatik kapatma başlatmadan temizlenir. Zorunlu timer metadata'sı yeniden yüklenir ve Windows'un daha önce başlattığı geri sayımın sürdüğü varsayılır.
- Zorunlu timer değiştirilirken önce `shutdown.exe /a`, sonra yeni kapatma planlanır. Yeni plan başarısızsa önceki kalan süreyi geri kurmayı dener; geri yükleme de başarısızsa durum boş olarak yayınlanır ve hata döner. `shutdown /a` Windows'ta sistem genelidir; yalnız bu uygulamanın zorunlu timer'ı aktifken çağrılır ve arayüzde başka bekleyen kapatmaları da iptal edebileceği belirtilir.
- `shutdown_now(mode)`, mevcut timer'ı iptal edip anlık kapatmayı aynı kilit altında uygular. Komut başarısızsa eski timer'ı korur/geri kurar; başarılıysa timer durumunu boşaltıp yayınlar.
- WS protokolü: `action` (sabit action ID), `timer_start` (mode, minutes), `timer_extend`, `timer_cancel`, `shutdown_now` (mode). Her komut `request_id` ile `command_result` alır. Bağlantı açıldığında ve her timer geçişinde `timer_state` yayınlanır.
- `timer_state`: `timer_id`, `mode` (`normal`/`forced` veya boş), `target_timestamp`, `server_time` ve `state_version`. Timestamp değerleri Unix epoch milisaniyesidir; timer yokken ID/mode/target null olur.
- Deck: başlatıcılar ve sistem eylemleri için büyük grid, ayrı medya/ses grubu, kip seçimi ve hazır/özel dakika alanı. Anlık kapatma iki aşamalı basılı-tut + `confirm` koruması taşır.
- Timer aktifken dört sekmenin üzerinde görünen sabit floating pill: sunucu zamanına göre geri sayım, kip, +5 dk, iptal; pointer ile sürüklenir, köşeye oturur ve konumu `localStorage`'da saklanır. Bir dakikanın altında kırmızı olur. Eylem geri bildirimi, 44px+ hedefler ve desteklenirse kısa titreşim kullanılır.

## Güvenlik ve hata davranışı

- Tüm WS eylemleri geçerli cihaz token'lı mevcut `/ws/control` üzerinden geçer. Unknown action, geçersiz timer modu/süresi ve hatalı mesaj reddedilir; hiçbir istemci girdisi shell'e aktarılmaz.
- Windows olmayan sistemlerde masaüstü eylemleri açık hata döndürür; sunucu import edilebilir kalır.
- Zorunlu timer iptal/yeniden plan hataları state'i başarı gibi göstermeden raporlanır. Broadcast hatası timer durumunu geri almaz; bağlantı yeniden açılınca snapshot tekrar gönderilir. Timer dosyası atomik replace ile yazılır; geçersiz dosya sessizce üzerine yazılmaz.
- Testlerde gerçek uygulama, tuş, kilit veya kapatma çağrısı çalıştırılmaz; controller sahte/monkeypatch edilir.

## Builder incelemesi kararları

Bağımsız tasarım incelemesindeki üç belirsizlik şöyle çözüldü: timer metadata'sı sunucu yeniden başlatmalarında korunur; `/shutdown /a` yalnız uygulamanın zorunlu timer'ı aktifken kullanılır ve Windows'un global iptal sınırı UI'da açıklanır; anlık kapatma mevcut timer'ı aynı işlemde değiştirir ve başarısızlıkta eski durumu korumaya çalışır.

## Tasarım ilkeleri

Var olan koyu tema ve 4 sekmeli navigasyon korunur. 375px temel genişliğe göre 8pt ritmi, başparmak alanında ana eylemler, tutarlı kartlar, belirgin zorunlu kip uyarısı ve düşük yoğunluklu basılma animasyonu kullanılır. Floating pill alt navigasyon ve sekme içeriğinin üzerinde kalır; sürükleme eylem düğmelerinden ayrı bir tutamaçtan yapılır.
