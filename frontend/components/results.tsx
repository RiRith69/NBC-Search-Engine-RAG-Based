import { useState } from "react";
import {
  AlertCircle,
  ArrowUpRight,
  Check,
  ChevronDown,
  Copy,
  FileText,
  LibraryBig,
  LoaderCircle,
  RotateCcw,
  SearchX,
} from "lucide-react";
import { modeNames, type Passage, type Turn } from "@/lib/api";
import { Button } from "./ui/button";

const NBC_PRAKAS_CATALOG =
  "https://www.nbc.gov.kh/en/legislation/prakas-new";

function SourceCard({ item, expanded }: { item: Passage; expanded: boolean }) {
  const [open, setOpen] = useState(false);
  const [copied, setCopied] = useState("");
  const name =
    item.document_title ||
    (item.source_filename ?? item.document_id ?? item.chunk_id);
  const text = item.chunk_text;
  const chars = Array.from(text);
  const long = chars.length > 540 || text.split("\n").length > 9;
  const excerpt = chars
    .slice(0, 540)
    .join("")
    .split("\n")
    .slice(0, 9)
    .join("\n");
  const page = item.page_number != null ? " – Page " + item.page_number : "";
  const citation = "[" + item.rank + "] " + name + page;
  const meta = [
    item.document_id != null && item.document_title
      ? "Document " + item.document_id
      : "",
    item.prakas_no ? "Prakas " + item.prakas_no : "",
    item.chunk_id != null ? "Chunk " + item.chunk_id : "",
    item.rrf_score != null ? "RRF " + item.rrf_score : "",
  ].filter(Boolean);
  async function copy() {
    try {
      await navigator.clipboard.writeText(
        [citation, ...meta, text, item.source_filename, item.source_url]
          .filter(Boolean)
          .join("\n"),
      );
      setCopied("Copied");
    } catch {
      setCopied("Select text to copy");
    }
    window.setTimeout(() => setCopied(""), 2200);
  }
  return (
    <article className="source">
      <div className="flex items-start justify-between gap-2">
        <h3>
          <span className="rank">[{item.rank}]</span> {name}
          {page}
        </h3>
        <Button
          variant="ghost"
          size="icon"
          onClick={copy}
          aria-label="Copy passage and citation"
          title="Copy passage and citation"
        >
          {copied === "Copied" ? <Check size={16} /> : <Copy size={16} />}
        </Button>
      </div>
      {copied && (
        <div role="status" className="text-xs text-muted-foreground text-right">
          {copied}
        </div>
      )}
      {meta.length > 0 && (
        <div className="meta">
          {meta.map((m) => (
            <span key={m}>{m}</span>
          ))}
        </div>
      )}
      <blockquote>
        {long && !(open || expanded) ? excerpt + "…" : text}
      </blockquote>
      {long && !expanded && (
        <Button
          className="pl-0"
          size="sm"
          variant="ghost"
          aria-expanded={open}
          onClick={() => setOpen(!open)}
        >
          {open ? "Show less" : "Show full passage"}{" "}
          <ChevronDown size={14} className={open ? "rotate-180" : ""} />
        </Button>
      )}
      {(item.source_filename || item.source_url) && (
        <footer>
          <FileText size={15} />
          {item.source_url ? (
            <a
              className="source-file-link"
              href={item.source_url}
              target="_blank"
              rel="noopener noreferrer"
              title="Open the original NBC PDF at the cited page"
            >
              {item.source_filename || "Open official PDF"}
              <ArrowUpRight size={14} />
            </a>
          ) : (
            <span>{item.source_filename}</span>
          )}
        </footer>
      )}
    </article>
  );
}

export function Results({
  turn,
  retry,
  expanded,
  pending,
}: {
  turn: Turn;
  retry: () => void;
  expanded: boolean;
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
          Searching documents…
        </div>
      ) : (
        <>
          <header className="result-label">
            <LibraryBig size={18} />
            <h2>
              {response.results.length}{" "}
              {response.results.length === 1 ? "passage" : "passages"}
            </h2>
            <span>·</span>
            {modeNames[response.mode]}
          </header>
          <div className="catalog-link">
            <a
              href={NBC_PRAKAS_CATALOG}
              target="_blank"
              rel="noopener noreferrer"
            >
              Browse all NBC Prakas <ArrowUpRight size={14} />
            </a>
          </div>
          {!response.results.length && (
            <div className="feedback" role="status">
              <SearchX size={21} />
              <span>
                No matching passages. I search NBC regulations only; try a
                topic such as “liquidity” or “reserve”.
              </span>
            </div>
          )}
          {response.results.map((hit) => (
            <SourceCard key={hit.rank} item={hit} expanded={expanded} />
          ))}
        </>
      )}
    </section>
  );
}
