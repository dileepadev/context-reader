import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

import {
  ApiError,
  canRetry,
  describe,
  getDocuments,
  isAbort,
  streamChat,
  uploadDocument,
} from "./api.ts";
import { parseEvent, readEvents } from "./sse.ts";
import type { ChatEvent } from "./types.ts";

process.env.NEXT_PUBLIC_API_URL = "http://api.test/";
const realFetch = globalThis.fetch;
afterEach(() => {
  globalThis.fetch = realFetch;
});

const STREAM =
  'event: sources\ndata: {"sources": []}\n\n' +
  'event: token\ndata: {"text": "Zürich 🚲\\n\\nSecond"}\n\n' +
  'event: done\ndata: {"request_id": "r1", "citations": [1]}\n\n';

/** A body that arrives in pieces of `size` bytes, and then ends or fails. */
function body(text: string, size: number, failure?: Error): ReadableStream<Uint8Array> {
  const bytes = new TextEncoder().encode(text);
  let position = 0;
  return new ReadableStream({
    pull(controller) {
      if (position < bytes.length) {
        controller.enqueue(bytes.slice(position, (position += size)));
      } else if (failure) controller.error(failure);
      else controller.close();
    },
  });
}

function answer(response: Response | Error) {
  const calls: { url: string; init?: RequestInit }[] = [];
  globalThis.fetch = async (url, init) => {
    calls.push({ url: String(url), init });
    if (response instanceof Error) throw response;
    return response;
  };
  return calls;
}

async function collect(events: AsyncGenerator<ChatEvent>): Promise<ChatEvent[]> {
  const all: ChatEvent[] = [];
  for await (const event of events) all.push(event);
  return all;
}

async function failure(promise: Promise<unknown>): Promise<ApiError> {
  const error = await promise.then(
    () => assert.fail("should have failed"),
    (reason: unknown) => reason,
  );
  assert.ok(error instanceof ApiError, String(error));
  return error;
}

test("events split at any byte are read correctly", async () => {
  const bytes = new TextEncoder().encode(STREAM).length;
  for (let size = 1; size <= bytes; size++) {
    const events = await collect(readEvents(body(STREAM, size)));
    assert.deepEqual(
      events.map((event) => event.name),
      ["sources", "token", "done"],
      `in pieces of ${size}`,
    );
    assert.deepEqual(events[1]?.data, { text: "Zürich 🚲\n\nSecond" });
  }
});

test("comments and incomplete events are skipped", () => {
  assert.equal(parseEvent(": keep-alive"), null);
  assert.equal(parseEvent("event: token"), null);
});

test("stopping early cancels the response", async () => {
  let cancelled = false;
  const endless = new ReadableStream<Uint8Array>({
    pull: (controller) =>
      controller.enqueue(new TextEncoder().encode('event: token\ndata: {"text": "x"}\n\n')),
    cancel: () => void (cancelled = true),
  });
  for await (const event of readEvents(endless)) if (event) break;
  assert.equal(cancelled, true);
});

test("a question is sent encoded and its events are passed on", async () => {
  const calls = answer(new Response(body(STREAM, 7)));
  const events = await collect(streamChat("What's 5 & 6?"));
  assert.equal(calls[0]?.url, "http://api.test/chat?query=What%27s+5+%26+6%3F");
  assert.equal(events.at(-1)?.name, "done");
});

test("an error event is thrown with the server's message", async () => {
  const event = 'event: error\ndata: {"code": "busy", "message": "Later.", "request_id": "r2"}\n\n';
  answer(new Response(body(event, 100)));
  const error = await failure(collect(streamChat("x")));
  assert.deepEqual([error.code, error.message, error.requestId], ["busy", "Later.", "r2"]);
});

test("an answer that ends or breaks off without `done` is a failure", async () => {
  const half = STREAM.slice(0, STREAM.indexOf("event: done"));
  for (const reason of [undefined, new TypeError("network error")]) {
    answer(new Response(body(half, 10, reason)));
    assert.equal((await failure(collect(streamChat("x")))).code, "interrupted");
  }
});

test("stopping an answer is not reported as a failure", async () => {
  const abort = new DOMException("Stopped", "AbortError");
  for (const response of [abort, new Response(body(STREAM.slice(0, 40), 10, abort))]) {
    answer(response);
    await assert.rejects(collect(streamChat("x")), isAbort);
  }
});

test("errors from the server, a proxy and the network all have a message", async () => {
  const json = { error: { code: "empty_file", message: "This file is empty.", request_id: "r3" } };
  answer(Response.json(json, { status: 400 }));
  assert.equal((await failure(uploadDocument(new File([], "a.txt")))).message, json.error.message);

  answer(new Response("<h1>Bad gateway</h1>", { status: 502 }));
  assert.match((await failure(getDocuments())).message, /502/);

  answer(new TypeError("fetch failed"));
  const error = await failure(getDocuments());
  assert.equal(error.code, "unreachable");
  assert.equal(describe(error), error.message);
  assert.doesNotMatch(describe(new Error("secret detail")), /secret/);
});

test("a refused question is not worth repeating", () => {
  const error = (code: string) => new ApiError({ code, message: "", request_id: null });
  assert.equal(canRetry(error("prompt_injection")), false);
  assert.equal(canRetry(error("provider_busy")), true);
  assert.equal(canRetry(new Error()), true);
});

test("an upload says whether the file was new", async () => {
  for (const [status, created] of [
    [201, true],
    [200, false],
  ] as const) {
    const calls = answer(Response.json({ id: "d1" }, { status }));
    const result = await uploadDocument(new File(["x"], "a.txt"));
    assert.deepEqual(result, { document: { id: "d1" }, created });
    assert.ok(calls[0]?.init?.body instanceof FormData);
  }
});
