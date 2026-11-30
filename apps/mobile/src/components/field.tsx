import { TextInput } from "react-native";

import { T, useTheme } from "./ui";

export function Field({ label, value, onChangeText, secure, testID, keyboard }: {
  label: string; value: string; onChangeText: (v: string) => void; secure?: boolean; testID?: string;
  keyboard?: "default" | "email-address" | "phone-pad";
}) {
  const t = useTheme();
  return (
    <>
      <T bold size={14}>{label}</T>
      <TextInput testID={testID} value={value} onChangeText={onChangeText} secureTextEntry={secure} autoCapitalize="none"
                 keyboardType={keyboard ?? "default"} accessibilityLabel={label}
                 style={{ borderWidth: 1, borderColor: t.border, borderRadius: 12, padding: 12, fontSize: 16, color: t.text,
                          backgroundColor: t.card }} />
    </>
  );
}
