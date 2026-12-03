const assert = require('node:assert/strict');
const fs = require('node:fs');
const vm = require('node:vm');
const source = fs.readFileSync(require('node:path').join(__dirname, '../frontend/app.js'), 'utf8');
const enter = source.slice(source.indexOf('async function enterLandscapeFullscreen('), source.indexOf('\nasync function exitLandscapeFullscreen('));
const exit = source.slice(source.indexOf('async function exitLandscapeFullscreen('), source.indexOf('\nwindow.addEventListener("pcdeckbackbutton"'));

async function check(nativeMode, denied) {
  const calls = [];
  const state = { nativeMode };
  const target = { requestFullscreen: async () => { if (denied) throw Error('not granted'); document.fullscreenElement = target; } };
  const document = { fullscreenElement: null, exitFullscreen: async () => { document.fullscreenElement = null; calls.push('exit'); } };
  const context = vm.createContext({ state, document,
    window: { PcDeckBridge: { setOrientation: async ({orientation}) => calls.push(orientation), setImmersiveMode: async ({enabled}) => calls.push(enabled) }, screen: { orientation: { lock: async () => {} } } },
    setLandscapeFullscreenActive: (active) => { state.active = active; }, showToast() {}, unlockScreenOrientation() {},
  });
  vm.runInContext(enter + '\n' + exit, context);
  assert.equal(await context.enterLandscapeFullscreen(target, 'media'), true);
  assert.equal(state.active, true);
  assert.equal(state.landscapeFullscreenMode, 'media');
  assert.equal(await context.exitLandscapeFullscreen(), true);
  assert.equal(state.active, false);
  assert.equal(state.landscapeFullscreenTarget, null);
  if (nativeMode) assert.deepEqual(calls, ['landscape', true, false, 'unspecified']);
  else if (!denied) assert.deepEqual(calls, ['exit']);
}
(async () => {
  await check(true, false);
  await check(false, false);
  await check(false, true);
  console.log('Media fullscreen: native, browser, denied-browser fallback and exit passed');
})().catch(error => { console.error(error); process.exitCode = 1; });
