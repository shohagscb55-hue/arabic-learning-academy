import { Link, Redirect } from "expo-router";
import { useState } from "react";

import { Field } from "@/components/field";
import { Arabic, Button, H, Screen, T, useTheme } from "@/components/ui";
import { errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function LoginScreen() {
  const { user, signIn, startAsGuest } = useAuth();
  const t = useTheme();
  const [login, setLogin] = useState("");
  const [password, setPassword] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (user) return <Redirect href="/" />;

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await signIn(login.trim(), password);
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  async function guest() {
    setBusy(true);
    setError(null);
    try {
      await startAsGuest();
    } catch (e) {
      setError(errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <Arabic size={30}>أَهْلًا وَسَهْلًا</Arabic>
      <H>আরবি একাডেমিতে স্বাগতম</H>
      <Field label="ইমেইল, মোবাইল নম্বর বা ইউজারনেম" value={login} onChangeText={setLogin} testID="login" keyboard="email-address" />
      <Field label="পাসওয়ার্ড" value={password} onChangeText={setPassword} secure testID="password" />
      {error && <T testID="login-error" style={{ color: t.danger }}>{error}</T>}
      <Button title={busy ? "অপেক্ষা করুন…" : "লগইন"} onPress={submit} disabled={busy || !login || !password} testID="submit" />
      <Button title="অ্যাকাউন্ট ছাড়াই শুরু করুন" variant="outline" onPress={guest} disabled={busy} testID="guest" />
      <Link href="/register"><T style={{ color: t.accent }}>নতুন অ্যাকাউন্ট খুলুন</T></Link>
    </Screen>
  );
}
