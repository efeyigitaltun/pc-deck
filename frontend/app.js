const TOKEN_KEY = "pc-kontrol-device-token";
const DEVICE_NAME_KEY = "pc-kontrol-device-name";
const LAST_PC_KEY = "pc-kontrol-last-pc-url";
const LAST_PC_NAME_KEY = "pc-kontrol-last-pc-name";
const LAST_CONNECTION_MODE_KEY = "pc-kontrol-last-connection-mode";
const LOCAL_PC_URL_KEY = "pc-kontrol-local-pc-url";
const LOCAL_PC_NAME_KEY = "pc-kontrol-local-pc-name";
const REMOTE_PC_URL_KEY = "pc-kontrol-remote-pc-url";
const REMOTE_PC_NAME_KEY = "pc-kontrol-remote-pc-name";
const USB_PC_URL = "http://127.0.0.1:8000";
const USB_PC_NAME = "USB Kablo";
const CONTROL_PROTOCOL = "pc-control.v1";
const SCREEN_PROTOCOL = "pc-screen.v1";
const SENSITIVITY_KEY = "pc-kontrol-touchpad-sensitivity";
const SCREEN_MONITOR_KEY = "pc-kontrol-screen-monitor";
const VIRTUAL_DISPLAY_MONITOR_KEY = "pc-kontrol-virtual-display-monitor";
const SCREEN_PROFILE_KEY = "pc-kontrol-screen-profile";
const SCREEN_CURSOR_KEY = "pc-kontrol-screen-cursor";
const SCREEN_FIT_KEY = "pc-kontrol-screen-fit";
const DEFAULT_SENSITIVITY = 2.0;
const FETCH_TIMEOUT_MS = 3500;
// Windows topology changes and monitor enumeration can outlast connection probes.
const SCREEN_API_TIMEOUT_MS = 15000;
const WEBSOCKET_CONNECT_TIMEOUT_MS = 4000;
const SMTP_PROVIDER_PRESETS = Object.freeze({
  gmail: { smtp_host: "smtp.gmail.com", smtp_port: 587 },
  outlook: { smtp_host: "smtp-mail.outlook.com", smtp_port: 587 },
  yandex: { smtp_host: "smtp.yandex.com", smtp_port: 465 },
});

const pairingScreen = document.querySelector("#pairing-screen");
const appShell = document.querySelector("#app-shell");
const pairingForm = document.querySelector("#pairing-form");
const pairingCode = document.querySelector("#pairing-code");
const pairingMessage = document.querySelector("#pairing-message");
const pairingHeading = document.querySelector("#pairing-heading");
const pairingDescription = document.querySelector("#pairing-description");
const pcPicker = document.querySelector("#pc-picker");
const connectionModeSwitch = document.querySelector("#connection-mode-switch");
const connectionModeButtons = [...connectionModeSwitch.querySelectorAll("[data-connection-mode]")];
const remotePicker = document.querySelector("#remote-picker");
const usbPicker = document.querySelector("#usb-picker");
const usbPickerStatus = document.querySelector("#usb-picker-status");
const remotePcForm = document.querySelector("#remote-pc-form");
const remotePcAddress = document.querySelector("#remote-pc-address");
const remotePcStatus = document.querySelector("#remote-pc-status");
const emailCodeSendButton = document.querySelector("#email-code-send");
const emailSendStatus = document.querySelector("#email-send-status");
const emailSettingsOpenButton = document.querySelector("#email-settings-open");
const emailSettingsDialog = document.querySelector("#email-settings-dialog");
const emailSettingsCloseButton = document.querySelector("#email-settings-close");
const emailSettingsForm = document.querySelector("#email-settings-form");
const emailProviderSelect = document.querySelector("#email-provider");
const emailSmtpHost = document.querySelector("#email-smtp-host");
const emailSmtpPort = document.querySelector("#email-smtp-port");
const emailSmtpEnabled = document.querySelector("#email-smtp-enabled");
const emailSmtpUsername = document.querySelector("#email-smtp-username");
const emailSmtpPassword = document.querySelector("#email-smtp-password");
const emailPasswordToggle = document.querySelector("#email-password-toggle");
const emailPasswordState = document.querySelector("#email-password-state");
const emailRecipient = document.querySelector("#email-recipient");
const emailSettingsTestButton = document.querySelector("#email-settings-test");
const emailSettingsMessage = document.querySelector("#email-settings-message");
const pairingCancelButton = document.querySelector("#pairing-cancel-button");
const alternateProfileButton = document.querySelector("#alternate-profile-button");
const pcDiscoverButton = document.querySelector("#pc-discover");
const pcPickerStatus = document.querySelector("#pc-picker-status");
const pcList = document.querySelector("#pc-list");
const pcManualForm = document.querySelector("#pc-manual-form");
const pcAddress = document.querySelector("#pc-address");
const pcChangeButton = document.querySelector("#pc-change-button");
const connectionType = document.querySelector("#connection-type");
const connectionDot = document.querySelector("#connection-dot");
const connectionState = document.querySelector("#connection-state");
const connectionCancelButton = document.querySelector("#connection-cancel-button");
const latencyValue = document.querySelector("#latency-value");
const wakeToggle = document.querySelector("#wake-toggle");
const logoutButton = document.querySelector("#logout-button");
const connectionOpenButton = document.querySelector("#connection-open-button");
const toast = document.querySelector("#toast");
const deckPanel = document.querySelector("#panel-deck");
const deckGrid = document.querySelector("#deck-grid");
const deckStatus = document.querySelector("#deck-status");
const deckFullscreenToggle = document.querySelector("#deck-fullscreen-toggle");
const deckFullscreenExit = document.querySelector("#deck-fullscreen-exit");
const deckEditToggle = document.querySelector("#deck-edit-toggle");
const deckAddOpen = document.querySelector("#deck-add-open");
const powerSheet = document.querySelector("#power-sheet");
const appEditor = document.querySelector("#app-editor");
const templateGrid = document.querySelector("#template-grid");
const appEditorForm = document.querySelector("#app-editor-form");
const appEditorMessage = document.querySelector("#app-editor-message");
const timerPill = document.querySelector("#timer-pill");
const timerPillHandle = document.querySelector("#timer-pill-handle");
const timerCountdown = document.querySelector("#timer-countdown");
const timerPillMode = document.querySelector("#timer-pill-mode");
const timerActionMessage = document.querySelector("#timer-action-message");
const modeDescription = document.querySelector("#mode-description");
const forcedWarning = document.querySelector("#forced-warning");
const holdShutdownButton = document.querySelector("#hold-shutdown");
const touchSurface = document.querySelector("#touch-surface");
const sensitivityRange = document.querySelector("#sensitivity-range");
const sensitivityValue = document.querySelector("#sensitivity-value");
const dragLockButton = document.querySelector("#drag-lock");
const keyboardToggle = document.querySelector("#keyboard-toggle");
const keyboardPanel = document.querySelector("#keyboard-panel");
const keyboardInput = document.querySelector("#keyboard-input");
const windowToolbar = document.querySelector("#window-toolbar");
const screenMonitorSelect = document.querySelector("#screen-monitor-select");
const screenMonitorRefresh = document.querySelector("#screen-monitor-refresh");
const virtualDisplayToggle = document.querySelector("#virtual-display-toggle");
const virtualDisplayLabel = document.querySelector("#virtual-display-label");
const screenProfileSelect = document.querySelector("#screen-profile-select");
const screenQualityToggle = document.querySelector("#screen-quality-toggle");
const screenQualityLabel = document.querySelector("#screen-quality-label");
const screenControlToggle = document.querySelector("#screen-control-toggle");
const screenCursorToggle = document.querySelector("#screen-cursor-toggle");
const screenSideModeToggle = document.querySelector("#screen-side-mode");
const screenZoomReset = document.querySelector("#screen-zoom-reset");
const screenFps = document.querySelector("#screen-fps");
const screenLatency = document.querySelector("#screen-latency");
const screenViewport = document.querySelector("#screen-viewport");
const screenCanvas = document.querySelector("#screen-canvas");
const screenImage = document.querySelector("#screen-image");
const screenPlaceholder = document.querySelector("#screen-placeholder");
const screenStatus = document.querySelector("#screen-status");
const screenPanel = document.querySelector("#panel-live");
const screenFullscreenToggle = document.querySelector("#screen-fullscreen-toggle");
const screenFullscreenExit = document.querySelector("#screen-fullscreen-exit");
const screenFullscreenControlToggle = document.querySelector("#screen-fullscreen-control-toggle");
const screenFullscreenFitToggle = document.querySelector("#screen-fullscreen-fit-toggle");
const screenFullscreenControlPanel = document.querySelector("#screen-fullscreen-control-panel");
const screenFullscreenControlsToggle = document.querySelector("#screen-fullscreen-controls-toggle");
const screenFullscreenControls = document.querySelector(".screen-fullscreen-controls");
const screenFullscreenZoomReset = document.querySelector("#screen-fullscreen-zoom-reset");
const screenKeyboardToggle = document.querySelector("#screen-keyboard-toggle");
const screenFullscreenKeyboardToggle = document.querySelector("#screen-fullscreen-keyboard-toggle");
const liveKeyboard = document.querySelector("#live-keyboard");
const liveKeyboardInput = document.querySelector("#live-keyboard-input");
const liveKeyboardSend = document.querySelector("#live-keyboard-send");
const liveKeyboardClose = document.querySelector("#live-keyboard-close");
const liveKeyboardQuickkeys = document.querySelector("#live-keyboard-quickkeys");
const LIVE_KEY_REPEAT_DELAY_MS = 400;
const LIVE_KEY_REPEAT_INTERVAL_MS = 75;
const LIVE_KEY_REPEAT_KEYS = new Set(["backspace", "up", "down", "left", "right"]);
let liveKeyRepeatTimer = null;
let liveKeyRepeatButton = null;
let liveKeyRepeatPointerId = null;
let liveKeyRepeatClickButton = null;

const state = {
  socket: null,
  socketConnectTimer: null,
  screenConnectTimer: null,
  pendingFetches: new Map(),
  profileGeneration: 0,
  connectionAttemptPending: false,
  resumeProfileOnOnline: false,
  showAlternateProfileShortcut: false,
  emailConfigured: false,
  emailBusy: false,
  emailCooldownUntil: 0,
  emailCountdownTimer: null,
  emailRecipientMasked: "",
  emailFeedbackVersion: 0,
  emailSettingsBusy: false,
  emailStatusMessage: "",
  emailStatusKind: "",
  heartbeatTimer: null,
  reconnectTimer: null,
  stableTimer: null,
  reconnectAttempts: 0,
  pingSequence: 0,
  commandSequence: 0,
  pendingPings: new Map(),
  pendingCommands: new Map(),
  timerStateVersion: -1,
  serverOffsetMs: 0,
  timerId: null,
  timerMode: null,
  timerTargetTimestamp: null,
  selectedMode: "normal",
  pillCorner: "bottom-right",
  pillDrag: null,
  holdTimer: null,
  holdReady: false,
  appActive: false,
  wakeLockEnabled: false,
  wakeLock: null,
  toastTimer: null,
  deckButtons: [],
  deckPages: [],
  activeDeckPage: "general",
  deckLoaded: false,
  deckLoadFailed: false,
  deckEditing: false,
  deckSaving: false,
  deckExporting: false,
  inputOfflineNotified: false,
  dragLocked: false,
  gesture: null,
  touchPoints: new Map(),
  lastTapAt: 0,
  sensitivity: DEFAULT_SENSITIVITY,
  moveRemainderX: 0,
  moveRemainderY: 0,
  scrollRemainderX: 0,
  scrollRemainderY: 0,
  remoteKeyboardDraft: "",
  keyboardComposing: false,
  screenSocket: null,
  screenGeneration: 0,
  screenStarting: false,
  screenReady: false,
  screenControlEnabled: false,
  screenMonitors: [],
  virtualDisplayStatus: null,
  virtualDisplayBusy: false,
  virtualDisplayPollTimer: null,
  virtualDisplayMonitorId: null,
  selectedMonitorId: null,
  screenObjectUrl: null,
  screenFrameWidth: 0,
  screenFrameHeight: 0,
  screenPendingFrameId: null,
  screenRenderer: "image",
  screenCanvasContext: null,
  screenCursorEnabled: true,
  screenZoom: 1,
  screenPanX: 0,
  screenPanY: 0,
  screenPointers: new Map(),
  screenGesture: null,
  screenLongPressTimer: null,
  screenFrameCount: 0,
  screenFpsWindowStart: 0,
  screenFullscreenActive: false,
  screenFullscreenControlsOpen: false,
  screenFitMode: "fill",
  liveKeyboardOpen: false,
  deckFullscreenActive: false,
  landscapeFullscreenTarget: null,
  landscapeFullscreenMode: null,
  landscapeFullscreenTransition: false,
  fullscreenPillHome: null,
  nativeMode: false,
  connectionMode: "local",
  pcBaseUrl: null,
  selectedPcName: "",
  discoveredPcs: [],
};

function isNativeApp() {
  return Boolean(window.Capacitor?.isNativePlatform?.());
}

function suggestedDeviceName() {
  const userAgent = navigator.userAgent || "";
  const browser = /Edg\//.test(userAgent) ? "Edge"
    : /Firefox\//.test(userAgent) ? "Firefox"
      : /Chrome\//.test(userAgent) ? "Chrome"
        : /Safari\//.test(userAgent) ? "Safari" : "Web";
  const model = navigator.userAgentData?.model?.trim();
  if (/Android/i.test(userAgent)) {
    const userAgentModel = userAgent.match(/Android [^;]+;\s*([^;)]+)/i)?.[1]?.trim();
    const deviceModel = model || (userAgentModel && userAgentModel !== "K" && !/wv/i.test(userAgentModel)
      ? userAgentModel : "");
    return deviceModel ? `${deviceModel} · ${browser}` : `Android · ${browser}`;
  }
  if (/iPhone/i.test(userAgent)) return `iPhone · ${browser}`;
  if (/iPad/i.test(userAgent)) return `iPad · ${browser}`;
  if (/Windows/i.test(userAgent)) return `Windows · ${browser}`;
  if (/Macintosh|Mac OS X/i.test(userAgent)) return `Mac · ${browser}`;
  return `Web · ${browser}`;
}

function getDeviceName() {
  const fallback = suggestedDeviceName();
  try {
    const savedName = localStorage.getItem(DEVICE_NAME_KEY);
    const normalized = savedName?.replace(/[\\u0000-\\u001f\\u007f]/g, " ").trim().slice(0, 48);
    if (normalized) return normalized;
    localStorage.setItem(DEVICE_NAME_KEY, fallback);
  } catch {}
  return fallback;
}

function tokenStorageKey(baseUrl = state.pcBaseUrl) {
  if (!baseUrl) return TOKEN_KEY;
  const origin = new URL(baseUrl).origin;
  return isNativeApp() || origin !== window.location.origin ? `${TOKEN_KEY}:${origin}` : TOKEN_KEY;
}

function getDeviceToken(baseUrl = state.pcBaseUrl) {
  try { return localStorage.getItem(tokenStorageKey(baseUrl)); } catch { return null; }
}

function setDeviceToken(token, baseUrl = state.pcBaseUrl) {
  try { localStorage.setItem(tokenStorageKey(baseUrl), token); } catch {}
}

function removeDeviceToken(baseUrl = state.pcBaseUrl) {
  try { localStorage.removeItem(tokenStorageKey(baseUrl)); } catch {}
}

function apiUrl(path, baseUrl = state.pcBaseUrl) {
  return new URL(path, baseUrl || window.location.origin).toString();
}

function fetchWithTimeout(resource, options = {}, timeoutMs = FETCH_TIMEOUT_MS) {
  const controller = new AbortController();
  const timeoutId = window.setTimeout(() => {
    state.pendingFetches.delete(controller);
    controller.abort();
  }, timeoutMs);
  state.pendingFetches.set(controller, timeoutId);
  // Keep the controller registered so a profile change can abort a body still being read.
  return fetch(resource, { ...options, signal: controller.signal }).catch((error) => {
    window.clearTimeout(timeoutId);
    state.pendingFetches.delete(controller);
    throw error;
  });
}

function abortPendingFetches() {
  for (const [controller, timeoutId] of state.pendingFetches) {
    window.clearTimeout(timeoutId);
    controller.abort();
  }
  state.pendingFetches.clear();
}

function webSocketUrl(path) {
  const base = new URL(state.pcBaseUrl || window.location.origin);
  const scheme = base.protocol === "https:" ? "wss:" : "ws:";
  const address = new URL(`${scheme}//${base.host}${path}`);
  address.searchParams.set("device_name", getDeviceName());
  return address.toString();
}

function normalizePcAddress(address) {
  const input = String(address || "").trim();
  if (!input) throw new Error("PC IP adresini girin.");
  const url = new URL(input.includes("://") ? input : `http://${input}`);
  if (!["http:", "https:"].includes(url.protocol) || url.username || url.password
      || url.pathname !== "/" || url.search || url.hash) {
    throw new Error("PC adresi yalnızca IP/ana bilgisayar adı ve port içerebilir.");
  }
  if (!url.port) url.port = "8000";
  return url.origin;
}

function normalizeConnectionMode(mode) {
  return mode === "remote" || mode === "usb" ? mode : "local";
}

function connectionProfileKeys(mode) {
  return mode === "remote"
    ? { url: REMOTE_PC_URL_KEY, name: REMOTE_PC_NAME_KEY }
    : { url: LOCAL_PC_URL_KEY, name: LOCAL_PC_NAME_KEY };
}

function readConnectionProfile(mode) {
  if (mode === "usb") return { url: USB_PC_URL, name: USB_PC_NAME };
  const keys = connectionProfileKeys(mode);
  try {
    const storedUrl = localStorage.getItem(keys.url)
      || (mode === "local" ? localStorage.getItem(LAST_PC_KEY) : null);
    if (!storedUrl) return null;
    const url = normalizePcAddress(storedUrl);
    const name = localStorage.getItem(keys.name)
      || (mode === "local" ? localStorage.getItem(LAST_PC_NAME_KEY) : null)
      || new URL(url).hostname;
    return { url, name };
  } catch {
    return null;
  }
}

function readLastConnectionMode() {
  try {
    const mode = localStorage.getItem(LAST_CONNECTION_MODE_KEY);
    return mode === "remote" || mode === "usb" ? mode : "local";
  } catch { return "local"; }
}

function storeConnectionProfile(mode, baseUrl, name) {
  const pcName = name || new URL(baseUrl).hostname;
  try {
    localStorage.setItem(LAST_CONNECTION_MODE_KEY, mode);
    if (mode === "usb") return;
    const keys = connectionProfileKeys(mode);
    localStorage.setItem(keys.url, baseUrl);
    localStorage.setItem(keys.name, pcName);
    if (mode === "local") {
      localStorage.setItem(LAST_PC_KEY, baseUrl);
      localStorage.setItem(LAST_PC_NAME_KEY, pcName);
    }
  } catch {}
}

const BRAND_ICONS = Object.freeze({
  discord: "/assets/icons/discord.svg",
  steam: "/assets/icons/steam.svg",
  epic: "/assets/icons/epicgames.svg",
  opera: "/assets/icons/operagx.svg",
  spotify: "/assets/icons/spotify.svg",
  youtube: "/assets/icons/youtube.svg",
  twitch: "/assets/icons/twitch.svg",
  obs: "/assets/icons/obsstudio.svg",
  whatsapp: "/assets/icons/whatsapp.svg",
  vscode: "/assets/icons/vscode.svg",
});

const ICONS = {
  "volume-down": '<svg viewBox="0 0 64 64" preserveAspectRatio="xMidYMid meet" fill="none" aria-hidden="true"><path d="M10 25v14h11l15 12V13L21 25H10z" fill="currentColor"/><path d="M45 24a12 12 0 010 16" stroke="currentColor" stroke-width="5" stroke-linecap="round"/><path d="M51 17a22 22 0 010 30" stroke="currentColor" stroke-width="4" stroke-linecap="round" opacity=".65"/></svg>',
  "volume-up": '<svg viewBox="0 0 64 64" preserveAspectRatio="xMidYMid meet" fill="none" aria-hidden="true"><path d="M9 25v14h12l15 12V13L21 25H9z" fill="currentColor"/><path d="M45 24a12 12 0 010 16M51 17a22 22 0 010 30M57 10a32 32 0 010 44" stroke="currentColor" stroke-width="4" stroke-linecap="round"/></svg>',
  mute: '<svg viewBox="0 0 64 64" preserveAspectRatio="xMidYMid meet" fill="none" aria-hidden="true"><path d="M9 25v14h12l15 12V13L21 25H9z" fill="currentColor"/><path d="m46 24 12 16m0-16L46 40" stroke="currentColor" stroke-width="5" stroke-linecap="round"/></svg>',
  "play-pause": '<svg viewBox="0 0 64 64" preserveAspectRatio="xMidYMid meet" fill="none" aria-hidden="true"><path d="M16 12v40l31-20-31-20z" fill="currentColor"/><path d="M53 16v32" stroke="currentColor" stroke-width="5" stroke-linecap="round" opacity=".72"/></svg>',
  generic: '<svg viewBox="0 0 64 64" preserveAspectRatio="xMidYMid meet" fill="none" aria-hidden="true"><rect x="10" y="10" width="44" height="44" rx="10" stroke="currentColor" stroke-width="5"/><path d="M22 32h20M32 22v20" stroke="currentColor" stroke-width="5" stroke-linecap="round"/></svg>',
};

function iconMarkup(icon) {
  const assetPath = BRAND_ICONS[icon];
  return assetPath
    ? `<img class="deck-brand-logo" src="${assetPath}" alt="" draggable="false">`
    : ICONS[icon] || ICONS.generic;
}

const TEMPLATES = [
  { id: "twitch", name: "Twitch", icon: "twitch", color: "#9146FF", action: { type: "builtin", action: "web.twitch" } },
  { id: "obs", name: "OBS", icon: "obs", color: "#252932", action: { type: "builtin", action: "app.obs" } },
  { id: "vscode", name: "VS Code", icon: "vscode", color: "#007ACC", action: { type: "builtin", action: "app.vscode" } },
  { id: "capcut", name: "CapCut", icon: "capcut", color: "#25272B", action: { type: "builtin", action: "web.capcut" } },
  { id: "whatsapp", name: "WhatsApp", icon: "whatsapp", color: "#25D366", action: { type: "builtin", action: "web.whatsapp" } },
];

function showToast(message, kind = "info") {
  toast.textContent = message;
  toast.dataset.kind = kind;
  toast.hidden = false;
  window.clearTimeout(state.toastTimer);
  state.toastTimer = window.setTimeout(() => { toast.hidden = true; }, 5200);
}

function setPairingMessage(message = "", kind = "error") {
  pairingMessage.textContent = message;
  pairingMessage.dataset.kind = kind;
}

function setConnectionStatus(status) {
  const statusStyles = {
    connected: { label: "Bağlı", className: "is-connected" },
    reconnecting: { label: "Yeniden Bağlanıyor", className: "is-connecting" },
    disconnected: { label: "Bağlantı Kesildi", className: "is-disconnected" },
  };
  const current = statusStyles[status];
  connectionState.textContent = current.label;
  connectionDot.classList.remove("is-connected", "is-connecting", "is-disconnected");
  connectionDot.classList.add(current.className);
}

function setConnectionAttemptPending(pending) {
  state.connectionAttemptPending = Boolean(pending);
  pairingCancelButton.hidden = !state.connectionAttemptPending || pairingScreen.hidden;
  connectionCancelButton.hidden = !state.connectionAttemptPending || !state.appActive;
}

function cancelProfileNetworkWork() {
  state.profileGeneration += 1;
  desktopTools.reset();
  cancelDeckDrag();
  deckIconContext = null;
  closeDialog(deckIconEditor);
  state.deckSaving = false;
  state.deckLoaded = false;
  state.deckLoadFailed = false;
  state.deckPages = [];
  state.deckButtons = [];
  state.activeDeckPage = "general";
  newButtonIconContext = null;
  closeDialog(appEditor);
  deckPageEditorContext = null;
  closeDialog(document.querySelector("#deck-page-editor"));
  abortPendingFetches();
  window.clearTimeout(state.reconnectTimer);
  window.clearTimeout(state.stableTimer);
  state.reconnectTimer = null;
  state.stableTimer = null;
  stopSocket();
  stopScreenStream();
  stopVirtualDisplayStatusPolling();
  state.screenMonitors = [];
  state.selectedMonitorId = null;
  state.virtualDisplayStatus = null;
  state.virtualDisplayBusy = false;
  state.virtualDisplayMonitorId = null;
  pcDiscoverButton.disabled = false;
  screenMonitorSelect.replaceChildren(new Option("Monitörler yükleniyor…", ""));
  screenMonitorSelect.disabled = true;
  virtualDisplayLabel.textContent = "3. Ekran · Durum alınıyor…";
  virtualDisplayToggle.disabled = true;
  setConnectionAttemptPending(false);
  return state.profileGeneration;
}

function updateConnectionType() {
  if (state.connectionMode === "remote") {
    connectionType.textContent = "Tailscale";
    return;
  }
  let host = window.location.hostname.toLowerCase();
  if (state.pcBaseUrl) {
    try { host = new URL(state.pcBaseUrl).hostname.toLowerCase(); } catch {}
  }
  if (state.connectionMode === "usb") {
    connectionType.textContent = "USB Kablo";
    return;
  }
  const isLoopback = host === "localhost" || host === "::1" || host === "[::1]" || host.startsWith("127.");
  connectionType.textContent = isLoopback && state.nativeMode ? "USB-C / Yerel" : isLoopback ? "Yerel / USB" : "Wi-Fi";
}

function updateConnectionModeUi() {
  const isRemote = state.connectionMode === "remote";
  const isUsb = state.connectionMode === "usb";
  const hasSelectedPc = Boolean(state.pcBaseUrl);
  for (const button of connectionModeButtons) {
    const selected = button.dataset.connectionMode === state.connectionMode;
    button.classList.toggle("is-active", selected);
    button.setAttribute("aria-pressed", String(selected));
  }
  pcPicker.hidden = isRemote || isUsb || !state.nativeMode || hasSelectedPc;
  remotePicker.hidden = !isRemote;
  usbPicker.hidden = !isUsb;
  pairingForm.hidden = !hasSelectedPc;
  pcChangeButton.hidden = !state.nativeMode || isRemote || isUsb || !hasSelectedPc;
}

function updateAlternateProfileButton() {
  const alternateMode = state.connectionMode === "remote" ? "local" : "remote";
  const profile = readConnectionProfile(alternateMode);
  alternateProfileButton.hidden = !state.showAlternateProfileShortcut || !profile;
  alternateProfileButton.dataset.mode = alternateMode;
  alternateProfileButton.textContent = alternateMode === "remote"
    ? "Uzaktan Bağlan (Tailscale) ile Dene"
    : "Yerel Ağ Profili ile Dene";
}

function resetEmailControls() {
  state.emailConfigured = false;
  state.emailBusy = false;
  state.emailRecipientMasked = "";
  state.emailStatusMessage = "";
  state.emailStatusKind = "";
  state.emailCooldownUntil = 0;
  state.emailFeedbackVersion += 1;
  emailCodeSendButton.hidden = false;
  emailCodeSendButton.disabled = false;
  emailCodeSendButton.textContent = "Kodu E-postama Gönder";
  emailSendStatus.hidden = true;
  emailSendStatus.textContent = "";
  window.clearInterval(state.emailCountdownTimer);
  state.emailCountdownTimer = null;
}

function renderEmailControls() {
  const remaining = Math.max(0, Math.ceil((state.emailCooldownUntil - Date.now()) / 1000));
  emailCodeSendButton.hidden = false;
  emailCodeSendButton.disabled = state.emailBusy || remaining > 0;
  emailCodeSendButton.textContent = state.emailBusy
    ? "Gönderiliyor…"
    : remaining > 0 ? `Kodu E-postama Gönder · ${remaining} sn` : "Kodu E-postama Gönder";
  const message = [state.emailStatusMessage, remaining > 0 ? `Yeniden gönderim ${remaining} sn sonra.` : ""]
    .filter(Boolean)
    .join(" ");
  emailSendStatus.textContent = message;
  emailSendStatus.dataset.kind = state.emailStatusKind;
  emailSendStatus.hidden = !message;
  if (remaining === 0 && state.emailCountdownTimer !== null) {
    window.clearInterval(state.emailCountdownTimer);
    state.emailCountdownTimer = null;
  }
}

function startEmailCountdown() {
  window.clearInterval(state.emailCountdownTimer);
  state.emailCountdownTimer = window.setInterval(renderEmailControls, 1000);
  renderEmailControls();
}

function emailTargetBaseUrl() {
  if (state.connectionMode === "usb") return USB_PC_URL;
  if (state.connectionMode === "remote") {
    const address = remotePcAddress.value.trim() || state.pcBaseUrl;
    return normalizePcAddress(address);
  }
  if (state.pcBaseUrl) return state.pcBaseUrl;
  const address = pcAddress.value.trim();
  if (address) return normalizePcAddress(address);
  if (!state.nativeMode) return normalizePcAddress(window.location.origin);
  throw new Error("Önce bilgisayarı seçin veya IP adresini girin.");
}

function emailRequestIsCurrent(generation, mode) {
  return generation === state.profileGeneration && mode === state.connectionMode;
}

async function refreshEmailStatus() {
  const baseUrl = state.pcBaseUrl;
  const generation = state.profileGeneration;
  const feedbackVersion = state.emailFeedbackVersion;
  if (!baseUrl) {
    resetEmailControls();
    return;
  }
  try {
    const response = await fetchWithTimeout(apiUrl("/api/auth/email-status", baseUrl), { cache: "no-store" });
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl
        || feedbackVersion !== state.emailFeedbackVersion) return;
    if (!response.ok) throw new Error("E-posta ayarları alınamadı.");
    const status = await response.json();
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl
        || feedbackVersion !== state.emailFeedbackVersion) return;
    state.emailConfigured = status.configured === true;
    state.emailRecipientMasked = state.emailConfigured && typeof status.recipient_masked === "string"
      ? status.recipient_masked
      : "";
    if (!state.emailConfigured) {
      state.emailCooldownUntil = 0;
      state.emailStatusMessage = "PC'de e-posta ayarı etkin değil.";
      state.emailStatusKind = "info";
      renderEmailControls();
      return;
    }
    state.emailCooldownUntil = Date.now() + Math.max(0, Number(status.remaining_seconds) || 0) * 1000;
    state.emailStatusMessage = state.emailRecipientMasked
      ? `Kayıtlı alıcı: ${state.emailRecipientMasked}.`
      : "Kod bilgisayarda kayıtlı e-posta adresine gönderilir.";
    state.emailStatusKind = "info";
    if (state.emailCooldownUntil > Date.now()) startEmailCountdown();
    else renderEmailControls();
  } catch {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl
        && feedbackVersion === state.emailFeedbackVersion) {
      state.emailConfigured = false;
      state.emailRecipientMasked = "";
      renderEmailControls();
    }
  }
}

async function sendPairingCodeEmail() {
  if (state.emailBusy) return;
  const remaining = Math.max(0, Math.ceil((state.emailCooldownUntil - Date.now()) / 1000));
  if (remaining > 0) return;

  let baseUrl;
  try {
    baseUrl = emailTargetBaseUrl();
  } catch (error) {
    state.emailStatusMessage = error.message || "Önce bilgisayar adresini seçin.";
    state.emailStatusKind = "error";
    renderEmailControls();
    return;
  }

  const mode = state.connectionMode;
  const generation = state.profileGeneration;
  state.emailFeedbackVersion += 1;
  state.emailBusy = true;
  state.emailStatusMessage = "E-posta gönderiliyor…";
  state.emailStatusKind = "info";
  renderEmailControls();
  try {
    const response = await fetchWithTimeout(apiUrl("/api/auth/send-code-email", baseUrl), {
      method: "POST",
      cache: "no-store",
    });
    if (!emailRequestIsCurrent(generation, mode)) return;
    if (response.status === 429) {
      const retryAfter = Math.max(1, Number(response.headers.get("Retry-After")) || 60);
      state.emailCooldownUntil = Date.now() + retryAfter * 1000;
      state.emailStatusMessage = await readError(response, "E-posta kısa süre önce gönderildi.");
      if (!emailRequestIsCurrent(generation, mode)) return;
      state.emailStatusKind = "error";
      startEmailCountdown();
      return;
    }
    if (!response.ok) {
      const message = await readError(response, "E-posta gönderilemedi.");
      if (!emailRequestIsCurrent(generation, mode)) return;
      state.emailStatusMessage = response.status === 400 || response.status === 503
        ? "PC'de e-posta ayarı etkin değil."
        : message;
      state.emailStatusKind = "error";
      return;
    }
    const result = await response.json();
    if (!emailRequestIsCurrent(generation, mode)) return;
    const cooldown = Math.max(1, Number(result.cooldown_seconds) || 60);
    state.emailCooldownUntil = Date.now() + cooldown * 1000;
    state.emailStatusMessage = "6 haneli kod e-postanıza gönderildi.";
    state.emailStatusKind = "success";
    startEmailCountdown();
  } catch (error) {
    if (!emailRequestIsCurrent(generation, mode)) return;
    const networkError = error instanceof TypeError || error.name === "AbortError";
    state.emailStatusMessage = networkError
      ? mode === "remote"
        ? "Sunucuya ulaşılamadı, Tailscale'i kontrol edin."
        : mode === "usb"
          ? "Sunucuya ulaşılamadı. USB bağlantısını kontrol edin."
          : "Sunucuya ulaşılamadı. Aynı Wi-Fi ağına bağlı olduğunuzu kontrol edin."
      : error.message || "E-posta gönderilemedi. SMTP ayarlarını kontrol edin.";
    state.emailStatusKind = "error";
  } finally {
    if (emailRequestIsCurrent(generation, mode)) {
      state.emailBusy = false;
      renderEmailControls();
    }
  }
}

function setEmailSettingsMessage(message, kind = "") {
  emailSettingsMessage.textContent = message;
  emailSettingsMessage.dataset.kind = kind;
}

function setEmailSettingsBusy(busy) {
  state.emailSettingsBusy = busy;
  emailSettingsForm.querySelector('button[type="submit"]').disabled = busy;
  emailSettingsTestButton.disabled = busy;
}

function emailProviderForHost(host) {
  return Object.entries(SMTP_PROVIDER_PRESETS)
    .find(([, preset]) => preset.smtp_host === host)?.[0] || "custom";
}

function applyEmailProviderPreset() {
  const preset = SMTP_PROVIDER_PRESETS[emailProviderSelect.value];
  if (!preset) return;
  emailSmtpHost.value = preset.smtp_host;
  emailSmtpPort.value = String(preset.smtp_port);
}

async function loadEmailSettings() {
  const baseUrl = state.pcBaseUrl;
  const generation = state.profileGeneration;
  if (!baseUrl) return;
  if (!emailSettingsDialog.open) openDialog(emailSettingsDialog);
  setEmailSettingsMessage("E-posta ayarları yükleniyor…", "info");
  try {
    const response = await fetchWithTimeout(apiUrl("/api/settings/email", baseUrl), {
      headers: authHeaders(),
      cache: "no-store",
    });
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    if (!response.ok) throw new Error(await readError(response, "E-posta ayarları alınamadı."));
    const settings = await response.json();
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    emailProviderSelect.value = emailProviderForHost(settings.smtp_host);
    emailSmtpHost.value = settings.smtp_host || "";
    emailSmtpPort.value = String(settings.smtp_port || 587);
    emailSmtpEnabled.checked = settings.smtp_enabled === true;
    emailSmtpUsername.value = settings.smtp_username || "";
    emailSmtpPassword.value = "";
    emailRecipient.value = settings.recipient_email || "";
    emailPasswordState.textContent = settings.has_password === true
      ? "Kayıtlı şifre boş bırakılırsa korunur."
      : "Henüz uygulama şifresi kaydedilmedi.";
    setEmailSettingsMessage("Ayarları düzenleyip kaydedebilirsiniz.", "info");
  } catch (error) {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) {
      setEmailSettingsMessage(error.message || "E-posta ayarları alınamadı.", "error");
    }
  }
}

function emailSettingsPayload() {
  return {
    smtp_enabled: emailSmtpEnabled.checked,
    smtp_host: emailSmtpHost.value.trim(),
    smtp_port: Number(emailSmtpPort.value),
    smtp_username: emailSmtpUsername.value.trim(),
    smtp_app_password: emailSmtpPassword.value,
    recipient_email: emailRecipient.value.trim(),
  };
}

async function persistEmailSettings(baseUrl, generation) {
  const response = await fetchWithTimeout(apiUrl("/api/settings/email", baseUrl), {
    method: "PUT",
    headers: authHeaders(true),
    body: JSON.stringify(emailSettingsPayload()),
    cache: "no-store",
  });
  if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return null;
  if (!response.ok) throw new Error(await readError(response, "E-posta ayarları kaydedilemedi."));
  const settings = await response.json();
  emailSmtpPassword.value = "";
  emailPasswordState.textContent = settings.has_password === true
    ? "Kayıtlı şifre boş bırakılırsa korunur."
    : "Henüz uygulama şifresi kaydedilmedi.";
  return settings;
}

async function saveEmailSettings() {
  if (!state.pcBaseUrl || state.emailSettingsBusy) return false;
  const baseUrl = state.pcBaseUrl;
  const generation = state.profileGeneration;
  setEmailSettingsBusy(true);
  setEmailSettingsMessage("E-posta ayarları kaydediliyor…", "info");
  try {
    const settings = await persistEmailSettings(baseUrl, generation);
    if (!settings) return false;
    setEmailSettingsMessage("E-posta ayarları kaydedildi.", "success");
    return true;
  } catch (error) {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) {
      setEmailSettingsMessage(error.message || "E-posta ayarları kaydedilemedi.", "error");
    }
    return false;
  } finally {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) {
      setEmailSettingsBusy(false);
    }
  }
}

async function testEmailSettings() {
  if (!state.pcBaseUrl || state.emailSettingsBusy) return;
  const baseUrl = state.pcBaseUrl;
  const generation = state.profileGeneration;
  setEmailSettingsBusy(true);
  setEmailSettingsMessage("Ayarlar kaydediliyor ve test e-postası gönderiliyor…", "info");
  try {
    const settings = await persistEmailSettings(baseUrl, generation);
    if (!settings) return;
    const response = await fetchWithTimeout(apiUrl("/api/settings/email/test", baseUrl), {
      method: "POST",
      headers: authHeaders(),
      cache: "no-store",
    });
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    if (!response.ok) throw new Error(await readError(response, "Test e-postası gönderilemedi."));
    const result = await response.json();
    const recipient = result.recipient_masked ? ` (${result.recipient_masked})` : "";
    setEmailSettingsMessage(`Test e-postası gönderildi${recipient}.`, "success");
  } catch (error) {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) {
      setEmailSettingsMessage(error.message || "Test e-postası gönderilemedi.", "error");
    }
  } finally {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) {
      setEmailSettingsBusy(false);
    }
  }
}

function showPairing(message = "") {
  cancelProfileNetworkWork();
  state.appActive = false;
  state.resumeProfileOnOnline = false;
  state.showAlternateProfileShortcut = false;
  void exitLandscapeFullscreen();
  appShell.hidden = true;
  pairingScreen.hidden = false;
  const hasSelectedPc = Boolean(state.pcBaseUrl);
  updateConnectionModeUi();
  pairingHeading.textContent = hasSelectedPc
    ? "Cihaz Eşleştir"
    : state.connectionMode === "remote" ? "Uzaktan Bağlan (Tailscale)"
      : state.connectionMode === "usb" ? "USB Kablo (Ağsız)"
        : state.nativeMode ? "PC Bul / Bağlan" : "Cihaz Eşleştir";
  pairingDescription.textContent = hasSelectedPc
    ? `${state.selectedPcName || new URL(state.pcBaseUrl).hostname} bilgisayarına bağlanmak için 6 haneli eşleştirme kodunu girin.`
    : state.connectionMode === "remote"
      ? "PC'nin Tailscale IP'sini veya MagicDNS adını girin. Varsayılan port 8000'dir."
      : state.connectionMode === "usb"
        ? "Wi-Fi veya mobil veri gerekmez; USB kablosuyla doğrudan bilgisayara bağlanın."
        : state.nativeMode
          ? "Aynı yerel ağdaki PC Kontrol Merkezi'ni seçin veya IP adresini elle girin."
          : "Telefonunuzu bu bilgisayara bağlamak için sunucu terminalindeki tek kullanımlık 6 haneli kodu girin.";
  setPairingMessage(message, message ? "error" : "");
  if (state.connectionMode === "remote") remotePcStatus.textContent = message;
  if (state.connectionMode === "usb") usbPickerStatus.textContent = message || "USB bağlantısı için hazır. Hedef: 127.0.0.1:8000";
  pairingCode.value = "";
  updateAlternateProfileButton();
  if (hasSelectedPc) {
    window.setTimeout(() => pairingCode.focus(), 0);
    void refreshEmailStatus();
  } else {
    resetEmailControls();
  }
  if (state.nativeMode && !hasSelectedPc && state.connectionMode === "local" && !pcList.childElementCount) {
    void discoverPcs();
  }
}

function showConnectionPicker(message = "", mode = state.connectionMode, options = {}) {
  cancelProfileNetworkWork();
  state.appActive = false;
  state.connectionMode = normalizeConnectionMode(mode);
  state.pcBaseUrl = null;
  state.selectedPcName = "";
  state.resumeProfileOnOnline = Boolean(options.autoResume);
  state.showAlternateProfileShortcut = Boolean(options.showAlternateProfile);
  resetEmailControls();
  void exitLandscapeFullscreen();
  appShell.hidden = true;
  pairingScreen.hidden = false;
  pairingHeading.textContent = "Bağlantı / Profil Seçimi";
  pairingDescription.textContent = state.connectionMode === "remote"
    ? "Tailscale üzerinden kayıtlı profili deneyin veya PC'nin IP/MagicDNS adresini girin."
    : state.connectionMode === "usb"
      ? "Wi-Fi veya mobil veri olmadan, USB kablosu üzerinden bilgisayara bağlanın."
      : "Yerel ağdaki PC'yi seçin ya da diğer bağlantı profillerinden birine geçin.";
  if (state.connectionMode === "remote") {
    const profile = readConnectionProfile("remote");
    if (profile) remotePcAddress.value = profile.url;
    remotePcStatus.textContent = message || "PC ve telefonda Tailscale açık olmalı.";
  } else if (state.connectionMode === "usb") {
    usbPickerStatus.textContent = message || "USB bağlantısı için hazır. Hedef: 127.0.0.1:8000";
  } else {
    pcPickerStatus.textContent = message || "Yerel ağ profilinizi seçin veya yeniden tarayın.";
  }
  updateConnectionModeUi();
  updateConnectionType();
  setPairingMessage(message, message ? "error" : "");
  pairingCode.value = "";
  updateAlternateProfileButton();
  if (state.nativeMode && state.connectionMode === "local") void discoverPcs();
}

function showPcPicker(message = "") {
  showConnectionPicker(message, "local");
}

function openConnectionPicker() {
  showConnectionPicker("", state.connectionMode);
}

function cancelConnectionAttempt() {
  state.resumeProfileOnOnline = false;
  showConnectionPicker("Bağlantı denemesi iptal edildi. Bir profil seçin veya ağı değiştirdikten sonra yeniden deneyin.", state.connectionMode, {
    showAlternateProfile: true,
  });
}

function resumeSavedProfileOnNetworkChange() {
  if (document.visibilityState !== "visible") return;
  if (state.appActive) {
    if (state.connectionAttemptPending && !state.socket) {
      window.clearTimeout(state.reconnectTimer);
      state.reconnectTimer = null;
      connectSocket();
    }
    return;
  }
  if (!state.resumeProfileOnOnline || state.connectionAttemptPending) return;
  const mode = state.connectionMode;
  const profile = readConnectionProfile(mode);
  if (!profile) {
    state.resumeProfileOnOnline = false;
    updateAlternateProfileButton();
    return;
  }
  void connectToPc(profile.url, profile.name, mode, true);
}

function showApp() {
  state.appActive = true;
  pairingScreen.hidden = true;
  appShell.hidden = false;
  updateConnectionType();
  setConnectionAttemptPending(state.connectionAttemptPending);
  void loadDeckConfig();
}

function renderPcList() {
  const pcs = [...state.discoveredPcs];
  try {
    const localProfile = readConnectionProfile("local");
    const knownUrls = pcs.map((pc) => {
      try { return normalizePcAddress(pc.url || `http://${pc.ip}:${pc.port || 8000}`); } catch { return null; }
    });
    if (localProfile && !knownUrls.includes(localProfile.url)) {
      const parsed = new URL(localProfile.url);
      pcs.push({ name: localProfile.name, ip: parsed.hostname, port: Number(parsed.port || 8000), url: localProfile.url });
    }
  } catch {}

  pcList.replaceChildren();
  for (const pc of pcs) {
    const button = document.createElement("button");
    button.className = "pc-card";
    button.type = "button";
    button.setAttribute("role", "listitem");
    const name = document.createElement("strong");
    name.textContent = pc.name || pc.ip;
    const address = document.createElement("span");
    address.textContent = pc.url || `http://${pc.ip}:${pc.port || 8000}`;
    button.append(name, address);
    button.addEventListener("click", () => void connectToPc(pc.url || address.textContent, pc.name || pc.ip, "local"));
    pcList.append(button);
  }
}

async function discoverPcs() {
  if (!state.nativeMode || !window.PcDeckBridge) {
    pcPickerStatus.textContent = "Bu cihazda yerel ağ keşfi kullanılamıyor; IP adresini elle girebilirsiniz.";
    renderPcList();
    return;
  }
  const generation = state.profileGeneration;
  pcDiscoverButton.disabled = true;
  pcPickerStatus.textContent = "Yerel ağ taranıyor…";
  try {
    const result = await window.PcDeckBridge.discover({ timeoutMs: 3000 });
    if (generation !== state.profileGeneration) return;
    state.discoveredPcs = Array.isArray(result?.pcs) ? result.pcs.filter((pc) => pc && typeof pc.ip === "string") : [];
    renderPcList();
    pcPickerStatus.textContent = state.discoveredPcs.length
      ? `${state.discoveredPcs.length} bilgisayar bulundu.`
      : "Bilgisayar bulunamadı. PC'nin açık ve aynı Wi-Fi ağında olduğundan emin olun.";
  } catch {
    if (generation !== state.profileGeneration) return;
    state.discoveredPcs = [];
    renderPcList();
    pcPickerStatus.textContent = "Ağ taraması yapılamadı. IP adresini elle girmeyi deneyin.";
  } finally {
    if (generation === state.profileGeneration) pcDiscoverButton.disabled = false;
  }
}

function connectionFailureMessage(mode = state.connectionMode) {
  if (mode === "usb") {
    return "USB bağlantısı kurulamadı. Kablonun takılı olduğunu, PC uygulamasının açık olduğunu ve telefonda USB Hata Ayıklama'nın etkin olduğunu kontrol edin.";
  }
  return mode === "remote"
    ? "PC'ye ulaşılamadı. PC ve telefonda Tailscale'in açık olduğundan emin olun."
    : "Sunucuya ulaşılamadı. Aynı ağa bağlı olduğunuzu kontrol edin.";
}

async function connectToPc(address, name = "", mode = state.connectionMode, automatic = false) {
  const generation = cancelProfileNetworkWork();
  state.appActive = false;
  state.resumeProfileOnOnline = Boolean(automatic);
  state.showAlternateProfileShortcut = false;
  state.connectionMode = normalizeConnectionMode(mode);
  state.pcBaseUrl = null;
  state.selectedPcName = "";
  state.emailCooldownUntil = 0;
  resetEmailControls();
  restoreScreenProfileForMode();
  appShell.hidden = true;
  pairingScreen.hidden = false;
  pairingHeading.textContent = state.connectionMode === "remote"
    ? "Uzaktan Bağlan (Tailscale)"
    : state.connectionMode === "usb" ? "USB Kablo (Ağsız)"
      : state.nativeMode ? "PC Bul / Bağlan" : "Cihaz Eşleştir";
  pairingDescription.textContent = state.connectionMode === "usb"
    ? "USB kablosu üzerinden 127.0.0.1:8000 adresine bağlanılıyor."
    : "Kayıtlı bağlantı deneniyor; bu sırada ağı değiştirebilir veya denemeyi iptal edebilirsiniz.";
  setPairingMessage("Bağlantı deneniyor…", "info");

  let baseUrl;
  try {
    baseUrl = state.connectionMode === "usb" ? USB_PC_URL : normalizePcAddress(address);
  } catch (error) {
    updateConnectionModeUi();
    if (state.connectionMode === "remote") remotePcStatus.textContent = error.message;
    else if (state.nativeMode && !pcPicker.hidden) pcPickerStatus.textContent = error.message;
    else setPairingMessage(error.message, "error");
    updateAlternateProfileButton();
    return;
  }
  setConnectionAttemptPending(true);

  state.pcBaseUrl = baseUrl;
  state.selectedPcName = name || new URL(baseUrl).hostname;
  storeConnectionProfile(state.connectionMode, baseUrl, state.selectedPcName);
  updateConnectionModeUi();
  updateAlternateProfileButton();
  updateConnectionType();
  if (state.connectionMode === "remote") {
    remotePcAddress.value = baseUrl;
    remotePcStatus.textContent = "Uzak PC doğrulanıyor…";
  }

  const token = getDeviceToken(baseUrl);
  if (!token) {
    try {
      const response = await fetchWithTimeout(apiUrl("/api/auth/email-status", baseUrl), { cache: "no-store" });
      if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
      if (!response.ok) throw new Error("PC yanıt vermiyor.");
    } catch {
      if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
      showConnectionPicker(connectionFailureMessage(state.connectionMode), state.connectionMode, {
        autoResume: automatic,
        showAlternateProfile: true,
      });
      return;
    }
  }

  if (token) {
    if (!pcPicker.hidden && state.connectionMode === "local") {
      pcPickerStatus.textContent = "Kayıtlı bağlantı doğrulanıyor…";
    } else {
      setPairingMessage("Kayıtlı bağlantı doğrulanıyor…", "info");
    }
    const valid = await validateToken(token, baseUrl);
    if (generation !== state.profileGeneration) return;
    if (valid === true) {
      state.reconnectAttempts = 0;
      state.resumeProfileOnOnline = false;
      showApp();
      connectSocket();
      return;
    }
    if (valid === false) removeDeviceToken(baseUrl);
    if (valid === null) {
      showConnectionPicker(connectionFailureMessage(state.connectionMode), state.connectionMode, {
        autoResume: true,
        showAlternateProfile: true,
      });
      return;
    }
  }

  setConnectionAttemptPending(false);
  showPairing(token ? "Önceki oturum doğrulanamadı. Yeni bir eşleştirme kodu girin." : "");
  if (state.connectionMode === "remote") remotePcStatus.textContent = "Adres kaydedildi. Eşleştirme kodunu girin.";
}

function selectConnectionMode(mode) {
  if (mode !== "local" && mode !== "remote" && mode !== "usb") return;
  state.resumeProfileOnOnline = false;
  state.showAlternateProfileShortcut = false;
  try { localStorage.setItem(LAST_CONNECTION_MODE_KEY, mode); } catch {}
  state.connectionMode = mode;
  restoreScreenProfileForMode();
  const savedProfile = readConnectionProfile(mode);
  if (savedProfile) {
    if (mode === "remote") remotePcAddress.value = savedProfile.url;
    void connectToPc(savedProfile.url, savedProfile.name, mode);
    return;
  }
  if (mode === "local" && !state.nativeMode) {
    void connectToPc(window.location.origin, window.location.hostname, "local");
    return;
  }
  state.connectionMode = mode;
  if (mode === "remote") remotePcStatus.textContent = "Tailscale IP'sini veya MagicDNS adını girin.";
  showConnectionPicker("", mode);
}

async function validateToken(token, baseUrl = state.pcBaseUrl) {
  try {
    const response = await fetchWithTimeout(apiUrl("/api/session", baseUrl), {
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    if (response.status === 401) return false;
    return response.ok ? true : null;
  } catch {
    return null;
  }
}

async function readError(response, fallback) {
  try {
    const body = await response.json();
    return body.detail || fallback;
  } catch {
    return fallback;
  }
}

function authHeaders(json = false) {
  const headers = { Authorization: `Bearer ${getDeviceToken() || ""}` };
  if (json) headers["Content-Type"] = "application/json";
  return headers;
}

function readScreenPreference(key) {
  try { return localStorage.getItem(key); } catch { return null; }
}

function writeScreenPreference(key, value) {
  try { localStorage.setItem(key, value); } catch {}
}

function virtualDisplayMonitorStorageKey() {
  try {
    const origin = new URL(state.pcBaseUrl || window.location.origin).origin;
    return `${VIRTUAL_DISPLAY_MONITOR_KEY}:${origin}`;
  } catch {
    return VIRTUAL_DISPLAY_MONITOR_KEY;
  }
}

function getVirtualDisplayMonitorId() {
  if (Number.isInteger(state.virtualDisplayMonitorId)) return state.virtualDisplayMonitorId;
  const saved = Number(readScreenPreference(virtualDisplayMonitorStorageKey()));
  if (!Number.isInteger(saved) || saved < 1) return null;
  state.virtualDisplayMonitorId = saved;
  return saved;
}

function saveVirtualDisplayMonitorId(monitorId) {
  state.virtualDisplayMonitorId = Number.isInteger(monitorId) && monitorId > 0 ? monitorId : null;
  if (state.virtualDisplayMonitorId === null) {
    try { localStorage.removeItem(virtualDisplayMonitorStorageKey()); } catch {}
  } else {
    writeScreenPreference(virtualDisplayMonitorStorageKey(), String(state.virtualDisplayMonitorId));
  }
}

function isVirtualDisplayMonitorSelected() {
  if (!Number.isInteger(state.selectedMonitorId)) return false;
  if (getVirtualDisplayMonitorId() === state.selectedMonitorId) return true;
  if (!state.virtualDisplayStatus?.target?.is_virtual) return false;
  const rightmost = state.screenMonitors.reduce((furthest, monitor) => {
    if (!furthest || monitor.left + monitor.width > furthest.left + furthest.width) return monitor;
    return furthest;
  }, null);
  return Boolean(rightmost && !rightmost.is_primary && rightmost.id === state.selectedMonitorId);
}

function setScreenCursorEnabled(enabled, persist = false) {
  state.screenCursorEnabled = Boolean(enabled);
  screenCursorToggle.setAttribute("aria-pressed", String(state.screenCursorEnabled));
  screenCursorToggle.setAttribute(
    "aria-label",
    state.screenCursorEnabled ? "Fare imleci yayında gösteriliyor" : "Fare imleci yayında gizli"
  );
  screenCursorToggle.title = state.screenCursorEnabled ? "Fare imlecini gizle" : "Fare imlecini göster";
  if (persist) writeScreenPreference(SCREEN_CURSOR_KEY, String(state.screenCursorEnabled));
}

function screenProfilePreferenceKey(mode = state.connectionMode) {
  return `${SCREEN_PROFILE_KEY}:${mode}`;
}

function updateScreenQualityToggle() {
  const isUsb = state.connectionMode === "usb";
  const isRemote = !isUsb && screenProfileSelect.value === "remote";
  screenQualityLabel.textContent = isRemote ? "Uzak" : "Yerel";
  screenQualityToggle.disabled = isUsb;
  screenProfileSelect.disabled = isUsb;
  screenQualityToggle.setAttribute("aria-pressed", String(isRemote));
  screenQualityToggle.setAttribute(
    "aria-label",
    isUsb ? "USB bağlantısında tam kalite etkin"
      : isRemote ? "Yerel görüntü kalitesine geç" : "Uzak görüntü kalitesine geç"
  );
}

function restoreScreenProfileForMode() {
  if (state.connectionMode === "usb") {
    screenProfileSelect.value = "local";
    updateScreenQualityToggle();
    return;
  }
  const modeProfile = readScreenPreference(screenProfilePreferenceKey());
  const legacyProfile = state.connectionMode === "local" ? readScreenPreference(SCREEN_PROFILE_KEY) : null;
  const savedProfile = modeProfile || legacyProfile;
  const hasSavedProfile = [...screenProfileSelect.options].some((option) => option.value === savedProfile);
  screenProfileSelect.value = hasSavedProfile
    ? savedProfile
    : state.connectionMode === "remote" ? "remote" : "local";
  updateScreenQualityToggle();
}

function setScreenFitMode(mode, persist = false) {
  state.screenFitMode = mode === "contain" ? "contain" : "fill";
  screenViewport.dataset.fit = state.screenFitMode;
  const fillEnabled = state.screenFitMode === "fill";
  screenFullscreenFitToggle.setAttribute("aria-pressed", String(fillEnabled));
  screenFullscreenFitToggle.setAttribute(
    "aria-label",
    fillEnabled ? "Tam kapla açık; orijinal orana geç" : "Orijinal oran açık; tam kaplaya geç"
  );
  screenFullscreenFitToggle.title = fillEnabled
    ? "Tam Kapla · Orijinal Oran'a geç"
    : "Orijinal Oran · Tam Kapla'ya geç";
  if (persist) writeScreenPreference(SCREEN_FIT_KEY, state.screenFitMode);
  resetScreenZoom();
}

function toggleScreenFitMode() {
  setScreenFitMode(state.screenFitMode === "fill" ? "contain" : "fill", true);
}

function restoreScreenPreferences() {
  const monitorId = Number(readScreenPreference(SCREEN_MONITOR_KEY));
  if (Number.isSafeInteger(monitorId) && monitorId > 0) state.selectedMonitorId = monitorId;
  restoreScreenProfileForMode();
  const cursorPreference = readScreenPreference(SCREEN_CURSOR_KEY);
  setScreenCursorEnabled(cursorPreference === null || cursorPreference !== "false");
  setScreenFitMode(readScreenPreference(SCREEN_FIT_KEY));
}

function isLiveTabActive() {
  return !screenPanel.hidden;
}

function moveTimerPillIntoFullscreen() {
  if (timerPill.parentElement === screenPanel) return;
  state.fullscreenPillHome = {
    parent: timerPill.parentElement,
    nextSibling: timerPill.nextSibling,
    corner: state.pillCorner,
  };
  screenPanel.append(timerPill);
  timerPill.dataset.corner = "bottom-left";
  timerPill.style.left = "";
  timerPill.style.top = "";
  timerPill.style.right = "";
  timerPill.style.bottom = "";
}

function restoreTimerPillAfterFullscreen() {
  const home = state.fullscreenPillHome;
  if (!home) return;
  if (home.nextSibling?.parentNode === home.parent) home.parent.insertBefore(timerPill, home.nextSibling);
  else home.parent.append(timerPill);
  state.fullscreenPillHome = null;
  setPillCorner(home.corner || "bottom-right");
}

function refreshScreenGeometry() {
  window.requestAnimationFrame(() => {
    const { width, height } = getScreenDimensions();
    if (width > 0 && height > 0) applyScreenTransform();
  });
}

function unlockScreenOrientation() {
  try { window.screen?.orientation?.unlock?.(); } catch {}
}

function setScreenFullscreenControlsOpen(open) {
  const isOpen = Boolean(open && state.screenFullscreenActive);
  state.screenFullscreenControlsOpen = isOpen;
  screenPanel.classList.toggle("has-screen-controls-open", isOpen);
  screenFullscreenControlPanel.setAttribute("aria-hidden", String(!isOpen));
  screenFullscreenControlPanel.inert = !isOpen;
  screenFullscreenControlsToggle.setAttribute("aria-expanded", String(isOpen));
  screenFullscreenControlsToggle.setAttribute(
    "aria-label",
    isOpen ? "Canlı ekran kısayollarını gizle" : "Canlı ekran kısayollarını göster",
  );
  screenFullscreenControlsToggle.title = isOpen ? "Kısayolları gizle" : "Kısayolları göster";
}

function setLandscapeFullscreenActive(active) {
  const mode = state.landscapeFullscreenMode;
  const isActive = Boolean(active && mode);
  state.screenFullscreenActive = isActive && mode === "screen";
  state.deckFullscreenActive = isActive && mode === "deck";
  const mediaActive = isActive && mode === "media";
  document.querySelector("#panel-media").classList.toggle("is-fullscreen", mediaActive);
  appShell.classList.toggle("is-media-fullscreen", mediaActive);
  document.querySelector("#media-fullscreen-exit").hidden = !mediaActive;
  setScreenFullscreenControlsOpen(false);
  screenPanel.classList.toggle("is-fullscreen", state.screenFullscreenActive);
  deckPanel.classList.toggle("is-fullscreen", state.deckFullscreenActive);
  appShell.classList.toggle("is-screen-fullscreen", state.screenFullscreenActive);
  appShell.classList.toggle("is-deck-fullscreen", state.deckFullscreenActive);
  deckFullscreenExit.hidden = !state.deckFullscreenActive;
  screenFullscreenToggle.setAttribute("aria-label", state.screenFullscreenActive ? "Tam ekrandan çık" : "Yatay tam ekrana geç");
  if (state.screenFullscreenActive) moveTimerPillIntoFullscreen();
  else restoreTimerPillAfterFullscreen();
}

async function enterLandscapeFullscreen(target, mode) {
  if (!target || !["deck", "screen", "media"].includes(mode) || state.landscapeFullscreenTransition) return false;
  if (state.landscapeFullscreenTarget === target && state.landscapeFullscreenMode === mode) return true;
  state.landscapeFullscreenTransition = true;
  state.landscapeFullscreenTarget = target;
  state.landscapeFullscreenMode = mode;
  if (mode === "screen") moveTimerPillIntoFullscreen();

  try {
    if (state.nativeMode) {
      const nativeBridge = window.PcDeckBridge;
      if (!nativeBridge?.setOrientation || !nativeBridge?.setImmersiveMode) {
        throw new Error("Android tam ekran özellikleri kullanılamıyor.");
      }
      await nativeBridge.setOrientation({ orientation: "landscape" });
      await nativeBridge.setImmersiveMode({ enabled: true });
    } else {
      try {
        if (typeof target.requestFullscreen !== "function") throw new Error("Bu tarayıcı tam ekran modunu desteklemiyor.");
        await target.requestFullscreen();
      } catch (error) {
        if (mode !== "media") throw error;
        showToast("Medya odak modu açıldı. Yatay kullanım için cihazı yana çevirin.", "info");
      }
      try {
        const orientation = window.screen?.orientation;
        if (typeof orientation?.lock === "function") await orientation.lock("landscape");
      } catch {
        // Orientation lock is optional when the browser does not support it.
      }
    }
    setLandscapeFullscreenActive(true);
    if (mode === "screen") refreshScreenGeometry();
    return true;
  } catch (error) {
    if (state.nativeMode && window.PcDeckBridge) {
      try { await window.PcDeckBridge.setImmersiveMode({ enabled: false }); } catch {}
      try { await window.PcDeckBridge.setOrientation({ orientation: "unspecified" }); } catch {}
    } else {
      unlockScreenOrientation();
      if (document.fullscreenElement === target) {
        try { await document.exitFullscreen(); } catch {}
      }
    }
    setLandscapeFullscreenActive(false);
    state.landscapeFullscreenTarget = null;
    state.landscapeFullscreenMode = null;
    showToast(error.message || "Yatay tam ekrana geçilemedi.", "warning");
    return false;
  } finally {
    state.landscapeFullscreenTransition = false;
  }
}

async function exitLandscapeFullscreen() {
  const target = state.landscapeFullscreenTarget;
  const mode = state.landscapeFullscreenMode;
  if (!target) {
    if (state.fullscreenPillHome) restoreTimerPillAfterFullscreen();
    return false;
  }
  if (state.landscapeFullscreenTransition) return false;
  state.landscapeFullscreenTransition = true;

  try {
    if (state.nativeMode) {
      const nativeBridge = window.PcDeckBridge;
      if (nativeBridge) {
        let exitError = null;
        try { await nativeBridge.setImmersiveMode({ enabled: false }); } catch (error) { exitError = error; }
        try { await nativeBridge.setOrientation({ orientation: "unspecified" }); } catch (error) { exitError ||= error; }
        if (exitError) throw exitError;
      }
    } else {
      if (document.fullscreenElement === target) await document.exitFullscreen();
      unlockScreenOrientation();
    }
  } catch (error) {
    showToast(error.message || "Tam ekrandan çıkılamadı.", "warning");
  } finally {
    setLandscapeFullscreenActive(false);
    state.landscapeFullscreenTarget = null;
    state.landscapeFullscreenMode = null;
    state.landscapeFullscreenTransition = false;
    if (mode === "screen") {
      state.screenPointers.clear();
      state.screenGesture = null;
      window.clearTimeout(state.screenLongPressTimer);
      state.screenLongPressTimer = null;
      refreshScreenGeometry();
    }
  }
  return true;
}

window.addEventListener("pcdeckbackbutton", () => {
  if (state.nativeMode && state.landscapeFullscreenMode) void exitLandscapeFullscreen();
});
document.addEventListener("keydown", (event) => {
  if (event.key === "Escape" && state.landscapeFullscreenMode === "media") void exitLandscapeFullscreen();
});

function setScreenStatus(message) {
  screenStatus.textContent = message;
}

function renderVirtualDisplayStatus(status) {
  state.virtualDisplayStatus = status;
  const target = status?.target;
  const active = Boolean(status?.active);
  virtualDisplayLabel.textContent = !status?.supported
    ? "3. Ekran · Windows gerekli"
    : !target
      ? "3. Ekran · Hedef seçilmedi"
      : active ? "3. Ekranı Kapat" : "3. Ekranı Aç";
  virtualDisplayToggle.setAttribute("aria-pressed", String(active));
  virtualDisplayToggle.setAttribute(
    "aria-label",
    target
      ? `${target.name}: sanal ekran ${active ? "açık" : "kapalı"}. Durumu değiştirmek için dokunun.`
      : "Sanal ekran hedefi tepsi menüsünden seçilmelidir.",
  );
  virtualDisplayToggle.title = target
    ? `${target.name} · ${status.auto_manage_virtual_display ? "Otomatik yönetim açık" : "Otomatik yönetim kapalı"}`
    : "Hedefi tepsi menüsündeki 3. Sanal Ekran bölümünden seçin";
  virtualDisplayToggle.classList.toggle("is-on", active);
  virtualDisplayToggle.disabled = !status?.supported || !target || state.virtualDisplayBusy;
}

async function refreshVirtualDisplayStatus() {
  const generation = state.profileGeneration;
  const baseUrl = state.pcBaseUrl;
  try {
    const response = await fetchWithTimeout(apiUrl("/api/virtual-display", baseUrl), {
      headers: authHeaders(),
      cache: "no-store",
    }, SCREEN_API_TIMEOUT_MS);
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return false;
    if (response.status === 401) {
      removeDeviceToken(baseUrl);
      showPairing("Cihaz yetkisi geçersiz. Yeniden eşleştirin.");
      return false;
    }
    if (!response.ok) throw new Error(await readError(response, "Sanal ekran durumu alınamadı."));
    const status = await response.json();
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return false;
    renderVirtualDisplayStatus(status);
    return true;
  } catch (error) {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) {
      state.virtualDisplayStatus = null;
      virtualDisplayLabel.textContent = "3. Ekran · Durum alınamadı";
      virtualDisplayToggle.title = error.name === "AbortError"
        ? "Windows ekran yanıtı zaman aşımına uğradı. Monitörleri yenileyin."
        : error.message || "PC bağlantısını kontrol edip monitörleri yenileyin.";
      virtualDisplayLabel.textContent += ` · ${virtualDisplayToggle.title}`;
      virtualDisplayToggle.disabled = true;
    }
    return false;
  }
}

function startVirtualDisplayStatusPolling() {
  window.clearInterval(state.virtualDisplayPollTimer);
  state.virtualDisplayPollTimer = window.setInterval(() => {
    if (state.appActive && isLiveTabActive() && document.visibilityState === "visible") {
      void refreshVirtualDisplayStatus();
    }
  }, 10_000);
  void refreshVirtualDisplayStatus();
}

function stopVirtualDisplayStatusPolling() {
  window.clearInterval(state.virtualDisplayPollTimer);
  state.virtualDisplayPollTimer = null;
}

function setScreenControlEnabled(enabled) {
  state.screenControlEnabled = Boolean(enabled);
  const label = state.screenControlEnabled
    ? "Ekran kontrolü açık; dokunmatik kilidi kapat"
    : "Sadece izleme kilidi açık";
  screenControlToggle.setAttribute("aria-pressed", String(state.screenControlEnabled));
  screenControlToggle.setAttribute("aria-label", label);
  screenControlToggle.querySelector("span").textContent = state.screenControlEnabled
    ? "Kontrol açık"
    : "Sadece izle";
  screenFullscreenControlToggle.setAttribute("aria-pressed", String(state.screenControlEnabled));
  screenFullscreenControlToggle.setAttribute("aria-label", label);
  screenFullscreenControlToggle.title = state.screenControlEnabled ? "Dokunmatik kilidini aç" : "Dokunmatik kilidi";
}

function getScreenDimensions() {
  if (state.screenRenderer === "canvas" && screenCanvas.width > 0 && screenCanvas.height > 0) {
    return { width: screenCanvas.width, height: screenCanvas.height };
  }
  if (state.screenFrameWidth > 0 && state.screenFrameHeight > 0) {
    return { width: state.screenFrameWidth, height: state.screenFrameHeight };
  }
  return { width: screenImage.naturalWidth, height: screenImage.naturalHeight };
}

function clampScreenPan() {
  const { width: frameWidth, height: frameHeight } = getScreenDimensions();
  if (!frameWidth || !frameHeight) return;
  const bounds = screenViewport.getBoundingClientRect();
  const fit = Math.min(bounds.width / frameWidth, bounds.height / frameHeight);
  const baseWidth = state.screenFitMode === "fill" ? bounds.width : frameWidth * fit;
  const baseHeight = state.screenFitMode === "fill" ? bounds.height : frameHeight * fit;
  const scaledWidth = baseWidth * state.screenZoom;
  const scaledHeight = baseHeight * state.screenZoom;
  const maxX = Math.max(0, (scaledWidth - bounds.width) / 2);
  const maxY = Math.max(0, (scaledHeight - bounds.height) / 2);
  state.screenPanX = Math.max(-maxX, Math.min(maxX, state.screenPanX));
  state.screenPanY = Math.max(-maxY, Math.min(maxY, state.screenPanY));
}

function applyScreenTransform() {
  clampScreenPan();
  const transform = `translate3d(${state.screenPanX}px, ${state.screenPanY}px, 0) scale(${state.screenZoom})`;
  screenCanvas.style.transform = transform;
  screenImage.style.transform = transform;
  screenZoomReset.textContent = `${state.screenZoom.toFixed(state.screenZoom % 1 ? 1 : 0)}×`;
}

function resetScreenZoom() {
  state.screenZoom = 1;
  state.screenPanX = 0;
  state.screenPanY = 0;
  applyScreenTransform();
}

function screenPointToRatio(clientX, clientY) {
  const { width: naturalWidth, height: naturalHeight } = getScreenDimensions();
  if (!state.screenReady || !naturalWidth || !naturalHeight) return null;
  const viewportBounds = screenViewport.getBoundingClientRect();
  if (clientX < viewportBounds.left || clientY < viewportBounds.top
      || clientX > viewportBounds.right || clientY > viewportBounds.bottom) return null;
  const activeElement = state.screenRenderer === "canvas" && !screenCanvas.hidden
    ? screenCanvas
    : screenImage;
  const activeBounds = activeElement.getBoundingClientRect();
  const zoom = Math.max(0.001, state.screenZoom);
  const baseWidth = activeBounds.width / zoom;
  const baseHeight = activeBounds.height / zoom;
  if (!baseWidth || !baseHeight) return null;
  const fit = state.screenFitMode === "contain"
    ? Math.min(baseWidth / naturalWidth, baseHeight / naturalHeight)
    : null;
  const imageWidth = fit === null ? activeBounds.width : naturalWidth * fit * zoom;
  const imageHeight = fit === null ? activeBounds.height : naturalHeight * fit * zoom;
  const imageLeft = activeBounds.left + (activeBounds.width - imageWidth) / 2;
  const imageTop = activeBounds.top + (activeBounds.height - imageHeight) / 2;
  const localX = clientX - imageLeft;
  const localY = clientY - imageTop;
  if (localX < 0 || localY < 0 || localX > imageWidth || localY > imageHeight) return null;
  const sourceX = localX / imageWidth * naturalWidth;
  const sourceY = localY / imageHeight * naturalHeight;
  return {
    x_ratio: Math.max(0, Math.min(1, sourceX / Math.max(1, naturalWidth - 1))),
    y_ratio: Math.max(0, Math.min(1, sourceY / Math.max(1, naturalHeight - 1))),
  };
}

async function refreshScreenMonitors({ monitors: suppliedMonitors = null, preferredMonitorId = null } = {}) {
  const generation = state.profileGeneration;
  const baseUrl = state.pcBaseUrl;
  screenMonitorSelect.disabled = true;
  setScreenStatus("Monitör listesi alınıyor…");
  try {
    let monitors = suppliedMonitors;
    if (monitors === null) {
      const response = await fetchWithTimeout(apiUrl("/api/monitors", baseUrl), {
        headers: authHeaders(),
        cache: "no-store",
      }, SCREEN_API_TIMEOUT_MS);
      if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return false;
      if (response.status === 401) {
        removeDeviceToken(baseUrl);
        showPairing("Cihaz yetkisi geçersiz. Yeniden eşleştirin.");
        return false;
      }
      if (!response.ok) throw new Error(await readError(response, "Monitör listesi alınamadı."));
      monitors = await response.json();
    }
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return false;
    if (!Array.isArray(monitors)) throw new Error("Sunucudan geçersiz monitör listesi geldi.");
    state.screenMonitors = monitors;
    screenMonitorSelect.replaceChildren();
    for (const monitor of monitors) {
      const option = document.createElement("option");
      option.value = String(monitor.id);
      const displayRole = monitor.is_primary ? "Ana Ekran" : "Yan Ekran";
      option.textContent = `Monitör ${monitor.id} (${displayRole}) · ${monitor.width}×${monitor.height}`;
      screenMonitorSelect.append(option);
    }
    if (!monitors.length) {
      const option = document.createElement("option");
      option.value = "";
      option.textContent = "Monitör bulunamadı";
      screenMonitorSelect.append(option);
      setScreenStatus("Windows tarafından etkin monitör bulunamadı.");
      await refreshVirtualDisplayStatus();
      return false;
    }
    const preferred = monitors.find((monitor) => monitor.id === preferredMonitorId);
    const selectedExists = monitors.some((monitor) => monitor.id === state.selectedMonitorId);
    const selected = preferred || (selectedExists
      ? monitors.find((monitor) => monitor.id === state.selectedMonitorId)
      : monitors.find((monitor) => monitor.is_primary) || monitors[0]);
    state.selectedMonitorId = selected.id;
    screenMonitorSelect.value = String(selected.id);
    writeScreenPreference(SCREEN_MONITOR_KEY, String(selected.id));
    screenMonitorSelect.disabled = false;
    await refreshVirtualDisplayStatus();
    return true;
  } catch (error) {
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return false;
    setScreenStatus(error.message || "Monitör listesi alınamadı.");
    showToast(error.message || "Monitör listesi alınamadı.", "warning");
    return false;
  }
}

async function waitForScreenReady(timeoutMs = 5000) {
  const deadline = performance.now() + timeoutMs;
  while (performance.now() < deadline) {
    if (state.screenReady) return;
    if (!state.screenSocket && !state.screenStarting) {
      throw new Error("Ana ekranda canlı yayın başlatılamadı; 3. ekran kapatılmadı.");
    }
    await new Promise((resolve) => window.setTimeout(resolve, 50));
  }
  throw new Error("Ana ekran yayını zamanında hazır olmadı; 3. ekran kapatılmadı.");
}

async function switchScreenMonitor(monitorId, waitUntilReady = false) {
  const monitor = state.screenMonitors.find((item) => item.id === monitorId);
  if (!monitor) throw new Error("Ana monitör bulunamadı; 3. ekran kapatılmadı.");
  state.selectedMonitorId = monitor.id;
  screenMonitorSelect.value = String(monitor.id);
  writeScreenPreference(SCREEN_MONITOR_KEY, String(monitor.id));
  resetScreenZoom();
  stopScreenStream();
  const shouldResume = state.appActive
    && isLiveTabActive()
    && document.visibilityState === "visible";
  if (!shouldResume) return;
  await startScreenStream();
  if (waitUntilReady) await waitForScreenReady();
}

function stopScreenStream() {
  window.clearTimeout(state.screenConnectTimer);
  state.screenConnectTimer = null;
  state.screenGeneration += 1;
  state.screenStarting = false;
  state.screenReady = false;
  state.screenPendingFrameId = null;
  state.screenFrameWidth = 0;
  state.screenFrameHeight = 0;
  state.screenFrameCount = 0;
  state.screenFpsWindowStart = 0;
  screenFps.textContent = "— FPS";
  screenLatency.textContent = "— ms";
  const socket = state.screenSocket;
  state.screenSocket = null;
  setNativeScreenAwake(false);
  if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
    socket.close(1000, "Live screen left or backgrounded");
  }
  if (state.screenObjectUrl) URL.revokeObjectURL(state.screenObjectUrl);
  state.screenObjectUrl = null;
  screenImage.onload = null;
  screenImage.onerror = null;
  screenImage.removeAttribute("src");
  screenImage.hidden = true;
  screenCanvas.hidden = true;
  screenCanvas.width = 0;
  screenCanvas.height = 0;
  screenPlaceholder.hidden = false;
  setScreenStatus("Yayın kapalı");
}

function screenConnectionIsCurrent(socket, generation) {
  return state.screenSocket === socket && generation === state.screenGeneration;
}

async function recoverFromUnavailableMonitor(socket, generation) {
  if (!screenConnectionIsCurrent(socket, generation)) return;
  showToast("Seçilen monitör artık etkin değil; etkin ekrana geçiliyor.", "info");
  stopScreenStream();
  state.screenMonitors = [];
  if (!(await refreshScreenMonitors())) return;
  if (!state.appActive || !isLiveTabActive() || document.visibilityState !== "visible") return;
  void startScreenStream();
}

function updateRenderedFps() {
  const now = performance.now();
  state.screenFrameCount += 1;
  const elapsed = now - state.screenFpsWindowStart;
  if (elapsed >= 1000) {
    screenFps.textContent = `${Math.round(state.screenFrameCount * 1000 / elapsed)} FPS`;
    state.screenFrameCount = 0;
    state.screenFpsWindowStart = now;
  }
}

function renderScreenImageFallback(frame, socket, generation) {
  return new Promise((resolve, reject) => {
    const nextUrl = URL.createObjectURL(frame);
    const previousUrl = state.screenObjectUrl;
    state.screenObjectUrl = nextUrl;
    screenCanvas.hidden = true;
    screenImage.hidden = false;
    screenImage.onload = () => {
      screenImage.onload = null;
      screenImage.onerror = null;
      if (previousUrl) URL.revokeObjectURL(previousUrl);
      if (!screenConnectionIsCurrent(socket, generation)) {
        URL.revokeObjectURL(nextUrl);
        resolve(false);
        return;
      }
      state.screenFrameWidth = screenImage.naturalWidth;
      state.screenFrameHeight = screenImage.naturalHeight;
      applyScreenTransform();
      resolve(true);
    };
    screenImage.onerror = () => {
      screenImage.onload = null;
      screenImage.onerror = null;
      URL.revokeObjectURL(nextUrl);
      if (state.screenObjectUrl === nextUrl) state.screenObjectUrl = null;
      reject(new Error("Ekran karesi görüntülenemedi."));
    };
    screenImage.src = nextUrl;
  });
}

async function renderScreenFrame(frame, socket, generation) {
  const frameId = state.screenPendingFrameId;
  if (!Number.isSafeInteger(frameId)) {
    setScreenStatus("Kare numarası alınamadı; yayın yeniden başlatılmalı.");
    socket.close(4000, "Missing screen frame id");
    return;
  }
  try {
    let drawn = false;
    if (state.screenRenderer === "canvas") {
      let bitmap = null;
      try { bitmap = await createImageBitmap(frame); } catch { state.screenRenderer = "image"; }
      if (bitmap && screenConnectionIsCurrent(socket, generation)) {
        const frameWidth = bitmap.width;
        const frameHeight = bitmap.height;
        const context = state.screenCanvasContext;
        if (context) {
          try {
            if (screenCanvas.width !== frameWidth || screenCanvas.height !== frameHeight) {
              screenCanvas.width = frameWidth;
              screenCanvas.height = frameHeight;
            }
            context.drawImage(bitmap, 0, 0);
          } finally {
            bitmap.close();
          }
          state.screenFrameWidth = frameWidth;
          state.screenFrameHeight = frameHeight;
          if (state.screenObjectUrl) URL.revokeObjectURL(state.screenObjectUrl);
          state.screenObjectUrl = null;
          screenCanvas.hidden = false;
          screenImage.hidden = true;
          screenImage.onload = null;
          screenImage.onerror = null;
          screenImage.removeAttribute("src");
          applyScreenTransform();
          drawn = true;
        } else {
          bitmap.close();
          state.screenRenderer = "image";
        }
      } else if (bitmap) {
        bitmap.close();
        return;
      }
    }
    if (!drawn) drawn = await renderScreenImageFallback(frame, socket, generation);
    if (!drawn || !screenConnectionIsCurrent(socket, generation)) return;
    screenPlaceholder.hidden = true;
    state.screenPendingFrameId = null;
    updateRenderedFps();
    socket.send(JSON.stringify({ type: "ack", frame_id: frameId }));
  } catch (error) {
    if (screenConnectionIsCurrent(socket, generation)) {
      setScreenStatus(error.message || "Ekran karesi çizilemedi; yayın ACK bekliyor.");
    }
  }
}

function setNativeScreenAwake(enabled) {
  if (!state.nativeMode || !window.PcDeckBridge) return;
  const keepAwake = Boolean(enabled || state.wakeLockEnabled || state.screenStarting || state.screenSocket);
  Promise.resolve(window.PcDeckBridge.setKeepScreenOn({ enabled: keepAwake })).catch(() => {});
}

async function startScreenStream() {
  if (!state.appActive || !isLiveTabActive() || document.visibilityState !== "visible") return;
  if (state.screenSocket || state.screenStarting) return;
  const generation = ++state.screenGeneration;
  state.screenStarting = true;
  setNativeScreenAwake(true);
  setScreenStatus("Ekran yayını başlatılıyor…");
  try {
    if (!state.screenMonitors.length && !(await refreshScreenMonitors())) return;
    if (generation !== state.screenGeneration || !state.appActive || !isLiveTabActive()) return;
    const monitorId = Number(screenMonitorSelect.value || state.selectedMonitorId);
    const profile = state.connectionMode === "usb" ? "local" : screenProfileSelect.value;
    const token = getDeviceToken();
    if (!token || !Number.isInteger(monitorId)) throw new Error("Ekran yayını için geçerli cihaz veya monitör bulunamadı.");
    try {
      state.screenCanvasContext = screenCanvas.getContext("2d", { alpha: false, desynchronized: true });
    } catch {
      state.screenCanvasContext = screenCanvas.getContext("2d");
    }
    state.screenRenderer = typeof createImageBitmap === "function" && state.screenCanvasContext
      ? "canvas"
      : "image";
    const socket = new WebSocket(webSocketUrl("/ws/screen"), [SCREEN_PROTOCOL, `auth.${token}`]);
    state.screenSocket = socket;
    socket.binaryType = "blob";
    state.screenConnectTimer = window.setTimeout(() => {
      if (!screenConnectionIsCurrent(socket, generation) || socket.readyState !== WebSocket.CONNECTING) return;
      state.screenConnectTimer = null;
      state.screenSocket = null;
      state.screenStarting = false;
      state.screenReady = false;
      screenPlaceholder.hidden = false;
      setNativeScreenAwake(false);
      socket.close(4001, "Screen connection timed out");
      setScreenStatus("Ekran yayını bağlantısı zaman aşımına uğradı. Yeniden deneyin.");
    }, WEBSOCKET_CONNECT_TIMEOUT_MS);
    socket.addEventListener("open", () => {
      if (!screenConnectionIsCurrent(socket, generation)) return;
      window.clearTimeout(state.screenConnectTimer);
      state.screenConnectTimer = null;
      socket.send(JSON.stringify({
        type: "start",
        monitor_id: monitorId,
        profile,
        show_cursor: state.screenCursorEnabled,
      }));
    });
    socket.addEventListener("message", (event) => {
      if (!screenConnectionIsCurrent(socket, generation)) return;
      if (typeof event.data === "string") {
        let message;
        try { message = JSON.parse(event.data); } catch { return; }
        if (message.type === "screen_ready") {
          state.screenReady = true;
          state.screenStarting = false;
          state.screenFrameCount = 0;
          state.screenFpsWindowStart = performance.now();
          screenLatency.textContent = "— ms";
          setScreenStatus(`Canlı · ${message.monitor.width}×${message.monitor.height} · ${message.profile}`);
        } else if (message.type === "screen_frame") {
          if (!Number.isSafeInteger(message.frame_id) || message.frame_id < 1) {
            socket.close(4000, "Invalid screen frame id");
            return;
          }
          state.screenPendingFrameId = message.frame_id;
        } else if (message.type === "screen_metrics") {
          if (Number.isSafeInteger(message.frame_id) && Number.isFinite(message.latency_ms)) {
            screenLatency.textContent = `${Math.max(0, Math.round(message.latency_ms))} ms`;
          }
        } else if (message.type === "screen_error") {
          if (message.code === "monitor_unavailable") {
            void recoverFromUnavailableMonitor(socket, generation);
          } else {
            setScreenStatus(message.message || "Ekran yayını hatası.");
          }
        }
        return;
      }
      const frame = event.data instanceof Blob ? event.data : new Blob([event.data], { type: "image/jpeg" });
      void renderScreenFrame(frame, socket, generation);
    });
    socket.addEventListener("close", () => {
      if (state.screenSocket !== socket) return;
      window.clearTimeout(state.screenConnectTimer);
      state.screenConnectTimer = null;
      state.screenSocket = null;
      state.screenStarting = false;
      setNativeScreenAwake(false);
      state.screenReady = false;
      state.screenPendingFrameId = null;
      state.screenFrameWidth = 0;
      state.screenFrameHeight = 0;
      screenPlaceholder.hidden = false;
      if (state.screenObjectUrl) URL.revokeObjectURL(state.screenObjectUrl);
      state.screenObjectUrl = null;
      screenImage.onload = null;
      screenImage.onerror = null;
      screenImage.removeAttribute("src");
      screenImage.hidden = true;
      screenCanvas.hidden = true;
      screenCanvas.width = 0;
      screenCanvas.height = 0;
      screenFps.textContent = "— FPS";
      screenLatency.textContent = "— ms";
      if (state.appActive && isLiveTabActive() && document.visibilityState === "visible") {
        setScreenStatus("Ekran yayını kesildi. Yenile simgesine dokunarak tekrar deneyin.");
      }
    });
    socket.addEventListener("error", () => {
      if (state.screenSocket === socket) setScreenStatus("Ekran yayını bağlantısı kurulamadı.");
    });
  } catch (error) {
    if (generation === state.screenGeneration) {
      state.screenStarting = false;
      setScreenStatus(error.message || "Ekran yayını başlatılamadı.");
      showToast(error.message || "Ekran yayını başlatılamadı.", "warning");
    }
  } finally {
    if (generation === state.screenGeneration && !state.screenSocket) {
      state.screenStarting = false;
      setNativeScreenAwake(false);
    }
  }
}

function sendScreenClick(clientX, clientY, button) {
  if (!state.screenControlEnabled || !state.screenReady) return false;
  const ratio = screenPointToRatio(clientX, clientY);
  if (!ratio) {
    showToast("Siyah boşluk alanı tıklanamaz.", "info");
    return false;
  }
  return sendControlCommand({
    type: "screen_click",
    monitor_id: state.selectedMonitorId,
    ...ratio,
    button,
  }, button === "right" ? "Ekrana sağ tık gönderildi." : "Ekrana tık gönderildi.");
}

function clearHeartbeat() {
  window.clearInterval(state.heartbeatTimer);
  state.heartbeatTimer = null;
  state.pendingPings.clear();
}

function stopSocket() {
  window.clearInterval(state.heartbeatTimer);
  window.clearTimeout(state.reconnectTimer);
  window.clearTimeout(state.stableTimer);
  window.clearTimeout(state.socketConnectTimer);
  state.heartbeatTimer = null;
  state.reconnectTimer = null;
  state.stableTimer = null;
  state.socketConnectTimer = null;
  state.pendingPings.clear();
  const socket = state.socket;
  state.socket = null;
  if (socket && (socket.readyState === WebSocket.OPEN || socket.readyState === WebSocket.CONNECTING)) {
    socket.close(1000, "Session ended");
  }
}

function sendPing(socket) {
  if (socket.readyState !== WebSocket.OPEN) return;
  const id = `${Date.now()}-${++state.pingSequence}`;
  state.pendingPings.set(id, performance.now());
  socket.send(JSON.stringify({ type: "ping", id }));
  if (state.pendingPings.size > 4) state.pendingPings.delete(state.pendingPings.keys().next().value);
}

function scheduleReconnect() {
  if (!state.appActive || state.reconnectTimer !== null) return;
  const exponent = Math.min(state.reconnectAttempts, 5);
  const baseDelay = Math.min(30_000, 1_000 * (2 ** exponent));
  const delay = Math.round(baseDelay * (0.85 + Math.random() * 0.3));
  state.reconnectAttempts += 1;
  setConnectionAttemptPending(true);
  state.reconnectTimer = window.setTimeout(() => {
    state.reconnectTimer = null;
    connectSocket();
  }, delay);
}

function connectSocket() {
  if (!state.appActive || state.socket) return;
  const token = getDeviceToken();
  if (!token) {
    showPairing("Bu cihazın yetkisi bulunamadı. Yeniden eşleştirin.");
    return;
  }
  const generation = state.profileGeneration;
  let opened = false;
  setConnectionAttemptPending(true);
  setConnectionStatus("reconnecting");
  latencyValue.textContent = "— ms";
  const address = webSocketUrl("/ws/control");
  let socket;
  try {
    socket = new WebSocket(address, [CONTROL_PROTOCOL, `auth.${token}`]);
  } catch {
    setConnectionStatus("disconnected");
    showConnectionPicker(connectionFailureMessage(), state.connectionMode, {
      autoResume: true,
      showAlternateProfile: true,
    });
    return;
  }
  state.socket = socket;
  state.socketConnectTimer = window.setTimeout(() => {
    if (state.socket !== socket || socket.readyState !== WebSocket.CONNECTING) return;
    state.socketConnectTimer = null;
    state.socket = null;
    socket.close(4001, "Control connection timed out");
    if (generation === state.profileGeneration && state.appActive) {
      showConnectionPicker(connectionFailureMessage(), state.connectionMode, {
        autoResume: true,
        showAlternateProfile: true,
      });
    }
  }, WEBSOCKET_CONNECT_TIMEOUT_MS);
  socket.addEventListener("open", () => {
    if (state.socket !== socket || generation !== state.profileGeneration) {
      socket.close(1000, "Profile changed");
      return;
    }
    opened = true;
    window.clearTimeout(state.socketConnectTimer);
    state.socketConnectTimer = null;
    setConnectionAttemptPending(false);
    state.inputOfflineNotified = false;
    state.remoteKeyboardDraft = "";
    if (keyboardInput.value) syncKeyboardDraft();
    setConnectionStatus("connected");
    sendPing(socket);
    state.heartbeatTimer = window.setInterval(() => sendPing(socket), 3000);
    desktopTools.start();
    window.clearTimeout(state.stableTimer);
    state.stableTimer = window.setTimeout(() => { state.reconnectAttempts = 0; }, 10_000);
  });
  socket.addEventListener("message", (event) => {
    if (state.socket !== socket) return;
    let message;
    try { message = JSON.parse(event.data); } catch { return; }
    if (message.type === "pong") {
      const sentAt = state.pendingPings.get(String(message.id));
      if (sentAt === undefined) return;
      state.pendingPings.delete(String(message.id));
      latencyValue.textContent = `${Math.round(performance.now() - sentAt)} ms`;
    } else if (message.type === "timer_state") {
      applyTimerState(message);
    } else if (message.type === "command_result") {
      handleCommandResult(message);
    } else if (message.type === "system_error") {
      showToast(message.message || "Windows sistem işlemi tamamlanamadı.", "warning");
    }
  });
  socket.addEventListener("close", async () => {
    if (state.socket !== socket) return;
    window.clearTimeout(state.socketConnectTimer);
    state.socketConnectTimer = null;
    state.socket = null;
    resetInputUiAfterDisconnect();
    clearHeartbeat();
    window.clearTimeout(state.stableTimer);
    state.stableTimer = null;
    latencyValue.textContent = "— ms";
    if (!state.appActive || generation !== state.profileGeneration) return;
    setConnectionStatus("disconnected");
    setConnectionAttemptPending(true);
    if (!opened) {
      showConnectionPicker(connectionFailureMessage(), state.connectionMode, {
        autoResume: true,
        showAlternateProfile: true,
      });
      return;
    }
    const currentToken = getDeviceToken();
    if (!currentToken) {
      showPairing("Bu cihazın yetkisi bulunamadı. Yeniden eşleştirin.");
      return;
    }
    const valid = await validateToken(currentToken, state.pcBaseUrl);
    if (!state.appActive || generation !== state.profileGeneration || state.socket) return;
    if (valid === false) {
      removeDeviceToken();
      showPairing("Cihaz yetkisi kaldırılmış. Devam etmek için yeniden eşleştirin.");
      return;
    }
    if (valid === null) {
      showConnectionPicker(connectionFailureMessage(), state.connectionMode, {
        autoResume: true,
        showAlternateProfile: true,
      });
      return;
    }
    scheduleReconnect();
  });
  socket.addEventListener("error", () => {});
}

function vibrateTap(duration = 10) {
  if (typeof navigator.vibrate === "function") navigator.vibrate(duration);
}

function setDeckStatus(message, kind = "") {
  deckStatus.textContent = message;
  deckStatus.dataset.kind = kind;
}

function renderDeck() {
  renderDeckPages();
  document.querySelector("#deck-edit-hint").hidden = !state.deckEditing;
  document.querySelector("#deck-empty").hidden = !state.deckLoaded || state.deckButtons.length > 0;
  deckGrid.style.setProperty("--deck-rows", String(Math.max(1, Math.ceil(state.deckButtons.length / 5))));
  deckGrid.replaceChildren();
  for (const button of state.deckButtons) {
    const key = document.createElement("button");
    key.type = "button";
    key.className = "deck-key";
    key.classList.toggle("has-custom-icon", Boolean(button.icon_image));
    key.dataset.buttonId = button.id;
    key.dataset.icon = button.icon;
    key.style.setProperty("--key-color", /^#[0-9a-f]{6}$/i.test(button.color) ? button.color : "#69758f");
    key.setAttribute("aria-label", state.deckEditing ? `${button.name} tuşunu düzenle veya sürükle` : button.name);
    key.title = state.deckEditing ? `${button.name} — düzenle veya sürükle` : button.name;
    key.innerHTML = `<span class="deck-key-logo">${iconMarkup(button.icon)}</span>`;
    if (button.icon_image) {
      const image = document.createElement("img");
      image.src = button.icon_image;
      image.alt = "";
      image.draggable = false;
      key.querySelector(".deck-key-logo").replaceChildren(image);
    }
    const label = document.createElement("span");
    label.className = "deck-key-label";
    label.textContent = button.name;
    key.append(label);
    key.disabled = state.deckSaving || !state.deckLoaded;
    deckGrid.append(key);
  }
  deckGrid.classList.toggle("is-editing", state.deckEditing);
  deckGrid.setAttribute("aria-busy", String(state.deckSaving));
  deckEditToggle.disabled = state.deckSaving || !state.deckLoaded;
  deckAddOpen.disabled = state.deckSaving || !state.deckLoaded || state.deckButtons.length >= 15;
  document.querySelector("#deck-export").disabled = state.deckSaving || state.deckExporting || !state.deckLoaded;
  document.querySelector("#deck-import").disabled = state.deckSaving || (!state.deckLoaded && !state.deckLoadFailed);
  document.querySelector("#deck-reload").hidden = !state.deckLoadFailed;
  deckEditToggle.setAttribute("aria-pressed", String(state.deckEditing));
  deckEditToggle.setAttribute("aria-label", state.deckEditing ? "Deck düzenleme modunu kapat" : "Deck düzenleme modunu aç");
  deckEditToggle.title = state.deckEditing ? "Düzenlemeyi bitir" : "Düzenle";
}

async function loadDeckConfig() {
  if (!getDeviceToken()) return;
  const generation = state.profileGeneration;
  const baseUrl = state.pcBaseUrl;
  state.deckLoaded = false;
  state.deckLoadFailed = false;
  renderDeck();
  setDeckStatus("Tuşlar yükleniyor");
  deckGrid.setAttribute("aria-busy", "true");
  try {
    const response = await fetchWithTimeout(apiUrl("/api/deck?pages=true", baseUrl), { headers: authHeaders(), cache: "no-store" });
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    if (!response.ok) throw new Error(await readError(response, "Deck ayarları yüklenemedi."));
    const config = await response.json();
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    applyDeckPages(config);
    state.deckLoaded = true;
    renderDeck();
    setDeckStatus(`${state.deckButtons.length} tuş hazır`);
  } catch (error) {
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    state.deckLoaded = false;
    state.deckLoadFailed = true;
    renderDeck();
    setDeckStatus("Yükleme başarısız", "error");
    showToast(error.message || "Deck ayarları yüklenemedi.", "warning");
  } finally {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) deckGrid.setAttribute("aria-busy", "false");
  }
}

async function saveDeckButtons(buttons, successMessage, allowRecovery = false, replacementPages = null) {
  if ((!state.deckLoaded && !(allowRecovery && state.deckLoadFailed)) || state.deckSaving) return false;
  const generation = state.profileGeneration;
  const baseUrl = state.pcBaseUrl;
  const pages = replacementPages || (state.deckPages?.length
    ? state.deckPages.map((page) => page.id === state.activeDeckPage ? { ...page, buttons } : page)
    : null);
  state.deckSaving = true;
  renderDeck();
  setDeckStatus("Kaydediliyor…");
  try {
    const response = await fetchWithTimeout(apiUrl("/api/deck", baseUrl), {
      method: "PUT",
      headers: authHeaders(true),
      body: JSON.stringify({ buttons, ...(pages ? { pages } : {}) }),
      cache: "no-store",
    });
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return false;
    if (!response.ok) throw new Error(await readError(response, "Deck ayarları kaydedilemedi."));
    const config = await response.json();
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return false;
    if (Array.isArray(config.pages)) applyDeckPages(config);
    else state.deckButtons = config.buttons;
    state.deckLoaded = true;
    state.deckLoadFailed = false;
    renderDeck();
    setDeckStatus(`${state.deckButtons.length} tuş hazır`, "success");
    showToast(successMessage, "success");
    return true;
  } catch (error) {
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return false;
    setDeckStatus("Kaydedilemedi", "error");
    showToast(error.message || "Deck ayarları kaydedilemedi.", "warning");
    return false;
  } finally {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) {
      state.deckSaving = false;
      renderDeck();
    }
  }
}

function setDeckEditMode(enabled) {
  cancelDeckDrag();
  state.deckEditing = enabled;
  document.querySelector(".deck-case").classList.toggle("is-editing", enabled);
  renderDeck();
  if (enabled) showToast("Düzenleme açık: sıralamak için sürükleyin, ikon için tuşa dokunun.");
}

function openDialog(dialog) {
  if (typeof dialog.showModal === "function") dialog.showModal();
  else dialog.setAttribute("open", "");
}

function closeDialog(dialog) {
  if (typeof dialog.close === "function" && dialog.open) dialog.close();
  else dialog.removeAttribute("open");
}

function setEditorMessage(message = "", kind = "") {
  appEditorMessage.textContent = message;
  appEditorMessage.dataset.kind = kind;
}

function renderTemplates() {
  templateGrid.replaceChildren();
  for (const template of TEMPLATES) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "template-button";
    button.dataset.templateId = template.id;
    button.style.setProperty("--key-color", template.color);
    button.innerHTML = `<span class="template-icon">${iconMarkup(template.icon)}</span><span>${template.name}</span>`;
    button.disabled = state.deckButtons.length >= 15 || state.deckSaving;
    templateGrid.append(button);
  }
}

function openEditor(buttonToEdit = null) {
  if (!buttonToEdit?.id) buttonToEdit = null;
  if (!state.deckLoaded) return;
  if (!buttonToEdit && state.deckButtons.length >= 15) {
    showToast("Deck en fazla 15 tuş içerebilir.", "warning");
    return;
  }
  renderTemplates();
  appEditorForm.reset();
  document.querySelector("#editor-heading").textContent = buttonToEdit ? "Çoklu aksiyonu düzenle" : "Yeni buton ekle";
  appEditor.querySelector(".template-section").hidden = Boolean(buttonToEdit);
  newButtonIconContext = { image: buttonToEdit?.icon_image || null, editingId: buttonToEdit?.id || null, loading: false, generation: state.profileGeneration, baseUrl: state.pcBaseUrl, pageId: state.activeDeckPage };
  multiActionDraft = buttonToEdit?.action.type === "multi" ? buttonToEdit.action.steps.map((step) => ({ ...step })) : [];
  document.querySelector("#app-action-mode").value = buttonToEdit ? "multi" : "single";
  if (buttonToEdit) {
    document.querySelector("#app-name").value = buttonToEdit.name;
    document.querySelector("#app-color").value = buttonToEdit.color;
    const iconSelect = document.querySelector("#app-icon");
    if (![...iconSelect.options].some((option) => option.value === buttonToEdit.icon)) iconSelect.add(new Option(buttonToEdit.icon, buttonToEdit.icon));
    iconSelect.value = buttonToEdit.icon;
  }
  updateActionMode();
  renderMultiActionSteps();
  renderIconPicker(document.querySelector("#app-icon-preview"), newButtonIconContext.image, document.querySelector("#app-icon").value);
  document.querySelector("#app-icon-file").value = "";
  document.querySelector("#app-icon-message").textContent = "PNG, WebP veya JPG · 4 MB · 16 MP";
  setEditorMessage();
  openDialog(appEditor);
}

function uniqueId(name) {
  const base = name.toLowerCase().normalize("NFKD").replace(/[\u0300-\u036f]/g, "")
    .replace(/[^a-z0-9]+/g, "-").replace(/^-|-$/g, "").slice(0, 40) || "custom-app";
  let candidate = base;
  let suffix = 2;
  while ((state.deckPages?.length ? state.deckPages.flatMap((page) => page.buttons) : state.deckButtons).some((button) => button.id === candidate)) {
    const ending = `-${suffix++}`;
    candidate = `${base.slice(0, 40 - ending.length)}${ending}`;
  }
  return candidate;
}

async function addDeckButton(button) {
  if (state.deckSaving) return;
  if (!isNewButtonContextCurrent(newButtonIconContext)) return;
  if (newButtonIconContext.loading) { setEditorMessage("İkonun hazırlanmasını bekleyin.", "error"); return; }
  if (newButtonIconContext.image) button = { ...button, icon_image: newButtonIconContext.image };
  if (state.deckButtons.length >= 15) {
    showToast("Deck en fazla 15 tuş içerebilir.", "warning");
    return;
  }
  if (state.deckButtons.some((item) => item.id === button.id)) {
    setEditorMessage("Bu şablon zaten Deck'te bulunuyor.", "error");
    return;
  }
  if (state.deckPages?.some((page) => page.id !== state.activeDeckPage && page.buttons.some((item) => item.id === button.id))) {
    button = { ...button, id: uniqueId(button.id) };
  }
  const saved = await saveDeckButtons([...state.deckButtons, button], `${button.name} Deck'e eklendi.`);
  if (saved) closeDialog(appEditor);
}

function deckPagePreferenceKey() {
  return `pc-kontrol-deck-page:${state.pcBaseUrl}`;
}

function applyDeckPages(config) {
  const pages = config.version === 2 ? config.pages : [{ id: "general", name: "Genel", buttons: config.buttons }];
  if (!Array.isArray(pages) || !pages.length || pages.some((page) => !Array.isArray(page.buttons))) throw new Error("Deck sayfa yanıtı geçersiz.");
  const preferred = state.deckPages.length ? state.activeDeckPage : readScreenPreference(deckPagePreferenceKey());
  state.deckPages = pages;
  const page = pages.find((item) => item.id === preferred) || pages[0];
  state.activeDeckPage = page.id;
  state.deckButtons = page.buttons;
}

function selectDeckPage(pageId, automatic = false) {
  if (state.deckSaving || !state.deckLoaded) return;
  const page = state.deckPages.find((item) => item.id === pageId);
  if (!page) return;
  if (!automatic) desktopTools.manualPageSelected();
  cancelDeckDrag();
  closeDialog(deckIconEditor);
  closeDialog(appEditor);
  deckIconContext = null;
  newButtonIconContext = null;
  state.activeDeckPage = page.id;
  state.deckButtons = page.buttons;
  writeScreenPreference(deckPagePreferenceKey(), page.id);
  renderDeck();
  setDeckStatus(`${page.name} · ${page.buttons.length}/15 tuş`);
}

function renderDeckPages() {
  const tabs = document.querySelector("#deck-pages");
  tabs.replaceChildren();
  for (const page of state.deckPages) {
    const button = document.createElement("button");
    button.type = "button";
    button.className = "deck-page-tab";
    button.textContent = page.name;
    button.dataset.pageId = page.id;
    button.setAttribute("aria-pressed", String(page.id === state.activeDeckPage));
    button.disabled = state.deckSaving || !state.deckLoaded;
    tabs.append(button);
  }
  document.querySelector("#deck-page-add").disabled = !state.deckLoaded || state.deckSaving || state.deckPages.length >= 8;
  document.querySelector("#deck-page-rename").disabled = !state.deckLoaded || state.deckSaving;
  document.querySelector("#deck-page-delete").disabled = !state.deckLoaded || state.deckSaving || state.deckPages.length <= 1;
}

document.querySelector("#deck-pages").addEventListener("click", (event) => {
  const button = event.target.closest("[data-page-id]");
  if (button) selectDeckPage(button.dataset.pageId);
});
let deckPageEditorContext = null;
function openDeckPageEditor(rename = false) {
  if (!state.deckLoaded || state.deckSaving || (!rename && state.deckPages.length >= 8)) return;
  const page = rename ? state.deckPages.find((item) => item.id === state.activeDeckPage) : null;
  deckPageEditorContext = { pageId: page?.id || null, generation: state.profileGeneration, baseUrl: state.pcBaseUrl };
  document.querySelector("#deck-page-heading").textContent = rename ? "Sayfayı adlandır" : "Yeni sayfa";
  document.querySelector("#deck-page-name").value = page?.name || "";
  document.querySelector("#deck-page-message").textContent = "";
  openDialog(document.querySelector("#deck-page-editor"));
}
document.querySelector("#deck-page-add").addEventListener("click", () => openDeckPageEditor());
document.querySelector("#deck-page-rename").addEventListener("click", () => openDeckPageEditor(true));
document.querySelector("#deck-page-close").addEventListener("click", () => closeDialog(document.querySelector("#deck-page-editor")));
document.querySelector("#deck-page-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  const context = deckPageEditorContext;
  if (!context || context.generation !== state.profileGeneration || context.baseUrl !== state.pcBaseUrl || state.deckSaving) return;
  const name = document.querySelector("#deck-page-name").value.trim();
  if (!name || name.length > 24) { document.querySelector("#deck-page-message").textContent = "Sayfa adı 1–24 karakter olmalı."; return; }
  const id = context.pageId || `page-${Date.now().toString(36)}-${Math.random().toString(36).slice(2, 7)}`;
  const pages = context.pageId ? state.deckPages.map((page) => page.id === id ? { ...page, name } : page)
    : [...state.deckPages, { id, name, buttons: [] }];
  const saved = await saveDeckButtons(state.deckButtons, "Sayfa kaydedildi.", false, pages);
  if (saved && context === deckPageEditorContext) {
    closeDialog(document.querySelector("#deck-page-editor"));
    selectDeckPage(id);
  }
});
document.querySelector("#deck-page-delete").addEventListener("click", async () => {
  if (!state.deckLoaded || state.deckSaving || state.deckPages.length <= 1) return;
  const current = state.deckPages.find((page) => page.id === state.activeDeckPage);
  if (!window.confirm(`${current.name} sayfası ve içindeki ${current.buttons.length} tuş silinsin mi?`)) return;
  const pages = state.deckPages.filter((page) => page.id !== current.id);
  if (await saveDeckButtons(pages[0].buttons, "Sayfa silindi.", false, pages)) selectDeckPage(pages[0].id);
});

let newButtonIconContext = null;
let multiActionDraft = [];
const deckIconEditor = document.querySelector("#deck-icon-editor");
const deckIconPreview = document.querySelector("#deck-icon-preview");
const deckIconFile = document.querySelector("#deck-icon-file");
const deckIconMessage = document.querySelector("#deck-icon-message");
let deckIconContext = null;
let deckDrag = null;
let deckSuppressClickUntil = 0;

function reorderDeckButtons(buttons, sourceId, targetId) {
  const from = buttons.findIndex((button) => button.id === sourceId);
  const to = buttons.findIndex((button) => button.id === targetId);
  if (from < 0 || to < 0 || from === to) return buttons;
  const reordered = [...buttons];
  const [button] = reordered.splice(from, 1);
  reordered.splice(to, 0, button);
  return reordered;
}

function cancelDeckDrag() {
  const drag = deckDrag;
  deckDrag = null;
  deckGrid.querySelectorAll(".is-dragging, .is-drop-target").forEach((key) => {
    key.classList.remove("is-dragging", "is-drop-target");
  });
  if (drag?.key.hasPointerCapture(drag.pointerId)) drag.key.releasePointerCapture(drag.pointerId);
}

deckGrid.addEventListener("pointerdown", (event) => {
  if (!state.deckEditing || !state.deckLoaded || state.deckSaving || !event.isPrimary || event.button !== 0) return;
  const key = event.target.closest(".deck-key");
  if (!key) return;
  cancelDeckDrag();
  deckDrag = {
    key, pointerId: event.pointerId, sourceId: key.dataset.buttonId,
    targetId: key.dataset.buttonId, x: event.clientX, y: event.clientY, moved: false,
    generation: state.profileGeneration,
  };
  key.setPointerCapture(event.pointerId);
});
deckGrid.addEventListener("pointermove", (event) => {
  const drag = deckDrag;
  if (!drag || drag.pointerId !== event.pointerId) return;
  if (drag.generation !== state.profileGeneration || !state.deckEditing) { cancelDeckDrag(); return; }
  if (Math.hypot(event.clientX - drag.x, event.clientY - drag.y) > 8) drag.moved = true;
  if (!drag.moved) return;
  event.preventDefault();
  drag.key.classList.add("is-dragging");
  const target = document.elementFromPoint(event.clientX, event.clientY)?.closest(".deck-key");
  deckGrid.querySelectorAll(".is-drop-target").forEach((key) => key.classList.remove("is-drop-target"));
  drag.targetId = target && deckGrid.contains(target) ? target.dataset.buttonId : null;
  if (drag.targetId) target.classList.add("is-drop-target");
});
deckGrid.addEventListener("pointerup", (event) => {
  const drag = deckDrag;
  if (!drag || drag.pointerId !== event.pointerId) return;
  cancelDeckDrag();
  if (!drag.moved) return;
  event.preventDefault();
  deckSuppressClickUntil = performance.now() + 500;
  if (drag.generation !== state.profileGeneration || !state.deckEditing) return;
  const reordered = reorderDeckButtons(state.deckButtons, drag.sourceId, drag.targetId);
  if (reordered !== state.deckButtons) void saveDeckButtons(reordered, "Tuş sıralaması kaydedildi.");
});
deckGrid.addEventListener("pointercancel", cancelDeckDrag);
deckGrid.addEventListener("lostpointercapture", cancelDeckDrag);
deckGrid.addEventListener("dragstart", (event) => event.preventDefault());
deckGrid.addEventListener("contextmenu", (event) => { if (state.deckEditing) event.preventDefault(); });

function isDeckIconContextCurrent(context) {
  return context && context === deckIconContext && context.generation === state.profileGeneration
    && context.baseUrl === state.pcBaseUrl && context.pageId === state.activeDeckPage && state.deckLoaded && !state.deckSaving;
}

function renderIconPicker(preview, imageSource, defaultIcon) {
  preview.innerHTML = iconMarkup(defaultIcon);
  if (imageSource) {
    const image = document.createElement("img");
    image.src = imageSource;
    image.alt = "Seçilen ikon";
    preview.replaceChildren(image);
  }
}

function renderDeckIconPreview() {
  renderIconPicker(deckIconPreview, deckIconContext.image, deckIconContext.icon);
}

function isNewButtonContextCurrent(context) {
  return context && context === newButtonIconContext && context.generation === state.profileGeneration
    && context.baseUrl === state.pcBaseUrl && context.pageId === state.activeDeckPage && state.deckLoaded && !state.deckSaving;
}

function openDeckIconEditor(button) {
  deckIconContext = {
    id: button.id, icon: button.icon, image: button.icon_image || null,
    generation: state.profileGeneration, baseUrl: state.pcBaseUrl, pageId: state.activeDeckPage, loading: false,
  };
  document.querySelector("#deck-icon-heading").textContent = `${button.name} · Düzenle`;
  deckIconFile.value = "";
  deckIconMessage.textContent = "";
  document.querySelector("#deck-action-edit").hidden = button.action.type !== "multi";
  renderDeckIconPreview();
  openDialog(deckIconEditor);
}

async function resizeDeckIcon(file) {
  if (!file || file.size > 4 * 1024 * 1024 || !["image/png", "image/webp", "image/jpeg"].includes(file.type)
      || (file.name && !/\.(png|webp|jpe?g)$/i.test(file.name))) {
    throw new Error("En fazla 4 MB PNG, WebP veya JPG seçin.");
  }
  const url = URL.createObjectURL(file);
  try {
    const image = new Image();
    image.src = url;
    await image.decode();
    if (!image.naturalWidth || !image.naturalHeight || image.naturalWidth * image.naturalHeight > 16_000_000) {
      throw new Error("İkon çözünürlüğü en fazla 16 megapiksel olmalı.");
    }
    const canvas = document.createElement("canvas");
    canvas.width = canvas.height = 128;
    const context = canvas.getContext("2d");
    if (!context) throw new Error("Bu cihazda ikon dönüştürülemedi.");
    const scale = Math.min(128 / image.naturalWidth, 128 / image.naturalHeight, 1);
    const width = image.naturalWidth * scale;
    const height = image.naturalHeight * scale;
    context.drawImage(image, (128 - width) / 2, (128 - height) / 2, width, height);
    const result = canvas.toDataURL("image/png");
    if (result.length > 65558) throw new Error("İkon çok ayrıntılı; daha basit bir PNG seçin (48 KiB sınırı).");
    return result;
  } finally {
    URL.revokeObjectURL(url);
  }
}

function bindDeckIconPicker(options) {
  const { fileInput, preview, resetButton, getContext, isCurrent, message, defaultIcon } = options;
  fileInput.addEventListener("change", async () => {
    const context = getContext();
    if (!isCurrent(context) || !fileInput.files[0]) return;
    const revision = (context.revision || 0) + 1;
    context.revision = revision;
    context.loading = true;
    message("İkon hazırlanıyor…");
    try {
      const image = await resizeDeckIcon(fileInput.files[0]);
      if (!isCurrent(context) || context.revision !== revision) return;
      context.image = image;
      renderIconPicker(preview, image, defaultIcon());
      message("Önizleme hazır. Tuşla birlikte bilgisayara kaydedilecek.");
    } catch (error) {
      if (isCurrent(context) && context.revision === revision) message(error.message || "Resim okunamadı.");
    } finally {
      if (context.revision === revision) context.loading = false;
    }
  });
  resetButton.addEventListener("click", () => {
    const context = getContext();
    if (!isCurrent(context)) return;
    context.revision = (context.revision || 0) + 1;
    context.loading = false;
    context.image = null;
    fileInput.value = "";
    renderIconPicker(preview, null, defaultIcon());
    message("Varsayılan ikon seçildi. Kalıcı olması için kaydedin.");
  });
}

bindDeckIconPicker({
  fileInput: deckIconFile, preview: deckIconPreview,
  resetButton: document.querySelector("#deck-icon-reset"),
  getContext: () => deckIconContext, isCurrent: isDeckIconContextCurrent,
  message: (text) => { deckIconMessage.textContent = text; }, defaultIcon: () => deckIconContext.icon,
});
bindDeckIconPicker({
  fileInput: document.querySelector("#app-icon-file"), preview: document.querySelector("#app-icon-preview"),
  resetButton: document.querySelector("#app-icon-reset"),
  getContext: () => newButtonIconContext, isCurrent: isNewButtonContextCurrent,
  message: (text) => { document.querySelector("#app-icon-message").textContent = text; },
  defaultIcon: () => document.querySelector("#app-icon").value,
});
document.querySelector("#app-icon").addEventListener("change", () => {
  if (newButtonIconContext) renderIconPicker(document.querySelector("#app-icon-preview"), newButtonIconContext.image, document.querySelector("#app-icon").value);
});
document.querySelector("#deck-icon-close").addEventListener("click", () => closeDialog(deckIconEditor));
deckIconEditor.addEventListener("close", () => { deckIconContext = null; });
appEditor.addEventListener("close", () => { newButtonIconContext = null; });
document.querySelector("#deck-icon-save").addEventListener("click", async () => {
  const context = deckIconContext;
  if (!isDeckIconContextCurrent(context) || context.loading) return;
  const buttons = state.deckButtons.map((button) => {
    if (button.id !== context.id) return button;
    const updated = { ...button };
    delete updated.icon_image;
    if (context.image) updated.icon_image = context.image;
    return updated;
  });
  if (await saveDeckButtons(buttons, "İkon kaydedildi.") && context === deckIconContext) closeDialog(deckIconEditor);
});
document.querySelector("#deck-action-edit").addEventListener("click", () => {
  if (!isDeckIconContextCurrent(deckIconContext)) return;
  const button = state.deckButtons.find((item) => item.id === deckIconContext.id);
  closeDialog(deckIconEditor);
  if (button) openEditor(button);
});
document.querySelector("#deck-button-delete").addEventListener("click", async () => {
  const context = deckIconContext;
  if (!isDeckIconContextCurrent(context) || !window.confirm("Bu tuş Deck'ten silinsin mi?")) return;
  if (await saveDeckButtons(state.deckButtons.filter((button) => button.id !== context.id), "Tuş silindi.") && context === deckIconContext) {
    closeDialog(deckIconEditor);
  }
});
for (const [selector, offset] of [["#deck-move-before", -1], ["#deck-move-after", 1]]) {
  document.querySelector(selector).addEventListener("click", async () => {
    const context = deckIconContext;
    if (!isDeckIconContextCurrent(context)) return;
    const index = state.deckButtons.findIndex((button) => button.id === context.id);
    const target = state.deckButtons[index + offset];
    if (!target) return;
    if (await saveDeckButtons(reorderDeckButtons(state.deckButtons, context.id, target.id), "Tuş taşındı.") && context === deckIconContext) {
      closeDialog(deckIconEditor);
    }
  });
}

function parseDeckImport(raw) {
  if (raw.length > 1_500_000) throw new Error("Profil dosyası en fazla 1,5 MB olmalı.");
  const config = JSON.parse(raw);
  if (!config || config.version !== 1 || !Array.isArray(config.buttons) || config.buttons.length > 15) {
    throw new Error("Geçerli bir sürüm 1 Deck profili seçin (en fazla 15 tuş).");
  }
  return config.buttons;
}

function parseDeckProfile(raw) {
  if (raw.length > 9_000_000) throw new Error("Profil en fazla 9 MB olmalı.");
  const config = JSON.parse(raw);
  if (config?.version === 1) return [{ id: "general", name: "Genel", buttons: parseDeckImport(raw) }];
  if (config?.version !== 2 || !Array.isArray(config.pages) || !config.pages.length || config.pages.length > 8) {
    throw new Error("Geçerli bir Deck profili seçin (en fazla 8 sayfa).");
  }
  if (config.pages.some((page) => !page || typeof page.id !== "string" || typeof page.name !== "string" || !Array.isArray(page.buttons) || page.buttons.length > 15)) {
    throw new Error("Profil sayfaları geçersiz.");
  }
  return config.pages;
}

const MULTI_ACTIONS = [
  ["app.discord", "Discord"], ["app.steam", "Steam"], ["app.spotify", "Spotify"],
  ["app.obs", "OBS Studio"], ["app.vscode", "VS Code"], ["app.calculator", "Hesap Makinesi"],
  ["app.notepad", "Not Defteri"], ["app.explorer", "Dosya Gezgini"],
  ["web.youtube", "YouTube"], ["web.twitch", "Twitch"],
  ["media.play_pause", "Oynat / duraklat"], ["media.next", "Sonraki parça"],
  ["media.previous", "Önceki parça"], ["media.mute", "Sessize al / aç"],
  ["media.volume_up", "Sesi artır"], ["media.volume_down", "Sesi azalt"],
];

function updateActionMode() {
  const multi = document.querySelector("#app-action-mode").value === "multi";
  document.querySelector("#multi-action-editor").hidden = !multi;
  document.querySelector("#app-single-action").hidden = multi;
  document.querySelector("#app-target").required = !multi;
  document.querySelector("#app-target").disabled = multi;
  const select = document.querySelector("#multi-action-builtin");
  select.replaceChildren();
  for (const [id, label] of MULTI_ACTIONS) select.add(new Option(label, id));
  syncMultiActionTypeControls();
}

function buildMultiActionStep(type, value) {
  if (type === "delay") {
    if (!/^\d{1,4}$/.test(value) || Number(value) > 2000) throw new Error("Bekleme 0–2000 ms olmalı.");
    return { type: "delay", ms: Number(value) };
  }
  if (type === "builtin") {
    if (!MULTI_ACTIONS.some(([id]) => id === value)) throw new Error("Hazır eylem geçersiz.");
    return { type, action: value };
  }
  if (type === "url" && /^https?:\/\//i.test(value)) return { type, url: value };
  if (type === "executable" && /\.exe$/i.test(value)) return { type, path: value };
  throw new Error("Geçerli HTTP/HTTPS adresi veya mutlak .exe yolu girin.");
}

function renderMultiActionSteps() {
  const list = document.querySelector("#multi-action-steps");
  list.replaceChildren();
  multiActionDraft.forEach((step, index) => {
    const row = document.createElement("li");
    const label = document.createElement("span");
    label.textContent = step.type === "delay" ? `${step.ms} ms bekle`
      : step.type === "builtin" ? MULTI_ACTIONS.find(([id]) => id === step.action)?.[1] || step.action
        : step.url || step.path;
    row.append(label);
    for (const [action, text] of [["up", "↑"], ["down", "↓"], ["remove", "×"]]) {
      const button = document.createElement("button");
      button.type = "button";
      button.textContent = text;
      button.className = "step-tool";
      button.dataset.stepIndex = String(index);
      button.dataset.stepAction = action;
      button.setAttribute("aria-label", `${index + 1}. adım: ${action === "up" ? "yukarı taşı" : action === "down" ? "aşağı taşı" : "sil"}`);
      button.disabled = (action === "up" && index === 0) || (action === "down" && index === multiActionDraft.length - 1);
      row.append(button);
    }
    list.append(row);
  });
  document.querySelector("#multi-action-add").disabled = multiActionDraft.length >= 8;
}

document.querySelector("#app-action-mode").addEventListener("change", updateActionMode);
function syncMultiActionTypeControls() {
  const type = document.querySelector("#multi-action-type").value;
  const builtin = type === "builtin";
  document.querySelector("#multi-action-builtin").hidden = !builtin;
  document.querySelector('label[for="multi-action-builtin"]').hidden = !builtin;
  document.querySelector("#multi-action-value").hidden = builtin;
  document.querySelector("#multi-action-value-label").hidden = builtin;
  document.querySelector("#multi-action-value").value = "";
  document.querySelector("#multi-action-value").inputMode = type === "delay" ? "numeric" : "text";
  document.querySelector("#multi-action-value-label").textContent = type === "delay" ? "Bekleme (0–2000 ms)" : "HTTPS adresi veya .exe yolu";
}
document.querySelector("#multi-action-type").addEventListener("change", syncMultiActionTypeControls);
document.querySelector("#multi-action-add").addEventListener("click", () => {
  if (multiActionDraft.length >= 8) return;
  try {
    const type = document.querySelector("#multi-action-type").value;
    const value = document.querySelector(type === "builtin" ? "#multi-action-builtin" : "#multi-action-value").value.trim();
    const step = buildMultiActionStep(type, value);
    const totalDelay = [...multiActionDraft, step].reduce((total, item) => total + (item.ms || 0), 0);
    if (totalDelay > 5000) throw new Error("Toplam bekleme en fazla 5000 ms olabilir.");
    multiActionDraft.push(step);
    renderMultiActionSteps();
    setEditorMessage();
  } catch (error) { setEditorMessage(error.message, "error"); }
});
document.querySelector("#multi-action-steps").addEventListener("click", (event) => {
  const button = event.target.closest("[data-step-index]");
  if (!button) return;
  const index = Number(button.dataset.stepIndex);
  if (!Number.isInteger(index) || index < 0 || index >= multiActionDraft.length) return;
  if (button.dataset.stepAction === "remove") multiActionDraft.splice(index, 1);
  else {
    const target = index + (button.dataset.stepAction === "up" ? -1 : 1);
    if (target < 0 || target >= multiActionDraft.length) return;
    [multiActionDraft[index], multiActionDraft[target]] = [multiActionDraft[target], multiActionDraft[index]];
  }
  renderMultiActionSteps();
});

document.querySelector("#deck-reload").addEventListener("click", () => void loadDeckConfig());
document.querySelector("#deck-export").addEventListener("click", async () => {
  if (!state.deckLoaded || state.deckSaving || state.deckExporting) return;
  const content = JSON.stringify({ version: 2, pages: state.deckPages }, null, 2);
  state.deckExporting = true;
  document.querySelector("#deck-export").disabled = true;
  try {
    if (isNativeApp() && window.PcDeckBridge?.saveDeckProfile) {
      const result = await window.PcDeckBridge.saveDeckProfile({ content });
      if (result.saved) showToast("Deck profili dosyaya kaydedildi.", "success");
      return;
    }
    const file = new File([content], "pc-deck-profile.json", { type: "application/json" });
    if (navigator.canShare?.({ files: [file] })) {
      await navigator.share({ files: [file], title: "Deck profili" });
      return;
    }
    const url = URL.createObjectURL(file);
    const link = document.createElement("a");
    link.href = url;
    link.download = file.name;
    document.body.append(link);
    link.click();
    link.remove();
    window.setTimeout(() => URL.revokeObjectURL(url), 10000);
  } catch (error) {
    if (error.name !== "AbortError") showToast(error.message || "Profil dışa aktarılamadı.", "warning");
  } finally {
    state.deckExporting = false;
    document.querySelector("#deck-export").disabled = state.deckSaving || !state.deckLoaded;
  }
});
document.querySelector("#deck-import").addEventListener("change", async (event) => {
  const file = event.target.files[0];
  event.target.value = "";
  if (!file || (!state.deckLoaded && !state.deckLoadFailed) || state.deckSaving) return;
  const generation = state.profileGeneration;
  const baseUrl = state.pcBaseUrl;
  try {
    if (file.size > 9_000_000) throw new Error("Profil dosyası en fazla 9 MB olmalı.");
    const pages = parseDeckProfile(await file.text());
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl || state.deckSaving) return;
    const count = pages.reduce((total, page) => total + page.buttons.length, 0);
    if (!window.confirm(`${pages.length} sayfa / ${count} tuş içe aktarılacak ve mevcut Deck değiştirilecek. Dosyadaki uygulama yollarına ve bağlantılara güveniyor musunuz?`)) return;
    if (await saveDeckButtons(pages[0].buttons, "Deck profili içe aktarıldı.", true, pages)) selectDeckPage(pages[0].id);
  } catch (error) {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) showToast(error.message || "Profil okunamadı.", "warning");
  }
});

document.addEventListener("click", async (event) => {
  if (!(event.target instanceof Node) || !deckGrid.contains(event.target)) return;
  const key = event.target instanceof Element ? event.target.closest(".deck-key[data-button-id]") : null;
  if (!key || state.deckSaving) return;
  if (performance.now() < deckSuppressClickUntil) return;
  const button = state.deckButtons.find((item) => item.id === key.dataset.buttonId);
  if (!button) return;
  if (state.deckEditing) {
    openDeckIconEditor(button);
    return;
  }
  sendControlCommand({ type: "deck_action", button_id: button.id }, `${button.name} komutu PC'ye gönderildi.`);
});

deckEditToggle.addEventListener("click", () => setDeckEditMode(!state.deckEditing));
deckAddOpen.addEventListener("click", openEditor);
deckFullscreenToggle.addEventListener("click", () => {
  if (state.deckEditing) setDeckEditMode(false);
  void enterLandscapeFullscreen(deckPanel, "deck");
});
deckFullscreenExit.addEventListener("click", () => void exitLandscapeFullscreen());
document.querySelector("#media-fullscreen-toggle").addEventListener("click", () => {
  void enterLandscapeFullscreen(document.querySelector("#panel-media"), "media");
});
document.querySelector("#media-fullscreen-exit").addEventListener("click", () => void exitLandscapeFullscreen());
templateGrid.addEventListener("click", (event) => {
  const button = event.target instanceof Element ? event.target.closest("[data-template-id]") : null;
  if (!button) return;
  const template = TEMPLATES.find((item) => item.id === button.dataset.templateId);
  if (template) void addDeckButton({ ...template, action: { ...template.action } });
});
appEditorForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const name = document.querySelector("#app-name").value.trim();
  const target = document.querySelector("#app-target").value.trim();
  const color = document.querySelector("#app-color").value;
  const icon = document.querySelector("#app-icon").value;
  let action;
  if (document.querySelector("#app-action-mode").value === "multi") {
    if (multiActionDraft.length < 2) { setEditorMessage("En az iki adım ekleyin.", "error"); return; }
    action = { type: "multi", steps: multiActionDraft.map((step) => ({ ...step })) };
  } else if (/^https?:\/\//i.test(target)) {
    action = { type: "url", url: target };
  } else if (/\.exe$/i.test(target)) {
    action = { type: "executable", path: target };
  } else {
    setEditorMessage("Mutlak .exe yolu veya http/https adresi girin.", "error");
    return;
  }
  const customButton = { id: uniqueId(name), name, icon, color, action };
  if (newButtonIconContext?.editingId) {
    if (!isNewButtonContextCurrent(newButtonIconContext) || newButtonIconContext.loading) return;
    customButton.id = newButtonIconContext.editingId;
    if (newButtonIconContext.image) customButton.icon_image = newButtonIconContext.image;
    const saved = await saveDeckButtons(state.deckButtons.map((button) => button.id === customButton.id ? customButton : button), "Çoklu aksiyon güncellendi.");
    if (saved) closeDialog(appEditor);
    return;
  }
  await addDeckButton(customButton);
  if (state.deckButtons.some((item) => item.id === customButton.id)) appEditorForm.reset();
});

document.querySelector("#power-open").addEventListener("click", () => openDialog(powerSheet));
document.querySelector("#power-close").addEventListener("click", () => closeDialog(powerSheet));
document.querySelector("#editor-close").addEventListener("click", () => closeDialog(appEditor));
powerSheet.addEventListener("click", (event) => { if (event.target === powerSheet) closeDialog(powerSheet); });
appEditor.addEventListener("click", (event) => { if (event.target === appEditor) closeDialog(appEditor); });

document.querySelector("#timer-card").addEventListener("click", (event) => {
  const button = event.target instanceof Element ? event.target.closest("[data-minutes]") : null;
  if (button) startTimer(Number(button.dataset.minutes));
});

function setTimerActionMessage(message) {
  timerActionMessage.textContent = message;
}

function sendControlCommand(command, successMessage) {
  const socket = state.socket;
  if (!socket || socket.readyState !== WebSocket.OPEN) {
    setTimerActionMessage("Bilgisayar bağlantısı yok. Yeniden bağlanınca tekrar deneyin.");
    showToast("Bilgisayara bağlı değilsiniz.", "warning");
    return false;
  }
  const requestId = `${Date.now()}-${++state.commandSequence}`;
  state.pendingCommands.set(requestId, { successMessage });
  try {
    socket.send(JSON.stringify({ ...command, request_id: requestId }));
    vibrateTap();
    return true;
  } catch {
    state.pendingCommands.delete(requestId);
    showToast("Komut gönderilemedi. Bağlantıyı kontrol edin.", "warning");
    return false;
  }
}

function handleCommandResult(message) {
  const request = typeof message.request_id === "string" ? state.pendingCommands.get(message.request_id) : null;
  if (typeof message.request_id === "string") state.pendingCommands.delete(message.request_id);
  if (message.ok) {
    if (request?.successMessage) showToast(request.successMessage, "success");
    return;
  }
  const errorMessage = typeof message.message === "string" ? message.message : "Komut çalıştırılamadı.";
  setTimerActionMessage(errorMessage);
  showToast(errorMessage, "warning");
}

function sendInputEvent(message) {
  const socket = state.socket;
  if (!socket || socket.readyState !== WebSocket.OPEN) {
    if (!state.inputOfflineNotified) {
      showToast("Giriş kontrolü için bilgisayar bağlantısını bekleyin.", "warning");
      state.inputOfflineNotified = true;
    }
    return false;
  }
  try {
    socket.send(JSON.stringify(message));
    if (message.type === "mouse_button" && message.action === "click") vibrateTap(10);
    return true;
  } catch {
    if (!state.inputOfflineNotified) {
      showToast("Giriş olayı gönderilemedi. Bağlantıyı kontrol edin.", "warning");
      state.inputOfflineNotified = true;
    }
    return false;
  }
}

function stopLiveKeyboardKeyRepeat() {
  window.clearTimeout(liveKeyRepeatTimer);
  liveKeyRepeatTimer = null;
  liveKeyRepeatButton = null;
}

function clearLiveKeyboardKeyRepeat() {
  stopLiveKeyboardKeyRepeat();
  liveKeyRepeatPointerId = null;
  liveKeyRepeatClickButton = null;
}

function scheduleLiveKeyboardKeyRepeat(delay) {
  liveKeyRepeatTimer = window.setTimeout(() => {
    const button = liveKeyRepeatButton;
    if (!button) return;
    if (!sendLiveKeyboardKey(button.dataset.liveKey)) {
      stopLiveKeyboardKeyRepeat();
      return;
    }
    scheduleLiveKeyboardKeyRepeat(LIVE_KEY_REPEAT_INTERVAL_MS);
  }, delay);
}

function startLiveKeyboardKeyRepeat(button, pointerId) {
  clearLiveKeyboardKeyRepeat();
  const key = button.dataset.liveKey;
  if (!LIVE_KEY_REPEAT_KEYS.has(key)) return;
  liveKeyRepeatPointerId = pointerId;
  liveKeyRepeatClickButton = button;
  if (!sendLiveKeyboardKey(key)) return;
  liveKeyRepeatButton = button;
  scheduleLiveKeyboardKeyRepeat(LIVE_KEY_REPEAT_DELAY_MS);
}

function finishLiveKeyboardKeyRepeat(event, cancelled = false) {
  if (liveKeyRepeatPointerId === null || liveKeyRepeatPointerId !== event.pointerId) return;
  const button = liveKeyRepeatClickButton;
  stopLiveKeyboardKeyRepeat();
  liveKeyRepeatPointerId = null;
  if (cancelled || (button && !button.contains(event.target))) liveKeyRepeatClickButton = null;
}

function setLiveKeyboardOpen(open) {
  const shouldOpen = Boolean(open);
  state.liveKeyboardOpen = shouldOpen;
  if (!shouldOpen) {
    clearLiveKeyboardKeyRepeat();
    if (document.activeElement === liveKeyboardInput) liveKeyboardInput.blur();
  }
  liveKeyboard.hidden = !shouldOpen;
  for (const toggle of [screenKeyboardToggle, screenFullscreenKeyboardToggle]) {
    toggle.setAttribute("aria-expanded", String(shouldOpen));
    toggle.setAttribute("aria-label", shouldOpen ? "Klavye kapat" : "Klavye aç");
    toggle.title = shouldOpen ? "Klavye panelini kapat" : "Klavye";
  }
  refreshScreenGeometry();
}

function sendLiveKeyboardText(sendEnter = false) {
  const text = liveKeyboardInput.value;
  if (!text && !sendEnter) return false;
  if (text && !sendInputEvent({ type: "key_text", text })) return false;
  liveKeyboardInput.value = "";
  if (sendEnter && !sendInputEvent({ type: "key_special", key: "enter" })) return false;
  return true;
}

function sendLiveKeyboardKey(key) {
  if (liveKeyboardInput.value && !sendLiveKeyboardText()) return false;
  return sendInputEvent({ type: "key_special", key });
}

function sendPointerMove(dx, dy) {
  const scaledX = dx * state.sensitivity + state.moveRemainderX;
  const scaledY = dy * state.sensitivity + state.moveRemainderY;
  const relativeX = Math.trunc(scaledX);
  const relativeY = Math.trunc(scaledY);
  state.moveRemainderX = scaledX - relativeX;
  state.moveRemainderY = scaledY - relativeY;
  if (relativeX || relativeY) {
    sendInputEvent({ type: "mouse_move", dx: relativeX, dy: relativeY });
  }
}

function touchCenter() {
  const points = [...state.touchPoints.values()];
  if (!points.length) return null;
  return {
    x: points.reduce((sum, point) => sum + point.x, 0) / points.length,
    y: points.reduce((sum, point) => sum + point.y, 0) / points.length,
  };
}

function sendTouchScroll(dx, dy) {
  state.scrollRemainderX -= dx * 3;
  state.scrollRemainderY -= dy * 3;
  const wheelX = Math.trunc(state.scrollRemainderX / 120) * 120;
  const wheelY = Math.trunc(state.scrollRemainderY / 120) * 120;
  state.scrollRemainderX -= wheelX;
  state.scrollRemainderY -= wheelY;
  if (wheelX || wheelY) {
    if (state.gesture?.type === "two") state.gesture.moved = true;
    sendInputEvent({ type: "mouse_scroll", dx: wheelX, dy: wheelY });
  }
}

function touchpadPointerDown(event) {
  if (event.pointerType === "mouse" && event.button !== 0) return;
  event.preventDefault();
  try { touchSurface.setPointerCapture(event.pointerId); } catch {}
  state.touchPoints.set(event.pointerId, { x: event.clientX, y: event.clientY });
  if (state.touchPoints.size === 1) {
    const now = performance.now();
    const isDoubleTap = !state.dragLocked && state.lastTapAt > 0 && now - state.lastTapAt < 320;
    state.gesture = {
      type: "single",
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      lastX: event.clientX,
      lastY: event.clientY,
      moved: false,
      doubleTap: isDoubleTap,
      dragActive: isDoubleTap,
    };
    if (isDoubleTap) {
      state.lastTapAt = 0;
      sendInputEvent({ type: "mouse_button", button: "left", action: "down" });
    }
  } else if (state.touchPoints.size === 2) {
    if (state.gesture?.type === "single" && state.gesture.dragActive) {
      sendInputEvent({ type: "mouse_button", button: "left", action: "up" });
    }
    const center = touchCenter();
    state.gesture = {
      type: "two",
      lastX: center.x,
      lastY: center.y,
      travelDistance: 0,
      moved: false,
      cancelled: false,
    };
    state.lastTapAt = 0;
    state.scrollRemainderX = 0;
    state.scrollRemainderY = 0;
  } else {
    state.gesture = { type: "ignored" };
  }
}

function touchpadPointerMove(event) {
  const point = state.touchPoints.get(event.pointerId);
  if (!point) return;
  const dx = event.clientX - point.x;
  const dy = event.clientY - point.y;
  point.x = event.clientX;
  point.y = event.clientY;
  const gesture = state.gesture;
  if (gesture?.type === "single" && gesture.pointerId === event.pointerId) {
    if (Math.hypot(event.clientX - gesture.startX, event.clientY - gesture.startY) > 7) {
      gesture.moved = true;
    }
    gesture.lastX = event.clientX;
    gesture.lastY = event.clientY;
    if (dx || dy) sendPointerMove(dx, dy);
    return;
  }
  if (gesture?.type === "two" && state.touchPoints.size >= 2) {
    const center = touchCenter();
    const scrollX = center.x - gesture.lastX;
    const scrollY = center.y - gesture.lastY;
    gesture.lastX = center.x;
    gesture.lastY = center.y;
    gesture.travelDistance += Math.hypot(scrollX, scrollY);
    if (gesture.travelDistance > 6) gesture.moved = true;
    if (scrollX || scrollY) sendTouchScroll(scrollX, scrollY);
  }
}

function touchpadPointerUp(event, cancelled = false) {
  if (!state.touchPoints.has(event.pointerId)) return;
  event.preventDefault();
  const gesture = state.gesture;
  state.touchPoints.delete(event.pointerId);
  if (gesture?.type === "single" && gesture.pointerId === event.pointerId) {
    if (gesture.dragActive && !state.dragLocked) {
      sendInputEvent({ type: "mouse_button", button: "left", action: "up" });
    } else if (!cancelled && !gesture.moved && !state.dragLocked) {
      sendInputEvent({ type: "mouse_button", button: "left", action: "click" });
      if (!gesture.doubleTap) state.lastTapAt = performance.now();
    }
    state.gesture = null;
  } else if (gesture?.type === "two") {
    if (cancelled) gesture.cancelled = true;
    if (state.touchPoints.size === 0) {
      if (!cancelled && !gesture.cancelled && !gesture.moved) {
        sendInputEvent({ type: "mouse_button", button: "right", action: "click" });
      }
      state.gesture = null;
    } else {
      const remaining = touchCenter();
      gesture.lastX = remaining.x;
      gesture.lastY = remaining.y;
    }
  } else if (state.touchPoints.size === 0) {
    state.gesture = null;
  }
}

function cancelTouchpadGesture() {
  if (state.gesture?.type === "single" && state.gesture.dragActive && !state.dragLocked) {
    sendInputEvent({ type: "mouse_button", button: "left", action: "up" });
  }
  state.touchPoints.clear();
  state.gesture = null;
  state.moveRemainderX = 0;
  state.moveRemainderY = 0;
  state.scrollRemainderX = 0;
  state.scrollRemainderY = 0;
}

function setDragLock(enabled) {
  const shouldLock = Boolean(enabled);
  if (state.dragLocked === shouldLock) return;
  state.dragLocked = shouldLock;
  dragLockButton.setAttribute("aria-pressed", String(shouldLock));
  dragLockButton.classList.toggle("is-active", shouldLock);
  if (state.gesture?.type === "single" && state.gesture.dragActive) {
    state.gesture.dragActive = false;
  }
  sendInputEvent({ type: "mouse_button", button: "left", action: shouldLock ? "down" : "up" });
}

function setKeyboardPanelOpen(open) {
  const shouldOpen = Boolean(open);
  keyboardPanel.hidden = !shouldOpen;
  keyboardToggle.setAttribute("aria-expanded", String(shouldOpen));
  if (shouldOpen) keyboardInput.focus();
  else keyboardInput.blur();
}

function syncKeyboardDraft() {
  if (state.keyboardComposing) return;
  const previous = Array.from(state.remoteKeyboardDraft);
  const next = Array.from(keyboardInput.value);
  let common = 0;
  while (common < previous.length && common < next.length && previous[common] === next[common]) common += 1;
  for (let index = common; index < previous.length; index += 1) {
    sendInputEvent({ type: "key_special", key: "backspace" });
  }
  const addedText = next.slice(common).join("");
  if (addedText) sendInputEvent({ type: "key_text", text: addedText });
  state.remoteKeyboardDraft = keyboardInput.value;
}

function resetInputUiAfterDisconnect() {
  clearLiveKeyboardKeyRepeat();
  state.inputOfflineNotified = false;
  state.keyboardComposing = false;
  state.dragLocked = false;
  dragLockButton.setAttribute("aria-pressed", "false");
  dragLockButton.classList.remove("is-active");
  state.touchPoints.clear();
  state.gesture = null;
  state.lastTapAt = 0;
  state.remoteKeyboardDraft = "";
  keyboardInput.value = "";
}

touchSurface.addEventListener("pointerdown", touchpadPointerDown);
touchSurface.addEventListener("pointermove", touchpadPointerMove);
touchSurface.addEventListener("pointerup", (event) => touchpadPointerUp(event));
touchSurface.addEventListener("pointercancel", (event) => touchpadPointerUp(event, true));
touchSurface.addEventListener("lostpointercapture", (event) => touchpadPointerUp(event, true));

document.querySelector("#touch-left-click").addEventListener("click", () => {
  sendInputEvent({ type: "mouse_button", button: "left", action: "click" });
});
document.querySelector("#touch-right-click").addEventListener("click", () => {
  sendInputEvent({ type: "mouse_button", button: "right", action: "click" });
});
dragLockButton.addEventListener("click", () => setDragLock(!state.dragLocked));
function setSensitivity(value, persist = false) {
  const nextValue = Number(value);
  const min = Number(sensitivityRange.min);
  const max = Number(sensitivityRange.max);
  if (!Number.isFinite(nextValue) || nextValue < min || nextValue > max) return;
  state.sensitivity = nextValue;
  sensitivityRange.value = String(nextValue);
  sensitivityValue.textContent = `${nextValue.toFixed(1)}×`;
  if (persist) {
    try { localStorage.setItem(SENSITIVITY_KEY, nextValue.toFixed(1)); } catch {}
  }
}
function restoreSensitivity() {
  let savedValue = null;
  try { savedValue = localStorage.getItem(SENSITIVITY_KEY); } catch {}
  setSensitivity(savedValue ?? sensitivityRange.value);
}
sensitivityRange.addEventListener("input", () => setSensitivity(sensitivityRange.value, true));
keyboardToggle.addEventListener("click", () => setKeyboardPanelOpen(keyboardPanel.hidden));
keyboardInput.addEventListener("compositionstart", () => { state.keyboardComposing = true; });
keyboardInput.addEventListener("compositionend", () => {
  state.keyboardComposing = false;
  window.setTimeout(syncKeyboardDraft, 0);
});
keyboardInput.addEventListener("input", syncKeyboardDraft);
keyboardInput.addEventListener("keydown", (event) => {
  if (event.isComposing || state.keyboardComposing) return;
  if (event.key === "Enter") {
    event.preventDefault();
    sendInputEvent({ type: "key_special", key: "enter" });
    keyboardInput.value = "";
    state.remoteKeyboardDraft = "";
  } else if (event.key === "Backspace" && keyboardInput.value.length === 0) {
    event.preventDefault();
    sendInputEvent({ type: "key_special", key: "backspace" });
  }
});
windowToolbar.addEventListener("click", (event) => {
  const button = event.target instanceof Element ? event.target.closest("[data-window-action]") : null;
  if (!button) return;
  const action = button.dataset.windowAction;
  const labels = {
    alt_tab: "Pencere değiştirildi.",
    minimize: "Etkin pencere küçültüldü.",
    maximize: "Pencere büyütüldü veya geri yüklendi.",
    close: "Etkin pencereye güvenli kapatma isteği gönderildi.",
    snap_left: "Pencere sola yaslandı.",
    snap_right: "Pencere sağa yaslandı.",
    move_monitor_next: "Pencere diğer monitöre taşındı.",
  };
  if (labels[action]) sendControlCommand({ type: "window_action", action }, labels[action]);
});

function screenPointerDown(event) {
  if (!state.screenReady || (event.pointerType === "mouse" && event.button !== 0)) return;
  event.preventDefault();
  try { screenViewport.setPointerCapture(event.pointerId); } catch {}
  state.screenPointers.set(event.pointerId, { x: event.clientX, y: event.clientY });
  if (state.screenPointers.size === 1) {
    state.screenGesture = {
      type: "single",
      pointerId: event.pointerId,
      startX: event.clientX,
      startY: event.clientY,
      lastX: event.clientX,
      lastY: event.clientY,
      startPanX: state.screenPanX,
      startPanY: state.screenPanY,
      moved: false,
      longPressFired: false,
    };
    if (state.screenControlEnabled) {
      state.screenLongPressTimer = window.setTimeout(() => {
        const gesture = state.screenGesture;
        if (gesture?.type !== "single" || gesture.pointerId !== event.pointerId || gesture.moved) return;
        gesture.longPressFired = true;
        state.screenLongPressTimer = null;
        sendScreenClick(gesture.startX, gesture.startY, "right");
      }, 600);
    }
  } else if (state.screenPointers.size === 2) {
    window.clearTimeout(state.screenLongPressTimer);
    state.screenLongPressTimer = null;
    const points = [...state.screenPointers.values()];
    const centerX = (points[0].x + points[1].x) / 2;
    const centerY = (points[0].y + points[1].y) / 2;
    state.screenGesture = {
      type: "multi",
      startDistance: Math.max(1, Math.hypot(points[1].x - points[0].x, points[1].y - points[0].y)),
      startCenterX: centerX,
      startCenterY: centerY,
      startZoom: state.screenZoom,
      startPanX: state.screenPanX,
      startPanY: state.screenPanY,
    };
  } else {
    window.clearTimeout(state.screenLongPressTimer);
    state.screenLongPressTimer = null;
    state.screenGesture = { type: "ignored" };
  }
}

function screenPointerMove(event) {
  const point = state.screenPointers.get(event.pointerId);
  if (!point) return;
  event.preventDefault();
  point.x = event.clientX;
  point.y = event.clientY;
  const gesture = state.screenGesture;
  if (gesture?.type === "single" && gesture.pointerId === event.pointerId) {
    if (Math.hypot(event.clientX - gesture.startX, event.clientY - gesture.startY) > 7) {
      gesture.moved = true;
      window.clearTimeout(state.screenLongPressTimer);
      state.screenLongPressTimer = null;
    }
    if (gesture.moved && state.screenZoom > 1) {
      state.screenPanX = gesture.startPanX + event.clientX - gesture.startX;
      state.screenPanY = gesture.startPanY + event.clientY - gesture.startY;
      applyScreenTransform();
    }
    return;
  }
  if (gesture?.type === "multi" && state.screenPointers.size >= 2) {
    const points = [...state.screenPointers.values()].slice(0, 2);
    const centerX = (points[0].x + points[1].x) / 2;
    const centerY = (points[0].y + points[1].y) / 2;
    const distance = Math.max(1, Math.hypot(points[1].x - points[0].x, points[1].y - points[0].y));
    state.screenZoom = Math.max(1, Math.min(4, gesture.startZoom * distance / gesture.startDistance));
    state.screenPanX = gesture.startPanX + centerX - gesture.startCenterX;
    state.screenPanY = gesture.startPanY + centerY - gesture.startCenterY;
    applyScreenTransform();
  }
}

function screenPointerUp(event, cancelled = false) {
  if (!state.screenPointers.has(event.pointerId)) return;
  event.preventDefault();
  const gesture = state.screenGesture;
  state.screenPointers.delete(event.pointerId);
  if (gesture?.type === "single" && gesture.pointerId === event.pointerId) {
    window.clearTimeout(state.screenLongPressTimer);
    state.screenLongPressTimer = null;
    if (!cancelled && !gesture.moved && !gesture.longPressFired && state.screenControlEnabled) {
      sendScreenClick(event.clientX, event.clientY, "left");
    }
    state.screenGesture = null;
  } else if (gesture?.type === "multi") {
    if (state.screenPointers.size === 1 && !cancelled) {
      const [pointerId, point] = [...state.screenPointers.entries()][0];
      state.screenGesture = {
        type: "single",
        pointerId,
        startX: point.x,
        startY: point.y,
        startPanX: state.screenPanX,
        startPanY: state.screenPanY,
        moved: true,
        longPressFired: true,
      };
    } else if (state.screenPointers.size === 0 || cancelled) {
      state.screenGesture = null;
      state.screenPointers.clear();
    }
  } else if (!state.screenPointers.size) {
    state.screenGesture = null;
  }
}

screenViewport.addEventListener("pointerdown", screenPointerDown);
screenViewport.addEventListener("pointermove", screenPointerMove);
screenViewport.addEventListener("pointerup", (event) => screenPointerUp(event));
screenViewport.addEventListener("pointercancel", (event) => screenPointerUp(event, true));
screenViewport.addEventListener("lostpointercapture", (event) => screenPointerUp(event, true));
screenViewport.addEventListener("contextmenu", (event) => event.preventDefault());
function toggleScreenControl() {
  setScreenControlEnabled(!state.screenControlEnabled);
  if (!state.screenFullscreenActive) {
    showToast(state.screenControlEnabled ? "Ekran kontrolü açıldı." : "Ekran yalnızca izleme modunda.");
  }
}
screenControlToggle.addEventListener("click", toggleScreenControl);
screenFullscreenControlToggle.addEventListener("click", toggleScreenControl);
screenFullscreenControlsToggle.addEventListener("click", () => {
  setScreenFullscreenControlsOpen(!state.screenFullscreenControlsOpen);
});
screenFullscreenFitToggle.addEventListener("click", toggleScreenFitMode);
screenFullscreenControls.addEventListener("pointerdown", (event) => {
  if (event.target.closest?.("button")) event.preventDefault();
});
screenFullscreenControls.addEventListener("mousedown", (event) => {
  if (event.target.closest?.("button")) event.preventDefault();
});
screenZoomReset.addEventListener("click", resetScreenZoom);
screenFullscreenZoomReset.addEventListener("click", resetScreenZoom);
screenFullscreenToggle.addEventListener("click", () => {
  if (state.landscapeFullscreenMode === "screen") void exitLandscapeFullscreen();
  else void enterLandscapeFullscreen(screenPanel, "screen");
});
screenFullscreenExit.addEventListener("click", () => void exitLandscapeFullscreen());
const toggleLiveKeyboard = () => setLiveKeyboardOpen(!state.liveKeyboardOpen);
screenKeyboardToggle.addEventListener("click", toggleLiveKeyboard);
screenFullscreenKeyboardToggle.addEventListener("click", toggleLiveKeyboard);
liveKeyboardClose.addEventListener("click", () => setLiveKeyboardOpen(false));
liveKeyboardSend.addEventListener("click", () => sendLiveKeyboardText());
liveKeyboardInput.addEventListener("keydown", (event) => {
  if (event.key !== "Enter" || event.isComposing) return;
  event.preventDefault();
  sendLiveKeyboardText(true);
});
liveKeyboardQuickkeys.addEventListener("pointerdown", (event) => {
  const button = event.target.closest?.("button[data-live-key]");
  if (!button) return;
  event.preventDefault();
  clearLiveKeyboardKeyRepeat();
  if (event.button === 0 && event.isPrimary !== false) {
    startLiveKeyboardKeyRepeat(button, event.pointerId);
  }
});
liveKeyboardQuickkeys.addEventListener("mousedown", (event) => {
  if (event.target.closest?.("button[data-live-key]")) event.preventDefault();
});
for (const button of liveKeyboardQuickkeys.querySelectorAll("button[data-live-key]")) {
  button.addEventListener("pointerleave", () => {
    if (liveKeyRepeatButton === button) stopLiveKeyboardKeyRepeat();
  });
}
window.addEventListener("pointerup", (event) => finishLiveKeyboardKeyRepeat(event));
window.addEventListener("pointercancel", (event) => finishLiveKeyboardKeyRepeat(event, true));
window.addEventListener("blur", clearLiveKeyboardKeyRepeat);
liveKeyboardQuickkeys.addEventListener("click", (event) => {
  const button = event.target.closest?.("button[data-live-key]");
  if (!button) return;
  const suppressClick = liveKeyRepeatClickButton === button;
  liveKeyRepeatClickButton = null;
  if (!suppressClick) sendLiveKeyboardKey(button.dataset.liveKey);
});
document.addEventListener("fullscreenchange", () => {
  const target = state.landscapeFullscreenTarget;
  if (!state.nativeMode && target) {
    const active = document.fullscreenElement === target;
    if (active || state.landscapeFullscreenTransition) {
      setLandscapeFullscreenActive(active);
    } else {
      void exitLandscapeFullscreen();
    }
  }
  state.screenPointers.clear();
  state.screenGesture = null;
  window.clearTimeout(state.screenLongPressTimer);
  state.screenLongPressTimer = null;
  refreshScreenGeometry();
});
window.addEventListener("resize", refreshScreenGeometry);
window.addEventListener("orientationchange", refreshScreenGeometry);
window.addEventListener("pcdeckinsetschange", refreshScreenGeometry);
window.screen?.orientation?.addEventListener?.("change", refreshScreenGeometry);
window.visualViewport?.addEventListener?.("resize", refreshScreenGeometry);
window.visualViewport?.addEventListener?.("scroll", refreshScreenGeometry);
if (typeof ResizeObserver !== "undefined") {
  new ResizeObserver(refreshScreenGeometry).observe(screenViewport);
}
screenMonitorRefresh.addEventListener("click", async () => {
  stopScreenStream();
  state.screenMonitors = [];
  void refreshVirtualDisplayStatus();
  const loaded = await refreshScreenMonitors();
  if (loaded) void startScreenStream();
});
virtualDisplayToggle.addEventListener("click", async () => {
  const status = state.virtualDisplayStatus;
  if (!status?.supported || !status.target || state.virtualDisplayBusy) return;
  const generation = state.profileGeneration;
  const baseUrl = state.pcBaseUrl;
  const enabled = !status.active;
  const shouldResumeScreen = state.appActive
    && isLiveTabActive()
    && document.visibilityState === "visible";
  let primaryMonitorId = null;
  state.virtualDisplayBusy = true;
  renderVirtualDisplayStatus(status);
  try {
    if (enabled) {
      stopScreenStream();
    } else if (isVirtualDisplayMonitorSelected()) {
      const primaryMonitor = state.screenMonitors.find((monitor) => monitor.is_primary);
      if (!primaryMonitor) throw new Error("Ana monitör bulunamadı; 3. ekran kapatılmadı.");
      primaryMonitorId = primaryMonitor.id;
      await switchScreenMonitor(primaryMonitorId, shouldResumeScreen);
    }
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;

    const response = await fetchWithTimeout(apiUrl("/api/virtual-display", baseUrl), {
      method: "POST",
      headers: {
        Authorization: `Bearer ${getDeviceToken(baseUrl) || ""}`,
        "Content-Type": "application/json",
      },
      body: JSON.stringify({ enabled }),
      cache: "no-store",
    }, SCREEN_API_TIMEOUT_MS);
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    if (response.status === 401) {
      removeDeviceToken(baseUrl);
      showPairing("Cihaz yetkisi geçersiz. Yeniden eşleştirin.");
      return;
    }
    if (!response.ok) throw new Error(await readError(response, "Sanal ekran değiştirilemedi."));
    const result = await response.json();
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    renderVirtualDisplayStatus(result);
    if (enabled && Number.isInteger(result.new_monitor_id)) {
      saveVirtualDisplayMonitorId(result.new_monitor_id);
    } else if (!enabled) {
      saveVirtualDisplayMonitorId(null);
    }
    const suppliedMonitors = Array.isArray(result.monitors) ? result.monitors : null;
    let loaded = await refreshScreenMonitors({
      monitors: suppliedMonitors,
      preferredMonitorId: enabled ? result.new_monitor_id : primaryMonitorId,
    });
    if (!loaded && suppliedMonitors) {
      state.screenMonitors = [];
      loaded = await refreshScreenMonitors({ preferredMonitorId: enabled ? result.new_monitor_id : primaryMonitorId });
    }
    if (loaded && shouldResumeScreen) void startScreenStream();
    if (enabled && !Number.isInteger(result.new_monitor_id)) {
      showToast("3. ekran açıldı ancak Windows yeni monitörü henüz listelemedi. Monitörleri yenilemeyi deneyin.", "warning");
    } else {
      showToast(result.operation_message || "Sanal ekran durumu güncellendi.", "success");
    }
  } catch (error) {
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    showToast(error.message || "Sanal ekran değiştirilemedi.", "warning");
    await refreshVirtualDisplayStatus();
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl
        && shouldResumeScreen && state.appActive && isLiveTabActive()
        && (!state.screenSocket || state.screenSocket.readyState === WebSocket.CLOSED)) {
      state.screenMonitors = [];
      if (await refreshScreenMonitors()) void startScreenStream();
    }
  } finally {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) {
      state.virtualDisplayBusy = false;
      if (state.virtualDisplayStatus) renderVirtualDisplayStatus(state.virtualDisplayStatus);
    }
  }
});
screenMonitorSelect.addEventListener("change", () => {
  const nextId = Number(screenMonitorSelect.value);
  if (!Number.isInteger(nextId) || nextId < 1) return;
  state.selectedMonitorId = nextId;
  writeScreenPreference(SCREEN_MONITOR_KEY, String(nextId));
  stopScreenStream();
  void startScreenStream();
});
screenProfileSelect.addEventListener("change", () => {
  if (state.connectionMode === "usb") screenProfileSelect.value = "local";
  writeScreenPreference(screenProfilePreferenceKey(), screenProfileSelect.value);
  if (state.connectionMode === "local") writeScreenPreference(SCREEN_PROFILE_KEY, screenProfileSelect.value);
  updateScreenQualityToggle();
  stopScreenStream();
  void startScreenStream();
});
screenQualityToggle.addEventListener("click", () => {
  screenProfileSelect.value = screenProfileSelect.value === "remote" ? "local" : "remote";
  screenProfileSelect.dispatchEvent(new Event("change"));
});
screenCursorToggle.addEventListener("click", () => {
  setScreenCursorEnabled(!state.screenCursorEnabled, true);
  stopScreenStream();
  void startScreenStream();
});
screenSideModeToggle.addEventListener("click", () => {
  setScreenControlEnabled(false);
  void enterLandscapeFullscreen(screenPanel, "screen");
});

function applyTimerState(message) {
  const incomingVersion = message.state_version;
  if (!Number.isSafeInteger(incomingVersion) || incomingVersion < state.timerStateVersion) return;
  if (!Number.isSafeInteger(message.server_time)) return;
  const isActive = typeof message.timer_id === "string"
    && (message.mode === "normal" || message.mode === "forced")
    && Number.isSafeInteger(message.target_timestamp);
  const isInactive = message.timer_id === null && message.mode === null && message.target_timestamp === null;
  if (!isActive && !isInactive) return;
  state.timerStateVersion = incomingVersion;
  state.serverOffsetMs = message.server_time - Date.now();
  state.timerId = isActive ? message.timer_id : null;
  state.timerMode = isActive ? message.mode : null;
  state.timerTargetTimestamp = isActive ? message.target_timestamp : null;
  timerPill.hidden = !isActive || !state.appActive;
  appShell.classList.toggle("has-active-timer", isActive);
  forcedWarning.hidden = state.selectedMode !== "forced" && state.timerMode !== "forced";
  if (isActive) {
    timerPillMode.textContent = state.timerMode === "forced" ? "Zorunlu" : "Normal";
    setPillCorner(state.pillCorner);
    setTimerActionMessage(`${state.timerMode === "forced" ? "Zorunlu" : "Normal"} kapatma zamanlayıcısı aktif.`);
    renderTimerCountdown();
  } else {
    timerPill.classList.remove("is-urgent");
    timerCountdown.textContent = "--:--";
    setTimerActionMessage("Aktif kapatma zamanlayıcısı yok.");
  }
}

function renderTimerCountdown() {
  if (!Number.isSafeInteger(state.timerTargetTimestamp)) return;
  const remainingMs = Math.max(0, state.timerTargetTimestamp - (Date.now() + state.serverOffsetMs));
  const totalSeconds = Math.ceil(remainingMs / 1000);
  const minutes = Math.floor(totalSeconds / 60);
  const seconds = totalSeconds % 60;
  timerCountdown.textContent = `${String(minutes).padStart(2, "0")}:${String(seconds).padStart(2, "0")}`;
  timerPill.classList.toggle("is-urgent", remainingMs < 60_000);
}

function setPillCorner(corner, persist = false) {
  const corners = new Set(["top-left", "top-right", "bottom-left", "bottom-right"]);
  if (!corners.has(corner)) return;
  if (!document.querySelector("#panel-touchpad").hidden && corner.startsWith("top-")) {
    corner = `bottom-${corner.endsWith("left") ? "left" : "right"}`;
  }
  state.pillCorner = corner;
  timerPill.dataset.corner = corner;
  timerPill.style.left = "";
  timerPill.style.top = "";
  timerPill.style.right = "";
  timerPill.style.bottom = "";
  if (persist) {
    try { localStorage.setItem("pc-kontrol-timer-pill-corner", corner); } catch {}
  }
}

function restorePillCorner() {
  try {
    const corner = localStorage.getItem("pc-kontrol-timer-pill-corner");
    if (corner) setPillCorner(corner);
  } catch { setPillCorner("bottom-right"); }
}

function startTimer(minutes) {
  if (!Number.isInteger(minutes) || minutes < 1 || minutes > 1440) {
    setTimerActionMessage("Süre 1 ile 1440 dakika arasında olmalı.");
    return;
  }
  setTimerActionMessage("Zamanlayıcı kuruluyor…");
  sendControlCommand({ type: "timer_start", mode: state.selectedMode, minutes }, `${state.selectedMode === "forced" ? "Zorunlu" : "Normal"} kapatma zamanlayıcısı kuruldu.`);
}

function selectTimerMode(mode) {
  if (mode !== "normal" && mode !== "forced") return;
  state.selectedMode = mode;
  for (const button of document.querySelectorAll(".mode-option")) {
    const selected = button.dataset.mode === mode;
    button.classList.toggle("is-selected", selected);
    button.setAttribute("aria-pressed", String(selected));
  }
  forcedWarning.hidden = mode !== "forced" && state.timerMode !== "forced";
  modeDescription.textContent = mode === "forced"
    ? "Kaydedilmemiş işler kaybolabilir; iptal diğer sayaçları da durdurur."
    : "Açık belgelerde Windows kapanışı bekletebilir veya uyarabilir.";
}

for (const button of document.querySelectorAll(".mode-option")) {
  button.addEventListener("click", () => selectTimerMode(button.dataset.mode));
}
document.querySelector("#start-custom-timer").addEventListener("click", () => {
  startTimer(Number(document.querySelector("#custom-minutes").value));
});
timerPill.addEventListener("click", (event) => {
  const button = event.target.closest?.("[data-timer-action]");
  if (button?.dataset.timerAction === "extend") sendControlCommand({ type: "timer_extend" }, "Zamanlayıcıya 5 dakika eklendi.");
  if (button?.dataset.timerAction === "cancel") sendControlCommand({ type: "timer_cancel" }, "Kapatma zamanlayıcısı iptal edildi.");
});

function beginShutdownHold() {
  window.clearTimeout(state.holdTimer);
  state.holdReady = false;
  holdShutdownButton.classList.add("is-holding");
  holdShutdownButton.classList.remove("is-armed");
  state.holdTimer = window.setTimeout(() => {
    state.holdReady = true;
    state.holdTimer = null;
    holdShutdownButton.classList.add("is-armed");
    vibrateTap(22);
  }, 1800);
}
function cancelShutdownHold() {
  window.clearTimeout(state.holdTimer);
  state.holdTimer = null;
  state.holdReady = false;
  holdShutdownButton.classList.remove("is-holding", "is-armed");
}
function finishShutdownHold() {
  if (!holdShutdownButton.classList.contains("is-holding")) return;
  const confirmedHold = state.holdReady;
  cancelShutdownHold();
  if (!confirmedHold) {
    setTimerActionMessage("Onay için düğmeyi 2 saniye basılı tutun.");
    return;
  }
  const confirmation = state.selectedMode === "forced"
    ? "Zorunlu kapatma şimdi başlayacak. Kaydedilmemiş çalışmalar kaybolabilir. Devam edilsin mi?"
    : "Windows normal kapatma işlemini şimdi başlatacak. Devam edilsin mi?";
  if (!window.confirm(confirmation)) {
    setTimerActionMessage("Anlık kapatma onaylanmadı.");
    return;
  }
  sendControlCommand({ type: "shutdown_now", mode: state.selectedMode }, "Anlık kapatma isteği Windows'a gönderildi.");
}
holdShutdownButton.addEventListener("pointerdown", (event) => {
  if (event.button !== 0) return;
  event.preventDefault();
  holdShutdownButton.setPointerCapture(event.pointerId);
  beginShutdownHold();
});
holdShutdownButton.addEventListener("pointerup", finishShutdownHold);
holdShutdownButton.addEventListener("pointercancel", cancelShutdownHold);
holdShutdownButton.addEventListener("keydown", (event) => {
  if ((event.key === "Enter" || event.key === " ") && !event.repeat) { event.preventDefault(); beginShutdownHold(); }
});
holdShutdownButton.addEventListener("keyup", (event) => {
  if (event.key === "Enter" || event.key === " ") { event.preventDefault(); finishShutdownHold(); }
});
holdShutdownButton.addEventListener("blur", cancelShutdownHold);

function movePillWithKeyboard(event) {
  const horizontal = state.pillCorner.endsWith("left") ? "left" : "right";
  const vertical = state.pillCorner.startsWith("top") ? "top" : "bottom";
  let nextHorizontal = horizontal;
  let nextVertical = vertical;
  if (event.key === "ArrowLeft") nextHorizontal = "left";
  else if (event.key === "ArrowRight") nextHorizontal = "right";
  else if (event.key === "ArrowUp") nextVertical = "top";
  else if (event.key === "ArrowDown") nextVertical = "bottom";
  else return;
  event.preventDefault();
  setPillCorner(`${nextVertical}-${nextHorizontal}`, true);
}
timerPillHandle.addEventListener("keydown", movePillWithKeyboard);
timerPillHandle.addEventListener("pointerdown", (event) => {
  if (event.button !== 0) return;
  event.preventDefault();
  const rect = timerPill.getBoundingClientRect();
  state.pillDrag = { pointerId: event.pointerId, offsetX: event.clientX - rect.left, offsetY: event.clientY - rect.top };
  timerPillHandle.setPointerCapture(event.pointerId);
  timerPill.classList.add("is-dragging");
  timerPill.dataset.corner = "free";
  timerPill.style.right = "auto";
  timerPill.style.bottom = "auto";
  timerPill.style.left = `${rect.left}px`;
  timerPill.style.top = `${rect.top}px`;
});
timerPillHandle.addEventListener("pointermove", (event) => {
  if (!state.pillDrag || state.pillDrag.pointerId !== event.pointerId) return;
  const rect = timerPill.getBoundingClientRect();
  const navTop = document.querySelector(".bottom-nav").getBoundingClientRect().top;
  const bottomLimit = navTop - rect.height - 8;
  let minLeft = 8;
  let maxLeft = Math.max(minLeft, window.innerWidth - rect.width - 8);
  let minTop = document.querySelector(".connection-bar").getBoundingClientRect().bottom + 8;
  let maxTop = bottomLimit;
  const touchpadPanel = document.querySelector("#panel-touchpad");
  if (!touchpadPanel.hidden) {
    const surface = touchSurface.getBoundingClientRect();
    const surfaceMinTop = surface.top + 8;
    const surfaceMaxTop = Math.min(bottomLimit, surface.bottom - rect.height - 8);
    if (surface.width >= rect.width + 16 && surfaceMaxTop >= surfaceMinTop) {
      minLeft = surface.left + 8;
      maxLeft = surface.right - rect.width - 8;
      minTop = surfaceMinTop;
      maxTop = surfaceMaxTop;
    } else {
      const toolbar = windowToolbar.getBoundingClientRect();
      if (toolbar.height > 0) maxTop = Math.min(maxTop, toolbar.top - rect.height - 8);
    }
  }
  const left = Math.min(maxLeft, Math.max(minLeft, event.clientX - state.pillDrag.offsetX));
  const top = Math.min(maxTop, Math.max(minTop, event.clientY - state.pillDrag.offsetY));
  timerPill.style.left = `${left}px`;
  timerPill.style.top = `${top}px`;
});
function finishPillDrag(event) {
  if (!state.pillDrag || state.pillDrag.pointerId !== event.pointerId) return;
  state.pillDrag = null;
  timerPill.classList.remove("is-dragging");
  const rect = timerPill.getBoundingClientRect();
  const horizontal = rect.left + rect.width / 2 < window.innerWidth / 2 ? "left" : "right";
  const onTouchpad = !document.querySelector("#panel-touchpad").hidden;
  const vertical = onTouchpad || rect.top + rect.height / 2 >= window.innerHeight / 2 ? "bottom" : "top";
  setPillCorner(`${vertical}-${horizontal}`, true);
}
timerPillHandle.addEventListener("pointerup", finishPillDrag);
timerPillHandle.addEventListener("pointercancel", finishPillDrag);

pairingForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  const code = pairingCode.value.trim();
  if (!/^\d{6}$/.test(code)) {
    setPairingMessage("Lütfen 6 haneli kodu girin.");
    pairingCode.focus();
    return;
  }
  const baseUrl = state.pcBaseUrl;
  if (!baseUrl) return;
  const generation = state.profileGeneration;
  const submitButton = pairingForm.querySelector("button[type=submit]");
  submitButton.disabled = true;
  setConnectionAttemptPending(true);
  setPairingMessage("Bilgisayara güvenli bağlantı kuruluyor…", "info");
  try {
    const response = await fetchWithTimeout(apiUrl("/api/pair", baseUrl), {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ code, device_name: getDeviceName() }),
      cache: "no-store",
    });
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    if (!response.ok) {
      const message = await readError(response, "Eşleştirme başarısız oldu.");
      if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) setPairingMessage(message);
      return;
    }
    const result = await response.json();
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    setDeviceToken(result.device_token, baseUrl);
    state.reconnectAttempts = 0;
    setConnectionAttemptPending(false);
    showApp();
    connectSocket();
  } catch {
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    const message = connectionFailureMessage(state.connectionMode);
    showConnectionPicker(message, state.connectionMode, {
      autoResume: true,
      showAlternateProfile: true,
    });
  } finally {
    submitButton.disabled = false;
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) {
      setConnectionAttemptPending(false);
    }
  }
});

for (const button of connectionModeButtons) {
  button.addEventListener("click", () => selectConnectionMode(button.dataset.connectionMode));
}
pcDiscoverButton.addEventListener("click", () => void discoverPcs());
pcManualForm.addEventListener("submit", (event) => {
  event.preventDefault();
  void connectToPc(pcAddress.value, "", "local");
});
remotePcForm.addEventListener("submit", (event) => {
  event.preventDefault();
  void connectToPc(remotePcAddress.value, "", "remote");
});
pcChangeButton.addEventListener("click", () => {
  state.pcBaseUrl = null;
  state.selectedPcName = "";
  showPcPicker();
});
connectionOpenButton.addEventListener("click", () => openConnectionPicker());
emailCodeSendButton.addEventListener("click", () => void sendPairingCodeEmail());
emailSettingsOpenButton.addEventListener("click", () => void loadEmailSettings());
emailSettingsCloseButton.addEventListener("click", () => emailSettingsDialog.close());
emailProviderSelect.addEventListener("change", applyEmailProviderPreset);
emailPasswordToggle.addEventListener("click", () => {
  const visible = emailSmtpPassword.type === "password";
  emailSmtpPassword.type = visible ? "text" : "password";
  emailPasswordToggle.textContent = visible ? "Gizle" : "Göster";
  emailPasswordToggle.setAttribute("aria-pressed", String(visible));
});
emailSettingsForm.addEventListener("submit", (event) => {
  event.preventDefault();
  void saveEmailSettings();
});
emailSettingsTestButton.addEventListener("click", () => void testEmailSettings());
pairingCancelButton.addEventListener("click", cancelConnectionAttempt);
connectionCancelButton.addEventListener("click", cancelConnectionAttempt);
alternateProfileButton.addEventListener("click", () => {
  const mode = alternateProfileButton.dataset.mode;
  if (mode === "local" || mode === "remote") selectConnectionMode(mode);
});
for (const button of [emailCodeSendButton, pairingCancelButton, connectionCancelButton, alternateProfileButton]) {
  button.addEventListener("pointerdown", (event) => event.preventDefault());
}

function setWakeToggle(enabled) {
  wakeToggle.setAttribute("aria-checked", String(enabled));
  wakeToggle.classList.toggle("is-on", enabled);
}
async function enableWakeLock(showFeedback = true) {
  if (state.nativeMode && window.PcDeckBridge) {
    try {
      await window.PcDeckBridge.setKeepScreenOn({ enabled: true });
      state.wakeLockEnabled = true;
      setWakeToggle(true);
      if (showFeedback) showToast("Ekran açık tutuluyor.", "success");
    } catch {
      state.wakeLockEnabled = false;
      setWakeToggle(false);
      if (showFeedback) showToast("Ekranı açık tutma etkinleştirilemedi.", "warning");
    }
    return;
  }
  if (!window.isSecureContext) {
    if (showFeedback) showToast("Ekranı açık tutma için HTTPS veya localhost gerekir. Telefonun yerel IP üzerinden HTTP bağlantısında bu özellik kullanılamaz.", "warning");
    setWakeToggle(false);
    return;
  }
  if (!("wakeLock" in navigator)) {
    if (showFeedback) showToast("Bu tarayıcı Ekranı Açık Tut özelliğini desteklemiyor.", "warning");
    setWakeToggle(false);
    return;
  }
  try {
    const lock = await navigator.wakeLock.request("screen");
    state.wakeLock = lock;
    state.wakeLockEnabled = true;
    setWakeToggle(true);
    lock.addEventListener("release", () => {
      if (state.wakeLock === lock) state.wakeLock = null;
      if (!state.wakeLockEnabled) setWakeToggle(false);
    }, { once: true });
    if (showFeedback) showToast("Ekran açık tutuluyor.", "success");
  } catch (error) {
    state.wakeLock = null;
    state.wakeLockEnabled = false;
    setWakeToggle(false);
    if (showFeedback) showToast(error.name === "NotAllowedError" ? "Ekranı açık tutma izni verilemedi. Sayfanın görünür olduğundan emin olun." : "Ekranı açık tutma bu oturumda etkinleştirilemedi.", "warning");
  }
}
async function disableWakeLock(showFeedback = true) {
  state.wakeLockEnabled = false;
  setWakeToggle(false);
  setNativeScreenAwake(false);
  const lock = state.wakeLock;
  state.wakeLock = null;
  if (lock) {
    try { await lock.release(); } catch {}
  }
  if (showFeedback) showToast("Ekranı açık tutma kapatıldı.");
}
wakeToggle.addEventListener("click", () => {
  if (state.wakeLockEnabled) void disableWakeLock();
  else void enableWakeLock();
});
document.addEventListener("visibilitychange", () => {
  if (document.visibilityState === "visible") {
    resumeSavedProfileOnNetworkChange();
    if (state.wakeLockEnabled && !state.wakeLock) void enableWakeLock(false);
    if (state.appActive && isLiveTabActive()) {
      setScreenControlEnabled(false);
      void refreshVirtualDisplayStatus();
      void startScreenStream();
    }
  } else {
    clearLiveKeyboardKeyRepeat();
    stopScreenStream();
  }
});
window.addEventListener("online", resumeSavedProfileOnNetworkChange);

logoutButton.addEventListener("click", async () => {
  const baseUrl = state.pcBaseUrl;
  const token = getDeviceToken(baseUrl);
  if (!token) {
    showPairing("Bu cihazın yetkisi bulunamadı. Yeniden eşleştirin.");
    return;
  }
  const generation = state.profileGeneration;
  logoutButton.disabled = true;
  try {
    const response = await fetchWithTimeout(apiUrl("/api/unpair", baseUrl), {
      method: "POST",
      headers: { Authorization: `Bearer ${token}` },
      cache: "no-store",
    });
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    if (!response.ok && response.status !== 401) throw new Error(await readError(response, "Yetki kaldırılamadı."));
    await disableWakeLock(false);
    if (generation !== state.profileGeneration || baseUrl !== state.pcBaseUrl) return;
    removeDeviceToken(baseUrl);
    const message = response.status === 401
      ? "Cihaz yetkisi zaten geçersiz. Yeni kodla eşleştirin."
      : "Cihaz yetkisi kaldırıldı. Yeniden bağlanmak için yeni bir kod gerekir.";
    if (state.nativeMode) {
      state.pcBaseUrl = null;
      state.selectedPcName = "";
      showPcPicker(message);
    } else {
      showPairing(message);
    }
  } catch (error) {
    if (generation === state.profileGeneration && baseUrl === state.pcBaseUrl) {
      showToast(error.message || "Sunucuya ulaşılamadı; cihaz yetkisi kaldırılmadı.", "warning");
    }
  } finally {
    logoutButton.disabled = false;
  }
});

for (const tab of document.querySelectorAll(".nav-tab")) {
  tab.addEventListener("click", () => activateTab(tab));
  tab.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowLeft" && event.key !== "ArrowRight") return;
    event.preventDefault();
    const tabs = [...document.querySelectorAll(".nav-tab")];
    const nextTab = tabs[(tabs.indexOf(tab) + (event.key === "ArrowRight" ? 1 : -1) + tabs.length) % tabs.length];
    activateTab(nextTab);
    nextTab.focus();
  });
}
function activateTab(selectedTab) {
  if (state.landscapeFullscreenMode === "media" && selectedTab.dataset.tab !== "media") void exitLandscapeFullscreen();
  const enteringLive = selectedTab.dataset.tab === "live" && !isLiveTabActive();
  const leavingLive = isLiveTabActive() && selectedTab.dataset.tab !== "live";
  if (leavingLive) stopVirtualDisplayStatusPolling();
  if (selectedTab.dataset.tab !== "live") {
    setLiveKeyboardOpen(false);
    stopScreenStream();
    if (state.landscapeFullscreenMode === "screen") void exitLandscapeFullscreen();
  }
  if (state.landscapeFullscreenMode === "deck" && selectedTab.dataset.tab !== "deck") {
    void exitLandscapeFullscreen();
  }
  if (selectedTab.dataset.tab !== "touchpad") {
    cancelTouchpadGesture();
    setDragLock(false);
    setKeyboardPanelOpen(false);
  } else if (state.timerId) {
    const horizontal = state.pillCorner.endsWith("left") ? "left" : "right";
    setPillCorner(`bottom-${horizontal}`);
  }
  for (const tab of document.querySelectorAll(".nav-tab")) {
    const selected = tab === selectedTab;
    tab.classList.toggle("is-active", selected);
    tab.setAttribute("aria-selected", String(selected));
    tab.tabIndex = selected ? 0 : -1;
    document.getElementById(tab.getAttribute("aria-controls")).hidden = !selected;
  }
  void desktopTools.start();
  if (enteringLive) {
    setScreenControlEnabled(false);
    resetScreenZoom();
    state.screenMonitors = [];
    state.selectedMonitorId = null;
    startVirtualDisplayStatusPolling();
    if (document.visibilityState === "visible") void startScreenStream();
  }
}

document.querySelector("#deck-media-open").addEventListener("click", () => activateTab(document.querySelector("#tab-media")));

const desktopToolDeps = {
  context: () => ({
    generation: state.profileGeneration, baseUrl: state.pcBaseUrl,
    connected: Boolean(state.appActive && state.socket?.readyState === WebSocket.OPEN),
    visibleMedia: document.visibilityState === "visible" && !document.querySelector("#panel-media").hidden,
    visibleTools: document.visibilityState === "visible" && (!deckPanel.hidden || !document.querySelector("#panel-media").hidden),
    pages: state.deckPages, activePage: state.activeDeckPage,
    busy: !state.deckLoaded || state.deckEditing || state.deckSaving || Boolean(deckDrag) || Boolean(document.querySelector("dialog[open]")),
  }),
  request: async (path, options, context) => {
    const response = await fetchWithTimeout(apiUrl(path, context.baseUrl), {
      method: options.method || "GET", cache: "no-store",
      headers: { Authorization: `Bearer ${getDeviceToken(context.baseUrl) || ""}`, ...(options.body ? { "Content-Type": "application/json" } : {}) },
      ...(options.body ? { body: JSON.stringify(options.body) } : {}),
    });
    if (response.status === 401 && context.generation === state.profileGeneration && context.baseUrl === state.pcBaseUrl) {
      removeDeviceToken(context.baseUrl);
      showPairing("Cihaz yetkisi geçersiz. Yeniden eşleştirin.");
    }
    if (!response.ok) throw new Error(await readError(response, "PC aracı kullanılamıyor."));
    return response.json();
  },
  selectPage: (pageId) => selectDeckPage(pageId, true),
  command: sendControlCommand, toast: showToast, openDialog, closeDialog,
  onMedia: (media) => dashboardWidgets.media(media),
};
const desktopTools = window.PcDeckDesktopTools.create(desktopToolDeps);
const dashboardWidgets = window.PcDeckWidgets.create({ ...desktopToolDeps, artwork: (value) => desktopTools.setArtwork(value) });

async function initialize() {
  state.nativeMode = isNativeApp();
  state.connectionMode = readLastConnectionMode();
  updateConnectionType();
  restoreSensitivity();
  restoreScreenPreferences();
  restorePillCorner();
  selectTimerMode("normal");
  window.setInterval(renderTimerCountdown, 1000);
  if (!state.nativeMode && "serviceWorker" in navigator && window.isSecureContext) {
    navigator.serviceWorker.register("/sw.js?v=36").catch(() => {});
  }

  const mode = state.connectionMode;
  const savedProfile = readConnectionProfile(mode);
  if (savedProfile) {
    void connectToPc(savedProfile.url, savedProfile.name, mode, true);
    return;
  }
  if (!state.nativeMode && mode === "local") {
    void connectToPc(window.location.origin, window.location.hostname, "local", true);
    return;
  }
  showConnectionPicker("", mode);
}

void initialize();
