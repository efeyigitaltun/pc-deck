/* Explicit desktop tools. Clipboard contents never enter polling or persistence. */
(() => {
  "use strict";

  function chooseSmartPage(config, foreground, pages, activePage, handled, busy) {
    if (!config?.enabled || !foreground || foreground === handled || busy) return { pageId: null, handled };
    const rule = config.rules.find((item) => item.executable.toLowerCase() === foreground.toLowerCase());
    const pageId = rule && pages.some((page) => page.id === rule.page_id) && rule.page_id !== activePage ? rule.page_id : null;
    return { pageId, handled: foreground };
  }

  function validClipboard(text) {
    if (typeof text !== "string" || [...text].length > 32768 || text.includes("\0")) throw new Error("Pano en fazla 32768 karakter olmalı; NUL karakteri içeremez.");
    return text;
  }

  function formatMediaTime(seconds) {
    if (!Number.isFinite(seconds) || seconds < 0) return "—:—";
    const total = Math.floor(seconds);
    const hours = Math.floor(total / 3600);
    const minutes = Math.floor(total / 60) % 60;
    const tail = `${String(minutes).padStart(2, "0")}:${String(total % 60).padStart(2, "0")}`;
    return hours ? `${hours}:${tail}` : tail;
  }

  function create(deps) {
    const $ = (id) => document.querySelector(id);
    let snapshot = null;
    let smart = null;
    let smartLoadedAt = 0;
    let smartRevision = 0;
    let handled = null;
    let manualRevision = 0;
    let manualAwaitingBaseline = false;
    let timer = null;
    let polling = false;
    let epoch = 0;
    let audioRevision = 0;
    let editingVolume = false;
    let audioBusy = false;
    let smartSession = null;
    let smartDraft = [];
    let smartBusy = false;
    let clipRevision = 0;
    let clipSession = null;
    let clipBusy = false;
    let failedArtwork = "";
    const volume = $("#desktop-volume");
    const clipText = $("#clipboard-text");
    $("#media-artwork-image").addEventListener("load", () => {
      $("#media-artwork-image").animate?.([{ opacity: 0 }, { opacity: 1 }], { duration: 400, easing: "ease-out" });
    });
    $("#media-artwork-image").addEventListener("error", () => {
      failedArtwork = $("#media-artwork-image").src;
      $("#media-artwork-image").hidden = true;
      $("#media-artwork").dataset.hasArtwork = "false";
    });

    const current = (context, version) => version === epoch && context.generation === deps.context().generation && context.baseUrl === deps.context().baseUrl;
    function renderAudio(audio) {
      const available = Boolean(audio?.available && deps.context().connected);
      volume.disabled = !available || audioBusy;
      $("#desktop-mute").disabled = !available || audioBusy;
      $("#desktop-mute").setAttribute("aria-pressed", String(Boolean(audio?.muted)));
      $("#desktop-mute").textContent = audio?.muted ? "Sesi aç" : "Sessize al";
      if (!editingVolume) {
        volume.value = available ? String(audio.volume) : "0";
        $("#desktop-volume-value").textContent = available ? `${audio.volume}%` : "—";
        $("#media-volume-ring").style.setProperty("--volume-level", available ? String(Math.max(0, Math.min(100, Number(audio.volume) || 0))) : "0");
      }
      $("#desktop-audio-status").textContent = available ? (audio.muted ? "Sessiz" : "PC sesi") : audio?.message || "Ses bağlantısı bekleniyor";
    }

    function setArtwork(value) {
      const image = $("#media-artwork-image");
      const artwork = typeof value === "string" && value.length <= 350000 && /^data:image\/jpeg;base64,[A-Za-z0-9+/]+={0,2}$/.test(value) ? value : "";
      const visibleArtwork = artwork && artwork !== failedArtwork;
      if (!artwork) failedArtwork = "";
      if (visibleArtwork) {
        if (image.src !== artwork) image.src = artwork;
        image.hidden = false;
      } else {
        image.hidden = true;
        image.removeAttribute("src");
      }
      $("#media-artwork").dataset.hasArtwork = String(Boolean(visibleArtwork));
      $("#media-player-card").style.setProperty("--media-cover", visibleArtwork ? `url("${artwork}")` : "none");
      $("#media-player-card").dataset.hasArtwork = String(Boolean(visibleArtwork));
    }
    function renderMedia(media) {
      setArtwork(media?.artwork);
      deps.onMedia?.(media);
      $("#desktop-media-title").textContent = media?.available ? media.title || "Çalan medya yok" : media?.message || "Medya bilgisi bekleniyor";
      $("#desktop-media-artist").textContent = media?.available ? media.artist || "Windows medya oturumu" : "Medya tuşları bağlantı varken kullanılabilir";
      $("#desktop-play-label").textContent = media?.playing ? "Duraklat" : "Oynat";
      $("#desktop-play").dataset.playing = String(Boolean(media?.playing));
      $("#media-playback-state").textContent = media?.title ? (media.playing ? "ÇALIYOR" : "DURAKLATILDI") : "MEDYA YOK";
      const duration = Number(media?.duration_seconds);
      const knownDuration = Number.isFinite(duration) && duration > 0;
      const position = knownDuration ? Math.min(duration, Math.max(0, Number(media?.position_seconds) || 0)) : 0;
      $("#media-progress").max = knownDuration ? duration : 1;
      $("#media-progress").value = position;
      $("#media-progress").setAttribute("aria-label", knownDuration ? "Parça ilerlemesi" : "Parça süresi bilgisi yok");
      $("#media-elapsed").textContent = knownDuration ? formatMediaTime(position) : "—:—";
      $("#media-duration").textContent = knownDuration ? formatMediaTime(duration) : "—:—";
      for (const node of document.querySelectorAll("[data-desktop-media]")) node.disabled = !deps.context().connected;
    }

    async function loadSmart(context, version) {
      const revision = smartRevision;
      const settings = await deps.request("/api/desktop/smart-profiles", {}, context);
      if (!current(context, version) || revision !== smartRevision) return null;
      smart = settings;
      smartLoadedAt = Date.now();
      $("#smart-profile-state").textContent = smart.enabled ? "Otomatik sayfa açık" : "Otomatik sayfa kapalı";
      return settings;
    }

    async function poll() {
      window.clearTimeout(timer);
      if (polling) return;
      const context = deps.context();
      const version = epoch;
      const now = new Date();
      $("#media-clock").textContent = new Intl.DateTimeFormat("tr-TR", { hour: "2-digit", minute: "2-digit" }).format(now);
      $("#media-date").textContent = new Intl.DateTimeFormat("tr-TR", { weekday: "long", day: "numeric", month: "long" }).format(now);
      $("#media-live-badge").textContent = context.connected ? "● CANLI BAĞLANTI" : "BAĞLANTI YOK";
      $("#media-live-badge").dataset.connected = String(context.connected);
      $("#media-connection-label").textContent = context.connected ? "Bağlı" : "Bağlantı yok";
      if (!context.connected || !context.visibleTools) {
        if (!context.connected) { renderAudio(null); renderMedia(null); }
        timer = window.setTimeout(poll, 1500);
        return;
      }
      polling = true;
      const revision = audioRevision;
      const manualAtStart = manualRevision;
      try {
        const data = await deps.request("/api/desktop/state", {}, context);
        if (!current(context, version)) return;
        snapshot = revision === audioRevision && !audioBusy ? data : { ...data, audio: snapshot?.audio };
        if (revision === audioRevision && !audioBusy) renderAudio(data.audio);
        renderMedia(data.media);
        $("#smart-current-app").textContent = data.foreground || "Ön plandaki uygulama okunamıyor";
        $("#media-active-app").textContent = data.foreground || "Uygulama bilgisi yok";
        if (!smart || Date.now() - smartLoadedAt > 15000) {
          try { await loadSmart(context, version); } catch { /* Retry on the next refresh; keep last known configuration. */ }
        }
        if (!current(context, version)) return;
        if (manualAtStart !== manualRevision || manualAwaitingBaseline) {
          handled = data.foreground;
          manualAwaitingBaseline = false;
          return;
        }
        const active = deps.context();
        const decision = chooseSmartPage(smart, data.foreground, active.pages, active.activePage, handled, active.busy);
        handled = decision.handled;
        if (decision.pageId) deps.selectPage(decision.pageId);
      } catch (error) {
        if (current(context, version)) {
          renderAudio({ available: false, message: error.message || "PC durumu alınamadı" });
          renderMedia({ available: false, message: "Medya bilgisi alınamadı" });
        }
      } finally {
        polling = false;
        timer = window.setTimeout(poll, 1500);
      }
    }

    async function setAudio(payload) {
      if (audioBusy || !deps.context().connected) return;
      const context = deps.context();
      const version = epoch;
      const revision = ++audioRevision;
      audioBusy = true;
      renderAudio(snapshot?.audio);
      try {
        const audio = await deps.request("/api/desktop/audio", { method: "POST", body: payload }, context);
        if (!current(context, version) || revision !== audioRevision) return;
        snapshot = { ...snapshot, audio };
      } catch (error) {
        if (current(context, version)) deps.toast(error.message, "warning");
      } finally {
        if (current(context, version)) {
          audioBusy = false;
          renderAudio(snapshot?.audio);
        }
      }
    }

    volume.addEventListener("input", () => {
      editingVolume = true;
      $("#desktop-volume-value").textContent = `${volume.value}%`;
      $("#media-volume-ring").style.setProperty("--volume-level", String(Number(volume.value)));
    });
    volume.addEventListener("change", () => {
      const next = Number(volume.value);
      editingVolume = false;
      void setAudio({ volume: next });
    });
    volume.addEventListener("blur", () => { editingVolume = false; });
    $("#desktop-mute").addEventListener("click", () => {
      if (snapshot?.audio.available) void setAudio({ muted: !snapshot.audio.muted });
    });
    for (const button of document.querySelectorAll("[data-desktop-media]")) {
      button.addEventListener("click", () => deps.command({ type: "action", action: `media.${button.dataset.desktopMedia}` }, "Medya komutu gönderildi."));
    }

    function renderRules() {
      const pages = deps.context().pages;
      const list = $("#smart-profile-rules");
      list.replaceChildren();
      smartDraft.forEach((rule, index) => {
        const row = document.createElement("li");
        const label = document.createElement("span");
        label.textContent = `${rule.executable} → ${pages.find((page) => page.id === rule.page_id)?.name || "Silinmiş sayfa"}`;
        const remove = document.createElement("button");
        remove.type = "button";
        remove.className = "secondary-button";
        remove.textContent = "Sil";
        remove.setAttribute("aria-label", `${rule.executable} eşleştirmesini sil`);
        remove.addEventListener("click", () => { if (!smartBusy) { if (smartSession) smartSession.dirty = true; smartDraft.splice(index, 1); renderRules(); } });
        row.append(label, remove);
        list.append(row);
      });
    }

    $("#smart-profile-open").addEventListener("click", async () => {
      const context = deps.context();
      if (!context.connected || !context.pages.length) return;
      const version = epoch;
      const session = { dirty: false };
      smartSession = session;
      smartDraft = (smart?.rules || []).map((rule) => ({ ...rule }));
      $("#smart-profile-enabled").checked = Boolean(smart?.enabled);
      $("#smart-profile-exe").value = "";
      $("#smart-profile-message").textContent = "";
      const select = $("#smart-profile-page");
      select.replaceChildren();
      for (const page of context.pages) select.add(new Option(page.name, page.id));
      select.value = context.activePage;
      renderRules();
      deps.openDialog($("#smart-profile-dialog"));
      try {
        const data = await loadSmart(context, version);
        if (!current(context, version) || smartSession !== session || !data || session.dirty) return;
        smartDraft = data.rules.map((rule) => ({ ...rule }));
        $("#smart-profile-enabled").checked = data.enabled;
        renderRules();
      } catch (error) {
        if (current(context, version) && smartSession === session) $("#smart-profile-message").textContent = error.message;
      }
    });
    $("#smart-use-current").addEventListener("click", () => { $("#smart-profile-exe").value = snapshot?.foreground || ""; });
    $("#smart-profile-enabled").addEventListener("change", () => { if (smartSession) smartSession.dirty = true; });
    $("#smart-profile-add").addEventListener("click", () => {
      if (smartBusy) return;
      const executable = $("#smart-profile-exe").value.trim().toLowerCase();
      if (!executable.endsWith(".exe") || /[\\/:*?"<>|\x00-\x1f]/.test(executable) || executable.length > 128 || executable.length < 5) {
        $("#smart-profile-message").textContent = "Yalnız dosya adı girin; örnek: Code.exe.";
        return;
      }
      const rule = { executable, page_id: $("#smart-profile-page").value };
      if (smartSession) smartSession.dirty = true;
      const index = smartDraft.findIndex((item) => item.executable === executable);
      if (index < 0 && smartDraft.length >= 32) { $("#smart-profile-message").textContent = "En fazla 32 eşleştirme eklenebilir."; return; }
      if (index >= 0) smartDraft[index] = rule;
      else smartDraft.push(rule);
      renderRules();
      $("#smart-profile-message").textContent = "Eşleştirme hazır; kalıcı olması için kaydedin.";
    });
    $("#smart-profile-save").addEventListener("click", async () => {
      if (smartBusy || !smartSession) return;
      const context = deps.context();
      const version = epoch;
      const session = smartSession;
      smartBusy = true;
      smartRevision++;
      $("#smart-profile-save").disabled = true;
      try {
        const data = await deps.request("/api/desktop/smart-profiles", { method: "PUT", body: { enabled: $("#smart-profile-enabled").checked, rules: smartDraft } }, context);
        if (!current(context, version) || smartSession !== session) return;
        smart = data;
        smartLoadedAt = Date.now();
        handled = null;
        manualAwaitingBaseline = false;
        $("#smart-profile-state").textContent = data.enabled ? "Otomatik sayfa açık" : "Otomatik sayfa kapalı";
        deps.closeDialog($("#smart-profile-dialog"));
        deps.toast("Akıllı sayfa ayarları kaydedildi.", "success");
      } catch (error) {
        if (current(context, version) && smartSession === session) $("#smart-profile-message").textContent = error.message;
      } finally {
        if (current(context, version)) { smartBusy = false; $("#smart-profile-save").disabled = false; }
      }
    });
    $("#smart-profile-close").addEventListener("click", () => { smartSession = null; deps.closeDialog($("#smart-profile-dialog")); });
    $("#smart-profile-dialog").addEventListener("close", () => { smartSession = null; smartLoadedAt = 0; });

    function clearClipboard() {
      clipRevision++;
      clipSession = null;
      clipBusy = false;
      clipText.value = "";
      $("#clipboard-message").textContent = "";
      for (const button of document.querySelectorAll("[data-clipboard-operation]")) button.disabled = false;
    }
    clipText.addEventListener("input", () => { clipRevision++; });
    $("#clipboard-open").addEventListener("click", () => {
      clearClipboard();
      clipSession = {};
      deps.openDialog($("#clipboard-dialog"));
    });
    $("#clipboard-close").addEventListener("click", () => { clearClipboard(); deps.closeDialog($("#clipboard-dialog")); });
    $("#clipboard-dialog").addEventListener("close", clearClipboard);
    $("#clipboard-clear").addEventListener("click", () => { clipRevision++; clipText.value = ""; $("#clipboard-message").textContent = "Önizleme temizlendi."; });

    async function deviceClipboardRead() {
      if (window.PcDeckBridge?.readClipboard) return (await window.PcDeckBridge.readClipboard()).text;
      if (navigator.clipboard?.readText) return navigator.clipboard.readText();
      throw new Error("Tarayıcı pano okumasına izin vermiyor. Metni alana elle yapıştırabilirsiniz.");
    }
    async function deviceClipboardWrite(text) {
      if (window.PcDeckBridge?.writeClipboard) return window.PcDeckBridge.writeClipboard({ text });
      if (navigator.clipboard?.writeText) return navigator.clipboard.writeText(text);
      clipText.focus();
      clipText.select();
      if (!document.execCommand("copy")) throw new Error("Metni seçip cihazın Kopyala komutunu kullanın.");
    }
    async function clipboardOperation(operation) {
      if (clipBusy || !clipSession) return;
      const context = deps.context();
      const version = epoch;
      const session = clipSession;
      const revision = clipRevision;
      clipBusy = true;
      for (const button of document.querySelectorAll("[data-clipboard-operation]")) button.disabled = true;
      $("#clipboard-message").textContent = "İşleniyor…";
      try {
        let text;
        if (operation === "read-device") text = await deviceClipboardRead();
        else if (operation === "read-pc") text = (await deps.request("/api/clipboard", {}, context)).text;
        else if (operation === "write-device") await deviceClipboardWrite(validClipboard(clipText.value));
        else if (operation === "write-pc") await deps.request("/api/clipboard", { method: "POST", body: { text: validClipboard(clipText.value) } }, context);
        if (!current(context, version) || session !== clipSession || revision !== clipRevision) return;
        if (text !== undefined) clipText.value = validClipboard(text);
        $("#clipboard-message").textContent = text !== undefined ? "Metin önizlemeye alındı. Göndermek veya kopyalamak için ilgili düğmeye basın." : "Metin aktarıldı.";
      } catch (error) {
        if (current(context, version) && session === clipSession && revision === clipRevision) $("#clipboard-message").textContent = error.message || "Pano işlemi tamamlanamadı.";
      } finally {
        if (current(context, version) && session === clipSession) {
          clipBusy = false;
          for (const button of document.querySelectorAll("[data-clipboard-operation]")) button.disabled = false;
        }
      }
    }
    for (const button of document.querySelectorAll("[data-clipboard-operation]")) button.addEventListener("click", () => void clipboardOperation(button.dataset.clipboardOperation));

    return {
      setArtwork,
      start: poll,
      manualPageSelected: () => { manualRevision++; manualAwaitingBaseline = !snapshot; handled = snapshot?.foreground || null; },
      reset: () => {
        epoch++;
        audioRevision++;
        smartRevision++;
        snapshot = null;
        smart = null;
        handled = null;
        manualRevision++;
        manualAwaitingBaseline = false;
        audioBusy = false;
        smartBusy = false;
        editingVolume = false;
        smartSession = null;
        $("#smart-profile-save").disabled = false;
        $("#smart-profile-state").textContent = "Otomatik sayfa kapalı";
        $("#media-active-app").textContent = "—";
        $("#media-connection-label").textContent = "Bağlantı yok";
        $("#media-live-badge").textContent = "BAĞLANTI YOK";
        $("#media-live-badge").dataset.connected = "false";
        clearClipboard();
        deps.closeDialog($("#clipboard-dialog"));
        deps.closeDialog($("#smart-profile-dialog"));
        renderAudio(null);
        renderMedia(null);
      },
    };
  }

  window.PcDeckDesktopTools = { create, chooseSmartPage, validClipboard, formatMediaTime };
})();
