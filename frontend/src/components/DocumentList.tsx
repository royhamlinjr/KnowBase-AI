"use client";

import { useState } from "react";

import { Badge } from "@/components/ui/Badge";
import { Button } from "@/components/ui/Button";
import { Card } from "@/components/ui/Card";
import { DocumentItem, DocumentStatus } from "@/lib/api";

type DocumentListProps = {
  documents: DocumentItem[];
  onDelete: (documentId: string) => Promise<void>;
};

const STATUS_BADGE: Record<DocumentStatus, "neutral" | "indigo" | "success" | "error"> = {
  pending: "neutral",
  processing: "indigo",
  completed: "success",
  failed: "error",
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
      <Card className="p-8 text-center text-sm text-[var(--text-secondary)]">
        No documents uploaded yet. Upload a PDF, DOCX, or TXT file above to get started.
      </Card>
    );
  }

  return (
    <Card className="divide-y divide-[var(--border-color)]">
      {documents.map((doc) => (
        <div
          key={doc.id}
          className="flex flex-wrap items-center justify-between gap-4 p-4 transition-colors hover:bg-[var(--bg-secondary)]/40"
        >
          <div className="min-w-0 flex-1">
            <div className="flex flex-wrap items-center gap-2">
              <span className="truncate text-sm font-medium text-[var(--text-primary)]">
                {doc.filename}
              </span>
              <Badge variant={STATUS_BADGE[doc.status]}>{doc.status}</Badge>
            </div>

            <div className="mt-1 flex flex-wrap gap-3 text-xs text-[var(--text-secondary)]">
              <span>{doc.file_type.toUpperCase()}</span>
              <span>{formatBytes(doc.file_size)}</span>
              {doc.page_count !== null && <span>{doc.page_count} pages</span>}
              <span>{new Date(doc.created_at).toLocaleString()}</span>
            </div>

            {doc.status === "failed" && doc.error_message && (
              <p className="mt-1.5 text-xs text-[var(--error)]">{doc.error_message}</p>
            )}
          </div>

          <div className="flex items-center gap-2">
            {confirmingId === doc.id ? (
              <>
                <Button
                  type="button"
                  variant="danger"
                  size="sm"
                  disabled={deletingId === doc.id}
                  onClick={() => handleConfirmDelete(doc.id)}
                >
                  {deletingId === doc.id ? "Deleting..." : "Confirm"}
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={deletingId === doc.id}
                  onClick={() => setConfirmingId(null)}
                >
                  Cancel
                </Button>
              </>
            ) : (
              <Button
                type="button"
                variant="secondary"
                size="sm"
                onClick={() => setConfirmingId(doc.id)}
              >
                Delete
              </Button>
            )}
          </div>
        </div>
      ))}
    </Card>
  );
}
