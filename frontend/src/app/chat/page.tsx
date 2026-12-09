"use client";

import { useRouter, useSearchParams } from "next/navigation";
import { FormEvent, Suspense, useCallback, useEffect, useRef, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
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

function deduplicateSources(sources: Citation[]): Citation[] {
  const seen = new Set<string>();
  const unique: Citation[] = [];
  for (const src of sources) {
    const key = `${src.document_id}::${src.location_label}`;
    if (!seen.has(key)) {
      seen.add(key);
      unique.push(src);
    }
  }
  return unique;
}

function CitationBadges({ sources }: { sources: Citation[] }) {
  const [expandedIdx, setExpandedIdx] = useState<number | null>(null);
  const uniqueSources = deduplicateSources(sources);

  if (uniqueSources.length === 0) return null;

  return (
    <div className="mt-3 border-t border-[var(--border-color)] pt-2.5">
      <div className="text-xs font-medium text-[var(--text-secondary)]">Sources</div>
      <div className="mt-1.5 flex flex-wrap gap-1.5">
        {uniqueSources.map((src, idx) => (
          <button
            key={`${src.document_id}-${src.location_label}`}
            type="button"
            onClick={() => setExpandedIdx(expandedIdx === idx ? null : idx)}
            className="rounded-md border border-[var(--border-color)] bg-[var(--bg-secondary)] px-2.5 py-1 text-left text-xs text-[var(--text-primary)] transition-colors hover:border-[var(--accent-primary)]/50"
          >
            <span className="font-medium">{src.filename}</span>
            <span className="text-[var(--text-secondary)]"> · {src.location_label}</span>
          </button>
        ))}
      </div>
      {expandedIdx !== null && uniqueSources[expandedIdx] && (
        <div className="mt-2 rounded-lg border border-[var(--border-color)] bg-[var(--bg-secondary)] p-3 text-xs text-[var(--text-primary)]">
          <div className="font-medium">
            {uniqueSources[expandedIdx].filename} ({uniqueSources[expandedIdx].location_label})
          </div>
          <p className="mt-1 italic text-[var(--text-secondary)]">
            &ldquo;{uniqueSources[expandedIdx].snippet}&rdquo;
          </p>
        </div>
      )}
    </div>
  );
}

function ChatWorkspace() {
  const router = useRouter();
  const searchParams = useSearchParams();
  const initialQuery = searchParams.get("q");
  const initialHandledRef = useRef(false);
  const messagesEndRef = useRef<HTMLDivElement | null>(null);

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

  const sendQuestion = useCallback(
    async (rawQuestion: string, targetConvId: string | null) => {
      const trimmed = rawQuestion.trim();
      if (!trimmed) return;

      setError(null);
      setSending(true);
      try {
        let convId = targetConvId;
        if (!convId) {
          const created = await createConversation();
          setConversations((prev) => [created, ...prev]);
          setActiveId(created.id);
          convId = created.id;
        }

        const res = await askInConversation(convId, trimmed);
        setMessages((prev) => [...prev, res.user_message, res.assistant_message]);
        setQuestion("");

        // Refresh conversation list so auto-generated title appears immediately
        const updatedList = await listConversations();
        setConversations(updatedList);
      } catch (err: unknown) {
        if (!handleAuthError(err)) {
          setError(err instanceof Error ? err.message : "Failed to get an answer.");
        }
      } finally {
        setSending(false);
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
        if (initialQuery && !initialHandledRef.current) {
          initialHandledRef.current = true;
          sendQuestion(initialQuery, null);
          router.replace("/chat");
          return;
        }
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
  }, [handleAuthError, initialQuery, loadMessages, router, sendQuestion]);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, sending]);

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
    await sendQuestion(question, activeId);
  }

  return (
    <AppShell title="AI Assistant">
      <div className="mx-auto flex max-w-6xl flex-col gap-4 lg:h-[calc(100vh-6.5rem)]">
        {error && (
          <div
            role="alert"
            className="shrink-0 rounded-lg border border-[var(--error)]/30 bg-[var(--error)]/10 px-3 py-2 text-sm text-[var(--error)]"
          >
            {error}
          </div>
        )}

        {loadingList ? (
          <p className="text-sm text-[var(--text-secondary)]">Loading conversations...</p>
        ) : (
          <div className="grid min-h-0 flex-1 gap-6 lg:grid-cols-[260px_1fr]">
            {/* Sticky Conversation History */}
            <Card className="flex min-h-0 flex-col p-4">
              <Button type="button" onClick={handleNewConversation} className="w-full shrink-0">
                + New Conversation
              </Button>

              <div className="mt-4 flex-1 space-y-1.5 overflow-y-auto pr-1">
                {conversations.length === 0 ? (
                  <p className="text-xs text-[var(--text-secondary)]">
                    No conversations yet.
                  </p>
                ) : (
                  conversations.map((conv) => {
                    const isActive = activeId === conv.id;
                    return (
                      <div
                        key={conv.id}
                        className={`rounded-lg border p-2.5 text-sm transition-colors ${
                          isActive
                            ? "border-[var(--accent-primary)]/40 bg-[var(--accent-primary)]/10"
                            : "border-transparent hover:bg-[var(--bg-secondary)]"
                        }`}
                      >
                        <button
                          type="button"
                          onClick={() => {
                            setActiveId(conv.id);
                            loadMessages(conv.id);
                          }}
                          className="block w-full truncate text-left font-medium text-[var(--text-primary)]"
                        >
                          {conv.title}
                        </button>

                        <div className="mt-1 flex items-center justify-end gap-2">
                          {confirmDeleteId === conv.id ? (
                            <>
                              <button
                                type="button"
                                onClick={() => handleDeleteConversation(conv.id)}
                                className="text-xs font-medium text-[var(--error)] hover:underline"
                              >
                                Confirm
                              </button>
                              <button
                                type="button"
                                onClick={() => setConfirmDeleteId(null)}
                                className="text-xs text-[var(--text-secondary)] hover:underline"
                              >
                                Cancel
                              </button>
                            </>
                          ) : (
                            <button
                              type="button"
                              onClick={() => setConfirmDeleteId(conv.id)}
                              className="text-xs text-[var(--text-secondary)] hover:text-[var(--error)]"
                            >
                              Delete
                            </button>
                          )}
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </Card>

            {/* Independent Scrolling Chat Panel */}
            <Card className="flex min-h-[480px] flex-col p-4 sm:p-5 lg:min-h-0">
              <div className="flex-1 space-y-4 overflow-y-auto pr-1">
                {loadingMessages ? (
                  <p className="text-sm text-[var(--text-secondary)]">Loading messages...</p>
                ) : messages.length === 0 ? (
                  <div className="flex h-full items-center justify-center text-center text-sm text-[var(--text-secondary)]">
                    Ask a question about your uploaded documents to begin.
                  </div>
                ) : (
                  messages.map((msg) => (
                    <div
                      key={msg.id}
                      className={`rounded-xl p-4 text-sm ${
                        msg.role === "user"
                          ? "ml-auto max-w-[85%] bg-gradient-to-r from-[var(--accent-primary)] to-[var(--accent-secondary)] text-white"
                          : "mr-auto max-w-[90%] border border-[var(--border-color)] bg-[var(--bg-secondary)]/60 text-[var(--text-primary)]"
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

                {sending && (
                  <div className="mr-auto max-w-[90%] rounded-xl border border-[var(--border-color)] bg-[var(--bg-secondary)]/60 p-4 text-sm text-[var(--text-secondary)]">
                    Searching your documents and generating a cited answer...
                  </div>
                )}
                <div ref={messagesEndRef} />
              </div>

              <form
                onSubmit={handleAsk}
                className="mt-4 flex shrink-0 gap-2 border-t border-[var(--border-color)] pt-4"
              >
                <Input
                  type="text"
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  disabled={sending}
                  placeholder="Ask a question about your documents..."
                />
                <Button type="submit" disabled={sending || !question.trim()}>
                  {sending ? "Thinking..." : "Send"}
                </Button>
              </form>
            </Card>
          </div>
        )}
      </div>
    </AppShell>
  );
}

export default function ChatPage() {
  return (
    <Suspense
      fallback={
        <AppShell title="AI Assistant">
          <p className="text-sm text-[var(--text-secondary)]">Loading chat...</p>
        </AppShell>
      }
    >
      <ChatWorkspace />
    </Suspense>
  );
}
