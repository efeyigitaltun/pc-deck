const assert = require("node:assert/strict");
const fs = require("node:fs");
const path = require("node:path");
const vm = require("node:vm");

const appSource = fs.readFileSync(path.join(__dirname, "..", "frontend", "app.js"), "utf8");

function extractFunction(name) {
  const start = appSource.indexOf(`function ${name}(`);
  assert.notEqual(start, -1, `missing ${name} function`);
  const bodyStart = appSource.indexOf("{", start);
  let depth = 0;
  for (let index = bodyStart; index < appSource.length; index += 1) {
    if (appSource[index] === "{") depth += 1;
    if (appSource[index] === "}") depth -= 1;
    if (depth === 0) return appSource.slice(start, index + 1);
  }
  throw new Error(`unterminated ${name} function`);
}

function makeScreenContext(zoom, panX, panY, screenFitMode = "fill") {
  const viewport = { left: 12, top: 23, right: 412, bottom: 323, width: 400, height: 300 };
  const canvasBounds = {
    left: viewport.left + panX + (1 - zoom) * viewport.width / 2,
    top: viewport.top + panY + (1 - zoom) * viewport.height / 2,
    width: viewport.width * zoom,
    height: viewport.height * zoom,
  };
  const screenCanvas = {
    width: 1920,
    height: 1080,
    hidden: false,
    getBoundingClientRect: () => canvasBounds,
  };
  const screenImage = {
    naturalWidth: 0,
    naturalHeight: 0,
    getBoundingClientRect: () => viewport,
  };
  const commands = [];
  const toasts = [];
  const context = {
    state: {
      screenReady: true,
      screenRenderer: "canvas",
      screenFrameWidth: 0,
      screenFrameHeight: 0,
      screenZoom: zoom,
      screenFitMode,
      screenPanX: panX,
      screenPanY: panY,
      screenControlEnabled: false,
      screenFullscreenActive: false,
      selectedMonitorId: 2,
    },
    screenCanvas,
    screenImage,
    screenViewport: { getBoundingClientRect: () => viewport },
    screenControlToggle: {
      attributes: {},
      child: { textContent: "" },
      setAttribute(name, value) { this.attributes[name] = value; },
      querySelector() { return this.child; },
    },
    screenFullscreenControlToggle: {
      attributes: {},
      title: "",
      setAttribute(name, value) { this.attributes[name] = value; },
    },
    commands,
    toasts,
    showToast(message) { toasts.push(message); },
    sendControlCommand(command) {
      commands.push(command);
      return true;
    },
  };
  vm.createContext(context);
  vm.runInContext([
    extractFunction("getScreenDimensions"),
    extractFunction("screenPointToRatio"),
    extractFunction("setScreenControlEnabled"),
    extractFunction("toggleScreenControl"),
    extractFunction("sendScreenClick"),
  ].join("\n"), context);
  return { context, viewport };
}

function assertNear(actual, expected, label) {
  assert.ok(Math.abs(actual - expected) < 0.001, `${label}: expected ${expected}, got ${actual}`);
}

{
  const { context, viewport } = makeScreenContext(1, 0, 0);
  const center = context.screenPointToRatio(viewport.left + 200, viewport.top + 150);
  assert.ok(center, "canvas center must map to a screen coordinate even when img natural dimensions are zero");
  assertNear(center.x_ratio, 0.5, "1x center x");
  assertNear(center.y_ratio, 0.5, "1x center y");

  const topEdge = context.screenPointToRatio(viewport.left + 200, viewport.top + 15);
  assert.ok(topEdge, "fill mode must make the whole viewport clickable");
  assertNear(topEdge.y_ratio, 0.05, "fill mode top edge mapping");
  const leftEdge = context.screenPointToRatio(viewport.left, viewport.top + 150);
  const rightEdge = context.screenPointToRatio(viewport.right, viewport.top + 150);
  assertNear(leftEdge.x_ratio, 0, "fill mode left edge mapping");
  assertNear(rightEdge.x_ratio, 1, "fill mode right edge mapping");
}

{
  const { context, viewport } = makeScreenContext(1, 0, 0, "contain");
  context.state.screenRenderer = "image";
  context.state.screenFrameWidth = 1920;
  context.state.screenFrameHeight = 1080;
  context.screenCanvas.hidden = true;
  const letterbox = context.screenPointToRatio(viewport.left + 200, viewport.top + 15);
  assert.equal(letterbox, null, "contain letterbox pixels must not map to PC screen coordinates");
  const imageTop = context.screenPointToRatio(viewport.left + 200, viewport.top + 40);
  assert.ok(imageTop, "contain mode image area must remain clickable");
  assertNear(imageTop.y_ratio, 12 / 1079, "contain image top mapping");
}

{
  const { context } = makeScreenContext(2, 40, -20);
  const transformedCenter = context.screenPointToRatio(252, 153);
  assert.ok(transformedCenter, "panned and zoomed canvas center must remain clickable");
  assertNear(transformedCenter.x_ratio, 0.5, "2x panned center x");
  assertNear(transformedCenter.y_ratio, 0.5, "2x panned center y");

  context.toggleScreenControl();
  assert.equal(context.state.screenControlEnabled, true, "normal unlock toggle enables control");
  assert.equal(context.screenControlToggle.attributes["aria-pressed"], "true");
  assert.equal(context.screenFullscreenControlToggle.attributes["aria-pressed"], "true");
  assert.equal(context.sendScreenClick(252, 153, "left"), true);
  assert.equal(context.commands.length, 1);
  assert.equal(context.commands[0].type, "screen_click");
  assertNear(context.commands[0].x_ratio, 0.5, "sent click x");
  assertNear(context.commands[0].y_ratio, 0.5, "sent click y");

  context.toggleScreenControl();
  assert.equal(context.state.screenControlEnabled, false, "toggle relocks screen control");
  assert.equal(context.sendScreenClick(252, 153, "left"), false, "locked canvas must not send clicks");
  assert.equal(context.commands.length, 1, "locked state must leave the control WebSocket untouched");
}

console.log("Canvas coordinates for fill/contain and image fallback, letterbox handling, and control lock flow passed.");
