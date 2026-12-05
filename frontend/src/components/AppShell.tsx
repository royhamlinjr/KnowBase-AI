"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { ReactNode, useState } from "react";

import { clearToken } from "@/lib/auth";
import { ThemeToggle } from "./ThemeToggle";

type AppShellProps = {
  title: string;
  userEmail?: string;
  headerActions?: ReactNode;
  children: ReactNode;
};

const NAV_ITEMS = [
  { href: "/dashboard", label: "Dashboard" },
  { href: "/documents", label: "Documents" },
  { href: "/chat", label: "AI Assistant" },
];

export function AppShell({
  title,
  userEmail,
  headerActions,
  children,
}: AppShellProps) {
  const pathname = usePathname();
  const router = useRouter();
  const [mobileOpen, setMobileOpen] = useState(false);

  function handleLogout() {
    clearToken();
    router.replace("/login");
  }

  const sidebarContent = (
    <div className="flex h-full flex-col justify-between p-4">
      <div>
        <Link
          href="/dashboard"
          className="flex items-center gap-2.5 px-2 py-1.5 text-base font-semibold tracking-tight text-[var(--text-primary)]"
        >
          <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-[var(--accent-primary)] to-[var(--accent-secondary)] text-xs font-bold text-white">
            K
          </span>
          <span>KnowBase AI</span>
        </Link>

        <nav aria-label="Sidebar navigation" className="mt-6 space-y-1">
          {NAV_ITEMS.map((item) => {
            const active = pathname === item.href;
            return (
              <Link
                key={item.href}
                href={item.href}
                onClick={() => setMobileOpen(false)}
                className={`flex items-center rounded-lg px-3 py-2 text-sm font-medium transition-colors duration-150 ${
                  active
                    ? "bg-gradient-to-r from-[var(--accent-primary)]/15 to-[var(--accent-secondary)]/10 text-[var(--accent-primary)]"
                    : "text-[var(--text-secondary)] hover:bg-[var(--bg-main)] hover:text-[var(--text-primary)]"
                }`}
              >
                {item.label}
              </Link>
            );
          })}
        </nav>
      </div>

      <div className="border-t border-[var(--border-color)] pt-4">
        {userEmail && (
          <div className="mb-3 truncate px-2 text-xs text-[var(--text-secondary)]" title={userEmail}>
            {userEmail}
          </div>
        )}
        <button
          type="button"
          onClick={handleLogout}
          className="flex w-full items-center rounded-lg px-3 py-2 text-sm font-medium text-[var(--text-secondary)] transition-colors duration-150 hover:bg-[var(--bg-main)] hover:text-[var(--error)] focus:outline-none focus:ring-2 focus:ring-[var(--accent-primary)]"
        >
          Log out
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen bg-[var(--bg-main)] text-[var(--text-primary)]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-60 shrink-0 border-r border-[var(--border-color)] bg-[var(--bg-secondary)] lg:block">
        {sidebarContent}
      </aside>

      {/* Mobile Drawer */}
      {mobileOpen && (
        <div className="fixed inset-0 z-40 flex lg:hidden">
          <div
            className="fixed inset-0 bg-black/50"
            onClick={() => setMobileOpen(false)}
          />
          <aside className="relative z-50 w-64 border-r border-[var(--border-color)] bg-[var(--bg-secondary)]">
            {sidebarContent}
          </aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-20 flex h-14 items-center justify-between gap-4 border-b border-[var(--border-color)] bg-[var(--bg-card)]/90 px-4 backdrop-blur-sm sm:px-6">
          <div className="flex items-center gap-3">
            <button
              type="button"
              onClick={() => setMobileOpen(true)}
              aria-label="Open navigation menu"
              className="inline-flex h-9 w-9 items-center justify-center rounded-lg border border-[var(--border-color)] text-[var(--text-secondary)] hover:bg-[var(--bg-secondary)] lg:hidden"
            >
              <svg className="h-4 w-4" viewBox="0 0 24 24" fill="none" stroke="currentColor" strokeWidth="2">
                <path d="M4 6h16M4 12h16M4 18h16" />
              </svg>
            </button>
            <h1 className="text-base font-semibold tracking-tight text-[var(--text-primary)]">
              {title}
            </h1>
          </div>

          <div className="flex items-center gap-2.5">
            {headerActions}
            <ThemeToggle />
          </div>
        </header>

        <main className="flex-1 p-4 sm:p-6">{children}</main>
      </div>
    </div>
  );
}
