import type { ReactNode } from "react";

// Agent answers come as a small Markdown subset: paragraphs, **bold**, *italics*,
// "-" and "1." lists, and line breaks. This renders that subset as React elements only,
// so any HTML in the text stays plain text.

const BULLET = /^\s*[-*•]\s+(.*)$/;
const NUMBERED = /^\s*(\d+)[.)]\s+(.*)$/;
const INLINE =
  /\*\*(.+?)\*\*|__(.+?)__|(?<![\w*])\*(?![\s*])(.+?)(?<!\s)\*(?![\w*])|(?<!\w)_(?![\s_])(.+?)(?<!\s)_(?!\w)/g;

type Block =
  | { kind: "paragraph"; lines: string[] }
  | { kind: "list"; ordered: boolean; start: number; items: string[] };

function blocks(text: string): Block[] {
  const result: Block[] = [];
  for (const line of text.replace(/\r\n?/g, "\n").split("\n")) {
    const last = result.at(-1);
    if (line.trim() === "") {
      result.push({ kind: "paragraph", lines: [] });
      continue;
    }
    const numbered = line.match(NUMBERED);
    const bullet = numbered ? null : line.match(BULLET);
    if (numbered || bullet) {
      const ordered = numbered !== null;
      const itemText = numbered ? numbered[2] : (bullet?.[1] ?? "");
      if (last?.kind === "list" && last.ordered === ordered) {
        last.items.push(itemText);
      } else {
        const start = numbered ? Number(numbered[1]) : 1;
        result.push({ kind: "list", ordered, start, items: [itemText] });
      }
    } else if (last?.kind === "list") {
      // A wrapped line continues the list item above it.
      last.items[last.items.length - 1] += ` ${line.trim()}`;
    } else if (last?.kind === "paragraph") {
      last.lines.push(line);
    } else {
      result.push({ kind: "paragraph", lines: [line] });
    }
  }
  return result.filter(
    (block) => block.kind === "list" || block.lines.length > 0,
  );
}

function inline(text: string): ReactNode[] {
  const nodes: ReactNode[] = [];
  let cursor = 0;
  for (const match of text.matchAll(INLINE)) {
    const index = match.index ?? 0;
    if (index > cursor) nodes.push(text.slice(cursor, index));
    const [, bold, boldAlt, italic, italicAlt] = match;
    nodes.push(
      bold !== undefined || boldAlt !== undefined ? (
        <strong key={index} className="font-bold">
          {bold ?? boldAlt}
        </strong>
      ) : (
        <em key={index}>{italic ?? italicAlt}</em>
      ),
    );
    cursor = index + match[0].length;
  }
  if (cursor < text.length) nodes.push(text.slice(cursor));
  return nodes;
}

function paragraphLines(lines: string[]): ReactNode[] {
  return lines.flatMap((line, index) =>
    index === 0
      ? inline(line)
      : [<br key={`br-${String(index)}`} />, ...inline(line)],
  );
}

/** Shows an agent answer with its paragraphs, lists and emphasis. */
export function AgentText({
  text,
  className = "",
}: {
  text: string;
  className?: string;
}) {
  return (
    <div className={`flex flex-col gap-2 ${className}`}>
      {blocks(text).map((block, index) => {
        const key = String(index);
        if (block.kind === "paragraph") {
          return <p key={key}>{paragraphLines(block.lines)}</p>;
        }
        const items = block.items.map((item, itemIndex) => (
          <li key={String(itemIndex)} className="pl-1">
            {inline(item)}
          </li>
        ));
        return block.ordered ? (
          <ol
            key={key}
            start={block.start}
            className="flex list-decimal flex-col gap-1 pl-5"
          >
            {items}
          </ol>
        ) : (
          <ul key={key} className="flex list-disc flex-col gap-1 pl-5">
            {items}
          </ul>
        );
      })}
    </div>
  );
}

/** One plain line for lists and previews: Markdown marks and line breaks removed. */
export function plainPreview(text: string): string {
  return text
    .split("\n")
    .map((line) => line.replace(NUMBERED, "$1. $2").replace(BULLET, "$1"))
    .join(" ")
    .replace(INLINE, (_match, bold, boldAlt, italic, italicAlt) =>
      String(bold ?? boldAlt ?? italic ?? italicAlt),
    )
    .replace(/\s+/g, " ")
    .trim();
}
