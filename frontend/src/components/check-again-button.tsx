"use client";

import { useRouter } from "next/navigation";
import { useTransition } from "react";

export function CheckAgainButton() {
  const router = useRouter();
  const [isPending, startTransition] = useTransition();

  return (
    <button
      type="button"
      aria-disabled={isPending}
      onClick={() => {
        if (!isPending) startTransition(() => router.refresh());
      }}
      className="cursor-pointer font-semibold text-accent hover:underline aria-disabled:cursor-default aria-disabled:opacity-60"
    >
      {isPending ? "Checking…" : "Check again"}
    </button>
  );
}
