"use client";

import { useState } from "react";

import {
  claudeCodeCommand,
  claudeDesktopConfig,
  EXAMPLE_FOLDER,
} from "@/lib/connect";

import { CopyBlock } from "./copy-block";

const assistants = ["Claude Code", "Claude Desktop"] as const;

export function ConnectSetup() {
  const [assistant, setAssistant] =
    useState<(typeof assistants)[number]>("Claude Code");
  const [folder, setFolder] = useState("");
  const path = folder.trim() || EXAMPLE_FOLDER;

  return (
    <ol className="grid gap-10">
      <Step number={1} title="Start RxAssist">
        <p>
          The assistant uses the database and search on this computer. In the
          RxAssist folder, run:
        </p>
        <CopyBlock text="docker compose up -d --wait" label="start command" />
      </Step>

      <Step number={2} title="Connect your assistant">
        <fieldset>
          <legend className="sr-only">Your assistant</legend>
          <div className="inline-flex rounded-full bg-white p-1">
            {assistants.map((name) => (
              <label
                key={name}
                className="cursor-pointer rounded-full px-4 py-2 font-semibold has-checked:bg-accent has-checked:text-on-accent has-focus-visible:outline-2 has-focus-visible:outline-offset-2 has-focus-visible:outline-accent sm:px-5"
              >
                <input
                  type="radio"
                  name="assistant"
                  className="sr-only"
                  checked={assistant === name}
                  onChange={() => setAssistant(name)}
                />
                {name}
              </label>
            ))}
          </div>
        </fieldset>
        <label className="block">
          <span className="font-semibold text-ink">
            Where is the RxAssist folder?
          </span>
          <input
            value={folder}
            onChange={(event) => setFolder(event.target.value)}
            placeholder={EXAMPLE_FOLDER}
            spellCheck={false}
            autoCapitalize="none"
            autoComplete="off"
            className="mt-2 block w-full rounded-2xl border border-field-line bg-field px-4 py-3 text-ink placeholder:text-muted"
          />
        </label>
        {assistant === "Claude Code" ? (
          <>
            <p>Run this in a terminal:</p>
            <CopyBlock text={claudeCodeCommand(path)} label="command" />
          </>
        ) : (
          <>
            <p>
              Open Settings, then Developer, then Edit Config. Add this to{" "}
              <span className="font-semibold text-ink">
                claude_desktop_config.json
              </span>
              , next to any servers already there. Then quit Claude Desktop and
              open it again.
            </p>
            <CopyBlock text={claudeDesktopConfig(path)} label="configuration" />
            <p>
              If it can’t find uv, replace “uv” with the full path that{" "}
              <code className="font-mono text-[0.95em] text-ink">which uv</code>{" "}
              prints in a terminal.
            </p>
          </>
        )}
      </Step>

      <Step number={3} title="Ask something">
        <p>Mention RxAssist, so that the assistant knows where to look.</p>
        <CopyBlock
          text="Use RxAssist: what does the metformin label say about alcohol? Quote it and verify the quote."
          label="question"
          spoken
        />
      </Step>
    </ol>
  );
}

function Step({
  number,
  title,
  children,
}: {
  number: number;
  title: string;
  children: React.ReactNode;
}) {
  return (
    <li className="grid gap-4 md:grid-cols-[3.5rem_minmax(0,1fr)]">
      <span
        aria-hidden
        className="flex size-11 items-center justify-center rounded-full bg-accent text-xl font-extrabold text-on-accent"
      >
        {number}
      </span>
      <div className="grid gap-4 text-lg leading-relaxed text-muted">
        <h3 className="text-2xl font-extrabold tracking-[-0.025em] text-ink sm:text-3xl">
          {title}
        </h3>
        {children}
      </div>
    </li>
  );
}
