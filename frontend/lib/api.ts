import { readEvents } from "./sse.ts";
import type { ChatEvent, Failure, StoredDocument } from "./types.ts";

/** A failure with a message that can be shown as it is. */
export class ApiError extends Error {
  code: string;
  requestId: string | null;

  constructor({ code, message, request_id }: Failure) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.requestId = request_id;
  }
}

/** True when the user stopped the request, which is not a failure. */
export function isAbort(error: unknown): boolean {
  return error instanceof DOMException && error.name === "AbortError";
}

// Asking the same again would be refused again.
const FINAL = ["prompt_injection", "question_too_long", "empty_question", "content_filtered"];

export function canRetry(error: unknown): boolean {
  return !(error instanceof ApiError && FINAL.includes(error.code));
}

/** Any error as text for the user. */
export function describe(error: unknown): string {
  return error instanceof ApiError ? error.message : "Something went wrong. Try again.";
}

export async function getDocuments(signal?: AbortSignal): Promise<StoredDocument[]> {
  return (await request("/documents", { signal })).json();
}

/** Uploads a file. `created` is false when the same file had been uploaded before. */
export async function uploadDocument(
  file: File,
  signal?: AbortSignal,
): Promise<{ document: StoredDocument; created: boolean }> {
  const body = new FormData();
  body.append("file", file);
  const response = await request("/upload", { method: "POST", body, signal });
  return { document: await response.json(), created: response.status === 201 };
}

/** Streams an answer. Every failure is thrown, also one that arrives as an `error` event. */
export async function* streamChat(
  question: string,
  signal?: AbortSignal,
): AsyncGenerator<Exclude<ChatEvent, { name: "error" }>> {
  const query = new URLSearchParams({ query: question });
  const response = await request(`/chat?${query}`, { signal, cache: "no-store" });
  if (response.body) {
    try {
      for await (const event of readEvents(response.body)) {
        if (event.name === "error") throw new ApiError(event.data);
        yield event;
        if (event.name === "done") return;
      }
    } catch (error) {
      if (error instanceof ApiError || isAbort(error)) throw error;
      // Falls through: the connection was lost while reading.
    }
  }
  throw new ApiError({
    code: "interrupted",
    message: "The connection was lost before the answer was complete. Try again.",
    request_id: response.headers.get("x-request-id"),
  });
}

async function request(path: string, init: RequestInit): Promise<Response> {
  let response: Response;
  try {
    response = await fetch(`${process.env.NEXT_PUBLIC_API_URL?.replace(/\/$/, "")}${path}`, init);
  } catch (error) {
    if (isAbort(error)) throw error;
    throw new ApiError({
      code: "unreachable",
      message: "The server can't be reached. Check that it is running, then try again.",
      request_id: null,
    });
  }
  if (response.ok) return response;
  const body = await response.json().catch(() => null);
  throw new ApiError(
    body?.error ?? {
      code: "http_error",
      message: `The server answered with an error (${response.status}). Try again.`,
      request_id: response.headers.get("x-request-id"),
    },
  );
}
