# Stream Deck Görünümü ve Dinamik Deck Uygulama Planı

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Deck sekmesini 15 logo-only fiziksel tuş gridine dönüştürmek ve tuşları güvenli JSON config üzerinden yönetmek.

**Architecture:** `DeckConfigStore` `backend/deck_config.json` dosyasını doğrular ve atomik kaydeder. Token korumalı `/api/deck` config’i sunar; mevcut yetkili `/ws/control` yeni `deck_action` mesajını button ID üzerinden çözerek `SystemController` whitelist’ine iletir. Frontend sabit SVG logo registry’sinden grid üretir; ekleme ve güç kontrollerini erişilebilir dialog’larda sunar.

**Tech Stack:** Python 3.11+, FastAPI/Pydantic mevcut bağımlılıkları, stdlib JSON/path/subprocess, HTML/CSS/vanilla JS, stdlib unittest.

**Spec:** `docs/superpowers/specs/2026-11-27-stream-deck-design.md`

## Global Constraints

- Yalnız mevcut token doğrulamalı `/api/deck` ve `/ws/control` kullanılır.
- Maximum 15 tuş; portrait 3 sütun, landscape 5 sütun; tüm tuşlar kare ve yalnızca SVG logo gösterir.
- Action çeşitleri yalnız `builtin`, mutlak yerel `.exe`, `http`/`https` URL’dir; shell/cmd ve kullanıcı argümanı yoktur.
- İkonlar yalnız sabit SVG registry anahtarları; renk `#RRGGBB`; ID’ler benzersiz, kısa ve doğrulanmış.
- Ekle/sil hemen atomik kaydedilir; config dizisinin sırası gösterim sırasıdır.
- Gerçek executable, URL/protokol ve media action’ları testlerde çalıştırılmaz; mock edilir.
- Script/style `?v=3`, Service Worker cache `v3`; yeni runtime paketi eklenmez.

## Review Focus

- Dışarıdan gelen exe yolu, URL şeması, UNC/relative path veya shell metni: reddedilir ve hiçbir process/open çağrısı yapılmaz. (`test_deck_config` / `test_system_control`)
- Yinelenen/bozuk ID, bilinmeyen ikon/action, invalid renk veya 15’ten fazla tuş: kaydedilmez, mevcut dosya korunur. (`test_deck_config`)
- Geçersiz token ile GET/PUT: 401, config değişmez. (`test_deck_api`)
- Olmayan button ID’si veya unsupported action: WS error sonucu, OS çağrısı yok. (`test_ws_protocol`)
- Başlatıcı ya da PUT hatası: kullanıcı başarı görmez; hata görünür ve son geçerli grid korunur. (`test_system_control`, frontend contract)

---

### Task 1: Deck config store ve sabit Windows başlatıcıları

**Files:**
- Create: `backend/deck_config.py`
- Create: `backend/deck_config.json`
- Modify: `backend/system_control.py`
- Create: `tests/test_deck_config.py`
- Modify: `tests/test_system_control.py`

**Interfaces:**
- Produces: `DeckConfigStore.load() -> dict`, `get_button(button_id: str) -> dict | None`, `replace(buttons: list[dict]) -> dict`.
- Produces: `SystemController.execute_deck_action(button: dict) -> None`.
- Stored button shape: `{id, name, icon, color, action}`; action is `{type: "builtin", action: str}`, `{type: "executable", path: str}`, or `{type: "url", url: str}`.

- [ ] **Step 1: Write failing store/controller tests**

Test defaults, roundtrip/atomic replace, malformed/duplicate/oversized config rejection, safe target validation, app paths/protocols, exe shell-free launch, URL scheme rejection and launch errors.

- [ ] **Step 2: Run tests to verify expected failures**

Run: `python -m unittest tests.test_deck_config tests.test_system_control -v`
Expected: FAIL because the config store and dynamic launch methods are absent.

- [ ] **Step 3: Implement config schema and launch whitelist**

Add the 10 default keys; allow only fixed builtin IDs, absolute local `.exe` paths, and HTTP(S) URLs. Use atomic temp-file replacement, `subprocess.Popen([...], shell=False)` for EXEs, `os.startfile` for fixed protocols/URLs; implement Discord path/shortcut fallback and Spotify web fallback.

- [ ] **Step 4: Run focused tests**

Run: `python -m unittest tests.test_deck_config tests.test_system_control -v`
Expected: PASS; no real application or URL is launched.

### Task 2: Authenticated Deck API and WebSocket dispatch

**Files:**
- Modify: `backend/main.py`
- Create: `tests/test_deck_api.py`
- Modify: `tests/test_ws_protocol.py`

**Interfaces:**
- Consumes: `DeckConfigStore`, `SystemController.execute_deck_action`.
- Produces: `GET /api/deck -> {version, buttons}`, `PUT /api/deck` with `{buttons}`, and WS `deck_action` with `button_id`/`request_id`.

- [ ] **Step 1: Write failing API and WS tests**

Assert token authorization, bad config status/error, persistence, valid button dispatch, unknown button rejection, and command_result request ID matching.

- [ ] **Step 2: Run tests to verify expected failures**

Run: `python -m unittest tests.test_deck_api tests.test_ws_protocol -v`
Expected: FAIL because routes and `deck_action` dispatch do not exist.

- [ ] **Step 3: Implement API and dispatcher**

Reuse the existing bearer validation and WebSocket gate. PUT validates before replacing; deck action resolves only a currently configured ID and returns the existing command_result protocol.

- [ ] **Step 4: Run focused tests**

Run: `python -m unittest tests.test_deck_api tests.test_ws_protocol -v`
Expected: PASS for token, persistence and dispatch failure/success cases.

### Task 3: Dynamic icon-only grid and editor

**Files:**
- Modify: `frontend/index.html`
- Modify: `frontend/app.js`
- Modify: `tests/test_frontend_contract.py`

**Interfaces:**
- Consumes: authenticated Deck API and `deck_action` WS protocol.
- Produces: runtime grid rendering, template add, custom add, edit/delete, success/error toast and power drawer controls.

- [ ] **Step 1: Write failing frontend contract tests**

Assert grid placeholder, SVG-only registry rendering, all templates, accessible no-label key structure, power/editor dialogs, API save flow and WS button-ID payload.

- [ ] **Step 2: Run tests to verify expected failures**

Run: `python -m unittest tests.test_frontend_contract -v`
Expected: FAIL because the current Deck is static and has no editor/API client.

- [ ] **Step 3: Implement API-backed UI state**

Load the current device token’s Deck with `cache: "no-store"`; render buttons with DOM APIs and static SVG registry values. Save each add/delete immediately, preserve the last rendered list on errors, and dispatch configured IDs only.

- [ ] **Step 4: Run frontend contract tests**

Run: `python -m unittest tests.test_frontend_contract -v`
Expected: PASS for templates, custom entry and message contract.

### Task 4: Physical key styling, orientation, dialogs and cache bump

**Files:**
- Modify: `frontend/style.css`
- Modify: `frontend/index.html`
- Modify: `frontend/app.js`
- Modify: `frontend/sw.js`

**Interfaces:**
- Consumes: Task 3 grid and modal elements.
- Produces: matte hardware frame, square beveled keys, portrait 3×5 / landscape 5×3, accessible power/editor bottom sheets, v3 assets/cache.

- [ ] **Step 1: Add failing layout/cache contract checks**

Assert square keys, 3/5-column orientation rules, brand-color bevel and active compression, modal timer placement, `?v=3`, and `pc-kontrol-shell-v3` precache values.

- [ ] **Step 2: Run tests to verify expected failures**

Run: `python -m unittest tests.test_frontend_contract -v`
Expected: FAIL against old card/grid styles and v2 asset cache.

- [ ] **Step 3: Implement responsive Stream Deck styling and dialogs**

Keep 44px+ controls, 12–16px spacing, safe-area-aware sheets and touch feedback. Move the timer card into the power dialog; bump CSS/JS URLs and service worker cache manifest/name.

- [ ] **Step 4: Run complete verification**

Run: `python -m unittest discover -s tests -v`
Expected: all backend, timer, API, WS and frontend tests PASS.

Run: `python -m compileall -q backend tests && node --check frontend/app.js && node --check frontend/sw.js && python -m json.tool frontend/manifest.json && ruff check backend tests`
Expected: exit code 0.
