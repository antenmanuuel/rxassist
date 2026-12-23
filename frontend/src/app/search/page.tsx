import type { Metadata } from "next";

import { LabelSearch } from "@/components/label-search";
import { getWriter } from "@/lib/writer";

export const metadata: Metadata = { title: "Search labels" };

export default function SearchPage() {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 pt-12 sm:px-8 sm:pt-20">
      <h1 className="text-5xl font-extrabold tracking-[-0.045em] sm:text-7xl">
        Search the labels
      </h1>
      <LabelSearch writer={getWriter()} />
    </main>
  );
}
