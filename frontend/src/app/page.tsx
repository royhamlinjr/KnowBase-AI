"use client";

import { useEffect, useState } from "react";

type HealthResponse = {
  status: string;
  service: string;
};

export default function Home() {
  const [health, setHealth] = useState<HealthResponse | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const apiUrl = process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
    fetch(`${apiUrl}/health`)
      .then(async (res) => {
        if (!res.ok) {
          throw new Error(`HTTP ${res.status}`);
        }
        return (await res.json()) as HealthResponse;
      })
      .then((data) => setHealth(data))
      .catch((err: unknown) => {
        setError(err instanceof Error ? err.message : "Failed to reach backend");
      });
  }, []);

  return (
    <main className="flex min-h-screen flex-col items-center justify-center bg-zinc-50 p-6 text-zinc-900">
      <div className="w-full max-w-md rounded-xl border border-zinc-200 bg-white p-6 shadow-sm">
        <h1 className="text-2xl font-semibold tracking-tight">KnowBase AI</h1>
        <p className="mt-1 text-sm text-zinc-600">
          Private multi-user RAG workspace
        </p>

        <div className="mt-6 rounded-lg border border-zinc-200 bg-zinc-50 p-4 text-sm">
          <div className="font-medium text-zinc-700">Backend Health</div>
          {health && (
            <p className="mt-1 text-emerald-700">
              Connected: {health.service} ({health.status})
            </p>
          )}
          {error && (
            <p className="mt-1 text-red-600">Error: {error}</p>
          )}
          {!health && !error && (
            <p className="mt-1 text-zinc-500">Checking backend...</p>
          )}
        </div>
      </div>
    </main>
  );
}
