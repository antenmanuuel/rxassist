import type { Metadata } from "next";
import { Hanken_Grotesk, Source_Serif_4 } from "next/font/google";
import Link from "next/link";
import { Suspense } from "react";

import { HeaderSearch } from "@/components/header-search";

import "./globals.css";

const hanken = Hanken_Grotesk({
  variable: "--font-hanken",
  subsets: ["latin"],
});

// Used only for text quoted from a label, so readers can tell a source from
// something RxAssist wrote.
const sourceSerif = Source_Serif_4({
  variable: "--font-source-serif",
  subsets: ["latin"],
});

export const metadata: Metadata = {
  title: { default: "RxAssist", template: "%s | RxAssist" },
  description:
    "Look up a medicine or a symptom, read what the official label says, and find it nearby. For educational use only.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html
      lang="en"
      // Tells Next.js to jump, not glide, when a link opens another page.
      data-scroll-behavior="smooth"
      className={`${hanken.variable} ${sourceSerif.variable}`}
    >
      <body className="flex min-h-dvh flex-col antialiased">
        <header className="sticky top-0 z-30 border-b border-line/70 bg-page/80 backdrop-blur-xl">
          <div className="mx-auto flex h-16 max-w-7xl items-center gap-5 px-5 sm:gap-8 sm:px-8">
            <Link
              href="/"
              className="text-xl font-extrabold tracking-[-0.03em]"
            >
              RxAssist
            </Link>
            <div className="ml-auto hidden w-full max-w-md sm:block">
              <Suspense>
                <HeaderSearch />
              </Suspense>
            </div>
            <Link
              href="/search"
              className="ml-auto font-semibold hover:text-accent sm:ml-0"
            >
              Search
            </Link>
            <Link
              href="/medications"
              className="font-semibold hover:text-accent"
            >
              Medications
            </Link>
            <Link
              href="/history"
              className="hidden font-semibold hover:text-accent sm:block"
            >
              History
            </Link>
            <Link
              href="/compare"
              className="hidden font-semibold hover:text-accent sm:block"
            >
              Compare
            </Link>
            <Link
              href="/connect"
              className="hidden font-semibold hover:text-accent sm:block"
            >
              Connect
            </Link>
          </div>
        </header>
        {children}
        <footer className="mt-20 bg-soft">
          <div className="mx-auto flex max-w-7xl flex-col gap-x-12 gap-y-3 px-5 py-10 text-sm text-muted sm:flex-row sm:justify-between sm:px-8">
            <p className="max-w-prose">
              For educational use only. RxAssist does not give medical advice.
              Ask a pharmacist or doctor about your own medications.
            </p>
            <div className="flex shrink-0 flex-wrap gap-x-6 gap-y-2 font-semibold text-ink">
              <Link href="/history" className="hover:text-accent">
                Your questions
              </Link>
              <Link href="/compare" className="hover:text-accent">
                Compare labels
              </Link>
              <Link href="/evaluation" className="hover:text-accent">
                How well it works
              </Link>
              <Link href="/connect" className="hover:text-accent">
                Connect an assistant
              </Link>
              <Link href="/status" className="hover:text-accent">
                System status
              </Link>
            </div>
          </div>
        </footer>
      </body>
    </html>
  );
}
