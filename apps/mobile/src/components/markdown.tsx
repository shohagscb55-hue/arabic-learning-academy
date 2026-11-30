import { Text, View } from "react-native";

import { parseMarkdown, type Inline } from "@/lib/markdown";

import { Arabic, ListenButton, T, useTheme } from "./ui";

function Line({ inline }: { inline: Inline[] }) {
  const t = useTheme();
  return (
    <Text style={{ color: t.text, fontSize: 16, lineHeight: 26 }}>
      {inline.map((p, i) => <Text key={i} style={p.bold ? { fontWeight: "700" } : undefined}>{p.text}</Text>)}
    </Text>
  );
}

/** Lesson Markdown: Arabic-only lines are large RTL lines with a listen button. */
export function Markdown({ children }: { children: string }) {
  return (
    <View style={{ gap: 10 }}>
      {parseMarkdown(children).map((b, i) => {
        if (b.type === "heading") return <T key={i} bold size={b.level === 2 ? 19 : 17}>{b.text}</T>;
        if (b.type === "arabic") {
          return (
            <View key={i} style={{ flexDirection: "row", alignItems: "center", justifyContent: "flex-end", gap: 10 }}>
              <ListenButton text={b.text} />
              <Arabic size={28}>{b.text}</Arabic>
            </View>
          );
        }
        if (b.type === "list") {
          return (
            <View key={i} style={{ gap: 4 }}>
              {b.items.map((item, j) => (
                <View key={j} style={{ flexDirection: "row", gap: 6 }}>
                  <T>{b.ordered ? `${j + 1}.` : "•"}</T>
                  <View style={{ flex: 1 }}><Line inline={item} /></View>
                </View>
              ))}
            </View>
          );
        }
        return <Line key={i} inline={b.inline} />;
      })}
    </View>
  );
}
