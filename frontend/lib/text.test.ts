import assert from "node:assert/strict";
import { test } from "node:test";

import { citedNumbers, splitAnswer, withoutOpenBracket } from "./citations.ts";
import { findProblem } from "./files.ts";
import { formatCost, formatCount, formatDuration } from "./format.ts";

test("citations are cut out of the text", () => {
  const parts = splitAnswer("Nine. [Chunk 2] Noon [Chunks 1, 3][chunk 2 and 1].", [1, 2, 3]);
  assert.deepEqual(parts, [
    { text: "Nine. " },
    { citations: [2] },
    { text: " Noon " },
    { citations: [1, 3] },
    { citations: [2, 1] },
    { text: "." },
  ]);
  assert.deepEqual(citedNumbers(parts), [2, 1, 3]);
});

test("numbers without a source stay text", () => {
  const text = "A [Chunk 9] b [1] c [Chunk x]";
  assert.deepEqual(splitAnswer(text, [1]), [{ text }]);
  assert.deepEqual(splitAnswer("Only [Chunk 1, Chunk 9]", [1]).at(-1), { citations: [1] });
  assert.deepEqual(splitAnswer("", [1]), []);
});

test("a citation is hidden until it is complete", () => {
  assert.equal(withoutOpenBracket("At noon. [Chu"), "At noon. ");
  assert.equal(withoutOpenBracket("At noon. [Chunk 1]"), "At noon. [Chunk 1]");
  assert.equal(withoutOpenBracket(`[${"x".repeat(80)}`), `[${"x".repeat(80)}`);
});

test("files are checked before they are sent", () => {
  assert.equal(findProblem({ name: "Report.PDF", size: 20_000_000 }), null);
  assert.match(findProblem({ name: "a.doc", size: 1 }) ?? "", /PDF, DOCX and TXT/);
  assert.match(findProblem({ name: "a.txt", size: 0 }) ?? "", /empty/);
  assert.match(findProblem({ name: "a.txt", size: 20_000_001 }) ?? "", /20 MB/);
});

test("costs, counts and times are readable", () => {
  assert.deepEqual([null, 0, 0.0000002, 0.0060002, 1.5].map(formatCost), [
    "cost unknown",
    "free",
    "under $0.0001",
    "$0.0060",
    "$1.50",
  ]);
  assert.deepEqual([formatCount(1, "page"), formatCount(1200, "page")], ["1 page", "1,200 pages"]);
  assert.deepEqual([formatDuration(850), formatDuration(2140)], ["850 ms", "2.1 s"]);
});
