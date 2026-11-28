# Faz 2 — Deck, Medya ve Zamanlayıcı Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Token doğrulamalı WebSocket'ten yalnızca whitelist Windows eylemleri çalıştırmak; normal/zorunlu timer'ı ve mobil Deck kontrollerini güvenilir biçimde sunmak.

**Architecture:** `SystemController` sabit Windows primitive'lerini sağlar; `TimerManager` tek aktif timer'ı kilit, atomik JSON metadata ve WS snapshot yayınlarıyla yönetir. `main.py` mevcut yetkilendirilmiş WebSocket'i `action` ve timer protokolüyle genişletir; `app.js` Deck komutlarını yollar, timer durumunu sunucu saatiyle işler ve sekmeler üstü kapsülü sürükler.

**Tech Stack:** Python 3.11+, FastAPI, asyncio, ctypes/subprocess (stdlib), HTML/CSS/vanilla JS; yeni runtime paketi yok.

**Spec:** `docs/superpowers/specs/2026-11-27-phase-2-deck-media-timer-design.md`

## Global Constraints

- Windows 10/11 hedeflenir; non-Windows masaüstü eylemleri açıkça desteklenmez.
- Telefon yalnız mevcut geçerli `device_token` ile `/ws/control` kullanır.
- Hiçbir istemci girdisi shell, executable adı veya process argümanı olamaz; eylemler sabit whitelist'tir.
- Normal shutdown `/s /t 0` kullanır; forced shutdown `/s /f /t <seconds>` kullanır.
- Zamanlayıcı 1–1440 dakika kabul eder; +5 dk hedef zamana 300 saniye ekler.
- Timer timestamp/server_time Unix epoch milisaniyesi; her durum değişiminde `state_version` artar.
- Gerçek uygulama başlatma, key injection ve shutdown testlerde çalıştırılmaz; side effect'ler mock edilir.
- Kullanıcı mevcut `backend/paired_devices.json` verisi korunur; commit/branch oluşturulmaz.

## Review Focus

- Unknown action, ekstra payload veya serbest komut metni: reddedilir, OS çağrısı yapılmaz. (`test_system_control`)
- Yanlış mode, bool/float/string dakika, 0 veya 1441+: timer state değişmeden hata döner. (`test_timer_manager` / `test_ws_protocol`)
- Forced +5 dk/cancel sırasında `/a` veya yeni `/t` başarısız olur: eski state/OS timer geri yüklenir veya boş state yayınlanıp açık hata döner. (`test_timer_manager`)
- Sunucu restart'ında gelecek timer devam eder; süresi geçmiş persisted timer kapatma başlatmadan silinir. (`test_timer_manager`)
- Yeniden bağlantıda snapshot günceldir; istemci daha düşük `state_version` mesajını uygulamaz. (`test_ws_protocol`, frontend contract check)

---

### Task 1: Güvenli Windows eylem whitelist'i

**Files:**
- Create: `backend/system_control.py`
- Create: `tests/__init__.py`
- Create: `tests/test_system_control.py`

**Interfaces:**
- Produces: `SystemController.execute(action: str) -> None`, `request_normal_shutdown() -> None`, `schedule_forced_shutdown(seconds: int) -> None`, `abort_shutdown() -> None`.
- Action IDs: `app.chrome`, `app.calculator`, `app.notepad`, `app.explorer`, `media.volume_up`, `media.volume_down`, `media.mute`, `media.play_pause`, `media.next`, `media.previous`, `system.lock`, `system.monitor_off`.
- Uygulama çağrıları sabit executable/path, `shell=False`; shutdown çağrıları sabit executable + doğrulanmış integer argümanları.

- [x] **Step 1: Failing whitelist testlerini yaz**

`test_unknown_action_is_rejected_without_side_effect`, `test_every_allowed_action_has_a_handler`, `test_app_launch_uses_fixed_executable_without_shell`, `test_forced_shutdown_uses_force_flag_and_validated_seconds`, `test_normal_shutdown_never_uses_force_flag`, `test_non_windows_control_returns_clear_error` testlerini ekle. Windows/ctypes ve subprocess bağımlılıklarını enjekte edilebilir yap.

- [x] **Step 2: Testleri çalıştır ve RED'i doğrula**

Run: `python -m unittest tests.test_system_control -v`
Expected: FAIL, çünkü `backend.system_control` henüz yok.

- [x] **Step 3: `SystemController` uygula**

`execute` yalnız tanımlı action ID'lerini kabul etsin; Chrome için bilinen kurulum dizinlerini ara, diğer uygulamaları sabit executable ile aç. Ses/medya için Windows VK kodlarını, kilit ve monitor-off için `user32` API'lerini kullan. Shutdown/abort için `subprocess.run([...], shell=False, check=True)` çağır; forced süreyi 0–86400 saniye aralığında doğrula.

- [x] **Step 4: Testleri GREEN doğrula**

Run: `python -m unittest tests.test_system_control -v`
Expected: tüm whitelist ve komut argümanı testleri PASS; gerçek OS eylemi yok.

### Task 2: Atomik ve kalıcı timer yöneticisi

**Files:**
- Create: `backend/timer_manager.py`
- Create: `tests/test_timer_manager.py`
- Modify: `.gitignore` (timer state ve temp dosyasını hariç tut)

**Interfaces:**
- Consumes: Task 1 `SystemController` shutdown primitive'leri.
- Produces: `TimerManager.start(mode: str, minutes: int)`, `extend()`, `cancel()`, `shutdown_now(mode: str)`, `snapshot()`, `restore()` ve `close()` async arayüzleri; broadcast callback.
- Persisted state: `backend/timer_state.json`, atomik temp-file replace; JSON geçersizse fail closed.

- [x] **Step 1: Failing timer testlerini yaz**

`test_start_publishes_versioned_snapshot`, `test_extend_adds_exactly_five_minutes`, `test_cancel_clears_timer_and_increments_version`, `test_forced_replace_rolls_back_previous_timer_on_failure`, `test_shutdown_now_replaces_active_timer`, `test_future_timer_restores_after_restart`, `test_expired_state_is_cleared_without_shutdown`, `test_invalid_mode_and_minutes_do_not_mutate_state` testlerini ekle. Sahte controller, sahte clock/sleep ve geçici dizin kullan.

- [x] **Step 2: Testleri çalıştır ve RED'i doğrula**

Run: `python -m unittest tests.test_timer_manager -v`
Expected: FAIL, çünkü `TimerManager` henüz yok.

- [x] **Step 3: `TimerManager` uygula**

Bütün değişimleri `asyncio.Lock` altında serialleştir. Forced timer replace öncesi app-owned timer için `shutdown /a`, ardından yeni `/s /f /t`; hata olursa eski kalan saniyeyi geri kur. `extend()` mevcut future target'a 300000ms eklesin. State persist/broadcast et; restart'ta future normal timer görevini sürdürsün ve forced timer metadata'sını yüklesin; geçmiş timer'ı kapatma çalıştırmadan temizlesin. Anlık kapatma mevcut timer'ı aynı işlemde değiştirsin.

- [x] **Step 4: Testleri GREEN doğrula**

Run: `python -m unittest tests.test_timer_manager -v`
Expected: tüm timer state, persistence, rollback ve sınır testleri PASS.

### Task 3: WebSocket eylem protokolü ve senkronizasyon

**Files:**
- Modify: `backend/main.py`
- Create: `tests/test_ws_protocol.py`

**Interfaces:**
- Consumes: `SystemController.execute`, `TimerManager` async arayüzleri.
- Produces: WS message types `action`, `timer_start`, `timer_extend`, `timer_cancel`, `shutdown_now`; replies `command_result`; snapshots/broadcasts `timer_state`.
- Timer snapshot alanları `timer_id`, `mode`, `target_timestamp`, `server_time`, `state_version`; inactive ID/mode/target `null`.

- [x] **Step 1: Failing protocol testlerini yaz**

`test_action_dispatch_rejects_unknown_id`, `test_timer_start_validates_mode_and_minutes`, `test_connect_sends_current_timer_snapshot`, `test_snapshot_broadcasts_after_state_change` testlerini ekle. WS/controller fakes kullan; token doğrulamasını mevcut auth manager ile izole et.

- [x] **Step 2: Testleri çalıştır ve RED'i doğrula**

Run: `python -m unittest tests.test_ws_protocol -v`
Expected: FAIL, çünkü action/timer dispatcher ve snapshot akışı henüz yok.

- [x] **Step 3: WS dispatcher ve lifespan wiring uygula**

`main.py` başlangıcında manager restore et. Mevcut token gate'ten sonra her WS bağlantısına `timer_state` snapshot gönder; yalnız tanınan JSON message types/action ID'lerini dispatch et. Her komuta `request_id` içeren başarı/hata `command_result` dön; tüm aktif authorized WS'lere timer geçişlerini yayınla. Hatalı JSON ve kapalı socket server task'ını düşürmesin.

- [x] **Step 4: Testleri GREEN doğrula**

Run: `python -m unittest tests.test_ws_protocol -v`
Expected: bağlantı snapshot'ı, whitelist dispatch, hata ve state-version kontrolleri PASS.

### Task 4: Mobil Deck, medya ve yüzen timer kapsülü

**Files:**
- Modify: `frontend/index.html`
- Modify: `frontend/style.css`
- Modify: `frontend/app.js`
- Create: `tests/test_frontend_contract.py`
- Modify: `README.md`

**Interfaces:**
- Consumes: Task 3 WS message schema; four existing tabs and Phase 1 pairing/localStorage.
- Produces: app/action grid, separate media controls, shutdown timer card and cross-tab floating timer pill.

- [x] **Step 1: Failing frontend contract checks yaz**

`test_deck_has_all_action_ids`, `test_timer_ui_has_both_modes_and_warning`, `test_floating_capsule_is_global_and_has_timer_controls`, `test_frontend_uses_snapshot_version_and_request_protocol`, `test_lower_state_version_is_not_accepted_by_client_contract` testlerini stdlib HTML/text parsing ile yaz.

- [x] **Step 2: Testleri çalıştır ve RED'i doğrula**

Run: `python -m unittest tests.test_frontend_contract -v`
Expected: FAIL, mevcut Deck placeholder'ında eylem ve timer kontrolleri yok.

- [x] **Step 3: Mobil Deck ve kapsülü uygula**

Deck'te uygulama/system grid, ayrı medya/ses bölümü, segmented mode, 15/30/60 dk ve 1–1440 özel dakika alanı kullan. Forced modda sürekli veri kaybı ve global Windows shutdown-abort uyarısı göster. Instant shutdown 2 saniye basılı tutma ve confirm gerektirsin. Sabit kapsülü tüm sekmeler üstünde tut; pointer drag/snap ile köşeye taşı, konumu localStorage'a kaydet, countdown'u server/client clock offset ile hesapla, yalnız artan `state_version` uygula, 60 saniye altında kırmızı yap. Basış micro-animation ve desteklenirse kısa vibration ekle.

- [x] **Step 4: README ve frontend contract testini güncelle**

Faz 2 eylemleri, timer davranışı ve `.venv` kurulum/çalıştırma adımlarını README'ye ekle. Yeni paket olmadığı için `requirements.txt` değiştirme.

- [x] **Step 5: Tüm doğrulamaları çalıştır**

Run: `python -m unittest discover -s tests -v`
Expected: bütün backend/timer/protocol/frontend contract testleri PASS.

Run: `python -m compileall -q backend tests && node --check frontend/app.js && node --check frontend/sw.js`
Expected: exit code 0.
