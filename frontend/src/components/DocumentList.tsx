"use client";

import { useState } from "react";

import { DocumentItem, DocumentStatus } from "@/lib/api";

type DocumentListProps = {
  documents: DocumentItem[];
  onDelete: (documentId: string) => Promise<void>;
};

const STATUS_STYLES: Record<DocumentStatus, string> = {
  pending: "bg-amber-50 text-amber-800 border-amber-200",
  processing: "bg-blue-50 text-blue-800 border-blue-200",
  completed: "bg-emerald-50 text-emerald-800 border-emerald-200",
  failed: "bg-red-50 text-red-800 border-red-200",
};

function formatBytes(bytes: number): string {
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function DocumentList({ documents, onDelete }: DocumentListProps) {
  const [confirmingId, setConfirmingId] = useState<string | null>(null);
  const [deletingId, setDeletingId] = useState<string | null>(null);

  async function handleConfirmDelete(id: string) {
    setDeletingId(id);
    try {
      await onDelete(id);
    } finally {
      setDeletingId(null);
      setConfirmingId(null);
    }
  }

  if (documents.length === 0) {
    return (
      <div className="rounded-xl border border-dashed border-zinc-300 bg-white p-8 text-center text-sm text-zinc-600">
        No documents uploaded yet. Upload a PDF, DOCX, or TXT file above to get started.
      </div>
    );
  }

  return (
    <div className="divide-y divide-zinc-200 rounded-xl border border-zinc-200 bg-white shadow-xs">
      {documents.map((doc) => (
        <div
          key={doc.id}
          className="flex flex-wrap items-center justify-between gap-4 p-4"
        >
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="truncate text-sm font-medium text-zinc-900">
                {doc.filename}
              </span>
              <span
                className={`rounded-full border px-2 py-0.5 text-xs font-medium ${STATUS_STYLES[doc.status]}`}
              >
                {doc.status}
              </span>
            </div>

            <div className="mt-1 flex flex-wrap gap-3 text-xs text-zinc-500">
              <span>{doc.file_type.toUpperCase()}</span>
              <span>{formatBytes(doc.file_size)}</span>
              {doc.page_count !== null && <span>{doc.page_count} pages</span>}
              <span>{new Date(doc.created_at).toLocaleString()}</span>
            </div>

            {doc.status === "failed" && doc.error_message && (
              <p className="mt-1.5 text-xs text-red-600">{doc.error_message}</p>
            )}
          </div>

          <div className="flex items-center gap-2">
            {confirmingId === doc.id ? (
              <>
                <button
                  type="button"
                  disabled={deletingId === doc.id}
                  onClick={() => handleConfirmDelete(doc.id)}
                  className="rounded-lg bg-red-600 px-3 py-1.5 text-xs font-medium text-white hover:bg-red-700 disabled:opacity-60"
                >
                  {deletingId === doc.id ? "Deleting..." : "Confirm"}
                </button>
                <button
                  type="button"
                  disabled={deletingId === doc.id}
                  onClick={() => setConfirmingId(null)}
                  className="rounded-lg border border-zinc-300 px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-100"
                >
                  Cancel
                </button>
              </>
            ) : (
              <button
                type="button"
                onClick={() => setConfirmingId(doc.id)}
                className="rounded-lg border border-zinc-300 px-3 py-1.5 text-xs font-medium text-zinc-700 hover:bg-zinc-100"
              >
                Delete
              </button>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
