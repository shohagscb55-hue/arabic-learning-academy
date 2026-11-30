import { Redirect } from "expo-router";
import { useState } from "react";

import { Field } from "@/components/field";
import { Button, H, Screen, T, useTheme } from "@/components/ui";
import { ApiError, errorText } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function RegisterScreen() {
  const { user, register } = useAuth();
  const t = useTheme();
  const [form, setForm] = useState({ display_name: "", email: "", username: "", password: "" });
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);
  if (user) return <Redirect href="/" />;
  const set = (k: keyof typeof form) => (v: string) => setForm((f) => ({ ...f, [k]: v }));

  async function submit() {
    setBusy(true);
    setError(null);
    try {
      await register({ ...form, email: form.email.trim() || undefined, username: form.username.trim() || form.email.split("@")[0] });
    } catch (e) {
      setError(e instanceof ApiError ? e.field("email") || e.field("password") || e.field("username") || e.messageBn : errorText(e));
    } finally {
      setBusy(false);
    }
  }

  return (
    <Screen>
      <H>নতুন অ্যাকাউন্ট</H>
      <Field label="আপনার নাম" value={form.display_name} onChangeText={set("display_name")} />
      <Field label="ইমেইল" value={form.email} onChangeText={set("email")} keyboard="email-address" testID="email" />
      <Field label="ইউজারনেম (ঐচ্ছিক)" value={form.username} onChangeText={set("username")} />
      <Field label="পাসওয়ার্ড (কমপক্ষে ৮ অক্ষর)" value={form.password} onChangeText={set("password")} secure testID="password" />
      {error && <T style={{ color: t.danger }}>{error}</T>}
      <Button title={busy ? "অপেক্ষা করুন…" : "অ্যাকাউন্ট খুলুন"} onPress={submit} disabled={busy || !form.email || !form.password} />
    </Screen>
  );
}
