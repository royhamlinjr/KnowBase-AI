import type { ReactNode } from "react";

type BadgeVariant = "neutral" | "indigo" | "success" | "warning" | "error";

const BADGE_CLASSES: Record<BadgeVariant, string> = {
  neutral:
    "border-[var(--border-color)] bg-[var(--bg-secondary)] text-[var(--text-secondary)]",
  indigo:
    "border-[var(--accent-primary)]/30 bg-[var(--accent-primary)]/10 text-[var(--accent-primary)]",
  success:
    "border-[var(--success)]/30 bg-[var(--success)]/10 text-[var(--success)]",
  warning:
    "border-[var(--warning)]/30 bg-[var(--warning)]/10 text-[var(--warning)]",
  error:
    "border-[var(--error)]/30 bg-[var(--error)]/10 text-[var(--error)]",
};

export function Badge({
  variant = "neutral",
  children,
  className = "",
}: {
  variant?: BadgeVariant;
  children: ReactNode;
  className?: string;
}) {
  return (
    <span
      className={`inline-flex items-center rounded-md border px-2 py-0.5 text-xs font-medium ${BADGE_CLASSES[variant]} ${className}`}
    >
      {children}
    </span>
  );
}
