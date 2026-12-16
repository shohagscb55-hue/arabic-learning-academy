import { router } from "expo-router";
import { useState } from "react";
import { Switch, View } from "react-native";

import { Button, Card, H, Screen, T, useTheme } from "@/components/ui";
import { useAuth } from "@/lib/auth";
import { APP_VERSION } from "@/lib/config";
import { registerForPush, unregisterPush } from "@/lib/push";

export default function MoreScreen() {
  const { user, signOut } = useAuth();
  const t = useTheme();
  const [reminders, setReminders] = useState(false);
  const [note, setNote] = useState<string | null>(null);

  async function toggleReminders(on: boolean) {
    setReminders(on);
    try {
      if (on) {
        const token = await registerForPush();
        if (!token) {
          setReminders(false);
          setNote("নোটিফিকেশন চালু করা যায়নি (অনুমতি দেওয়া হয়নি, অথবা এটি পরীক্ষামূলক সংস্করণ)।");
        } else setNote("প্রতিদিন পড়া বাকি থাকলে সন্ধ্যায় মনে করিয়ে দেব।");
      } else {
        await unregisterPush();
        setNote(null);
      }
    } catch {
      setReminders(!on);
      setNote("এখন পরিবর্তন করা যায়নি। পরে চেষ্টা করুন।");
    }
  }

  return (
    <Screen>
      <Card>
        <H level={2}>AI শিক্ষক</H>
        <T muted>প্রশ্ন, কথোপকথন, ব্যাকরণ সংশোধন, উচ্চারণ ও রিভিশন — বাংলায়।</T>
        <Button title="AI শিক্ষক খুলুন" variant="accent" onPress={() => router.push("/ai")} />
      </Card>
      <Card>
        <H level={2}>আরবি টাইপিং</H>
        <T muted>আরবি লেখা শিখুন — প্রতিটি অক্ষর চাপলেই তার নাম শুনবেন। ৮ স্তরের পাঠ, টেস্ট আর অগ্রগতি।</T>
        <Button title="টাইপিং খুলুন" variant="accent" onPress={() => router.push("/typing")} testID="open-typing" />
      </Card>
      <Card>
        <View style={{ flexDirection: "row", alignItems: "center", justifyContent: "space-between" }}>
          <T bold>পড়ার রিমাইন্ডার</T>
          <Switch value={reminders} onValueChange={toggleReminders} trackColor={{ true: t.accent }} accessibilityLabel="পড়ার রিমাইন্ডার" />
        </View>
        {note && <T muted size={14}>{note}</T>}
      </Card>
      <Card>
        <T>{user?.display_name || user?.username}</T>
        <T muted size={14}>{user?.email ?? user?.phone ?? ""}</T>
        {user?.is_guest ? (
          <T muted size={14} testID="guest-note">অতিথি হিসেবে শিখছেন — অগ্রগতি এই ফোনে সংরক্ষিত থাকে।</T>
        ) : (
          <Button title="লগআউট" variant="outline" onPress={() => void signOut()} testID="logout" />
        )}
      </Card>
      <T muted size={12} style={{ textAlign: "center" }}>সংস্করণ {APP_VERSION}</T>
    </Screen>
  );
}
