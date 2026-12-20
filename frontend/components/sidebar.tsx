import {
  Landmark,
  MessageSquare,
  PanelLeftClose,
  Plus,
  Settings2,
  Trash2,
} from "lucide-react";
import type { Chat } from "@/lib/api";
import { Button } from "./ui/button";

export function Sidebar({
  chats,
  active,
  onPick,
  onNew,
  onClose,
  onSettings,
  onRemove,
}: {
  chats: Chat[];
  active: string | null;
  onPick: (id: string) => void;
  onNew: () => void;
  onClose: () => void;
  onSettings: () => void;
  onRemove: (id: string) => void;
}) {
  return (
    <aside className="sidebar">
      <div className="brand">
        <span aria-hidden>
          <Landmark size={20} strokeWidth={1.8} />
        </span>
        NBC Search Engine
        <Button
          size="icon"
          variant="ghost"
          className="ml-auto"
          aria-label="Close sidebar"
          onClick={onClose}
        >
          <PanelLeftClose size={18} />
        </Button>
      </div>
      <Button className="new" onClick={onNew}>
        <Plus size={18} />
        New chat
      </Button>
      <h2 className="history-heading">Recent chats</h2>
      <nav aria-label="Recent chats">
        {!chats.length && (
          <p className="empty">Your searches will appear here.</p>
        )}
        {chats.map((chat) => (
          <div
            className="history-row"
            key={chat.id}
            data-current={active === chat.id}
          >
            <button
              onClick={() => onPick(chat.id)}
              title={chat.turns[0].query}
              aria-current={active === chat.id}
            >
              <MessageSquare size={15} />
              <span className="truncate">{chat.turns[0].query}</span>
            </button>
            <Button
              variant="ghost"
              size="icon"
              aria-label="Delete chat"
              onClick={() => onRemove(chat.id)}
            >
              <Trash2 size={15} />
            </Button>
          </div>
        ))}
      </nav>
      <div className="bottom">
        <Button variant="ghost" onClick={onSettings}>
          <Settings2 size={18} />
          Settings
        </Button>
      </div>
    </aside>
  );
}
