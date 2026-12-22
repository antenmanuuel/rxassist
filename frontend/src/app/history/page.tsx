import type { Metadata } from "next";

import { HistoryList } from "@/components/history-list";

export const metadata: Metadata = { title: "Your questions" };

export default function HistoryPage() {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 pt-12 sm:px-8 sm:pt-20">
      <h1 className="text-5xl font-extrabold tracking-[-0.045em] sm:text-7xl">
        Your questions
      </h1>
      <p className="mt-5 max-w-2xl text-xl text-muted">
        Go back to a question, with its written answer if you asked for one.
      </p>
      <HistoryList />
    </main>
  );
}
