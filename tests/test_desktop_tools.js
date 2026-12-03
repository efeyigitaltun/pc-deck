const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(require("node:path").join(__dirname, "../frontend/desktop-tools.js"), "utf8");

function harness() {
  const nodes = new Map();
  function node(id) {
    if (nodes.has(id)) return nodes.get(id);
    const listeners = new Map();
    const result = {
      value: "", textContent: "", disabled: false, checked: false, open: false, dataset: {}, style: { setProperty() {} }, children: [],
      addEventListener: (name, callback) => listeners.set(name, callback),
      emit: async (name) => listeners.get(name)?.({ target: result }),
      setAttribute() {}, removeAttribute(name) { delete this[name]; }, replaceChildren() { this.children = []; },
      append(...items) { this.children.push(...items); }, add(item) { this.children.push(item); }, focus() {}, select() {},
    };
    nodes.set(id, result);
    return result;
  }
  const media = ["previous", "play_pause", "next"].map((value) => { const item = node(value); item.dataset.desktopMedia = value; return item; });
  const clipboard = ["read-pc", "read-device", "write-pc", "write-device"].map((value) => { const item = node(value); item.dataset.clipboardOperation = value; return item; });
  const requests = [];
  const selected = [];
  const state = {
    generation: 1, baseUrl: "http://pc-one:8000", connected: true, visibleTools: true, busy: false,
    pages: [{ id: "general", name: "Genel" }, { id: "coding", name: "Kodlama" }], activePage: "general",
  };
  const data = { audio: { available: true, volume: 42, muted: false }, media: { available: true, title: "Song", artist: "Artist", playing: true }, foreground: "code.exe" };
  const settings = { enabled: true, rules: [{ executable: "code.exe", page_id: "coding" }, { executable: "obs64.exe", page_id: "general" }] };
  let deviceReads = 0;
  let deviceWritten = null;
  const window = {
    setTimeout: () => 1, clearTimeout() {},
    PcDeckBridge: {
      readClipboard: async () => { deviceReads++; return { text: "device text" }; },
      writeClipboard: async ({ text }) => { deviceWritten = text; },
    },
  };
  const deps = {
    context: () => state,
    request: async (path, options) => {
      requests.push({ path, options });
      if (path === "/api/desktop/state") return JSON.parse(JSON.stringify(data));
      if (path === "/api/desktop/smart-profiles") return JSON.parse(JSON.stringify(options.method === "PUT" ? options.body : settings));
      if (path === "/api/desktop/audio") return { available: true, volume: options.body.volume ?? 42, muted: options.body.muted ?? false };
      if (path === "/api/clipboard") return options.method === "POST" ? { saved: true } : { text: "PC text" };
      throw new Error(path);
    },
    selectPage: (id) => { selected.push(id); state.activePage = id; },
    toast() {}, command() {}, openDialog: (dialog) => { dialog.open = true; }, closeDialog: (dialog) => { dialog.open = false; void dialog.emit("close"); },
  };
  const context = vm.createContext({
    window, navigator: {}, Date, console,
    document: { querySelector: node, querySelectorAll: (selector) => selector === "[data-desktop-media]" ? media : selector === "[data-clipboard-operation]" ? clipboard : [], createElement: () => node(Symbol()) },
    Option: class { constructor(text, value) { this.text = text; this.value = value; } },
  });
  vm.runInContext(source, context);
  const api = window.PcDeckDesktopTools;
  return { node, state, data, settings, deps, requests, selected, api, tools: api.create(deps), deviceReads: () => deviceReads, deviceWritten: () => deviceWritten };
}

const flush = async () => { for (let i = 0; i < 12; i++) await Promise.resolve(); };

(async () => {
  const h = harness();
  await h.tools.start();
  assert.deepEqual(h.selected, ["coding"]);
  assert.equal(h.node("#desktop-volume").value, "42");
  assert.equal(h.node("#desktop-play-label").textContent, "Duraklat");
  assert.equal(h.node("#media-duration").textContent, "—:—");
  h.data.media.duration_seconds = 245;
  h.data.media.position_seconds = 125;
  await h.tools.start();
  assert.equal(h.node("#media-elapsed").textContent, "02:05");
  assert.equal(h.node("#media-duration").textContent, "04:05");
  assert.equal(h.node("#media-progress").value, 125);
  assert.equal(h.node("#media-progress").max, 245);
  h.data.media.artwork = "data:image/jpeg;base64,/9j/AA==";
  await h.tools.start();
  assert.equal(h.node("#media-artwork-image").src, h.data.media.artwork);
  assert.equal(h.node("#media-artwork-image").hidden, false);
  await h.node("#media-artwork-image").emit("error");
  await h.tools.start();
  assert.equal(h.node("#media-artwork-image").hidden, true, "failed image must keep the fallback on the next poll");
  h.data.media.artwork = "https://untrusted.example/cover.jpg";
  await h.tools.start();
  assert.equal(h.node("#media-artwork-image").hidden, true);
  assert.equal(h.node("#media-artwork-image").src, undefined);
  assert.equal(h.api.formatMediaTime(3661), "1:01:01");
  assert.equal(h.api.formatMediaTime(-1), "—:—");
  assert.equal(h.api.formatMediaTime(NaN), "—:—");
  const requestCount = h.requests.length;
  h.state.visibleTools = false;
  await h.tools.start();
  assert.equal(h.requests.length, requestCount, "background panels must not poll desktop state");
  h.state.visibleTools = true;
  assert.equal(h.requests.some((item) => item.path === "/api/clipboard"), false, "polling must never touch clipboard");
  assert.equal(h.deviceReads(), 0);
  h.state.busy = true;
  h.data.foreground = "obs64.exe";
  await h.tools.start();
  assert.deepEqual(h.selected, ["coding"], "editing/dialog must defer auto switch");
  h.state.busy = false;
  await h.tools.start();
  assert.deepEqual(h.selected, ["coding", "general"]);
  h.state.activePage = "coding";
  h.tools.manualPageSelected();
  await h.tools.start();
  assert.equal(h.state.activePage, "coding", "manual choice stays until foreground app changes");
  h.data.foreground = "code.exe";
  await h.tools.start();
  h.data.foreground = "obs64.exe";
  await h.tools.start();
  assert.equal(h.state.activePage, "general");

  await h.node("#clipboard-open").emit("click");
  await h.node("read-device").emit("click");
  await flush();
  assert.equal(h.deviceReads(), 1);
  assert.equal(h.node("#clipboard-text").value, "device text");
  await h.node("write-pc").emit("click");
  await flush();
  assert.equal(h.requests.at(-1).options.body.text, "device text");
  await h.node("read-pc").emit("click");
  await flush();
  await h.node("write-device").emit("click");
  await flush();
  assert.equal(h.deviceWritten(), "PC text");
  await h.node("#clipboard-close").emit("click");
  assert.equal(h.node("#clipboard-text").value, "");

  // Late read responses must not replace newly typed text or refill a closed dialog.
  await h.node("#clipboard-open").emit("click");
  let finish;
  const original = h.deps.request;
  h.deps.request = (path, options, context) => path === "/api/clipboard" ? new Promise((resolve) => { finish = resolve; }) : original(path, options, context);
  await h.node("read-pc").emit("click");
  h.node("#clipboard-text").value = "my draft";
  await h.node("#clipboard-text").emit("input");
  finish({ text: "late private text" });
  await flush();
  assert.equal(h.node("#clipboard-text").value, "my draft");
  await h.node("read-pc").emit("click");
  await h.node("#clipboard-close").emit("click");
  finish({ text: "late private text" });
  await flush();
  assert.equal(h.node("#clipboard-text").value, "");

  const stale = harness();
  let finishState;
  stale.deps.request = () => new Promise((resolve) => { finishState = resolve; });
  const pending = stale.tools.start();
  stale.state.generation++;
  stale.state.baseUrl = "http://another-pc:8000";
  stale.tools.reset();
  finishState(stale.data);
  await pending;
  assert.equal(stale.node("#desktop-volume").disabled, true);
  assert.deepEqual(stale.selected, []);
  assert.equal(stale.node("#clipboard-text").value, "");

  const manual = harness();
  let finishFirst;
  const manualRequest = manual.deps.request;
  manual.deps.request = (path, options, context) => path === "/api/desktop/state" ? new Promise((resolve) => { finishFirst = resolve; }) : manualRequest(path, options, context);
  const firstSnapshot = manual.tools.start();
  manual.state.activePage = "general";
  manual.tools.manualPageSelected();
  finishFirst(manual.data);
  await firstSnapshot;
  assert.deepEqual(manual.selected, [], "an in-flight first snapshot must respect manual page selection");
  const baseline = harness();
  baseline.tools.manualPageSelected();
  await baseline.tools.start();
  assert.deepEqual(baseline.selected, [], "manual selection before the first poll must establish a baseline");

  const unavailable = harness();
  unavailable.data.audio = { available: false, message: "No audio device" };
  await unavailable.tools.start();
  assert.equal(unavailable.node("#desktop-volume").disabled, true);
  for (const bad of [null, "x".repeat(32769), "a\0b"]) assert.throws(() => unavailable.api.validClipboard(bad));
  const decision = unavailable.api.chooseSmartPage({ enabled: true, rules: [{ executable: "code.exe", page_id: "deleted" }] }, "code.exe", unavailable.state.pages, "general", null, false);
  assert.equal(decision.pageId, null, "deleted-page rules must be ignored");
  console.log("Desktop tools: media, smart switching, explicit clipboard and stale-response tests passed");
})().catch((error) => { console.error(error); process.exitCode = 1; });
