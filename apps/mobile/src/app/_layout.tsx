import * as Notifications from "expo-notifications";
import { Stack, router } from "expo-router";
import { StatusBar } from "expo-status-bar";
import { useEffect, useState } from "react";
import { Linking, View } from "react-native";
import { SafeAreaProvider } from "react-native-safe-area-context";

import { Button, H, T, useTheme } from "@/components/ui";
import { request } from "@/lib/api";
import { AuthProvider } from "@/lib/auth";
import { APP_VERSION } from "@/lib/config";
import { versionLess } from "@/lib/markdown";
import { pathFromNotification } from "@/lib/push";
import type { AppVersion } from "@/lib/types";

/** Blocks the app when the backend says this version is too old (APP_MIN_VERSION). */
function UpdateGate({ children }: { children: React.ReactNode }) {
  const t = useTheme();
  const [info, setInfo] = useState<AppVersion | null>(null);
  useEffect(() => {
    request<AppVersion>("app/version/", { auth: false }).then(setInfo).catch(() => undefined); // offline: carry on
  }, []);
  if (info && versionLess(APP_VERSION, info.min_version)) {
    return (
      <View style={{ flex: 1, backgroundColor: t.bg, padding: 24, justifyContent: "center", gap: 16 }}>
        <H>আপডেট দরকার</H>
        <T>{info.message_bn}</T>
        {!!info.store_url && <Button title="আপডেট করুন" onPress={() => void Linking.openURL(info.store_url)} />}
      </View>
    );
  }
  return <>{children}</>;
}

export default function RootLayout() {
  const t = useTheme();
  useEffect(() => {
    // A tapped reminder opens the screen it points at.
    const sub = Notifications.addNotificationResponseReceivedListener((response) => {
      const path = pathFromNotification(response);
      if (path) router.push(path as never);
    });
    return () => sub.remove();
  }, []);

  return (
    <SafeAreaProvider>
      <AuthProvider>
        <UpdateGate>
          <StatusBar style="auto" />
          <Stack screenOptions={{ headerStyle: { backgroundColor: t.card }, headerTintColor: t.text, contentStyle: { backgroundColor: t.bg } }}>
            <Stack.Screen name="(tabs)" options={{ headerShown: false }} />
            <Stack.Screen name="login" options={{ title: "লগইন" }} />
            <Stack.Screen name="register" options={{ title: "নতুন অ্যাকাউন্ট" }} />
            <Stack.Screen name="course/[slug]" options={{ title: "কোর্স" }} />
            <Stack.Screen name="lesson/[id]" options={{ title: "পাঠ" }} />
            <Stack.Screen name="practice/[id]" options={{ title: "অনুশীলন" }} />
            <Stack.Screen name="ai/index" options={{ title: "AI শিক্ষক" }} />
            <Stack.Screen name="ai/[id]" options={{ title: "AI শিক্ষক" }} />
            <Stack.Screen name="typing/index" options={{ title: "আরবি টাইপিং" }} />
            <Stack.Screen name="typing/lesson/[id]" options={{ title: "টাইপিং পাঠ" }} />
            <Stack.Screen name="typing/test" options={{ title: "টাইপিং টেস্ট" }} />
            <Stack.Screen name="typing/free" options={{ title: "মুক্ত লেখা" }} />
          </Stack>
        </UpdateGate>
      </AuthProvider>
    </SafeAreaProvider>
  );
}
