import type { ReactNode } from "react";
import {
  ActivityIndicator, Alert, Linking, Platform, Pressable, ScrollView, StyleSheet, Text, View, useColorScheme, type StyleProp, type TextStyle,
  type ViewStyle,
} from "react-native";
import { SafeAreaView } from "react-native-safe-area-context";

import { playArabic } from "@/lib/audio";
import type { Audio } from "@/lib/types";

export const palette = {
  light: { bg: "#faf8f3", card: "#ffffff", text: "#1b2a4a", muted: "#5f6b80", border: "#e4e0d6", primary: "#1b2a4a",
           primaryText: "#fffdf7", accent: "#0f9b75", accentSoft: "#e3f5ee", danger: "#c0392b", warnSoft: "#fff4e0" },
  dark: { bg: "#0f1626", card: "#17213a", text: "#eef1f7", muted: "#9aa6bd", border: "#26324f", primary: "#3fc79e",
          primaryText: "#0f1626", accent: "#3fc79e", accentSoft: "#163b33", danger: "#ff7b6b", warnSoft: "#3a2d12" },
};

export function useTheme() {
  return palette[useColorScheme() === "dark" ? "dark" : "light"];
}

export function Screen({ children, scroll = true, style }: { children: ReactNode; scroll?: boolean; style?: StyleProp<ViewStyle> }) {
  const t = useTheme();
  const inner = <View style={[styles.screen, style]}>{children}</View>;
  return (
    <SafeAreaView style={{ flex: 1, backgroundColor: t.bg }} edges={["left", "right"]}>
      {scroll ? <ScrollView contentContainerStyle={{ paddingBottom: 32 }} keyboardShouldPersistTaps="handled">{inner}</ScrollView> : inner}
    </SafeAreaView>
  );
}

export function Card({ children, style }: { children: ReactNode; style?: StyleProp<ViewStyle> }) {
  const t = useTheme();
  return <View style={[styles.card, { backgroundColor: t.card, borderColor: t.border }, style]}>{children}</View>;
}

export function T({ children, style, muted, bold, size = 16, testID }: { children: ReactNode; style?: StyleProp<TextStyle>; muted?: boolean; bold?: boolean; size?: number; testID?: string }) {
  const t = useTheme();
  return <Text testID={testID} style={[{ color: muted ? t.muted : t.text, fontSize: size, lineHeight: size * 1.5, fontWeight: bold ? "700" : "400" }, style]}>{children}</Text>;
}

export function H({ children, level = 1 }: { children: ReactNode; level?: 1 | 2 | 3 }) {
  return <T bold size={level === 1 ? 24 : level === 2 ? 20 : 17} style={{ marginBottom: 6 }}>{children}</T>;
}

/** Arabic is always its own right-to-left block. */
export function Arabic({ children, size = 26, style }: { children: string; size?: number; style?: StyleProp<TextStyle> }) {
  const t = useTheme();
  return (
    <Text style={[{ color: t.text, fontSize: size, lineHeight: size * 1.7, writingDirection: "rtl", textAlign: "right" }, style]}
          accessibilityLanguage="ar">
      {children}
    </Text>
  );
}

export function Button({ title, onPress, variant = "primary", disabled, testID }: {
  title: string; onPress: () => void; variant?: "primary" | "outline" | "accent"; disabled?: boolean; testID?: string;
}) {
  const t = useTheme();
  const bg = variant === "primary" ? t.primary : variant === "accent" ? t.accent : "transparent";
  const fg = variant === "outline" ? t.text : t.primaryText;
  return (
    <Pressable testID={testID} accessibilityRole="button" accessibilityState={{ disabled: !!disabled }} onPress={onPress}
               disabled={disabled}
               style={({ pressed }) => [styles.button, { backgroundColor: bg, borderColor: variant === "outline" ? t.border : bg,
                                                         opacity: disabled ? 0.5 : pressed ? 0.85 : 1 }]}>
      <Text style={{ color: fg, fontSize: 16, fontWeight: "600" }}>{title}</Text>
    </Pressable>
  );
}

/** Shown when the phone has no Arabic text-to-speech voice and the word has no recording yet. */
export function explainMissingVoice() {
  const openSettings = () => {
    if (Platform.OS === "android") {
      Linking.sendIntent("com.android.settings.TTS_SETTINGS").catch(() => void Linking.openSettings());
    } else void Linking.openSettings();
  };
  Alert.alert(
    "আরবি কণ্ঠ ইনস্টল করা নেই",
    "এই শব্দের রেকর্ড করা অডিও এখনো নেই, আর আপনার ফোনে আরবি পড়ার কণ্ঠও নেই।\n\n" +
      "ঠিক করতে: সেটিংস → \"Text-to-speech output\" → Google ইঞ্জিনের পাশে ⚙️ → \"Install voice data\" → " +
      "\"Arabic\" ডাউনলোড করুন। তারপর আবার 🔊 চাপুন।",
    [{ text: "পরে", style: "cancel" }, { text: "সেটিংস খুলুন", onPress: openSettings }],
  );
}

export function ListenButton({ text, audio, purpose = "main", label = "🔊" }: { text: string; audio?: Audio[]; purpose?: "main" | "example"; label?: string }) {
  const t = useTheme();
  return (
    <Pressable accessibilityRole="button" accessibilityLabel="শুনুন" onPress={() => {
                 void playArabic(text, audio, { purpose }).then((r) => { if (r === "no-voice") explainMissingVoice(); });
               }}
               hitSlop={8} style={[styles.listen, { borderColor: t.accent, backgroundColor: t.accentSoft }]}>
      <Text style={{ fontSize: 16 }}>{label}</Text>
    </Pressable>
  );
}

export function Loading() {
  const t = useTheme();
  return <View style={styles.center}><ActivityIndicator color={t.accent} size="large" /></View>;
}

export function ErrorView({ message, onRetry }: { message: string; onRetry?: () => void }) {
  return (
    <View style={[styles.center, { gap: 12 }]}>
      <T muted style={{ textAlign: "center" }}>{message}</T>
      {onRetry && <Button title="আবার চেষ্টা করুন" variant="outline" onPress={onRetry} />}
    </View>
  );
}

export function OfflineBanner({ offline }: { offline?: boolean }) {
  const t = useTheme();
  if (!offline) return null;
  return (
    <View style={{ backgroundColor: t.warnSoft, padding: 10, borderRadius: 10, marginBottom: 12 }}>
      <T size={14}>📴 ইন্টারনেট নেই — আগে খোলা কনটেন্ট দেখাচ্ছি।</T>
    </View>
  );
}

const styles = StyleSheet.create({
  screen: { padding: 16, gap: 12 },
  card: { borderWidth: 1, borderRadius: 16, padding: 14, gap: 8 },
  button: { minHeight: 48, borderRadius: 12, borderWidth: 1, alignItems: "center", justifyContent: "center", paddingHorizontal: 16 },
  listen: { width: 40, height: 40, borderRadius: 20, borderWidth: 1, alignItems: "center", justifyContent: "center" },
  center: { flex: 1, alignItems: "center", justifyContent: "center", padding: 24, minHeight: 200 },
});
