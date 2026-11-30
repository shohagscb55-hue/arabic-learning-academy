/**
 * Push notifications (daily study reminder). Needs an EAS build with a project id (app.json
 * extra.eas.projectId); in Expo Go or without a project id registration is skipped quietly.
 */
import Constants from "expo-constants";
import * as Device from "expo-device";
import * as Notifications from "expo-notifications";
import AsyncStorage from "@react-native-async-storage/async-storage";
import { Platform } from "react-native";

import { request } from "./api";
import { APP_VERSION } from "./config";

const TOKEN_KEY = "push.token";

function projectId(): string | undefined {
  return (Constants.expoConfig?.extra as { eas?: { projectId?: string } } | undefined)?.eas?.projectId
    || Constants.easConfig?.projectId || undefined;
}

/** Ask permission (once) and register this installation with the backend. Returns the token or null. */
export async function registerForPush(): Promise<string | null> {
  if (!Device.isDevice || !projectId()) return null;
  if (Platform.OS === "android") {
    // Android 13+: the channel must exist before a token can be obtained.
    await Notifications.setNotificationChannelAsync("reminders", {
      // eslint-disable-next-line import/namespace -- re-exported enum; the plugin cannot follow `export *`
      name: "পড়ার রিমাইন্ডার", importance: Notifications.AndroidImportance.DEFAULT,
    });
  }
  let { status } = await Notifications.getPermissionsAsync();
  if (status !== "granted") status = (await Notifications.requestPermissionsAsync()).status;
  if (status !== "granted") return null;
  const token = (await Notifications.getExpoPushTokenAsync({ projectId: projectId() })).data;
  await request("notifications/devices/", {
    method: "POST", json: { token, platform: Platform.OS === "ios" ? "ios" : "android", app_version: APP_VERSION },
  });
  await AsyncStorage.setItem(TOKEN_KEY, token);
  return token;
}

export async function unregisterPush() {
  const token = await AsyncStorage.getItem(TOKEN_KEY);
  if (!token) return;
  await request("notifications/devices/", { method: "DELETE", json: { token } });
  await AsyncStorage.removeItem(TOKEN_KEY);
}

/** A tapped notification may carry a path to open (data.path). */
export function pathFromNotification(response: Notifications.NotificationResponse | null): string | null {
  const path = (response?.notification.request.content.data as { path?: unknown } | undefined)?.path;
  return typeof path === "string" && path.startsWith("/") ? path : null;
}
