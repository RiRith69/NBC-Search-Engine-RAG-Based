import { AlertCircle, ArrowUpRight, LoaderCircle, RotateCcw } from "lucide-react";
import Markdown from "react-markdown";
import remarkGfm from "remark-gfm";
import remarkMath from "remark-math";
import rehypeKatex from "rehype-katex";
import { type Passage, type SearchResult, type Turn } from "@/lib/api";
import { Button } from "./ui/button";

function citation(hit: Passage) {
  const page = String(hit.page_number ?? "");
  const hasPage = /^[1-9]\d*$/.test(page);
  const filename = hit.source_filename?.replace(/\.pdf$/i, "").replace(/[_-]+/g, " ");
  const name = hit.document_title ||
    (filename && !/^\d+$/.test(filename) ? filename :
      hit.prakas_no ? `NBC Prakas ${hit.prakas_no}` :
      hit.source_filename ? `NBC regulation · ${hit.source_filename}` : "NBC document");
  const label = hasPage ? `${name} – Page ${page}` : name;
  // Saved chats can predate the server's URL checks.
  try {
    const url = new URL(hit.source_url ?? "");
    if (["https://nbc.gov.kh", "https://www.nbc.gov.kh", "https://web.nbc.gov.kh"].includes(url.origin)
      && !url.username && !url.password) {
      if (hasPage && /\.pdf$/i.test(url.pathname)) url.hash = "page=" + page;
      return { label, href: url.href };
    }
  } catch {
    // A local record may have no public URL.
  }
  return { label, href: null };
}

function Answer({ response }: { response: SearchResult }) {
  if (!response.answer?.length) {
    const message = response.answer_status === "insufficient_evidence"
      ? "I couldn’t find enough evidence in the NBC documents to answer. Try a more specific question."
      : response.answer_status === "unavailable"
        ? "I couldn’t generate a supported answer this time. Please try again later."
        : "This search has no saved AI answer. Ask the question again to generate one.";
    return <p role="status" className="leading-7">{message}</p>;
  }

  const sources: ReturnType<typeof citation>[] = [];
  const statements = response.answer.map((claim) => {
    const hit = response.results.find((item) => item.rank === claim.source_rank)!;
    const source = citation(hit);
    let index = sources.findIndex((item) =>
      source.href ? item.href === source.href : !item.href && item.label === source.label,
    );
    if (index < 0) index = sources.push(source) - 1;
    return { text: claim.text, section: claim.section, number: index + 1, ...source };
  });

  return (
    <div className="answer">
      <h2>AI-generated answer</h2>
      {statements.map(({ text, section, number, href, label }, i) => (
        <div key={i} className="answer-part">
          {section && section !== "Answer" && section !== statements[i-1]?.section && (
            <h4>{section}</h4>
          )}
          <Markdown
            skipHtml
            remarkPlugins={[remarkGfm, remarkMath]}
            rehypePlugins={[[rehypeKatex, { trust: false, maxExpand: 200, maxSize: 8 }]]}
            disallowedElements={["img", "a", "input", "script", "iframe"]}
            unwrapDisallowed
            components={{
              table: ({ children }) => (
                <div className="answer-table"><table>{children}</table></div>
              ),
            }}
          >{text}</Markdown>
          {href && (
            <a href={href} target="_blank" rel="noopener noreferrer"
              aria-label={`Source ${number}, ${label}`} className="citation">
              [{number}]
            </a>
          )}
        </div>
      ))}
      <h3>Sources</h3>
      <ol className="answer-sources">
        {sources.map(({ href, label }, i) => (
          <li key={href ?? label}>
            {href ? (
              <a href={href} target="_blank" rel="noopener noreferrer">
                <span>[{i + 1}] {label}</span>
                <ArrowUpRight size={15} aria-hidden className="shrink-0" />
              </a>
            ) : (
              <span>[{i + 1}] {label} · Link unavailable</span>
            )}
          </li>
        ))}
      </ol>
    </div>
  );
}

export function Results({
  turn,
  retry,
  pending,
}: {
  turn: Turn;
  retry: () => void;
  pending: boolean;
}) {
  const { query, created, response, error } = turn;
  return (
    <section className="turn">
      <p className="question" dir="auto">
        {query}
      </p>
      <time dateTime={new Date(created).toISOString()}>
        {new Date(created).toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        })}
      </time>
      {error ? (
        <div className="feedback" role="alert">
          <AlertCircle size={19} />
          <span>{error}</span>
          <Button
            variant="outline"
            size="sm"
            disabled={pending}
            onClick={retry}
          >
            <RotateCcw size={14} />
            Retry
          </Button>
        </div>
      ) : !response ? (
        <div role="status" className="feedback">
          <LoaderCircle className="animate-spin" size={18} />
          One moment…
        </div>
      ) : response.message || !response.results.length ? (
        <p role="status" dir="auto" className="leading-7">
          {response.message ||
            "No matching passages. Try a different keyword or a Prakas number."}
        </p>
      ) : (
        <Answer response={response} />
      )}
    </section>
  );
}
