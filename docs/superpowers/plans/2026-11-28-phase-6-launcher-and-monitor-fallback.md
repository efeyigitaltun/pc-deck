# Faz 6: Başlatıcı ve Monitör Geri Dönüşü Uygulama Planı

> **For agentic workers:** Use this plan task-by-task. Steps use checkbox syntax.

**Goal:** Tek tıkla başlatma, kaybolan monitörde güvenli yayın sonlandırma ve otomatik etkin monitöre dönüş sağlamak.

**Architecture:** Başlatıcı Python/IPv4/ADB seçeneklerini algılayıp Uvicorn'u çalıştırır. Ekran yakalama, monitörün kaybolmasını sınıflandırılmış bir hata olarak WS istemcisine bildirir; frontend monitör listesini yenileyip birincil veya ilk etkin monitörü seçerek yayını yeniden başlatır.

**Tech Stack:** Windows batch, Python asyncio/FastAPI, JavaScript, unittest.

**Spec:** Kullanıcı isteği — Faz 6 (başlatıcı, sanal monitör koruması, dokümantasyon ve cache v11).

## Global Constraints

- Yeni Python bağımlılığı ekleme.
- Kontrol ve ekran WebSocket kanallarını ayrı tut.
- Frontend kaynakları/Service Worker cache sürümünü `v11` yap.
- Git commit oluşturma.

## Review Focus

- `.venv` yok, Python yok veya ağ arayüzü yok: başlatıcı anlaşılır hata versin; hata sonunda pencere açık kalsın.
- ADB yok/cihaz yok: sessizce devam et; bağlı cihaz varsa reverse başarısını bildir.
- Monitör ilk yakalamadan önce veya akış sırasında kaybolursa hata mesajı gönder, normal kapan ve etkin monitöre dön.
- Monitör listesi boşsa otomatik yeniden başlatma yapma.

---

### Task 1: Windows başlatıcısı ve günlük kullanım belgesi

**Files:** Create `start_pc_control.bat`; modify `README.md`.

- [x] Başlatıcıda `.venv\Scripts\python.exe` önceliği, PATH `python` fallback'i, varsayılan IPv4 seçimi, isteğe bağlı ADB reverse, Uvicorn ve son `pause` adımlarını uygula.
- [x] README'ye başlatma, Virtual Display Driver ve USB-C `adb reverse` yönergelerini ekle.

### Task 2: Monitör kaybını sınıflandır ve backend'de temiz kapat

**Files:** Modify `backend/screen_stream.py`, `backend/main.py`; test `tests/test_screen_stream.py`, `tests/test_screen_api.py`.

- [x] Monitör yokken yakalamanın sınıflandırılmış hata verdiğini test et ve doğrula.
- [x] `MonitorUnavailableError` ekle; seçili monitör listede yoksa bunu fırlat.
- [x] WS entegrasyon testinde `screen_error` kodu/mesajı ve normal kapanışı doğrula.
- [x] Akış döngüsünde bu hatayı JSON bilgilendirmesi ve temiz kapanışla işle; diğer yakalama hataları mevcut hata kapanışını korusun.

### Task 3: Frontend geri dönüşü ve cache v11

**Files:** Modify `frontend/app.js`, `frontend/index.html`, `frontend/sw.js`; test `tests/test_frontend_contract.py`.

- [x] Monitör kaybı için frontend sözleşme testini ekle/güncelle.
- [x] Bildirim göster, monitör listesini yenile, primary/ilk monitörü seç ve uygun koşullarda yayını yeniden başlat.
- [x] HTML/JS/Service Worker asset URL'leri ve cache adını `v11` yap.

### Task 4: Doğrulama

- [x] README/başlatıcı içeriğini gözden geçir.
- [x] `python -m unittest discover -s tests`, `ruff check backend tests` ve `node --check frontend/app.js` / `node --check frontend/sw.js` çalıştır.
