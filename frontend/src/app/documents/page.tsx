"use client";

import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { AppShell } from "@/components/AppShell";
import { DocumentList } from "@/components/DocumentList";
import { DocumentUpload } from "@/components/DocumentUpload";
import { ApiError, deleteDocument, DocumentItem, listDocuments } from "@/lib/api";
import { clearToken, getToken } from "@/lib/auth";

export default function DocumentsPage() {
  const router = useRouter();
  const [documents, setDocuments] = useState<DocumentItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  const fetchDocuments = useCallback(async () => {
    try {
      const items = await listDocuments();
      setDocuments(items);
      setError(null);
    } catch (err: unknown) {
      if (err instanceof ApiError && err.status === 401) {
        clearToken();
        router.replace("/login");
        return;
      }
      setError(err instanceof Error ? err.message : "Failed to load documents.");
    } finally {
      setLoading(false);
    }
  }, [router]);

  useEffect(() => {
    if (!getToken()) {
      router.replace("/login");
      return;
    }
    listDocuments()
      .then((items) => {
        setDocuments(items);
        setError(null);
      })
      .catch((err: unknown) => {
        if (err instanceof ApiError && err.status === 401) {
          clearToken();
          router.replace("/login");
          return;
        }
        setError(err instanceof Error ? err.message : "Failed to load documents.");
      })
      .finally(() => {
        setLoading(false);
      });
  }, [router]);

  // Poll every 3s only while at least one document is pending or processing
  useEffect(() => {
    const hasActive = documents.some(
      (doc) => doc.status === "pending" || doc.status === "processing"
    );
    if (!hasActive) return;

    const timer = setInterval(() => {
      fetchDocuments();
    }, 3000);

    return () => clearInterval(timer);
  }, [documents, fetchDocuments]);

  function handleUploaded(newDoc: DocumentItem) {
    setDocuments((prev) => [newDoc, ...prev]);
  }

  async function handleDelete(documentId: string) {
    setError(null);
    try {
      await deleteDocument(documentId);
      setDocuments((prev) => prev.filter((d) => d.id !== documentId));
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Failed to delete document.");
    }
  }

  return (
    <AppShell title="Documents">
      <div className="mx-auto max-w-5xl space-y-6">
        {loading ? (
          <p className="text-sm text-[var(--text-secondary)]">Loading documents...</p>
        ) : (
          <>
            <DocumentUpload onUploaded={handleUploaded} />

            {error && (
              <div
                role="alert"
                className="rounded-lg border border-[var(--error)]/30 bg-[var(--error)]/10 px-3 py-2 text-sm text-[var(--error)]"
              >
                {error}
              </div>
            )}

            <DocumentList documents={documents} onDelete={handleDelete} />
          </>
        )}
      </div>
    </AppShell>
  );
}
