import { Redirect, Tabs } from "expo-router";
import { Text } from "react-native";

import { Loading, useTheme } from "@/components/ui";
import { useAuth } from "@/lib/auth";

const icon = (emoji: string) => function TabIcon() {
  return <Text style={{ fontSize: 20 }}>{emoji}</Text>;
};

export default function TabsLayout() {
  const { user, loading } = useAuth();
  const t = useTheme();
  if (loading) return <Loading />;
  if (!user) return <Redirect href="/login" />;
  return (
    <Tabs screenOptions={{ tabBarActiveTintColor: t.accent, headerStyle: { backgroundColor: t.card }, headerTintColor: t.text,
                           tabBarStyle: { backgroundColor: t.card } }}>
      <Tabs.Screen name="index" options={{ title: "আজ", tabBarIcon: icon("🏠") }} />
      <Tabs.Screen name="courses" options={{ title: "কোর্স", tabBarIcon: icon("📚") }} />
      <Tabs.Screen name="saudi" options={{ title: "সৌদি", tabBarIcon: icon("🗣️") }} />
      <Tabs.Screen name="revision" options={{ title: "রিভিশন", tabBarIcon: icon("🔁") }} />
      <Tabs.Screen name="more" options={{ title: "আরও", tabBarIcon: icon("☰") }} />
    </Tabs>
  );
}
