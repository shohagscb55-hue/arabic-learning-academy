/** JWT storage in the Android keystore (expo-secure-store), never in plain AsyncStorage. */
import * as SecureStore from "expo-secure-store";

const ACCESS = "ala.access";
const REFRESH = "ala.refresh";

export const tokens = {
  getAccess: () => SecureStore.getItemAsync(ACCESS),
  getRefresh: () => SecureStore.getItemAsync(REFRESH),
  async set(access: string, refresh: string) {
    await SecureStore.setItemAsync(ACCESS, access);
    await SecureStore.setItemAsync(REFRESH, refresh);
  },
  async clear() {
    await SecureStore.deleteItemAsync(ACCESS);
    await SecureStore.deleteItemAsync(REFRESH);
  },
};
