import type { Metadata } from "next";
import { Suspense } from "react";

import { ToolAssistant } from "@/components/tool-assistant";
import { getWriter } from "@/lib/writer";

export const metadata: Metadata = { title: "Assistant" };

export default function AssistantPage() {
  const writer = getWriter();
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 pt-12 sm:px-8 sm:pt-20">
      <h1 className="max-w-[14ch] text-5xl font-extrabold tracking-[-0.045em] text-balance sm:text-7xl">
        Give it more than one thing to do
      </h1>
      <p className="mt-5 max-w-2xl text-lg text-muted sm:text-xl">
        <Suspense fallback="An AI">
          <Name />
        </Suspense>{" "}
        decides which steps your question needs: looking up products, comparing
        labels, checking when one changed or finding a store. Every sentence it
        writes needs a quote that our own code finds in the label.
      </p>
      <ToolAssistant writer={writer} />
    </main>
  );
}

async function Name() {
  return (await getWriter())?.assistant ?? "An AI";
}
