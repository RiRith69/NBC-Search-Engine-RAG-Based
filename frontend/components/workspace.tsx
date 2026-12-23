"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import * as Drawer from "@radix-ui/react-dialog";
import {
  BookOpenText,
  CircleHelp,
  Menu,
  Moon,
  PanelLeftOpen,
  RefreshCw,
  Sun,
} from "lucide-react";
import {
  health,
  modeNames,
  search,
  type Chat,
  type Health,
  type Turn,
} from "@/lib/api";
import { Button } from "./ui/button";
import { Dialog, DialogContent } from "./ui/dialog";
import { Sidebar } from "./sidebar";
import { Welcome } from "./welcome";
import { Composer } from "./composer";
import { Results } from "./results";

type Panel = "about" | "settings" | null;
const HISTORY_KEY = "nbc-search:chat-history:v1";

function isStoredTurn(value: unknown): value is Turn {
  if (!value || typeof value !== "object") return false;
  const turn = value as Record<string, unknown>;
  if (
    typeof turn.id !== "string" ||
    typeof turn.query !== "string" ||
    typeof turn.created !== "number" ||
    !Number.isFinite(turn.created) ||
    typeof turn.limit !== "number" ||
    !Number.isInteger(turn.limit) ||
    turn.limit < 1 ||
    turn.limit > 50
  ) {
    return false;
  }
  if (turn.error !== undefined && typeof turn.error !== "string") return false;
  if (turn.response === undefined) return true;
  const response = turn.response as Record<string, unknown> | null;
  return Boolean(
    response &&
      typeof response === "object" &&
      typeof response.mode === "string" &&
      response.mode in modeNames &&
      Array.isArray(response.results) &&
      response.results.every(
        (item: unknown) =>
          Boolean(item) &&
          typeof item === "object" &&
          typeof (item as Record<string, unknown>).chunk_text === "string" &&
          Number.isInteger((item as Record<string, unknown>).rank),
      ),
  );
}

function isStoredChat(value: unknown): value is Chat {
  if (!value || typeof value !== "object") return false;
  const chat = value as Record<string, unknown>;
  return (
    typeof chat.id === "string" &&
    Array.isArray(chat.turns) &&
    chat.turns.length > 0 &&
    chat.turns.every(isStoredTurn)
  );
}

export function Workspace() {
  const [chats, setChats] = useState<Chat[]>([]);
  const [historyReady, setHistoryReady] = useState(false);
  const [historyWritable, setHistoryWritable] = useState(false);
  const [historyError, setHistoryError] = useState<string | null>(null);
  const [active, setActive] = useState<string | null>(null);
  const [draft, setDraft] = useState("");
  const [pending, setPending] = useState(false);
  const [limit, setLimit] = useState(5);
  const [dark, setDark] = useState(false);
  const [expanded, setExpanded] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [drawer, setDrawer] = useState(false);
  const [panel, setPanel] = useState<Panel>(null);
  const [info, setInfo] = useState<Health | null | undefined>(undefined);
  const input = useRef<HTMLTextAreaElement>(null);
  const thread = useRef<HTMLDivElement>(null);
  const busy = useRef(false);
  const activeChat = chats.find((chat) => chat.id === active);
  const latest = activeChat?.turns.at(-1);
  const refresh = useCallback(() => {
    health()
      .then(setInfo)
      .catch(() => setInfo(null));
  }, []);
  useEffect(() => {
    try {
      const saved = localStorage.getItem(HISTORY_KEY);
      if (saved !== null) {
        const parsed: unknown = JSON.parse(saved);
        if (!Array.isArray(parsed) || !parsed.every(isStoredChat)) {
          throw new Error("Saved chat history has an unsupported format.");
        }
        setChats(parsed);
      }
      setHistoryWritable(true);
    } catch {
      setHistoryError(
        "Saved chat history could not be loaded. It stays on this browser and was not sent to the server.",
      );
    } finally {
      setHistoryReady(true);
    }
  }, []);
  useEffect(() => {
    if (!historyReady || !historyWritable) return;
    try {
      localStorage.setItem(HISTORY_KEY, JSON.stringify(chats));
      setHistoryError(null);
    } catch {
      setHistoryError(
        "Chat history could not be saved in this browser. You may need to free browser storage.",
      );
    }
  }, [chats, historyReady, historyWritable]);
  useEffect(() => {
    refresh();
  }, [refresh]);
  useEffect(() => {
    document.documentElement.classList.toggle("dark", dark);
  }, [dark]);
  useEffect(() => {
    if (thread.current && latest) {
      const target = thread.current.lastElementChild as HTMLElement | null;
      if (target) thread.current.scrollTop = target.offsetTop - 20;
    }
  }, [active, latest?.id, latest?.response, latest?.error]);
  function select(id: string | null) {
    setActive(id);
    setDraft("");
    setDrawer(false);
    requestAnimationFrame(() => input.current?.focus());
  }
  function remove(id: string) {
    setChats((old) => old.filter((c) => c.id !== id));
    if (active === id) select(null);
  }
  async function submit(retry?: Turn) {
    const query = retry?.query ?? draft;
    if (!query.trim() || busy.current) return;
    busy.current = true;
    setPending(true);
    const chatId = active ?? crypto.randomUUID();
    const turn: Turn = retry
      ? { ...retry, error: undefined }
      : { query, limit, id: crypto.randomUUID(), created: Date.now() };
    if (!retry) setDraft("");
    setActive(chatId);
    setChats((old) => {
      const existing = old.find((c) => c.id === chatId)?.turns ?? [];
      const turns = retry
        ? existing.map((t) => (t.id === turn.id ? turn : t))
        : [...existing, turn];
      return [{ id: chatId, turns }, ...old.filter((c) => c.id !== chatId)];
    });
    function finish(patch: Partial<Turn>) {
      setChats((old) =>
        old.map((c) =>
          c.id !== chatId
            ? c
            : {
                ...c,
                turns: c.turns.map((t) =>
                  t.id === turn.id ? { ...t, ...patch } : t,
                ),
              },
        ),
      );
    }
    try {
      const response = await search(query, turn.limit);
      finish({ response });
      if (response.mode !== info?.mode || !info?.search_available) refresh();
    } catch (e) {
      finish({ error: e instanceof Error ? e.message : "Search unavailable." });
      refresh();
    } finally {
      busy.current = false;
      setPending(false);
    }
  }
  const sidebar = (close: () => void) => (
    <Sidebar
      chats={chats}
      active={active}
      onNew={() => select(null)}
      onPick={select}
      onClose={close}
      onRemove={remove}
      onSettings={() => {
        setDrawer(false);
        setPanel("settings");
      }}
    />
  );
  const summary = info
    ? modeNames[info.mode]
    : info === null
      ? "API offline"
      : "Connecting…";
  return (
    <div className="workspace">
      {!collapsed && (
        <div className="desktop-side">{sidebar(() => setCollapsed(true))}</div>
      )}
      <Drawer.Root open={drawer} onOpenChange={setDrawer}>
        <Drawer.Portal>
          <Drawer.Overlay className="fixed inset-0 z-40 bg-black/30" />
          <Drawer.Content
            aria-describedby={undefined}
            className="fixed inset-y-0 left-0 z-50 outline-none"
          >
            <Drawer.Title className="sr-only">Search navigation</Drawer.Title>
            {sidebar(() => setDrawer(false))}
          </Drawer.Content>
        </Drawer.Portal>
      </Drawer.Root>
      <main>
        <header className="top">
          {collapsed && (
            <Button
              size="icon"
              variant="ghost"
              className="desktop-toggle"
              aria-label="Open sidebar"
              onClick={() => setCollapsed(false)}
            >
              <PanelLeftOpen size={18} />
            </Button>
          )}
          <Button
            size="icon"
            variant="ghost"
            className="mobile-toggle"
            aria-label="Open menu"
            onClick={() => setDrawer(true)}
          >
            <Menu size={21} />
          </Button>
          <button className="collection" onClick={() => setPanel("about")}>
            <BookOpenText size={17} />
            {summary}
            {info?.indexed_passages != null && (
              <span>{info.indexed_passages} passages</span>
            )}
          </button>
          <div className="ml-auto flex gap-1">
            <Button
              size="icon"
              variant="ghost"
              aria-label={dark ? "Light mode" : "Dark mode"}
              onClick={() => setDark(!dark)}
            >
              {dark ? <Sun size={19} /> : <Moon size={18} />}
            </Button>
            <Button
              size="icon"
              variant="ghost"
              aria-label="About this search"
              onClick={() => setPanel("about")}
            >
              <CircleHelp size={19} />
            </Button>
          </div>
        </header>
        {historyError && (
          <div role="alert" className="offline">
            {historyError}
          </div>
        )}
        {(info === null || info?.search_available === false) && (
          <div role="alert" className="offline">
            {info === null
              ? "Start the FastAPI backend to search."
              : "This collection is unavailable. Check the backend configuration."}
            <Button variant="outline" size="sm" onClick={refresh}>
              <RefreshCw size={14} />
              Reconnect
            </Button>
          </div>
        )}
        <div
          className={activeChat ? "scroll" : "scroll welcome-scroll"}
          ref={thread}
        >
          {activeChat ? (
            activeChat.turns.map((t) => (
              <Results
                key={t.id}
                turn={t}
                retry={() => submit(t)}
                pending={pending}
                expanded={expanded}
              />
            ))
          ) : (
            <Welcome
              onPick={(q) => {
                setDraft(q);
                input.current?.focus();
              }}
            />
          )}
        </div>
        <Composer
          value={draft}
          update={setDraft}
          submit={() => submit()}
          limit={limit}
          setLimit={setLimit}
          pending={pending}
          field={input}
          sample={info?.mode === "sample"}
        />
      </main>
      <Dialog
        open={panel !== null}
        onOpenChange={(open) => {
          if (!open) setPanel(null);
        }}
      >
        {panel === "settings" ? (
          <DialogContent
            title="Settings"
            subtitle="Chat history is stored locally in this browser, not synced to an account."
          >
            <label className="preference">
              Dark mode
              <input
                type="checkbox"
                checked={dark}
                onChange={(e) => setDark(e.target.checked)}
              />
            </label>
            <label className="preference">
              Always show full passages
              <input
                type="checkbox"
                checked={expanded}
                onChange={(e) => setExpanded(e.target.checked)}
              />
            </label>
            <div className="preference">
              Chat history
              <Button
                variant="outline"
                size="sm"
                disabled={!chats.length && !historyError}
                onClick={() => {
                  if (window.confirm("Clear the saved chat history in this browser?")) {
                    setChats([]);
                    select(null);
                    try {
                      localStorage.removeItem(HISTORY_KEY);
                      setHistoryWritable(true);
                      setHistoryError(null);
                    } catch {
                      setHistoryError(
                        "Could not clear saved chat history from this browser.",
                      );
                    }
                    setPanel(null);
                  }
                }}
              >
                Clear chats
              </Button>
            </div>
          </DialogContent>
        ) : (
          <DialogContent
            title="About this search"
            subtitle="This independent search tool displays original text. It does not generate answers."
          >
            <h3 className="font-semibold">{summary}</h3>
            <p className="mt-2 text-sm leading-6">
              {info?.mode === "sample"
                ? "BM25 searches a small selection of historical NBC excerpts. These passages may be incomplete or superseded. Use the source filename to open its PDF."
                : info?.mode === "local"
                  ? "BM25 searches the passages loaded from your local export."
                  : info?.mode === "hybrid"
                    ? "The backend uses your configured hybrid retriever. RRF scores indicate rank fusion and are not confidence percentages."
                    : "Connect the API to see the active collection."}
            </p>
            <p className="mt-4 text-sm leading-6">
              Each question is searched independently. Your chat history stays
              on this browser until you clear it.
            </p>
            <div className="preference mt-4">
              <span>
                {info?.search_available
                  ? "Search available"
                  : "Search unavailable"}
              </span>
              <Button size="sm" variant="outline" onClick={refresh}>
                <RefreshCw size={14} />
                Check again
              </Button>
            </div>
          </DialogContent>
        )}
      </Dialog>
    </div>
  );
}
