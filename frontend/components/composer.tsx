import { ArrowUp, ChevronDown, Layers, LoaderCircle } from "lucide-react";
import { useEffect, type RefObject } from "react";
import { Button } from "./ui/button";

export function Composer({
  value,
  update,
  submit,
  limit,
  setLimit,
  pending,
  field,
  sample,
}: {
  value: string;
  update: (s: string) => void;
  submit: () => void;
  limit: number;
  setLimit: (v: number) => void;
  pending: boolean;
  field: RefObject<HTMLTextAreaElement | null>;
  sample: boolean;
}) {
  useEffect(() => {
    const el = field.current;
    if (el) {
      el.style.height = "auto";
      el.style.height = Math.min(Math.max(el.scrollHeight, 39), 144) + "px";
    }
  }, [field, value]);
  return (
    <div className="dock">
      <form
        className="composer"
        onSubmit={(event) => {
          event.preventDefault();
          submit();
        }}
      >
        <textarea
          ref={field}
          maxLength={2000}
          rows={1}
          value={value}
          aria-label="Ask a question"
          placeholder="Ask about NBC regulations in English…"
          onChange={(e) => update(e.target.value)}
          onKeyDown={(e) => {
            if (
              e.key === "Enter" &&
              !e.shiftKey &&
              !e.nativeEvent.isComposing
            ) {
              e.preventDefault();
              submit();
            }
          }}
        />
        <div className="flex flex-wrap items-center gap-2">
          <label className="limit">
            <Layers size={15} />
            Up to {limit} {limit === 1 ? "passage" : "passages"}
            <ChevronDown size={14} />
            <select
              aria-label="Maximum passages"
              value={limit}
              onChange={(e) => setLimit(Number(e.target.value))}
            >
              {[1, 3, 5, 10, 20, 50].map((n) => (
                <option key={n} value={n}>
                  Up to {n} {n === 1 ? "passage" : "passages"}
                </option>
              ))}
            </select>
          </label>
          {value.length > 1800 && (
            <span className="text-xs text-muted-foreground">
              {value.length}/2000
            </span>
          )}
          <Button
            aria-label="Send question"
            className="send ml-auto"
            size="icon"
            type="submit"
            disabled={!value.trim() || pending}
          >
            {pending ? (
              <LoaderCircle size={19} className="animate-spin" />
            ) : (
              <ArrowUp size={21} strokeWidth={2.3} />
            )}
          </Button>
        </div>
      </form>
      <p className="notice" id="search-notice">
        {sample && "Sample collection. "}
        Gemini receives your question and selected passages. Use public information only.
        Check answers against the linked sources.
      </p>
    </div>
  );
}
