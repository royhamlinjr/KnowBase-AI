"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { FormEvent, useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { Logo } from "@/components/Logo";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { Input } from "@/components/ui/Input";
import { ApiError, getCurrentUser, User } from "@/lib/api";
import { clearToken, getToken } from "@/lib/auth";

function getDisplayName(user: User): string {
  if (user.full_name && user.full_name.trim()) {
    return user.full_name.trim().split(" ")[0];
  }
  return user.email.split("@")[0];
}

export default function HomePage() {
  const router = useRouter();
  const [user, setUser] = useState<User | null>(null);
  const [question, setQuestion] = useState("");
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }

    getCurrentUser()
      .then((currentUser) => setUser(currentUser))
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) {
          clearToken();
          router.replace("/login");
        }
      })
      .finally(() => setLoading(false));
  }, [router]);

  function handleStartChat(e: FormEvent<HTMLFormElement>) {
    e.preventDefault();
    const trimmed = question.trim();
    if (!trimmed) {
      router.push("/chat");
      return;
    }
    router.push(`/chat?q=${encodeURIComponent(trimmed)}`);
  }

  if (loading) {
    return (
      <AppShell title="Home">
        <p className="text-sm text-[var(--text-secondary)]">Loading workspace...</p>
      </AppShell>
    );
  }

  if (!user) return null;

  const displayName = getDisplayName(user);

  return (
    <AppShell title="Home" userEmail={user.email}>
      <div className="mx-auto flex min-h-[calc(100vh-10rem)] max-w-2xl flex-col items-center justify-center py-8">
        <div className="mb-4 flex items-center justify-center">
          <Logo size={40} />
        </div>

        <h2 className="text-center text-2xl font-semibold tracking-tight text-[var(--text-primary)] sm:text-3xl">
          Hello, {displayName}.
        </h2>
        <p className="mt-2 text-center text-sm text-[var(--text-secondary)]">
          What would you like to explore in your documents today?
        </p>

        <Card className="mt-8 w-full p-3 shadow-sm">
          <form onSubmit={handleStartChat} className="flex flex-col gap-3 sm:flex-row">
            <Input
              type="text"
              value={question}
              onChange={(e) => setQuestion(e.target.value)}
              placeholder="Ask anything about your uploaded files..."
              className="flex-1 border-0 bg-transparent focus:ring-0"
            />
            <Button type="submit">Ask KnowBase</Button>
          </form>
        </Card>

        <div className="mt-6 flex flex-wrap items-center justify-center gap-3 text-xs">
          <Link
            href="/documents"
            className="rounded-lg border border-[var(--border-color)] bg-[var(--bg-card)] px-3.5 py-2 font-medium text-[var(--text-secondary)] transition-colors hover:border-[var(--accent-primary)]/40 hover:text-[var(--text-primary)]"
          >
            Upload Documents
          </Link>
          <Link
            href="/chat"
            className="rounded-lg border border-[var(--border-color)] bg-[var(--bg-card)] px-3.5 py-2 font-medium text-[var(--text-secondary)] transition-colors hover:border-[var(--accent-primary)]/40 hover:text-[var(--text-primary)]"
          >
            Open Chat History
          </Link>
          <Link
            href="/dashboard"
            className="rounded-lg border border-[var(--border-color)] bg-[var(--bg-card)] px-3.5 py-2 font-medium text-[var(--text-secondary)] transition-colors hover:border-[var(--accent-primary)]/40 hover:text-[var(--text-primary)]"
          >
            View Dashboard
          </Link>
        </div>
      </div>
    </AppShell>
  );
}
