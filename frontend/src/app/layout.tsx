import type { Metadata } from "next";
import { Geist, Geist_Mono } from "next/font/google";
import "./globals.css";

const geistSans = Geist({
  variable: "--font-geist-sans",
  subsets: ["latin"],
});

const geistMono = Geist_Mono({
  variable: "--font-geist-mono",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: "KnowBase AI",
  description: "Private multi-user knowledge base with cited AI answers",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      className={`${geistSans.variable} ${geistMono.variable} h-full antialiased`}
    >
      <body className="min-h-full flex flex-col bg-zinc-50 text-zinc-900">
        <header className="border-b border-zinc-200 bg-white">
          <div className="mx-auto flex h-14 max-w-5xl items-center justify-between px-4 sm:px-6 lg:px-8">
            <a href="/" className="text-base font-semibold tracking-tight text-zinc-900">
              KnowBase AI
            </a>
            <nav aria-label="Main navigation" className="flex flex-wrap items-center gap-3 text-sm font-medium text-zinc-600">
              <a href="/dashboard" className="hover:text-zinc-900">
                Dashboard
              </a>
              <a href="/documents" className="hover:text-zinc-900">
                Documents
              </a>
              <a href="/chat" className="hover:text-zinc-900">
                Chat
              </a>
              <a href="/login" className="hover:text-zinc-900">
                Log in
              </a>
              <a
                href="/register"
                className="rounded-lg bg-zinc-900 px-3 py-1.5 text-white hover:bg-zinc-800"
              >
                Register
              </a>
            </nav>
          </div>
        </header>
        <div className="flex-1">{children}</div>
      </body>
    </html>
  );
}
