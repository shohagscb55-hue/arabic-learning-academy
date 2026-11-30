/**
 * Small Markdown parser for lesson text (the subset the content uses): ## / ### headings, paragraphs,
 * **bold**, "- " and "1. " lists. Lines that are only Arabic become large right-to-left lines with audio.
 */
export type Inline = { text: string; bold: boolean };
export type MdBlock =
  | { type: "heading"; level: 2 | 3; text: string }
  | { type: "arabic"; text: string }
  | { type: "paragraph"; inline: Inline[] }
  | { type: "list"; ordered: boolean; items: Inline[][] };

const ARABIC = /[؀-ۿ]/;
const LATIN_OR_BENGALI = /[A-Za-zঀ-৿]/;

export function isArabicOnly(text: string) {
  return ARABIC.test(text) && !LATIN_OR_BENGALI.test(text);
}

export function inline(text: string): Inline[] {
  const out: Inline[] = [];
  const parts = text.split("**");
  parts.forEach((part, i) => {
    if (part) out.push({ text: part, bold: i % 2 === 1 });
  });
  return out;
}

export function parseMarkdown(md: string): MdBlock[] {
  const blocks: MdBlock[] = [];
  for (const chunk of (md || "").replace(/\r\n/g, "\n").split(/\n\s*\n/)) {
    const lines = chunk.split("\n").map((l) => l.trimEnd()).filter((l) => l.trim());
    if (!lines.length) continue;
    const first = lines[0].trim();
    const heading = /^(#{2,3})\s+(.*)$/.exec(first);
    if (heading) {
      blocks.push({ type: "heading", level: heading[1].length === 2 ? 2 : 3, text: heading[2].trim() });
      if (lines.length > 1) blocks.push(...parseMarkdown(lines.slice(1).join("\n")));
      continue;
    }
    if (lines.every((l) => /^\s*[-*]\s+/.test(l))) {
      blocks.push({ type: "list", ordered: false, items: lines.map((l) => inline(l.replace(/^\s*[-*]\s+/, ""))) });
      continue;
    }
    if (lines.every((l) => /^\s*\d+[.)]\s+/.test(l))) {
      blocks.push({ type: "list", ordered: true, items: lines.map((l) => inline(l.replace(/^\s*\d+[.)]\s+/, ""))) });
      continue;
    }
    const text = lines.join(" ").trim();
    blocks.push(isArabicOnly(text) ? { type: "arabic", text } : { type: "paragraph", inline: inline(text) });
  }
  return blocks;
}

/** "1.2.3" < "1.10.0" comparison for the forced-update check. */
export function versionLess(a: string, b: string) {
  const pa = a.split(".").map(Number);
  const pb = b.split(".").map(Number);
  for (let i = 0; i < Math.max(pa.length, pb.length); i++) {
    const x = pa[i] ?? 0;
    const y = pb[i] ?? 0;
    if (x !== y) return x < y;
  }
  return false;
}
