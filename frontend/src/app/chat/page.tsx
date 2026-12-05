"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useCallback, useEffect, useState } from "react";

import { PageContainer } from "@/components/PageContainer";
import {
  ApiError,
  askInConversation,
  Citation,
  ConversationItem,
  createConversation,
  deleteConversation,
  listConversationMessages,
  listConversations,
  MessageItem,
} from "@/lib/api";
import { clearToken, getToken } from "@/lib/auth";

function CitationBadges({ sources }: { sources: Citation[] }) {
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null);

  if (sources.length === 0) return null;

  return (
    <div className="mt-3 border-t border-zinc-200 pt-2.5">
      <div className="text-xs font-medium text-zinc-500">Sources</div>
      <div className="mt-1.5 flex flex-wrap gap-1.5">
        {sources.map((src, idx) => (
          <button
            key={`${src.document_id}-${src.location_label}-${idx}`}
            type="button"
            onClick={() => setExpandedIdx(expandedIdx === idx ? null : idx)}
            className="rounded-md border border-zinc-300 bg-zinc-50 px-2 py-1 text-left text-xs text-zinc-700 hover:bg-zinc-100"
          >
            <span className="font-medium">{src.filename}</span>
            <span className="text-zinc-500"> · {src.location_label}</span>
          </button>
        ))}
      </div>
      {expandedIdx !== null && sources[expandedIdx] && (
        <div className="mt-2 rounded-lg border border-zinc-200 bg-zinc-50 p-2.5 text-xs text-zinc-700">
          <div className="font-medium text-zinc-900">
            {sources[expandedIdx].filename} ({sources[expandedIdx].location_label})
          </div>
          <p className="mt-1 italic text-zinc-600">
            &ldquo;{sources[expandedIdx].snippet}&rdquo;
          </p>
        </div>
      )}
    </div>
  );
}

export default function ChatPage() {
  const router = useRouter();
  const [conversations, setConversations] = useState<ConversationItem[]>([]);
  const [activeId, setActiveId] = useState<string | null>(null);
  const [messages, setMessages] = useState<MessageItem[]>([]);
  const [question, setQuestion] = useState("");
  const [loadingList, setLoadingList] = useState(true);
  const [loadingMessages, setLoadingMessages] = useState(false);
  const [sending, setSending] = useState(false);
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  const handleAuthError = useCallback(
    (err: unknown): boolean => {
      if (err instanceof ApiError && err.status === 401) {
        clearToken();
        router.replace("/login");
        return true;
      }
      return false;
    },
    [router]
  );

  const loadMessages = useCallback(
    async (convId: string) => {
      setLoadingMessages(true);
      setError(null);
      try {
        const msgs = await listConversationMessages(convId);
        setMessages(msgs);
      } catch (err: unknown) {
        if (!handleAuthError(err)) {
          setError(err instanceof Error ? err.message : "Failed to load messages.");
        }
      } finally {
        setLoadingMessages(false);
      }
    },
    [handleAuthError]
  );

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }

    listConversations()
      .then((items) => {
        setConversations(items);
        if (items.length > 0) {
          setActiveId(items[0].id);
          loadMessages(items[0].id);
        }
      })
      .catch((err: unknown) => {
        if (!handleAuthError(err)) {
          setError(err instanceof Error ? err.message : "Failed to load conversations.");
        }
      })
      .finally(() => setLoadingList(false));
  }, [handleAuthError, loadMessages, router]);

  async function handleNewConversation() {
    setError(null);
    try {
      const created = await createConversation();
      setConversations((prev) => [created, ...prev]);
      setActiveId(created.id);
      setMessages([]);
    } catch (err: unknown) {
      if (!handleAuthError(err)) {
        setError(err instanceof Error ? err.message : "Failed to create conversation.");
      }
    }
  }

  async function handleDeleteConversation(convId: string) {
    setError(null);
    try {
      await deleteConversation(convId);
      const remaining = conversations.filter((c) => c.id !== convId);
      setConversations(remaining);
      setConfirmDeleteId(null);
      if (activeId === convId) {
        if (remaining.length > 0) {
          setActiveId(remaining[0].id);
          loadMessages(remaining[0].id);
        } else {
          setActiveId(null);
          setMessages([]);
        }
      }
    } catch (err: unknown) {
      if (!handleAuthError(err)) {
        setError(err instanceof Error ? err.message : "Failed to delete conversation.");
      }
    }
  }

  async function handleAsk(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    if (sending) return;

    const trimmed = question.trim();
    if (!trimmed) return;

    setError(null);
    setSending(true);
    try {
      let targetId = activeId;
      if (!targetId) {
        const created = await createConversation(trimmed.slice(0, 60));
        setConversations((prev) => [created, ...prev]);
        setActiveId(created.id);
        targetId = created.id;
      }

      const res = await askInConversation(targetId, trimmed);
      setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
      setQuestion("");
    } catch (err: unknown) {
      if (!handleAuthError(err)) {
        setError(err instanceof Error ? err.message : "Failed to get an answer.");
      }
    } finally {
      setSending(false);
    }
  }

  if (loadingList) {
    return (
      <main className="py-12">
        <PageContainer>
          <p className="text-sm text-zinc-600">Loading chat...</p>
        </PageContainer>
      </main>
    );
  }

  return (
    <main className="py-8">
      <PageContainer>
        <div className="mb-4 flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold text-zinc-900">Chat</h1>
            <p className="text-sm text-zinc-600">
              Ask questions answered strictly from your uploaded documents.
            </p>
          </div>
          <div className="flex items-center gap-2">
            <Link
              href="/documents"
              className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm font-medium text-zinc-700 hover:bg-zinc-100"
            >
              Documents
            </Link>
            <Link
              href="/dashboard"
              className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm font-medium text-zinc-700 hover:bg-zinc-100"
            >
              Dashboard
            </Link>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="mb-4 rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        <div className="grid gap-6 lg:grid-cols-[260px_1fr]">
          {/* Sidebar */}
          <aside className="rounded-xl border border-zinc-200 bg-white p-4 shadow-xs">
            <button
              type="button"
              onClick={handleNewConversation}
              className="w-full rounded-lg bg-zinc-900 px-3 py-2 text-sm font-medium text-white hover:bg-zinc-800"
            >
              + New Conversation
            </button>

            <div className="mt-4 space-y-1.5">
              {conversations.length === 0 ? (
                <p className="text-xs text-zinc-500">No conversations yet.</p>
              ) : (
                conversations.map((conv) => (
                  <div
                    key={conv.id}
                    className={`rounded-lg border p-2 text-sm ${
                      activeId === conv.id
                        ? "border-zinc-900 bg-zinc-50"
                        : "border-transparent hover:bg-zinc-50"
                    }`}
                  >
                    <button
                      type="button"
                      onClick={() => {
                        setActiveId(conv.id);
                        loadMessages(conv.id);
                      }}
                      className="block w-full truncate text-left font-medium text-zinc-900"
                    >
                      {conv.title}
                    </button>

                    <div className="mt-1 flex items-center justify-end gap-2">
                      {confirmDeleteId === conv.id ? (
                        <>
                          <button
                            type="button"
                            onClick={() => handleDeleteConversation(conv.id)}
                            className="text-xs font-medium text-red-600 hover:underline"
                          >
                            Confirm
                          </button>
                          <button
                            type="button"
                            onClick={() => setConfirmDeleteId(null)}
                            className="text-xs text-zinc-500 hover:underline"
                          >
                            Cancel
                          </button>
                        </>
                      ) : (
                        <button
                          type="button"
                          onClick={() => setConfirmDeleteId(conv.id)}
                          className="text-xs text-zinc-400 hover:text-red-600"
                        >
                          Delete
                        </button>
                      )}
                    </div>
                  </div>
                ))
              )}
            </div>
          </aside>

          {/* Chat Panel */}
          <section className="flex min-h-[480px] flex-col rounded-xl border border-zinc-200 bg-white p-4 shadow-xs">
            <div className="flex-1 space-y-4 overflow-y-auto pr-1">
              {loadingMessages ? (
                <p className="text-sm text-zinc-500">Loading messages...</p>
              ) : messages.length === 0 ? (
                <div className="flex h-full items-center justify-center text-center text-sm text-zinc-500">
                  Ask a question about your uploaded documents to begin.
                </div>
              ) : (
                messages.map((msg) => (
                  <div
                    key={msg.id}
                    className={`rounded-xl p-4 text-sm ${
                      msg.role === "user"
                        ? "ml-auto max-w-[85%] bg-zinc-900 text-white"
                        : "mr-auto max-w-[90%] border border-zinc-200 bg-white text-zinc-900"
                    }`}
                  >
                    <div className="whitespace-pre-wrap leading-relaxed">
                      {msg.content}
                    </div>
                    {msg.role === "assistant" && msg.sources && (
                      <CitationBadges sources={msg.sources} />
                    )}
                  </div>
                ))
              )}
            </div>

            <form onSubmit={handleAsk} className="mt-4 flex gap-2 border-t border-zinc-200 pt-4">
              <input
                type="text"
                value={question}
                onChange={(e) => setQuestion(e.target.value)}
                disabled={sending}
                placeholder="Ask a question about your documents..."
                className="flex-1 rounded-lg border border-zinc-300 px-3 py-2 text-sm text-zinc-900 focus:border-zinc-900 focus:outline-none disabled:bg-zinc-100"
              />
              <button
                type="submit"
                disabled={sending || !question.trim()}
                className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 disabled:cursor-not-allowed disabled:opacity-60"
              >
                {sending ? "Thinking..." : "Send"}
              </button>
            </form>
          </section>
        </div>
      </PageContainer>
    </main>
  );
}
