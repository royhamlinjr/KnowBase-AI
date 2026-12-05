import Link from "next/link";

import { PageContainer } from "@/components/PageContainer";
import { ThemeToggle } from "@/components/ThemeToggle";
import { Card } from "@/components/ui/Card";

const features = [
  {
    title: "Private Document Vault",
    description:
      "Upload PDF, DOCX, and TXT files into isolated, user-scoped storage.",
  },
  {
    title: "Grounded RAG Answers",
    description:
      "Ask questions and get answers synthesized strictly from your own documents.",
  },
  {
    title: "Verifiable Citations",
    description:
      "Every response links back to the source document and page or section.",
  },
];

export default function Home() {
  return (
    <div className="min-h-screen bg-[var(--bg-main)] text-[var(--text-primary)]">
      <header className="border-b border-[var(--border-color)] bg-[var(--bg-card)]/90 backdrop-blur-sm">
        <PageContainer className="flex h-14 items-center justify-between">
          <Link href="/" className="flex items-center gap-2.5 text-base font-semibold tracking-tight">
            <span className="flex h-7 w-7 items-center justify-center rounded-lg bg-gradient-to-br from-[var(--accent-primary)] to-[var(--accent-secondary)] text-xs font-bold text-white">
              K
            </span>
            <span>KnowBase AI</span>
          </Link>
          <div className="flex items-center gap-2.5">
            <Link
              href="/login"
              className="rounded-lg px-3 py-1.5 text-sm font-medium text-[var(--text-secondary)] transition-colors hover:text-[var(--text-primary)]"
            >
              Log in
            </Link>
            <Link
              href="/register"
              className="rounded-lg bg-gradient-to-r from-[var(--accent-primary)] to-[var(--accent-secondary)] px-3.5 py-1.5 text-sm font-medium text-white shadow-xs hover:opacity-95"
            >
              Get started
            </Link>
            <ThemeToggle />
          </div>
        </PageContainer>
      </header>

      <main className="relative overflow-hidden py-20">
        <div
          aria-hidden="true"
          className="pointer-events-none absolute inset-x-0 top-0 -z-10 h-72 bg-[radial-gradient(ellipse_at_top,rgba(109,74,255,0.14),transparent_70%)]"
        />
        <PageContainer>
          <section className="max-w-2xl">
            <span className="inline-flex items-center rounded-md border border-[var(--accent-primary)]/30 bg-[var(--accent-primary)]/10 px-2.5 py-1 text-xs font-medium text-[var(--accent-primary)]">
              Private Knowledge Assistant
            </span>
            <h1 className="mt-4 text-3xl font-bold tracking-tight sm:text-4xl">
              Your private AI knowledge base, grounded with citations.
            </h1>
            <p className="mt-4 text-base leading-relaxed text-[var(--text-secondary)]">
              KnowBase AI lets you upload private documents and ask natural-language
              questions answered strictly from your own files.
            </p>
            <div className="mt-8 flex flex-wrap gap-3">
              <Link
                href="/register"
                className="rounded-lg bg-gradient-to-r from-[var(--accent-primary)] to-[var(--accent-secondary)] px-5 py-2.5 text-sm font-medium text-white shadow-xs hover:opacity-95"
              >
                Create free account
              </Link>
              <Link
                href="/login"
                className="rounded-lg border border-[var(--border-color)] bg-[var(--bg-card)] px-5 py-2.5 text-sm font-medium text-[var(--text-primary)] hover:bg-[var(--bg-secondary)]"
              >
                Sign in
              </Link>
            </div>
          </section>

          <section className="mt-16 grid gap-6 sm:grid-cols-3">
            {features.map((feature) => (
              <Card key={feature.title} className="p-5 hover:border-[var(--accent-primary)]/40">
                <h2 className="text-sm font-semibold text-[var(--text-primary)]">
                  {feature.title}
                </h2>
                <p className="mt-2 text-sm leading-relaxed text-[var(--text-secondary)]">
                  {feature.description}
                </p>
              </Card>
            ))}
          </section>
        </PageContainer>
      </main>
    </div>
  );
}
