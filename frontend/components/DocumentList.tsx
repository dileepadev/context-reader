import { formatCount } from "@/lib/format";
import type { StoredDocument } from "@/lib/types";

type Props = {
  /** Null until the server has answered. */
  documents: StoredDocument[] | null;
  problem: string | null;
  onRetry: () => void;
};

export function DocumentList({ documents, problem, onRetry }: Props) {
  return (
    <section aria-labelledby="documents" className="mt-6">
      <h2 id="documents" className="text-sm font-medium text-muted">
        Your documents
      </h2>
      {problem ? (
        <div
          role="alert"
          className="mt-2 rounded-lg bg-danger-soft px-3 py-2.5 text-sm text-danger"
        >
          <p>{problem}</p>
          <button type="button" onClick={onRetry} className="mt-1 rounded font-semibold underline">
            Try again
          </button>
        </div>
      ) : documents === null ? (
        <div role="status" className="mt-3 space-y-3">
          <span className="sr-only">Loading your documents</span>
          {["w-4/5", "w-3/5"].map((width) => (
            <div
              key={width}
              className={`h-4 animate-pulse rounded bg-sunken motion-reduce:animate-none ${width}`}
            />
          ))}
        </div>
      ) : documents.length === 0 ? (
        <p className="mt-2 text-sm text-muted">Nothing here yet.</p>
      ) : (
        <ul className="mt-1 max-h-48 divide-y divide-line overflow-y-auto lg:max-h-none">
          {documents.map((document) => (
            <li key={document.id} className="py-2.5 text-sm">
              <p className="font-medium wrap-anywhere">{document.filename}</p>
              <p className="text-muted">
                {document.pages !== null && `${formatCount(document.pages, "page")}, `}
                {formatCount(document.chunks, "passage")}
              </p>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
