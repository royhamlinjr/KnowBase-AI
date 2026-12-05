"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { PageContainer } from "@/components/PageContainer";
import {
  ApiError,
  DashboardStats,
  getCurrentUser,
  getDashboardStats,
  User,
} from "@/lib/api";
import { clearToken, getToken } from "@/lib/auth";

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

  function handleLogout() {
    clearToken();
    router.replace("/login");
  }

  if (loading) {
    return (
      <main className="py-12">
        <PageContainer>
          <p className="text-sm text-zinc-600">Loading dashboard...</p>
        </PageContainer>
      </main>
    );
  }

  if (!user) {
    return null;
  }

  return (
    <main className="py-10">
      <PageContainer className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-zinc-200 bg-white p-6 shadow-xs">
          <div>
            <h1 className="text-2xl font-semibold text-zinc-900">Dashboard</h1>
            <p className="mt-1 text-sm text-zinc-600">
              Signed in as <span className="font-medium text-zinc-900">{user.email}</span>
              {user.full_name ? ` (${user.full_name})` : ""}
            </p>
          </div>

          <div className="flex flex-wrap items-center gap-2">
            <Link
              href="/documents"
              className="rounded-lg border border-zinc-300 bg-white px-4 py-2 text-sm font-medium text-zinc-800 hover:bg-zinc-100 focus:outline-none focus:ring-2 focus:ring-zinc-900"
            >
              Documents
            </Link>
            <Link
              href="/chat"
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800 focus:outline-none focus:ring-2 focus:ring-zinc-900"
            >
              Open Chat
            </Link>
            <button
              type="button"
              onClick={handleLogout}
              className="rounded-lg border border-zinc-300 bg-white px-4 py-2 text-sm font-medium text-zinc-800 hover:bg-zinc-100 focus:outline-none focus:ring-2 focus:ring-zinc-900"
            >
              Log out
            </button>
          </div>
        </div>

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        {stats && (
          <>
            <section className="grid gap-4 sm:grid-cols-3">
              <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-xs">
                <div className="text-xs font-medium uppercase tracking-wide text-zinc-500">
                  Total Documents
                </div>
                <div className="mt-2 text-3xl font-semibold text-zinc-900">
                  {stats.total_documents}
                </div>
              </div>
              <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-xs">
                <div className="text-xs font-medium uppercase tracking-wide text-zinc-500">
                  Processed Documents
                </div>
                <div className="mt-2 text-3xl font-semibold text-emerald-700">
                  {stats.processed_documents}
                </div>
              </div>
              <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-xs">
                <div className="text-xs font-medium uppercase tracking-wide text-zinc-500">
                  Conversations
                </div>
                <div className="mt-2 text-3xl font-semibold text-zinc-900">
                  {stats.total_conversations}
                </div>
              </div>
            </section>

            <section className="grid gap-6 lg:grid-cols-2">
              <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-xs">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-semibold text-zinc-900">Recent Documents</h2>
                  <Link href="/documents" className="text-xs font-medium text-zinc-700 underline">
                    View all
                  </Link>
                </div>
                {stats.recent_documents.length === 0 ? (
                  <p className="mt-4 text-sm text-zinc-500">No documents uploaded yet.</p>
                ) : (
                  <ul className="mt-4 divide-y divide-zinc-100">
                    {stats.recent_documents.map((doc) => (
                      <li key={doc.id} className="flex items-center justify-between py-2.5 text-sm">
                        <span className="truncate font-medium text-zinc-800">{doc.filename}</span>
                        <span className="ml-2 shrink-0 rounded-full border border-zinc-200 bg-zinc-50 px-2 py-0.5 text-xs text-zinc-600">
                          {doc.status}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="rounded-xl border border-zinc-200 bg-white p-5 shadow-xs">
                <div className="flex items-center justify-between">
                  <h2 className="text-base font-semibold text-zinc-900">Recent Conversations</h2>
                  <Link href="/chat" className="text-xs font-medium text-zinc-700 underline">
                    Open chat
                  </Link>
                </div>
                {stats.recent_conversations.length === 0 ? (
                  <p className="mt-4 text-sm text-zinc-500">No conversations yet.</p>
                ) : (
                  <ul className="mt-4 divide-y divide-zinc-100">
                    {stats.recent_conversations.map((conv) => (
                      <li key={conv.id} className="flex items-center justify-between py-2.5 text-sm">
                        <span className="truncate font-medium text-zinc-800">{conv.title}</span>
                        <span className="ml-2 shrink-0 text-xs text-zinc-500">
                          {new Date(conv.updated_at).toLocaleDateString()}
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </section>
          </>
        )}
      </PageContainer>
    </main>
  );
}
