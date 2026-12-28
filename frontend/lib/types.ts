/** What the backend sends. Matches backend/store.py, retrieval.py and streaming.py. */

export type StoredDocument = {
  id: string;
  filename: string;
  /** Only a PDF has pages. */
  pages: number | null;
  chunks: number;
  uploaded_at: string;
};

export type Source = {
  /** What the answer cites it as: [Chunk 1]. */
  number: number;
  document_id: string;
  filename: string;
  page: number | null;
  chunk_index: number;
  text: string;
  /** Cosine distance to the question: 0 is the same text, 1 is unrelated. */
  distance: number;
};

export type Usage = {
  embedding_tokens: number;
  /** Null when the model's server doesn't report it. */
  prompt_tokens: number | null;
  completion_tokens: number | null;
  total_tokens: number;
  /** Null when the model's price isn't known. */
  cost_usd: number | null;
};

export type AnswerSummary = {
  request_id: string;
  citations: number[];
  guardrail_triggered: boolean;
  /** The answer reached the length limit. */
  truncated: boolean;
  model: string | null;
  prompt_version: string | null;
  latency_ms: number;
  usage: Usage;
};

export type Failure = { code: string; message: string; request_id: string | null };

export type ChatEvent =
  | { name: "sources"; data: { sources: Source[] } }
  | { name: "token"; data: { text: string } }
  | { name: "done"; data: AnswerSummary }
  | { name: "error"; data: Failure };
