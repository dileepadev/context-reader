import { useRef } from "react";

import { CitationMark, SourceCitation } from "@/components/SourceCitation";
import { TokenUsage } from "@/components/TokenUsage";
import { citedNumbers, splitAnswer, withoutOpenBracket } from "@/lib/citations";
import { formatCount } from "@/lib/format";
import type { AnswerSummary, Source } from "@/lib/types";

export type Exchange = {
  id: number;
  question: string;
  status: "searching" | "writing" | "done" | "stopped" | "failed";
  text: string;
  sources: Source[];
  summary?: AnswerSummary;
  error?: string;
  /** False when the same question would fail again. */
  retry?: boolean;
};

/** A question and its answer, in every state it can be in. */
export function Answer({ exchange, onRetry }: { exchange: Exchange; onRetry?: () => void }) {
  const passages = useRef(new Map<number, HTMLDetailsElement>());
  const { status, sources, summary } = exchange;
  const busy = status === "searching" || status === "writing";

  const text = status === "writing" ? withoutOpenBracket(exchange.text) : exchange.text;
  const parts = splitAnswer(
    text,
    sources.map((source) => source.number),
  );
  const cited = citedNumbers(parts);
  const isCited = (source: Source) => cited.includes(source.number);
  const others = sources.filter((source) => !isCited(source));

  function open(number: number) {
    const passage = passages.current.get(number);
    if (!passage) return;
    passage.open = true;
    passage.querySelector("summary")?.focus({ preventScroll: true });
    passage.scrollIntoView({ block: "nearest" });
  }

  const show = (source: Source) => (
    <li key={source.number}>
      <SourceCitation
        source={source}
        ref={(element) => {
          if (element) passages.current.set(source.number, element);
          return () => void passages.current.delete(source.number);
        }}
      />
    </li>
  );

  return (
    <article className="space-y-4">
      <h2 className="ml-auto w-fit max-w-[85%] rounded-2xl rounded-br-md bg-accent px-4 py-2.5 wrap-anywhere whitespace-pre-wrap text-accent-ink">
        <span className="sr-only">You asked: </span>
        {exchange.question}
      </h2>

      {/* Read out once the answer is complete, not word by word. */}
      <div aria-live="polite" aria-busy={busy} className="space-y-4">
        {status === "searching" && <Waiting>Searching your documents</Waiting>}
        {status === "writing" && !text && <Waiting>Reading the passages</Waiting>}

        {text && (
          <p className="max-w-prose leading-relaxed wrap-anywhere whitespace-pre-wrap">
            {parts.map((part, index) =>
              "text" in part
                ? part.text
                : part.citations.map((number) => {
                    const source = sources.find((candidate) => candidate.number === number);
                    return (
                      source && (
                        <CitationMark
                          key={`${index}-${number}`}
                          source={source}
                          onOpen={() => open(number)}
                        />
                      )
                    );
                  }),
            )}
            {status === "writing" && (
              <span
                aria-hidden
                className="ml-0.5 inline-block h-4 w-0.5 animate-pulse bg-accent align-text-bottom motion-reduce:animate-none"
              />
            )}
          </p>
        )}

        {status === "stopped" && <Note>You stopped this answer.</Note>}
        {summary?.truncated && <Note>This answer reached the length limit and is cut off.</Note>}
        {status === "done" && sources.length > 0 && cited.length === 0 && (
          <Note>This answer names no source. Check it before you rely on it.</Note>
        )}
        {status === "failed" && (
          <div className="flex w-fit flex-wrap items-center gap-x-4 gap-y-2 rounded-lg bg-danger-soft px-4 py-3 text-sm text-danger">
            <p>{exchange.error}</p>
            {onRetry && exchange.retry && (
              <button type="button" onClick={onRetry} className="rounded font-semibold underline">
                Ask again
              </button>
            )}
          </div>
        )}
      </div>

      {cited.length > 0 && (
        <section aria-label="Sources">
          <ul className="space-y-2">{sources.filter(isCited).map(show)}</ul>
        </section>
      )}
      {status === "done" && others.length > 0 && (
        <details className="text-sm">
          <summary className="w-fit rounded text-muted hover:text-ink">
            {formatCount(others.length, "passage")} found but not cited
          </summary>
          <ul className="mt-2 space-y-2">{others.map(show)}</ul>
        </details>
      )}
      {summary && <TokenUsage summary={summary} />}
    </article>
  );
}

function Waiting({ children }: { children: string }) {
  return (
    <p className="flex items-center gap-2.5 text-muted">
      <span
        aria-hidden
        className="size-2 animate-pulse rounded-full bg-accent motion-reduce:animate-none"
      />
      {children}…
    </p>
  );
}

function Note({ children }: { children: string }) {
  return <p className="border-l-2 border-field pl-3 text-sm text-muted">{children}</p>;
}
