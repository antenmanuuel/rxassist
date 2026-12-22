import Link from "next/link";

import { LabelDemo } from "@/components/label-demo";
import { MedicationSearch } from "@/components/medication-search";
import { searchPath } from "@/lib/search";

const symptoms = [
  {
    name: "Headache",
    question: "What can I buy for a headache?",
    color: "bg-topic-avoid",
  },
  {
    name: "Allergies",
    question: "What can I buy for allergies?",
    color: "bg-topic-dosing",
  },
  {
    name: "Heartburn",
    question: "What can I buy for heartburn?",
    color: "bg-topic-effects",
  },
  {
    name: "Cough",
    question: "What can I buy for a cough?",
    color: "bg-topic-storage",
  },
  {
    name: "Upset stomach",
    question: "What can I buy for an upset stomach?",
    color: "bg-topic-warnings",
  },
  {
    name: "Trouble sleeping",
    question: "What can I buy for trouble sleeping?",
    color: "bg-topic-interactions",
  },
];

export default function HomePage() {
  return (
    <main className="flex-1">
      <div className="mx-auto max-w-5xl px-5 pt-16 pb-16 text-center sm:px-8 sm:pt-28 sm:pb-24">
        <h1 className="text-[3.25rem] leading-[0.98] font-extrabold tracking-[-0.045em] text-balance sm:text-7xl lg:text-[6.25rem]">
          Know your medicine before you take it
        </h1>
        <p className="mx-auto mt-6 max-w-[38rem] text-lg leading-relaxed text-balance text-muted sm:text-2xl sm:leading-normal">
          Ask about a medicine or a symptom. See what the official label says,
          and where to find it near you.
        </p>
        <div className="mx-auto mt-9 max-w-2xl">
          <MedicationSearch asks />
        </div>
        <ul
          aria-label="Common symptoms"
          className="mx-auto mt-7 flex max-w-2xl flex-wrap justify-center gap-2"
        >
          {symptoms.map(({ name, question, color }) => (
            <li key={name}>
              <Link
                href={searchPath(question)}
                className={`${color} block rounded-full px-5 py-2.5 font-semibold text-topic-ink transition-transform hover:-translate-y-0.5 active:scale-[0.98]`}
              >
                {name}
              </Link>
            </li>
          ))}
        </ul>
      </div>

      <SymptomExample />
      <AssistantExample />

      <section
        aria-labelledby="example"
        className="mx-auto mt-4 max-w-[96rem] sm:px-4"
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
        <Tile
          title="Find it near you"
          color="bg-accent text-on-accent"
          link={{ href: "/medications?type=otc", text: "Pick a product" }}
        >
          Share your location to see the closest CVS, Walgreens and Walmart, get
          directions, and check stock on the store’s own site. Your location is
          used once and not saved.
        </Tile>
        <Tile
          title="Store brands and name brands"
          color="bg-topic-dosing text-topic-ink"
          link={{ href: "/medications", text: "Browse all medications" }}
        >
          Advil and the ibuprofen from CVS share an active ingredient. See them
          side by side, and see which medicines need a prescription.
        </Tile>
        <Tile
          title="Put two labels side by side"
          color="bg-topic-interactions text-topic-ink"
          link={{ href: "/compare", text: "Compare two labels" }}
        >
          Read the same part of both, such as their warnings or interactions, in
          the words of each label.
        </Tile>
        <Tile
          title="See what changed"
          color="bg-tint text-ink"
          link={{
            href: "/labels/19a69a72-ac5d-45d5-a94d-a5aaecbe4730/changes",
            text: "See what changed in Jantoven",
          }}
        >
          Manufacturers revise their labels. When RxAssist has the version
          before, it marks what was added and what was removed.
        </Tile>
      </section>

      <section className="mx-auto grid max-w-7xl gap-x-16 gap-y-12 px-5 pt-20 sm:px-8 sm:pt-28 md:grid-cols-3">
        <div>
          <h2 className="text-3xl font-extrabold tracking-[-0.03em] sm:text-4xl">
            Get it in plain words
          </h2>
          <p className="mt-3 max-w-md text-lg leading-relaxed text-muted">
            Claude explains the labels in plain words, with the exact quote
            behind every sentence. If the labels don’t say, it tells you so.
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
            Check it at the source
          </h2>
          <p className="mt-3 max-w-md text-lg leading-relaxed text-muted">
            Labels come from DailyMed, run by the National Library of Medicine.
            Every label page links to the original.
          </p>
          <Link
            href="/evaluation"
            className="mt-4 inline-block text-lg font-semibold text-accent hover:underline"
          >
            See how well it works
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

// Copied from the label of Advil, version 39, on DailyMed.
const advil = {
  path: "/labels/1a665e64-9f30-be37-4a83-38789f1f1e89",
  before: "temporarily relieves minor aches and pains due to: ",
  use: "headache",
  warning: "right before or after heart surgery",
};

function SymptomExample() {
  return (
    <section
      aria-labelledby="symptom"
      className="mx-auto max-w-[96rem] sm:px-4"
    >
      <div className="grid items-center gap-x-16 gap-y-10 bg-topic-avoid px-5 py-14 text-topic-ink sm:rounded-[2.5rem] sm:px-12 sm:py-20 lg:grid-cols-2 lg:px-20">
        <div>
          <h2
            id="symptom"
            className="max-w-[17ch] text-4xl leading-[1.02] font-extrabold tracking-[-0.04em] text-balance sm:text-6xl"
          >
            Say what’s wrong. See what’s made for it.
          </h2>
          <p className="mt-5 max-w-md text-lg leading-relaxed sm:text-xl">
            RxAssist lists products sold without a prescription whose own label
            names your symptom, with the warnings to read first. It doesn’t
            diagnose or choose for you, so check with a pharmacist or doctor.
          </p>
          <Link
            href={searchPath("What can I buy for a headache?")}
            className="mt-7 inline-block rounded-full bg-topic-ink px-7 py-3.5 text-lg font-semibold text-white transition-transform hover:scale-[1.03] active:scale-[0.98]"
          >
            Try it with a headache
          </Link>
        </div>
        <div className="rounded-3xl bg-page p-6 sm:p-9">
          <h3 className="text-3xl font-extrabold tracking-[-0.03em]">
            Ibuprofen
          </h3>
          <p className="mt-1 text-lg text-muted">Advil and store brands</p>
          <dl className="mt-6 space-y-5 text-lg">
            <div>
              <dt className="font-bold">Uses</dt>
              <dd className="mt-1 font-source text-xl leading-relaxed">
                {advil.before}
                <mark className="rounded bg-topic-avoid px-1.5 py-0.5 text-topic-ink">
                  {advil.use}
                </mark>
              </dd>
            </div>
            <div>
              <dt className="font-bold">Do not use</dt>
              <dd className="mt-1 font-source text-xl leading-relaxed">
                {advil.warning}
              </dd>
            </div>
          </dl>
          <p className="mt-6 border-t border-line pt-5 text-muted">
            Two lines from the Advil label.{" "}
            <Link
              href={advil.path}
              className="font-semibold text-accent hover:underline"
            >
              Read all of it
            </Link>
          </p>
        </div>
      </div>
    </section>
  );
}

// From a real run on 2026-12-22, shortened to one of its six statements.
const run = {
  question:
    "Compare the warnings of Advil and Tylenol, and where can I buy them near 60603?",
  steps: [
    "Look up Advil",
    "Look up Tylenol",
    "Find stores near 60603",
    "Compare warnings in 2 labels",
  ],
  statement:
    "Advil also warns that NSAIDs other than aspirin raise the risk of heart attack, heart failure and stroke, more so if used more or longer than directed.",
};

function AssistantExample() {
  return (
    <section
      aria-labelledby="assistant"
      className="mx-auto mt-4 max-w-[96rem] sm:px-4"
    >
      <div className="grid items-center gap-x-16 gap-y-10 bg-topic-ink px-5 py-14 text-white sm:rounded-[2.5rem] sm:px-12 sm:py-20 lg:grid-cols-2 lg:px-20">
        <div className="lg:order-last">
          <h2
            id="assistant"
            className="max-w-[17ch] text-4xl leading-[1.02] font-extrabold tracking-[-0.04em] text-balance sm:text-6xl"
          >
            Ask for two things at once
          </h2>
          <p className="mt-5 max-w-md text-lg leading-relaxed text-white/80 sm:text-xl">
            The assistant works out which steps your question needs and shows
            you each one. Every sentence comes with a quote that was found in
            the label.
          </p>
          <Link
            href="/assistant"
            className="mt-7 inline-block rounded-full bg-topic-warnings px-7 py-3.5 text-lg font-semibold text-topic-ink transition-transform hover:scale-[1.03] active:scale-[0.98]"
          >
            Try the assistant
          </Link>
        </div>
        <div>
          <p className="text-2xl leading-snug font-bold tracking-[-0.02em] sm:text-3xl">
            “{run.question}”
          </p>
          <ol
            aria-label="Steps it chose"
            className="mt-8 ml-1.5 space-y-4 border-l-2 border-white/25 pl-7 text-lg sm:text-xl"
          >
            {run.steps.map((step) => (
              <li key={step} className="relative">
                <span
                  aria-hidden
                  className="absolute top-2 -left-[2.2rem] size-3.5 rounded-full bg-topic-warnings"
                />
                {step}
              </li>
            ))}
          </ol>
          <p className="mt-8 rounded-3xl bg-page p-6 text-lg leading-relaxed text-ink sm:p-7">
            {run.statement}
            <span className="mt-3 block text-base text-muted">
              One sentence of its answer, which also listed six stores.
            </span>
          </p>
        </div>
      </div>
    </section>
  );
}

function Tile({
  title,
  color,
  link,
  children,
}: {
  title: string;
  color: string;
  link?: { href: React.ComponentProps<typeof Link>["href"]; text: string };
  children: React.ReactNode;
}) {
  return (
    <div
      className={`${color} flex min-h-80 flex-col justify-between gap-10 rounded-[2.5rem] p-8 sm:p-12`}
    >
      <h2 className="max-w-[14ch] text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl">
        {title}
      </h2>
      <div className="max-w-md text-lg leading-relaxed sm:text-xl">
        <p>{children}</p>
        {link && (
          <Link
            href={link.href}
            className="mt-4 inline-block font-semibold underline underline-offset-4"
          >
            {link.text}
          </Link>
        )}
      </div>
    </div>
  );
}
