export type Mode = "sample" | "local" | "hybrid";
export type Health = {
  api: "ok";
  mode: Mode;
  database: string;
  pgvector: boolean | null;
  search_available: boolean;
  indexed_passages: number | null;
};
export type Passage = {
  rank: number;
  chunk_text: string;
  chunk_id?: number | string;
  document_id?: number | string;
  document_title?: string;
  prakas_no?: string;
  page_number?: number | string;
  source_filename?: string;
  source_url?: string;
  rrf_score?: number;
};
export type SearchResult = {
  query: string;
  results: Passage[];
  total_results: number;
  mode: Mode;
  // Older API responses and saved chats omit these fields.
  intent?:
    | "greeting"
    | "gratitude"
    | "acknowledgment"
    | "farewell"
    | "out_of_scope"
    | "unsupported_language"
    | "search";
  context?: { text: string; source_ranks: number[] };
  answer_status?: "answered" | "insufficient_evidence" | "unavailable";
  answer?: { section?: string; text: string; source_rank: number; quote: string }[];
  message?: string;
};
export type Turn = {
  id: string;
  query: string;
  created: number;
  limit: number;
  response?: SearchResult;
  error?: string;
};
export type Chat = { id: string; turns: Turn[] };
export const modeNames: Record<Mode, string> = {
  sample: "Sample collection",
  hybrid: "Hybrid search",
  local: "Local collection",
};

export function isSearchResult(value: unknown): value is SearchResult {
  if (!value || typeof value !== "object") return false;
  const data = value as Partial<SearchResult>;
  return (
    typeof data.mode === "string" &&
    data.mode in modeNames &&
    (data.message === undefined || typeof data.message === "string") &&
    Array.isArray(data.results) &&
    data.results.every(
      (item) =>
        typeof item?.chunk_text === "string" && Number.isInteger(item.rank),
    ) &&
    (data.answer_status === "answered"
      ? Array.isArray(data.answer) &&
        data.answer.length > 0 &&
        data.answer.every(
          (claim) =>
            typeof claim?.text === "string" &&
            (claim.section === undefined || typeof claim.section === "string") &&
            typeof claim.quote === "string" &&
            data.results?.some((hit) => hit.rank === claim.source_rank),
        )
      : data.answer === undefined &&
        (data.answer_status === undefined ||
          data.answer_status === "insufficient_evidence" ||
          data.answer_status === "unavailable"))
  );
}

const base =
  (process.env.NEXT_PUBLIC_API_BASE || "http://127.0.0.1:8000").replace(
    /\/$/,
    "",
  ) + "/api/v1";

export async function health(): Promise<Health> {
  const res = await fetch(base + "/health", {
    cache: "no-store",
    signal: AbortSignal.timeout(10000),
  });
  if (!res.ok) throw new Error("Unavailable");
  return res.json();
}

export async function search(
  query: string,
  limit: number,
): Promise<SearchResult> {
  let response: Response;
  try {
    response = await fetch(base + "/search", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({
        query,
        top_k: limit,
        generate_answer: true,
      }),
      signal: AbortSignal.timeout(90000),
    });
  } catch (error) {
    if (error instanceof Error && error.name === "TimeoutError") {
      throw new Error("The search timed out. Please try again.");
    }
    throw new Error(
      "Cannot reach the search API. Check that the backend is running.",
    );
  }
  if (response.status === 422)
    throw new Error("Enter an English question or document number of up to 2,000 characters.");
  if (response.status === 503)
    throw new Error(
      "This collection is unavailable. Check the backend settings and connection.",
    );
  if (!response.ok) throw new Error("Search failed. Please try again.");
  try {
    const data: unknown = await response.json();
    if (!isSearchResult(data)) throw new Error();
    return data;
  } catch {
    throw new Error("The API returned an unreadable result. Please try again.");
  }
}
