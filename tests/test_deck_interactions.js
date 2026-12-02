const assert = require("node:assert/strict");
const fs = require("node:fs");
const vm = require("node:vm");
const source = fs.readFileSync(require("node:path").join(__dirname, "../frontend/app.js"), "utf8");
function extract(name) {
  const match = source.match(new RegExp(`(?:async )?function ${name}\\([^]*?\\n}`));
  assert.ok(match, `missing ${name}`);
  return match[0];
}

(async () => {
  const buttons = [{ id: "a" }, { id: "b" }, { id: "c" }];
  const ctx = vm.createContext({});
  vm.runInContext(extract("reorderDeckButtons"), ctx);
  ctx.buttons = buttons;
  assert.deepEqual(JSON.parse(vm.runInContext('JSON.stringify(reorderDeckButtons(buttons, "a", "c"))', ctx)), [buttons[1], buttons[2], buttons[0]]);
  assert.equal(vm.runInContext('reorderDeckButtons(buttons, "missing", "b")', ctx), buttons);
  assert.equal(buttons[0].id, "a", "reordering must not mutate saved state before PUT succeeds");

  vm.runInContext(extract("parseDeckImport"), ctx);
  ctx.raw = JSON.stringify({ version: 1, buttons });
  assert.equal(vm.runInContext("parseDeckImport(raw).length", ctx), 3);
  for (const raw of ['{}', '{"version":2,"buttons":[]}', '{"version":1,"buttons":{}}', '{broken']) {
    ctx.raw = raw;
    assert.throws(() => vm.runInContext("parseDeckImport(raw)", ctx));
  }

  const delays = [];
  const requests = [];
  const fetchCtx = vm.createContext({
    AbortController,
    FETCH_TIMEOUT_MS: 3500,
    state: { pendingFetches: new Map() },
    window: { setTimeout: (fn, delay) => { delays.push(delay); return 1; }, clearTimeout() {} },
    fetch: async (url, options) => { requests.push(options); return { ok: true }; },
  });
  vm.runInContext(extract("fetchWithTimeout"), fetchCtx);
  await vm.runInContext('fetchWithTimeout("http://127.0.0.1:8000/api/virtual-display", {}, 15000)', fetchCtx);
  await vm.runInContext('fetchWithTimeout("http://127.0.0.1:8000/api/session")', fetchCtx);
  assert.deepEqual(delays, [15000, 3500]);
  assert.ok(requests.every((options) => options.signal));

  // Run the actual Pointer Event listeners with a small DOM substitute.
  const listeners = new Map();
  const nodes = new Map();
  const saves = [];
  function key(id) {
    const classes = new Set();
    return {
      dataset: { buttonId: id }, closest() { return this; }, captured: false,
      classList: { add: (name) => classes.add(name), remove: (...names) => names.forEach((name) => classes.delete(name)) },
      setPointerCapture() { this.captured = true; }, hasPointerCapture() { return this.captured; },
      releasePointerCapture() { this.captured = false; },
    };
  }
  const a = key("a");
  const b = key("b");
  const deckGrid = {
    addEventListener: (name, listener) => listeners.set(name, listener),
    querySelectorAll: () => [a, b], contains: (node) => node === a || node === b,
  };
  const dragState = { deckEditing: true, deckLoaded: true, deckSaving: false, profileGeneration: 1, deckButtons: buttons };
  const dragCtx = vm.createContext({
    state: dragState, deckGrid, appEditor: { addEventListener() {} }, performance: { now: () => 100 },
    document: {
      querySelector: (selector) => {
        if (!nodes.has(selector)) nodes.set(selector, { addEventListener() {} });
        return nodes.get(selector);
      },
      elementFromPoint: () => b,
    },
    saveDeckButtons: (value) => { saves.push(value); return Promise.resolve(true); },
  });
  vm.runInContext(source.slice(source.indexOf("const deckIconEditor ="), source.indexOf('document.addEventListener("click", async (event) => {')), dragCtx);
  const pointer = (x = 0) => ({ target: a, isPrimary: true, pointerId: 7, pointerType: "touch", button: 0, clientX: x, clientY: 0, preventDefault() {} });
  listeners.get("pointerdown")(pointer());
  listeners.get("pointermove")(pointer(25));
  listeners.get("pointerup")(pointer(25));
  assert.equal(saves.length, 1);
  assert.deepEqual(Array.from(saves[0], (item) => item.id), ["b", "a", "c"]);
  assert.equal(a.captured, false);
  assert.equal(vm.runInContext("deckSuppressClickUntil", dragCtx), 600);
  for (const cancelEvent of ["pointercancel", "lostpointercapture"]) {
    listeners.get("pointerdown")(pointer());
    listeners.get("pointermove")(pointer(25));
    listeners.get(cancelEvent)(pointer(25));
    listeners.get("pointerup")(pointer(25));
    assert.equal(saves.length, 1, "cancel must not save a reorder");
  }
  listeners.get("pointerdown")(pointer());
  listeners.get("pointerup")(pointer());
  assert.equal(saves.length, 1, "tap must not reorder");
  dragState.deckEditing = false;
  listeners.get("pointerdown")(pointer());
  assert.equal(vm.runInContext("deckDrag", dragCtx), null, "normal mode must keep scrolling/clicking");
  dragState.deckEditing = true;
  listeners.get("pointerdown")(pointer());
  listeners.get("pointermove")(pointer(25));
  dragState.profileGeneration += 1;
  listeners.get("pointerup")(pointer(25));
  assert.equal(saves.length, 1, "old profile must not reorder a new profile");

  const revoked = [];
  const draws = [];
  const imageCtx = vm.createContext({
    URL: { createObjectURL: () => "blob:icon", revokeObjectURL: (url) => revoked.push(url) },
    Image: class { naturalWidth = 256; naturalHeight = 128; async decode() {} },
    document: { createElement: () => ({ getContext: () => ({ drawImage: (...args) => draws.push(args.slice(1)) }), toDataURL: () => "data:image/png;base64,preview" }) },
  });
  vm.runInContext(extract("resizeDeckIcon"), imageCtx);
  await vm.runInContext('resizeDeckIcon({type: "image/png", size: 100})', imageCtx);
  assert.deepEqual(draws[0], [0, 32, 128, 64], "icon must retain aspect ratio and be centered");
  assert.deepEqual(revoked, ["blob:icon"], "temporary image URLs must be released");
  await assert.rejects(vm.runInContext('resizeDeckIcon({type: "image/svg+xml", size: 100})', imageCtx));
  await assert.rejects(vm.runInContext('resizeDeckIcon({type: "image/png", size: 5000000})', imageCtx));

  const savedState = { deckLoaded: true, deckSaving: false, profileGeneration: 1, pcBaseUrl: "http://127.0.0.1:8000", deckButtons: buttons };
  let finishRequest;
  const saveCtx = vm.createContext({
    state: savedState, renderDeck() {}, setDeckStatus() {}, showToast() {},
    apiUrl: (path) => path, authHeaders: () => ({}), readError: async () => "failure",
    fetchWithTimeout: async () => ({ ok: false }),
  });
  vm.runInContext(extract("saveDeckButtons"), saveCtx);
  assert.equal(await vm.runInContext('saveDeckButtons([], "saved")', saveCtx), false);
  assert.equal(savedState.deckButtons, buttons, "failed PUT must preserve previous icons/order");
  assert.equal(savedState.deckSaving, false);
  savedState.deckLoaded = false;
  savedState.deckLoadFailed = true;
  saveCtx.fetchWithTimeout = async () => ({ ok: true, json: async () => ({ buttons }) });
  assert.equal(await vm.runInContext('saveDeckButtons(buttons, "recovered", true)', Object.assign(saveCtx, { buttons })), true,
    "validated import must recover a corrupt or unavailable Deck");
  assert.equal(savedState.deckLoaded, true);
  assert.equal(savedState.deckLoadFailed, false);
  saveCtx.fetchWithTimeout = () => new Promise((resolve) => { finishRequest = resolve; });
  const pendingSave = vm.runInContext('saveDeckButtons([], "saved")', saveCtx);
  savedState.profileGeneration += 1;
  savedState.pcBaseUrl = "http://other-pc:8000";
  savedState.deckSaving = true; // a save on the new profile owns this flag now
  finishRequest({ ok: true, json: async () => ({ buttons: [] }) });
  assert.equal(await pendingSave, false);
  assert.equal(savedState.deckButtons, buttons);
  assert.equal(savedState.deckSaving, true, "old save completion must not unlock a new profile's save");
  console.log("Deck reorder/import and screen request timeout tests passed");
})().catch((error) => { console.error(error); process.exitCode = 1; });
