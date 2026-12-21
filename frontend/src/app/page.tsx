import Link from "next/link";

import { LabelDemo } from "@/components/label-demo";
import { MedicationSearch } from "@/components/medication-search";

export default function HomePage() {
  return (
    <main className="flex-1">
      <div className="mx-auto max-w-5xl px-5 pt-16 pb-16 text-center sm:px-8 sm:pt-28 sm:pb-24">
        <h1 className="text-[3.25rem] leading-[0.98] font-extrabold tracking-[-0.045em] text-balance sm:text-7xl lg:text-[6.25rem]">
          Drug labels, made easy to read
        </h1>
        <p className="mx-auto mt-6 max-w-[38rem] text-lg leading-relaxed text-balance text-muted sm:text-2xl sm:leading-normal">
          Ask a question or look up a medication, and go straight to the words
          in the official label.
        </p>
        <div className="mx-auto mt-9 max-w-2xl">
          <MedicationSearch asks />
        </div>
        <Link
          href="/medications"
          className="mt-6 inline-block text-lg font-semibold text-accent hover:underline"
        >
          Browse all medications
        </Link>
      </div>

      <section
        aria-labelledby="example"
        className="mx-auto max-w-[96rem] sm:px-4"
      >
        <div className="bg-soft px-3 py-12 sm:rounded-[2.5rem] sm:px-8 sm:py-16 lg:px-14">
          <div className="mx-auto max-w-7xl">
            <h2
              id="example"
              className="px-2 text-4xl font-extrabold tracking-[-0.035em] text-balance sm:text-5xl"
            >
              Pick a question. See the exact words.
            </h2>
            <p className="mt-3 mb-8 px-2 text-lg text-muted sm:text-xl">
              This is a real label for metformin.
            </p>
            <LabelDemo />
          </div>
        </div>
      </section>

      <section className="mx-auto mt-4 grid max-w-[96rem] gap-4 px-3 sm:px-4 lg:grid-cols-2">
        <div className="flex min-h-80 flex-col justify-between gap-10 rounded-[2.5rem] bg-accent p-8 text-on-accent sm:p-12">
          <h2 className="max-w-[14ch] text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl">
            Older versions stay available
          </h2>
          <p className="max-w-md text-lg leading-relaxed sm:text-xl">
            Manufacturers revise their labels. RxAssist keeps the versions it
            has loaded, and tells you when you’re reading an old one.
          </p>
        </div>
        <div className="flex min-h-80 flex-col justify-between gap-10 rounded-[2.5rem] bg-topic-warnings p-8 text-topic-ink sm:p-12">
          <h2 className="max-w-[14ch] text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl">
            Check it at the source
          </h2>
          <p className="max-w-md text-lg leading-relaxed sm:text-xl">
            Labels come from DailyMed, run by the National Library of Medicine.
            Every label page links to the original.
          </p>
        </div>
      </section>

      <section className="mx-auto grid max-w-7xl gap-x-16 gap-y-12 px-5 pt-20 sm:px-8 sm:pt-28 md:grid-cols-2">
        <div>
          <h2 className="text-3xl font-extrabold tracking-[-0.03em] sm:text-4xl">
            Get a written answer
          </h2>
          <p className="mt-3 max-w-md text-lg leading-relaxed text-muted">
            A short answer in which every sentence quotes a label. If the labels
            don’t say, RxAssist tells you so.
          </p>
          <Link
            href="/search"
            className="mt-4 inline-block text-lg font-semibold text-accent hover:underline"
          >
            Ask a question
          </Link>
        </div>
        <div>
          <h2 className="text-3xl font-extrabold tracking-[-0.03em] sm:text-4xl">
            Use it from Claude
          </h2>
          <p className="mt-3 max-w-md text-lg leading-relaxed text-muted">
            Let your assistant search the same labels, compare them and check
            its quotes.
          </p>
          <Link
            href="/connect"
            className="mt-4 inline-block text-lg font-semibold text-accent hover:underline"
          >
            Connect an assistant
          </Link>
        </div>
      </section>
    </main>
  );
}
