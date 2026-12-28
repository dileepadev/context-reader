import type { Ref } from "react";

import type { Source } from "@/lib/types";

/** The number after a statement. Opens the passage it was taken from. */
export function CitationMark({ source, onOpen }: { source: Source; onOpen: () => void }) {
  return (
    <button
      type="button"
      onClick={onOpen}
      aria-label={`Source ${source.number}: ${describePlace(source)}`}
      title={describePlace(source)}
      className="mx-0.5 inline-flex h-5 min-w-5 items-center justify-center rounded-md bg-accent-soft px-1 align-text-top text-xs font-semibold text-accent tabular-nums transition-colors hover:bg-accent hover:text-accent-ink"
    >
      {source.number}
    </button>
  );
}

/** A passage from a document, closed until someone wants to read it. */
export function SourceCitation({ source, ref }: { source: Source; ref?: Ref<HTMLDetailsElement> }) {
  return (
    <details ref={ref} className="group rounded-lg border border-line bg-surface">
      <summary className="flex list-none items-center gap-2.5 rounded-lg px-3 py-2.5 text-sm [&::-webkit-details-marker]:hidden">
        <span className="flex h-5 min-w-5 shrink-0 items-center justify-center rounded-md bg-accent-soft px-1 text-xs font-semibold text-accent tabular-nums">
          {source.number}
        </span>
        <span className="min-w-0 truncate font-medium">{source.filename}</span>
        {source.page && <span className="shrink-0 text-muted">page {source.page}</span>}
        <svg
          viewBox="0 0 16 16"
          aria-hidden
          className="ml-auto size-4 shrink-0 text-muted transition-transform group-open:rotate-180 motion-reduce:transition-none"
        >
          <path d="m4 6 4 4 4-4" fill="none" stroke="currentColor" strokeWidth="1.5" />
        </svg>
      </summary>
      <div className="border-t border-line px-3 py-3">
        {/* A focusable box, so the keyboard can scroll it. */}
        <blockquote
          tabIndex={0}
          aria-label={`Passage ${source.number}`}
          className="max-h-72 overflow-y-auto text-sm leading-relaxed wrap-anywhere whitespace-pre-wrap"
        >
          {source.text}
        </blockquote>
        <p className="mt-2 text-xs text-muted">
          Similarity to your question: {(1 - source.distance).toFixed(2)} of 1
        </p>
      </div>
    </details>
  );
}

function describePlace(source: Source): string {
  return source.page ? `${source.filename}, page ${source.page}` : source.filename;
}
