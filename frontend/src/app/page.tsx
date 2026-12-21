import Link from "next/link";

import { LabelDemo } from "@/components/label-demo";
import { MedicationSearch } from "@/components/medication-search";

const plans = [
  {
    title: "Ask in your own words",
    text: "Get an answer that quotes the label. If the label doesn’t say, RxAssist will tell you so.",
  },
  {
    title: "Compare two medications",
    text: "Read the same section of two labels side by side.",
  },
  {
    title: "Use it from an AI assistant",
    text: "Let an assistant such as Claude look up the same passages.",
  },
];

export default function HomePage() {
  return (
    <main className="flex-1">
      <div className="mx-auto max-w-5xl px-5 pt-16 pb-16 text-center sm:px-8 sm:pt-28 sm:pb-24">
        <h1 className="text-[3.25rem] leading-[0.98] font-extrabold tracking-[-0.045em] text-balance sm:text-7xl lg:text-[6.25rem]">
          Drug labels, made easy to read
        </h1>
        <p className="mx-auto mt-6 max-w-[38rem] text-lg leading-relaxed text-balance text-muted sm:text-2xl sm:leading-normal">
          Look up a medication, pick a question, and go straight to the part of
          the official label that covers it.
        </p>
        <div className="mx-auto mt-9 max-w-2xl">
          <MedicationSearch />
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

      <section
        aria-labelledby="plans"
        className="mx-auto max-w-7xl px-5 pt-20 sm:px-8 sm:pt-28"
      >
        <h2
          id="plans"
          className="text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl"
        >
          Coming next
        </h2>
        <dl className="mt-10 grid gap-x-12 gap-y-8 md:grid-cols-3">
          {plans.map(({ title, text }) => (
            <div key={title}>
              <dt className="text-xl font-bold">{title}</dt>
              <dd className="mt-2 text-lg leading-relaxed text-muted">
                {text}
              </dd>
            </div>
          ))}
        </dl>
      </section>
    </main>
  );
}
