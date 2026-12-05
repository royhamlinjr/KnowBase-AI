"use client";

import { ChangeEvent, useRef, useState } from "react";

import { Card } from "@/components/ui/Card";
import { ApiError, DocumentItem, uploadDocumentWithProgress } from "@/lib/api";

const MAX_FILE_SIZE_BYTES = 10 * 1024 * 1024; // 10 MB
const ALLOWED_EXTENSIONS = [".pdf", ".docx", ".txt"];

type DocumentUploadProps = {
  onUploaded: (doc: DocumentItem) => void;
};

export function DocumentUpload({ onUploaded }: DocumentUploadProps) {
  const inputRef = useRef<HTMLInputElement | null>(null);
  const [uploading, setUploading] = useState(false);
  const [progress, setProgress] = useState<number>(0);
  const [error, setError] = useState<string | null>(null);

  function validateFile(file: File): string | null {
    const lowerName = file.name.toLowerCase();
    const hasValidExt = ALLOWED_EXTENSIONS.some((ext) => lowerName.endsWith(ext));
    if (!hasValidExt) {
      return "Unsupported file type. Please select a .pdf, .docx, or .txt file.";
    }
    if (file.size === 0) {
      return "The selected file is empty.";
    }
    if (file.size > MAX_FILE_SIZE_BYTES) {
      return "File exceeds the 10 MB size limit.";
    }
    return null;
  }

  async function handleFileChange(e: ChangeEvent<HTMLInputElement>) {
    const file = e.target.files?.[0];
    if (!file) return;

    setError(null);
    const validationError = validateFile(file);
    if (validationError) {
      setError(validationError);
      if (inputRef.current) inputRef.current.value = "";
      return;
    }

    setUploading(true);
    setProgress(0);
    try {
      const created = await uploadDocumentWithProgress(file, setProgress);
      onUploaded(created);
    } catch (err: unknown) {
      if (err instanceof ApiError) {
        setError(err.message);
      } else {
        setError("Failed to upload document. Please try again.");
      }
    } finally {
      setUploading(false);
      setProgress(0);
      if (inputRef.current) inputRef.current.value = "";
    }
  }

  return (
    <Card className="p-6">
      <div className="flex flex-wrap items-center justify-between gap-4 rounded-lg border border-dashed border-[var(--border-color)] bg-[var(--bg-secondary)]/50 p-5">
        <div>
          <h2 className="text-sm font-semibold text-[var(--text-primary)]">
            Upload Document
          </h2>
          <p className="mt-1 text-xs text-[var(--text-secondary)]">
            Supported formats: PDF, DOCX, TXT (max 10 MB).
          </p>
        </div>

        <label className="cursor-pointer rounded-lg bg-gradient-to-r from-[var(--accent-primary)] to-[var(--accent-secondary)] px-4 py-2 text-sm font-medium text-white shadow-xs transition-opacity hover:opacity-95">
          {uploading ? `Uploading ${progress}%...` : "Choose file"}
          <input
            ref={inputRef}
            type="file"
            accept=".pdf,.docx,.txt"
            disabled={uploading}
            onChange={handleFileChange}
            className="hidden"
          />
        </label>
      </div>

      {uploading && (
        <div className="mt-4">
          <div className="h-2 w-full overflow-hidden rounded-full bg-[var(--bg-secondary)]">
            <div
              className="h-full bg-gradient-to-r from-[var(--accent-primary)] to-[var(--accent-secondary)] transition-all duration-150"
              style={{ width: `${progress}%` }}
            />
          </div>
        </div>
      )}

      {error && (
        <div
          role="alert"
          className="mt-4 rounded-lg border border-[var(--error)]/30 bg-[var(--error)]/10 px-3 py-2 text-sm text-[var(--error)]"
        >
          {error}
        </div>
      )}
    </Card>
  );
}
