import { PageContainer } from "@/components/PageContainer";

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
    <main className="py-16">
      <PageContainer>
        <section className="max-w-2xl">
          <h1 className="text-3xl font-bold tracking-tight text-zinc-900 sm:text-4xl">
            Your private AI knowledge base, grounded with citations.
          </h1>
          <p className="mt-4 text-base leading-relaxed text-zinc-600">
            KnowBase AI lets you upload private documents and ask natural-language
            questions answered strictly from your own files.
          </p>
        </section>

        <section className="mt-12 grid gap-6 sm:grid-cols-3">
          {features.map((feature) => (
            <div
              key={feature.title}
              className="rounded-xl border border-zinc-200 bg-white p-5 shadow-xs"
            >
              <h2 className="text-sm font-semibold text-zinc-900">
                {feature.title}
              </h2>
              <p className="mt-2 text-sm leading-relaxed text-zinc-600">
                {feature.description}
              </p>
            </div>
          ))}
        </section>
      </PageContainer>
    </main>
  );
}
