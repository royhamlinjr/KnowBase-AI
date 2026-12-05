"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { Badge } from "@/components/ui/Badge";
import { Card } from "@/components/ui/Card";
import {
  ApiError,
  DashboardStats,
  DocumentStatus,
  getCurrentUser,
  getDashboardStats,
  User,
} from "@/lib/api";
import { clearToken, getToken } from "@/lib/auth";

const STATUS_BADGE: Record<DocumentStatus, "neutral" | "indigo" | "success" | "error"> = {
  pending: "neutral",
  processing: "indigo",
  completed: "success",
  failed: "error",
};

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [stats, setStats] = useState<DashboardStats | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      router.replace("/login");
      return;
    }

    Promise.all([getCurrentUser(), getDashboardStats()])
      .then(([currentUser, dashboardStats]) => {
        setUser(currentUser);
        setStats(dashboardStats);
      })
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) {
          clearToken();
          router.replace("/login");
          return;
        }
        setError(err instanceof Error ? err.message : "Failed to load dashboard.");
      })
      .finally(() => {
        setLoading(false);
      });
  }, [router]);

  if (loading) {
    return (
      <AppShell title="Dashboard">
        <p className="text-sm text-[var(--text-secondary)]">Loading dashboard...</p>
      </AppShell>
    );
  }

  if (!user) {
    return null;
  }

  return (
    <AppShell
      title="Dashboard"
      userEmail={user.email}
      headerActions={
        <Link
          href="/documents"
          className="rounded-lg bg-gradient-to-r from-[var(--accent-primary)] to-[var(--accent-secondary)] px-3 py-1.5 text-xs font-medium text-white shadow-xs hover:opacity-95"
        >
          Upload Document
        </Link>
      }
    >
      <div className="mx-auto max-w-5xl space-y-6">
        <Card className="p-6">
          <div className="flex flex-wrap items-center justify-between gap-4">
            <div>
              <h2 className="text-lg font-semibold text-[var(--text-primary)]">
                Welcome back{user.full_name ? `, ${user.full_name}` : ""}
              </h2>
              <p className="mt-1 text-sm text-[var(--text-secondary)]">
                Manage your private documents and ask cited questions.
              </p>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                href="/documents"
                className="rounded-lg border border-[var(--border-color)] bg-[var(--bg-card)] px-3.5 py-2 text-sm font-medium text-[var(--text-primary)] hover:bg-[var(--bg-secondary)]"
              >
                Manage Documents
              </Link>
              <Link
                href="/chat"
                className="rounded-lg bg-gradient-to-r from-[var(--accent-primary)] to-[var(--accent-secondary)] px-3.5 py-2 text-sm font-medium text-white shadow-xs hover:opacity-95"
              >
                Ask AI Assistant
              </Link>
            </div>
          </div>
        </Card>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-[var(--error)]/30 bg-[var(--error)]/10 px-3 py-2 text-sm text-[var(--error)]"
          >
            {error}
          </div>
        )}

        {stats && (
          <>
            <section className="grid gap-4 sm:grid-cols-3">
              <Card className="p-5">
                <div className="text-xs font-medium uppercase tracking-wide text-[var(--text-secondary)]">
                  Total Documents
                </div>
                <div className="mt-2 text-3xl font-semibold text-[var(--text-primary)]">
                  {stats.total_documents}
                </div>
              </Card>
              <Card className="p-5">
                <div className="text-xs font-medium uppercase tracking-wide text-[var(--text-secondary)]">
                  Processed Ready
                </div>
                <div className="mt-2 text-3xl font-semibold text-[var(--success)]">
                  {stats.processed_documents}
                </div>
              </Card>
              <Card className="p-5">
                <div className="text-xs font-medium uppercase tracking-wide text-[var(--text-secondary)]">
                  Conversations
                </div>
                <div className="mt-2 text-3xl font-semibold text-[var(--accent-primary)]">
                  {stats.total_conversations}
                </div>
              </Card>
            </section>

            <section className="grid gap-6 lg:grid-cols-2">
              <Card className="p-5">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                    Recent Documents
                  </h3>
                  <Link
                    href="/documents"
                    className="text-xs font-medium text-[var(--accent-primary)] hover:underline"
                  >
                    View all
                  </Link>
                </div>
                {stats.recent_documents.length === 0 ? (
                  <p className="mt-4 text-sm text-[var(--text-secondary)]">
                    No documents uploaded yet.
                  </p>
                ) : (
                  <ul className="mt-4 divide-y divide-[var(--border-color)]">
                    {stats.recent_documents.map((doc) => (
                      <li
                        key={doc.id}
                        className="flex items-center justify-between gap-2 py-2.5 text-sm"
                      >
                        <span className="truncate font-medium text-[var(--text-primary)]">
                          {doc.filename}
                        </span>
                        <Badge variant={STATUS_BADGE[doc.status]}>{doc.status}</Badge>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>

              <Card className="p-5">
                <div className="flex items-center justify-between">
                  <h3 className="text-sm font-semibold text-[var(--text-primary)]">
                    Recent Conversations
                  </h3>
                  <Link
                    href="/chat"
                    className="text-xs font-medium text-[var(--accent-primary)] hover:underline"
                  >
                    Open chat
                  </Link>
                </div>
                {stats.recent_conversations.length === 0 ? (
                  <p className="mt-4 text-sm text-[var(--text-secondary)]">
                    No conversations yet.
                  </p>
                ) : (
                  <ul className="mt-4 divide-y divide-[var(--border-color)]">
                    {stats.recent_conversations.map((conv) => (
                      <li
                        key={conv.id}
                        className="flex items-center justify-between gap-2 py-2.5 text-sm"
                      >
                        <span className="truncate font-medium text-[var(--text-primary)]">
                          {conv.title}
                        </span>
                        <span className="shrink-0 text-xs text-[var(--text-secondary)]">
                          {new Date(conv.updated_at).toLocaleDateString()}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </Card>
            </section>
          </>
        )}
      </div>
    </AppShell>
  );
}
