import type { Metadata } from "next";

import { ConnectSetup } from "@/components/connect-setup";
import { CopyBlock } from "@/components/copy-block";
import { ToolReference } from "@/components/mcp-reference";
import { McpWalkthrough } from "@/components/mcp-walkthrough";
import { reference } from "@/lib/mcp";

export const metadata: Metadata = {
  title: "Connect an assistant",
  description: "Let Claude search and check drug labels through RxAssist.",
};

const questions = [
  "Use RxAssist: what is sold without a prescription for heartburn, and who should be careful with it?",
  "Use RxAssist to compare the contraindications of warfarin and lisinopril.",
  "Use RxAssist to check this claim: metformin can be taken with any amount of alcohol.",
  "Use RxAssist to find who should not take atorvastatin, and quote the label.",
];

const commands = [
  ["claude mcp list", "Shows every server, and whether it connected."],
  ["claude mcp get rxassist", "Shows how RxAssist is set up."],
  ["claude mcp remove rxassist -s user", "Removes RxAssist from Claude Code."],
  [
    "/mcp",
    "Inside Claude Code: see the tools, reconnect, or turn RxAssist off for a project.",
  ],
  [
    "npx @modelcontextprotocol/inspector uv run --directory /path/to/rxassist rxassist-mcp",
    "Opens a page where you can call each tool yourself, without an assistant.",
  ],
];

const labelAddress = "rxassist://labels/6d6ee6f8-9650-ff4f-e053-2991aa0acf19";

export default function ConnectPage() {
  return (
    <main className="flex-1 pb-24">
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

      <Section id="walkthrough" title="See it work" soft>
        <p className="mt-4 mb-10 max-w-2xl text-lg leading-relaxed text-muted">
          What happens behind three requests. These calls and results are real,
          recorded from this server and shortened to fit. Each result is
          readable text, with the same data as JSON for programs.
        </p>
        <McpWalkthrough />
      </Section>

      <Section id="tools" title="All 11 tools">
        <p className="mt-4 mb-10 max-w-2xl text-lg leading-relaxed text-muted">
          The assistant picks them for you. They only read: none can change a
          label, run a command or open your files. Open one to see a recorded
          call, then change it and run it yourself. You don’t need an assistant
          for that, and what you type isn’t saved.
        </p>
        <ToolReference />
      </Section>

      <Section id="prompts" title="Ready-made tasks">
        <p className="mt-4 mb-8 max-w-2xl text-lg leading-relaxed text-muted">
          In Claude Code, type <Code>/</Code> to see them, or paste one of
          these. Words after the name fill in the task.
        </p>
        <ul className="grid gap-6 lg:grid-cols-2">
          {reference.prompts.map((prompt) => (
            <li key={prompt.name} className="grid min-w-0 gap-3">
              <p className="text-lg">
                <span className="font-bold">{prompt.title}.</span>{" "}
                <span className="text-muted">
                  {prompt.about} Asks for {prompt.arguments.join(", ")}.
                </span>
              </p>
              <CopyBlock text={prompt.command} label={prompt.title} />
            </li>
          ))}
        </ul>
      </Section>

      <Section id="resources" title="Attach a label to a chat">
        <p className="mt-4 mb-8 max-w-2xl text-lg leading-relaxed text-muted">
          Resources are documents the assistant can read without searching. In
          Claude Code, type <Code>@</Code> and pick one, or write the address
          after <Code>@rxassist:</Code>.
        </p>
        <dl className="grid max-w-4xl gap-x-10 gap-y-4 text-lg sm:grid-cols-[auto_minmax(0,1fr)]">
          {reference.resources.map((resource) => (
            <div key={resource.address} className="contents">
              <dt className="font-bold">{resource.title}</dt>
              <dd className="mb-2 font-mono text-base [overflow-wrap:anywhere] text-muted sm:mb-0">
                {resource.address}
              </dd>
            </div>
          ))}
        </dl>
        <div className="mt-8 max-w-4xl">
          <CopyBlock
            text={`Summarize the warnings in @rxassist:${labelAddress}`}
            label="example with a label"
            spoken
          />
        </div>
      </Section>

      <Section id="commands" title="Useful commands">
        <ul className="mt-8 grid gap-6">
          {commands.map(([command, about]) => (
            <li key={command} className="grid min-w-0 gap-2">
              <p className="text-lg text-muted">{about}</p>
              <CopyBlock text={command!} label={about!} />
            </li>
          ))}
        </ul>
        <p className="mt-12 max-w-2xl text-lg leading-relaxed text-muted">
          Your question and the label text go to the assistant you use, so leave
          out personal health details. The same is true of a ZIP code, if you
          give one to find stores. An assistant can still misread a label: check
          the section it names.
        </p>
      </Section>
    </main>
  );
}

function Section({
  id,
  title,
  soft = false,
  children,
}: {
  id: string;
  title: string;
  soft?: boolean;
  children: React.ReactNode;
}) {
  const heading = (
    <h2
      id={id}
      className="text-4xl font-extrabold tracking-[-0.035em] sm:text-5xl"
    >
      {title}
    </h2>
  );
  if (soft) {
    return (
      <section
        aria-labelledby={id}
        className="mx-auto mt-20 max-w-[96rem] sm:mt-28 sm:px-4"
      >
        <div className="bg-soft px-5 py-12 sm:rounded-[2.5rem] sm:px-10 sm:py-16 lg:px-16">
          <div className="mx-auto max-w-6xl">
            {heading}
            {children}
          </div>
        </div>
      </section>
    );
  }
  return (
    <section
      aria-labelledby={id}
      className="mx-auto max-w-7xl px-5 pt-20 sm:px-8 sm:pt-28"
    >
      {heading}
      {children}
    </section>
  );
}

function Code({ children }: { children: React.ReactNode }) {
  return (
    <code className="rounded-md bg-soft px-1.5 py-0.5 font-mono text-[0.95em] text-ink">
      {children}
    </code>
  );
}
