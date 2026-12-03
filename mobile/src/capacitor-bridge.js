import { Capacitor, registerPlugin } from "@capacitor/core";
import { LocalNotifications } from "@capacitor/local-notifications";

const PcDeckNative = registerPlugin("PcDeckNative");

window.Capacitor = window.Capacitor || Capacitor;
window.PcDeckBridge = {
  isNative: Capacitor.isNativePlatform(),
  notifications: {
    check: async () => (await LocalNotifications.checkPermissions()).display,
    request: async () => (await LocalNotifications.requestPermissions()).display,
    settings: () => PcDeckNative.openNotificationSettings(),
    exact: () => LocalNotifications.changeExactNotificationSetting(),
    exactStatus: () => LocalNotifications.checkExactNotificationSetting(),
    cancel: async () => {
      await LocalNotifications.cancel({ notifications: [{ id: 17001 }] });
      await PcDeckNative.cancelLegacyPomodoro();
    },
    schedule: async ({ at, body, muted }) => {
      const { sdk } = await PcDeckNative.notificationCapabilities();
      if (sdk < 26) {
        await PcDeckNative.scheduleLegacyPomodoro({ at, body, muted });
        return;
      }
      if (sdk >= 26) {
        await LocalNotifications.createChannel({id:"pomodoro",name:"Pomodoro",importance:4,vibration:true});
        await LocalNotifications.createChannel({id:"pomodoro-silent",name:"Pomodoro (sessiz)",importance:2,vibration:false});
      }
      await LocalNotifications.schedule({notifications:[{id:17001,title:"Pomodoro · Süre doldu",body,channelId:muted?"pomodoro-silent":"pomodoro",schedule:{at:new Date(at),allowWhileIdle:true}}]});
    },
  },
  discover: (options) => PcDeckNative.discover(options),
  setKeepScreenOn: (options) => PcDeckNative.setKeepScreenOn(options),
  setOrientation: (options) => PcDeckNative.setOrientation(options),
  setImmersiveMode: (options) => PcDeckNative.setImmersiveMode(options),
  saveDeckProfile: (options) => PcDeckNative.saveDeckProfile(options),
  readClipboard: () => PcDeckNative.readClipboard(),
  writeClipboard: (options) => PcDeckNative.writeClipboard(options),
};
