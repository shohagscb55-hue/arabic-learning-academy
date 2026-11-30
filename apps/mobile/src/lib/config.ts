/**
 * EXPO_PUBLIC_API_URL is baked in at build time (eas.json profiles). The default reaches a backend running
 * on the development computer from the Android emulator (10.0.2.2 = the host machine).
 */
export const API_URL = (process.env.EXPO_PUBLIC_API_URL || "http://10.0.2.2:8000/api/v1").replace(/\/+$/, "");

/** Site origin, for media paths the API returns relative (e.g. /media/audio/...). */
export const ORIGIN = API_URL.replace(/\/api\/v1$/, "");

export function absoluteUrl(path: string) {
  return /^https?:\/\//.test(path) ? path : `${ORIGIN}${path.startsWith("/") ? "" : "/"}${path}`;
}

export const APP_VERSION = "1.0.0";
