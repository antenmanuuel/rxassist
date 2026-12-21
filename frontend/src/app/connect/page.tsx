import type { Metadata } from "next";

import { ConnectSetup } from "@/components/connect-setup";
import { CopyBlock } from "@/components/copy-block";

export const metadata: Metadata = {
  title: "Connect an assistant",
  description: "Let Claude search and check drug labels through RxAssist.",
};

const tools = [
  ["Search medications", "Finds a stored medication and its labels"],
  [
    "Resolve a medication name",
    "Finds the ingredient behind a brand name, using the public RxNorm service",
  ],
  ["Search drug documentation", "Finds the passages closest to a question"],
  ["Get a drug label", "Lists a label’s products and sections"],
  ["Read a label section", "Reads the exact text of one section"],
  [
    "Compare drug labels",
    "Puts the same section of up to four labels together",
  ],
  ["Get label history", "Lists the versions stored here"],
  ["Verify a citation", "Checks that a quote is really in the label"],
  ["Get source metadata", "Shows where a label came from, and its dates"],
];

const questions = [
  "Use RxAssist to compare the contraindications of warfarin and lisinopril.",
  "Use RxAssist to check this claim: metformin can be taken with any amount of alcohol.",
  "Use RxAssist to find who should not take atorvastatin, and quote the label.",
];

export default function ConnectPage() {
  return (
    <main className="flex-1">
      <div className="mx-auto grid max-w-7xl items-end gap-x-16 gap-y-10 px-5 pt-12 pb-14 sm:px-8 sm:pt-20 sm:pb-20 lg:grid-cols-[1.1fr_1fr]">
        <div>
          <h1 className="text-5xl leading-[1] font-extrabold tracking-[-0.045em] text-balance sm:text-7xl">
            Let your assistant read the label
          </h1>
          <p className="mt-6 max-w-xl text-lg leading-relaxed text-muted sm:text-xl">
            Connect Claude to RxAssist. It can then search these drug labels,
            read them, and check its own quotes before it answers.
          </p>
        </div>
        <figure className="rounded-[2rem] bg-topic-dosing p-6 text-topic-ink sm:p-8">
          <blockquote className="font-source text-xl leading-relaxed sm:text-2xl">
            “Do not drink a lot of alcoholic drinks while taking metformin
            hydrochloride extended-release tablets.”
          </blockquote>
          <figcaption className="mt-5 font-semibold">
            Found in the metformin label, version 21. This is what the assistant
            gets back when it verifies a quote.
          </figcaption>
        </figure>
      </div>

      <section
        aria-labelledby="setup"
        className="mx-auto max-w-[96rem] sm:px-4"
      >
        <div className="bg-soft px-5 py-12 sm:rounded-[2.5rem] sm:px-10 sm:py-16 lg:px-16">
          <div className="mx-auto grid max-w-6xl gap-10 lg:grid-cols-[1fr_2.2fr]">
            <div>
              <h2
                id="setup"
                className="text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl"
              >
                Set it up
              </h2>
              <p className="mt-4 text-lg leading-relaxed text-muted">
                For a computer that already runs RxAssist. You don’t need an API
                key: your assistant writes the answer, on your own plan.
              </p>
            </div>
            <ConnectSetup />
          </div>
        </div>
      </section>

      <section
        aria-labelledby="questions"
        className="mx-auto max-w-7xl px-5 pt-20 sm:px-8 sm:pt-28"
      >
        <h2
          id="questions"
          className="text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl"
        >
          More to ask
        </h2>
        <div className="mt-8 grid gap-4">
          {questions.map((question, index) => (
            <CopyBlock
              key={question}
              text={question}
              label={`question ${index + 1}`}
              spoken
            />
          ))}
        </div>
      </section>

      <section
        aria-labelledby="tools"
        className="mx-auto max-w-7xl px-5 pt-20 sm:px-8 sm:pt-28"
      >
        <h2
          id="tools"
          className="text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl"
        >
          What it can do
        </h2>
        <p className="mt-4 max-w-2xl text-lg leading-relaxed text-muted">
          Nine tools that only read. None of them can change a label, run a
          command or open your files.
        </p>
        <dl className="mt-10 grid gap-x-12 gap-y-8 sm:grid-cols-2 lg:grid-cols-3">
          {tools.map(([name, purpose]) => (
            <div key={name}>
              <dt className="text-xl font-bold">{name}</dt>
              <dd className="mt-1 text-lg leading-relaxed text-muted">
                {purpose}
              </dd>
            </div>
          ))}
        </dl>
        <p className="mt-12 max-w-2xl text-lg leading-relaxed text-muted">
          Your question and the label text go to the assistant you use, so leave
          out personal health details. An assistant can still misread a label:
          check the section it names.
        </p>
      </section>
    </main>
  );
}
