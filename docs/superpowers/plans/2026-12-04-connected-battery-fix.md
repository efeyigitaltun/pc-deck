# Bağlı cihaz filtresi ve Bluetooth kulaklık hata düzeltmesi

Kullanıcı yalnız bağlı cihazların görünmesini ve bağlı BT kulaklığın eksiksiz listelenmesini istedi.

Kök nedenler: normalizer yalnız false değerini eliyordu, unknown/boxed COM değerleri kalıyordu. PowerShell WinRT Properties alanları JSON'a boş COM nesnesi olarak çıkıyordu. Kaynak PnP kayıtları Bluetooth hizmetleri ve sistem controller adlarını da ürün olarak sınıflandırabiliyordu. Kulaklık pilini sunan Hands-Free AG arayüzü erken filtreleniyordu; ürün adı üzerinden eşleştirme aynı adlı cihazları karıştırabilirdi.

Çözüm: IsConnected AQS filtresiyle doğrudan canlı BT uç noktaları temel alınır; boxed bağlantı alanları serileştirilmez. Uç noktanın uzak BT adresi PnP kök kimliğiyle eşleştirilir, fiziksel container içindeki ses/batarya alt arayüzleri yalnız zenginleştirme için kullanılır. Pil sunulmasa veya PnP eşleştirmesi bulunmasa da bağlı uç nokta gösterilir. Backend ve UI yalnız connected===true kayıtlarını gösterir. USB alıcı/USB audio bridge gibi radyo bağlantısını doğrulamayan kayıtlar dışarıda kalır. Bağlantı cache/poll 5 saniye, manuel refresh cache'i atlar. Kullanıcının işletim sistemi eşleşmeleri silinmez.

Doğrulama: normalizer bilinmeyen/boxed/truthy kayıtları eler; marka adlı kulaklık ses alt arayüzüyle tanınır; HFP alt arayüz pil yüzdesi korunur; aynı isim farklı kimlikler karışmaz; yenileme ve TTL sonrası kopan cihaz kaldırılır; UI'da savunma filtresi, API auth/no-store ve force refresh test edilir. Gerçek Windows sorgusunda yalnız soundcore R50i, headphones, connected=true ve %100 döndü. Kaynaklarda gerçek cihaz kimliği/MAC tutulmaz.
