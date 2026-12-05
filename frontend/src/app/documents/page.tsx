"use client";

import Link from "next/link";
import { useRouter } from "next/navigation";
import { useCallback, useEffect, useState } from "react";

import { DocumentList } from "@/components/DocumentList";
import { DocumentUpload } from "@/components/DocumentUpload";
import { PageContainer } from "@/components/PageContainer";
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

  if (loading) {
    return (
      <main className="py-12">
        <PageContainer>
          <p className="text-sm text-zinc-600">Loading documents...</p>
        </PageContainer>
      </main>
    );
  }

  return (
    <main className="py-10">
      <PageContainer className="space-y-6">
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold text-zinc-900">Documents</h1>
            <p className="mt-1 text-sm text-zinc-600">
              Manage your private knowledge base files.
            </p>
          </div>
          <Link
            href="/dashboard"
            className="rounded-lg border border-zinc-300 bg-white px-3 py-1.5 text-sm font-medium text-zinc-700 hover:bg-zinc-100"
          >
            Back to Dashboard
          </Link>
        </div>

        <DocumentUpload onUploaded={handleUploaded} />

        {error && (
          <div
            role="alert"
            className="rounded-lg border border-red-200 bg-red-50 px-3 py-2 text-sm text-red-700"
          >
            {error}
          </div>
        )}

        <DocumentList documents={documents} onDelete={handleDelete} />
      </PageContainer>
    </main>
  );
}
