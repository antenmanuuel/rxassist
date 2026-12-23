"use client";

import { type ReactNode, Suspense, use } from "react";

import type { Writer } from "@/lib/writer";

type Props = {
  writer: Promise<Writer | null>;
  children: (writer: Writer | null) => ReactNode;
};

/** Text that names the AI. Only this text waits for the name, not the page around it. */
export function WriterText({ writer, children }: Props) {
  return (
    <Suspense fallback={children(null)}>
      <Known writer={writer}>{children}</Known>
    </Suspense>
  );
}

function Known({ writer, children }: Props) {
  return children(use(writer));
}
