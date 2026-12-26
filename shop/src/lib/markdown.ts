/** The small subset of Markdown used by the content pages: "## " headings, "- " lists and paragraphs. No HTML passes through. */
export type Block = { type: "heading"; text: string; id: string } | { type: "list"; items: string[] } | { type: "paragraph"; text: string };

export function parseBlocks(source: string, prefix = "s"): Block[] {
  const blocks: Block[] = [];
  for (const chunk of source.replaceAll("\r", "").split(/\n{2,}/)) {
    let paragraph: string[] = [];
    const flush = () => {
      if (paragraph.length) blocks.push({ type: "paragraph", text: paragraph.join(" ") });
      paragraph = [];
    };
    for (const line of chunk.split("\n").map((l) => l.trim()).filter(Boolean)) {
      if (line.startsWith("## ")) {
        flush();
        blocks.push({ type: "heading", text: line.slice(3), id: `${prefix}-${blocks.filter((b) => b.type === "heading").length + 1}` });
      } else if (line.startsWith("- ")) {
        flush();
        const last = blocks.at(-1);
        if (last?.type === "list") last.items.push(line.slice(2));
        else blocks.push({ type: "list", items: [line.slice(2)] });
      } else paragraph.push(line);
    }
    flush();
  }
  return blocks;
}
