import { Capacitor, registerPlugin } from "@capacitor/core";

const PcDeckNative = registerPlugin("PcDeckNative");

window.Capacitor = window.Capacitor || Capacitor;
window.PcDeckBridge = {
  isNative: Capacitor.isNativePlatform(),
  discover: (options) => PcDeckNative.discover(options),
  setKeepScreenOn: (options) => PcDeckNative.setKeepScreenOn(options),
  setOrientation: (options) => PcDeckNative.setOrientation(options),
  setImmersiveMode: (options) => PcDeckNative.setImmersiveMode(options),
  saveDeckProfile: (options) => PcDeckNative.saveDeckProfile(options),
  readClipboard: () => PcDeckNative.readClipboard(),
  writeClipboard: (options) => PcDeckNative.writeClipboard(options),
};
