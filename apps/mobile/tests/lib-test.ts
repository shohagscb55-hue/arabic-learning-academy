import { mapIncomingPath } from "@/app/+native-intent";
import { isArabicOnly, parseMarkdown, versionLess } from "@/lib/markdown";

describe("markdown", () => {
  it("splits headings, Arabic lines, lists and bold text", () => {
    const blocks = parseMarkdown("## 'এটা' বলা\n\nكَتَبَ الوَلَدُ\n\n- এক\n- **দুই**\n\nসাধারণ **মোটা** লেখা");
    expect(blocks.map((b) => b.type)).toEqual(["heading", "arabic", "list", "paragraph"]);
    expect(blocks[2]).toEqual({ type: "list", ordered: false, items: [[{ text: "এক", bold: false }], [{ text: "দুই", bold: true }]] });
    expect(blocks[3]).toEqual({ type: "paragraph", inline: [{ text: "সাধারণ ", bold: false }, { text: "মোটা", bold: true }, { text: " লেখা", bold: false }] });
  });

  it("treats mixed Bengali/Arabic lines as normal paragraphs", () => {
    expect(isArabicOnly("هَذَا كِتَابٌ")).toBe(true);
    expect(isArabicOnly("উচ্চারণ: হাযা — هَذَا")).toBe(false);
  });

  it("compares versions numerically", () => {
    expect(versionLess("1.2.0", "1.10.0")).toBe(true);
    expect(versionLess("1.10.0", "1.2.0")).toBe(false);
    expect(versionLess("1.0", "1.0.0")).toBe(false);
  });
});

describe("deep links", () => {
  it.each([
    ["https://arabic.example.com/bn/lessons/12", "/lesson/12"],
    ["https://arabic.example.com/en/courses/foundations", "/course/foundations"],
    ["/ar/saudi", "/saudi"],
    ["/lessons/7/practice", "/practice/7"],
    ["arabicacademy://lesson/5", "/"],
    ["/revision", "/revision"],
    ["/bn/about", "/"],
  ])("%s -> %s", (input, expected) => {
    expect(mapIncomingPath(input)).toBe(expected);
  });

  it("maps the app scheme path form", () => {
    expect(mapIncomingPath("/lesson/5")).toBe("/lesson/5");
  });
});
