import type { Metadata } from "next";
import { Suspense } from "react";

import { CheckAgainButton } from "@/components/check-again-button";
import { StatusListLoading } from "@/components/status-list";
import { SystemStatus } from "@/components/system-status";

export const metadata: Metadata = { title: "System status" };

export default function StatusPage() {
  return (
    <main className="mx-auto w-full max-w-7xl flex-1 px-5 py-12 sm:px-8 sm:py-20">
      <div className="max-w-2xl text-lg">
        <div className="flex items-baseline justify-between border-b border-line pb-4">
          <h1 className="text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl">
            System status
          </h1>
          <CheckAgainButton />
        </div>
        <Suspense fallback={<StatusListLoading />}>
          <SystemStatus />
        </Suspense>
      </div>
    </main>
  );
}
