"use client";

import { useEffect, useRef, useState, type KeyboardEvent, type SubmitEvent } from "react";

import { Answer, type Exchange } from "@/components/Answer";
import { canRetry, describe, isAbort, streamChat } from "@/lib/api";
import { MAX_QUESTION_LENGTH } from "@/lib/files";

/** The conversation. Every question is answered on its own; nothing is kept after a reload. */
export function ChatWindow({ hasDocuments }: { hasDocuments: boolean }) {
  const [exchanges, setExchanges] = useState<Exchange[]>([]);
  const [draft, setDraft] = useState("");
  const [busy, setBusy] = useState(false);
  const request = useRef<AbortController>(null);
  const end = useRef<HTMLDivElement>(null);
  const field = useRef<HTMLTextAreaElement>(null);
  const follow = useRef(true);
  const nextId = useRef(0);

  useEffect(() => () => request.current?.abort(), []);

  // Keeps up with the answer, unless the reader has scrolled away from it.
  useEffect(() => {
    const check = () => {
      const { scrollHeight } = document.documentElement;
      follow.current = scrollHeight - window.innerHeight - window.scrollY < 120;
    };
    window.addEventListener("scroll", check, { passive: true });
    return () => window.removeEventListener("scroll", check);
  }, []);
  useEffect(() => {
    if (exchanges.length && follow.current) end.current?.scrollIntoView({ block: "end" });
  }, [exchanges]);

  async function ask(question: string) {
    const controller = new AbortController();
    request.current = controller;
    const id = nextId.current++;
    const update = (change: (exchange: Exchange) => Partial<Exchange>) =>
      setExchanges((all) =>
        all.map((exchange) =>
          exchange.id === id ? { ...exchange, ...change(exchange) } : exchange,
        ),
      );

    follow.current = true;
    setBusy(true);
    setExchanges((all) => [...all, { id, question, status: "searching", text: "", sources: [] }]);
    try {
      for await (const event of streamChat(question, controller.signal)) {
        if (event.name === "sources") {
          update(() => ({ status: "writing", sources: event.data.sources }));
        } else if (event.name === "token") {
          update(({ text }) => ({ text: text + event.data.text }));
        } else {
          update(() => ({ status: "done", summary: event.data }));
        }
      }
    } catch (error) {
      update(() =>
        isAbort(error)
          ? { status: "stopped" }
          : { status: "failed", error: describe(error), retry: canRetry(error) },
      );
    } finally {
      setBusy(false);
    }
  }

  function send() {
    const question = draft.trim();
    if (!question || busy || !hasDocuments) return;
    setDraft("");
    void ask(question);
  }

  function submit(event: SubmitEvent) {
    event.preventDefault();
    send();
  }

  function onKeyDown(event: KeyboardEvent) {
    // isComposing: Enter also picks a word when writing Japanese or Chinese.
    if (event.key === "Enter" && !event.shiftKey && !event.nativeEvent.isComposing) {
      event.preventDefault();
      send();
    }
  }

  const last = exchanges.at(-1);
  return (
    <div className="flex min-h-[70dvh] flex-1 flex-col lg:min-h-dvh">
      <div className="mx-auto w-full max-w-3xl flex-1 px-4 py-8 sm:px-8 lg:py-12">
        {exchanges.length === 0 ? (
          <div className="flex h-full flex-col justify-center py-8">
            <h2 className="text-2xl font-semibold tracking-tight text-balance sm:text-3xl">
              {hasDocuments ? "What do you want to know?" : "Add a document to start"}
            </h2>
            <p className="mt-3 max-w-prose text-pretty text-muted">
              {hasDocuments
                ? "Answers come only from your documents. Every number in an answer opens the passage it is based on."
                : "Upload a PDF, Word or text file. Then ask questions about it, and check every answer against the passage it comes from."}
            </p>
          </div>
        ) : (
          <div className="space-y-12">
            {exchanges.map((exchange) => (
              <Answer
                key={exchange.id}
                exchange={exchange}
                onRetry={exchange === last && !busy ? () => void ask(exchange.question) : undefined}
              />
            ))}
          </div>
        )}
      </div>

      <div className="sticky bottom-0 bg-page/95 px-4 pt-2 pb-4 backdrop-blur-sm sm:px-8">
        <form
          onSubmit={submit}
          className="mx-auto flex w-full max-w-3xl items-end gap-2 rounded-2xl border border-field bg-surface p-2 focus-within:border-accent focus-within:ring-2 focus-within:ring-accent"
        >
          <label className="sr-only" htmlFor="question">
            Your question
          </label>
          <textarea
            id="question"
            ref={field}
            rows={1}
            value={draft}
            onChange={(event) => setDraft(event.target.value)}
            onKeyDown={onKeyDown}
            disabled={!hasDocuments}
            maxLength={MAX_QUESTION_LENGTH}
            placeholder={hasDocuments ? "Ask about your documents" : "Add a document first"}
            className="field-sizing-content max-h-40 min-h-10 flex-1 resize-none bg-transparent px-2.5 py-2 text-base outline-none placeholder:text-muted disabled:cursor-not-allowed"
          />
          {busy ? (
            <button
              type="button"
              onClick={() => {
                request.current?.abort();
                field.current?.focus();
              }}
              className="h-10 rounded-xl bg-sunken px-4 font-medium hover:bg-line"
            >
              Stop
            </button>
          ) : (
            <button
              type="submit"
              disabled={!draft.trim() || !hasDocuments}
              className="h-10 rounded-xl bg-accent px-4 font-medium text-accent-ink transition-opacity disabled:cursor-not-allowed disabled:opacity-40"
            >
              Ask
            </button>
          )}
        </form>
        <p className="mx-auto mt-2 w-full max-w-3xl px-2 text-xs text-muted">
          Each question is answered on its own. Answers are written by AI and can be wrong.
        </p>
      </div>
      <div ref={end} />
    </div>
  );
}
