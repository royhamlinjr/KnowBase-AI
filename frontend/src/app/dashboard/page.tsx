"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useEffect, useState } from "react";

import { PageContainer } from "@/components/PageContainer";
import { getCurrentUser, User } from "@/lib/api";
import { clearToken, getToken } from "@/lib/auth";

export default function DashboardPage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = getToken();
    if (!token) {
      router.replace("/login");
      return;
    }

    getCurrentUser()
      .then((currentUser) => {
        setUser(currentUser);
      })
      .catch(() => {
        clearToken();
        router.replace("/login");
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
          <p className="text-sm text-zinc-600">Verifying session...</p>
        </PageContainer>
      </main>
    );
  }

  if (!user) {
    return null;
  }

  return (
    <main className="py-12">
      <PageContainer>
        <div className="flex flex-wrap items-center justify-between gap-4 rounded-xl border border-zinc-200 bg-white p-6 shadow-xs">
          <div>
            <h1 className="text-xl font-semibold text-zinc-900">Dashboard</h1>
            <p className="mt-1 text-sm text-zinc-600">
              Signed in as <span className="font-medium text-zinc-900">{user.email}</span>
              {user.full_name ? ` (${user.full_name})` : ""}
            </p>
          </div>

          <button
            type="button"
            onClick={handleLogout}
            className="rounded-lg border border-zinc-300 bg-white px-4 py-2 text-sm font-medium text-zinc-800 hover:bg-zinc-100"
          >
            Log out
          </button>
        </div>

        <div className="mt-6 flex flex-wrap items-center justify-between gap-4 rounded-xl border border-zinc-200 bg-white p-6 shadow-xs">
          <div>
            <h2 className="text-base font-semibold text-zinc-900">Document Library</h2>
            <p className="mt-1 text-sm text-zinc-600">
              Upload PDF, DOCX, or TXT files and track ingestion status.
            </p>
          </div>
          <div className="flex flex-wrap gap-2">
            <Link
              href="/documents"
              className="rounded-lg border border-zinc-300 bg-white px-4 py-2 text-sm font-medium text-zinc-800 hover:bg-zinc-100"
            >
              Open Documents
            </Link>
            <Link
              href="/chat"
              className="rounded-lg bg-zinc-900 px-4 py-2 text-sm font-medium text-white hover:bg-zinc-800"
            >
              Open Chat
            </Link>
          </div>
        </div>
      </PageContainer>
    </main>
  );
}
