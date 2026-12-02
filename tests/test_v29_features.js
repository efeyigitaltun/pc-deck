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
  const state = { deckPages: [], activeDeckPage: "general", pcBaseUrl: "http://usb:8000" };
  const ctx = vm.createContext({ state, readScreenPreference: () => "coding" });
  for (const name of ["deckPagePreferenceKey", "applyDeckPages", "parseDeckImport", "parseDeckProfile", "buildMultiActionStep"]) vm.runInContext(extract(name), ctx);
  vm.runInContext(source.slice(source.indexOf("const MULTI_ACTIONS ="), source.indexOf("function updateActionMode()")), ctx);
  ctx.raw = JSON.stringify({ version: 1, buttons: [{ id: "old" }] });
  assert.equal(vm.runInContext("parseDeckProfile(raw)[0].id", ctx), "general");
  ctx.config = { version: 2, pages: [{ id: "general", name: "Genel", buttons: [{ id: "a" }] }, { id: "coding", name: "Kodlama", buttons: [] }] };
  vm.runInContext("applyDeckPages(config)", ctx);
  assert.equal(state.activeDeckPage, "coding", "saved page preference must restore per PC");
  assert.equal(state.deckButtons.length, 0);
  ctx.raw = JSON.stringify(ctx.config);
  assert.equal(vm.runInContext("parseDeckProfile(raw).length", ctx), 2);
  for (const bad of [{ version: 2, pages: [] }, { version: 2, pages: [{ id: "a", name: "A", buttons: {} }] }, { version: 3, pages: [] }]) {
    ctx.raw = JSON.stringify(bad);
    assert.throws(() => vm.runInContext("parseDeckProfile(raw)", ctx));
  }
  assert.equal(vm.runInContext('buildMultiActionStep("delay", "100").ms', ctx), 100);
  assert.equal(vm.runInContext('buildMultiActionStep("builtin", "media.mute").action', ctx), "media.mute");
  for (const expression of ['buildMultiActionStep("delay", "2001")', 'buildMultiActionStep("delay", "true")', 'buildMultiActionStep("builtin", "shell:whoami")', 'buildMultiActionStep("url", "javascript:alert(1)")']) {
    assert.throws(() => vm.runInContext(expression, ctx));
  }

  // Exercise the exact shared picker used by both + and edit dialogs.
  const renders = [];
  const messages = [];
  const inputListeners = new Map();
  const resetListeners = new Map();
  const context = { image: null, loading: false };
  let current = true;
  let resolveResize;
  const pickerCtx = vm.createContext({
    resizeDeckIcon: () => new Promise((resolve) => { resolveResize = resolve; }),
    renderIconPicker: (...args) => renders.push(args),
    options: {
      fileInput: { files: [{ type: "image/jpeg", name: "local-photo.jpg" }], value: "selected", addEventListener: (event, callback) => inputListeners.set(event, callback) },
      resetButton: { addEventListener: (event, callback) => resetListeners.set(event, callback) },
      preview: {}, getContext: () => context, isCurrent: () => current,
      message: (text) => messages.push(text), defaultIcon: () => "generic",
    },
  });
  vm.runInContext(extract("bindDeckIconPicker") + "\nbindDeckIconPicker(options);", pickerCtx);
  const selecting = inputListeners.get("change")();
  assert.equal(context.loading, true);
  resolveResize("data:image/png;base64,jpg-rasterized");
  await selecting;
  assert.equal(context.image, "data:image/png;base64,jpg-rasterized");
  assert.equal(context.loading, false);
  assert.equal(renders.length, 1);
  resetListeners.get("click")();
  assert.equal(context.image, null);
  assert.equal(renders.at(-1)[1], null);
  const pending = inputListeners.get("change")();
  resetListeners.get("click")();
  resolveResize("stale-image");
  await pending;
  assert.equal(context.image, null, "reset must invalidate an in-flight decode");
  const switched = inputListeners.get("change")();
  current = false;
  resolveResize("other-page-image");
  await switched;
  assert.equal(context.image, null, "old page or PC must not receive an icon");

  const fields = new Map();
  for (const id of ["#multi-action-type", "#multi-action-builtin", 'label[for="multi-action-builtin"]', "#multi-action-value", "#multi-action-value-label"]) fields.set(id, { value: "", hidden: false, textContent: "" });
  const controlsCtx = vm.createContext({ document: { querySelector: (id) => fields.get(id) } });
  vm.runInContext(extract("syncMultiActionTypeControls"), controlsCtx);
  fields.get("#multi-action-type").value = "delay";
  vm.runInContext("syncMultiActionTypeControls()", controlsCtx);
  assert.equal(fields.get("#multi-action-builtin").hidden, true);
  fields.get("#multi-action-type").value = "builtin"; // form.reset() on reopen
  vm.runInContext("syncMultiActionTypeControls()", controlsCtx);
  assert.equal(fields.get("#multi-action-builtin").hidden, false);
  assert.equal(fields.get("#multi-action-value").hidden, true);
  console.log("v29 pages, multi-action builder and shared icon picker passed");
})().catch((error) => { console.error(error); process.exitCode = 1; });
