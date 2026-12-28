import { formatCost, formatDuration, formatNumber } from "@/lib/format";
import type { AnswerSummary } from "@/lib/types";

/** What an answer took. The details help to find it in the backend's logs. */
export function TokenUsage({ summary }: { summary: AnswerSummary }) {
  const { usage } = summary;
  const known = (tokens: number | null) =>
    tokens === null ? "not reported" : formatNumber(tokens);
  const rows = [
    ["Question, to search", known(usage.embedding_tokens)],
    ["Prompt with sources", known(usage.prompt_tokens)],
    ["Answer", known(usage.completion_tokens)],
    ["Model", summary.model ?? "not used"],
    ["Prompt version", summary.prompt_version ?? "not used"],
    ["Request ID", summary.request_id],
  ];
  return (
    <details className="text-xs text-muted">
      <summary className="w-fit rounded tabular-nums hover:text-ink">
        {formatNumber(usage.total_tokens)} tokens · {formatCost(usage.cost_usd)} ·{" "}
        {formatDuration(summary.latency_ms)}
      </summary>
      <dl className="mt-2 grid w-fit grid-cols-[auto_auto] gap-x-6 gap-y-1 tabular-nums">
        {rows.map(([name, value]) => (
          <div key={name} className="contents">
            <dt>{name}</dt>
            <dd className="text-ink wrap-anywhere">{value}</dd>
          </div>
        ))}
      </dl>
      <p className="mt-2 max-w-prose">The cost is an estimate from list prices.</p>
    </details>
  );
}
