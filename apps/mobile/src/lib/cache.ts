/** Offline cache for study content (AsyncStorage). Entries keep the server's ETag for revalidation. */
import AsyncStorage from "@react-native-async-storage/async-storage";

const PREFIX = "cache:v1:";
const MAX_ENTRIES = 300;

type Entry<T> = { data: T; etag: string | null; savedAt: number };

export async function readCache<T>(key: string): Promise<Entry<T> | null> {
  try {
    const raw = await AsyncStorage.getItem(PREFIX + key);
    return raw ? (JSON.parse(raw) as Entry<T>) : null;
  } catch {
    return null;
  }
}

export async function writeCache(key: string, data: unknown, etag: string | null) {
  try {
    await AsyncStorage.setItem(PREFIX + key, JSON.stringify({ data, etag, savedAt: Date.now() }));
    await prune();
  } catch {
    // A full disk must never break studying online.
  }
}

/** Keep the newest MAX_ENTRIES entries. */
async function prune() {
  const keys = (await AsyncStorage.getAllKeys()).filter((k) => k.startsWith(PREFIX));
  if (keys.length <= MAX_ENTRIES) return;
  const entries = await AsyncStorage.multiGet(keys);
  const oldest = entries
    .map(([k, v]) => ({ k, t: v ? (JSON.parse(v) as Entry<unknown>).savedAt : 0 }))
    .sort((a, b) => a.t - b.t)
    .slice(0, keys.length - MAX_ENTRIES)
    .map((e) => e.k);
  await AsyncStorage.multiRemove(oldest);
}

/** On sign-out: personal data (dashboard, saved words) must not stay on a shared phone. */
export async function clearCache() {
  const keys = (await AsyncStorage.getAllKeys()).filter((k) => k.startsWith(PREFIX));
  await AsyncStorage.multiRemove(keys);
}
