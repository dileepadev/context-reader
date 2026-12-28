export type AnswerPart = { text: string } | { citations: number[] };

// The same forms that find_citations() in backend/streaming.py understands.
const CITATION = /\[\s*chunks?\s+([^[\]]{1,60})\]/gi;

/** Splits an answer into text and citations. Numbers without a source stay as they are. */
export function splitAnswer(text: string, numbers: number[]): AnswerPart[] {
  const parts: AnswerPart[] = [];
  let position = 0;
  for (const match of text.matchAll(CITATION)) {
    const found = (match[1]?.match(/\d{1,3}/g) ?? []).map(Number);
    const citations = [...new Set(found)].filter((number) => numbers.includes(number));
    if (!citations.length) continue;
    if (match.index > position) parts.push({ text: text.slice(position, match.index) });
    parts.push({ citations });
    position = match.index + match[0].length;
  }
  if (position < text.length) parts.push({ text: text.slice(position) });
  return parts;
}

export function citedNumbers(parts: AnswerPart[]): number[] {
  return [...new Set(parts.flatMap((part) => ("citations" in part ? part.citations : [])))];
}

/** Hides a citation that is still being written, so that "[Chu" doesn't flash up. */
export function withoutOpenBracket(text: string): string {
  return text.replace(/\[[^\]\n]{0,60}$/, "");
}
