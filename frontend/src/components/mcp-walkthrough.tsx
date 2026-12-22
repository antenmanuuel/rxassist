"use client";

import { useState } from "react";

import { callText, reference, resultText } from "@/lib/mcp";

import { JsonBlock, ToolOutput } from "./json-block";

/** Real calls to the server for three requests, step by step. */
export function McpWalkthrough() {
  const [chosen, setChosen] = useState(0);
  const scenario = reference.scenarios[chosen]!;
  return (
    <div>
      <div
        role="tablist"
        aria-label="Example requests"
        className="flex flex-wrap gap-2"
      >
        {reference.scenarios.map((item, index) => (
          <button
            key={item.title}
            type="button"
            role="tab"
            id={`scenario-${index}`}
            aria-selected={index === chosen}
            aria-controls="scenario-steps"
            onClick={() => setChosen(index)}
            className="cursor-pointer rounded-full bg-white px-5 py-2.5 font-semibold aria-selected:bg-accent aria-selected:text-on-accent"
          >
            {item.title}
          </button>
        ))}
      </div>
      <ol
        id="scenario-steps"
        role="tabpanel"
        aria-labelledby={`scenario-${chosen}`}
        className="relative mt-10 grid gap-8 before:absolute before:top-4 before:bottom-4 before:left-[1.1rem] before:w-0.5 before:bg-line"
      >
        <Step who="You ask" color="bg-tint">
          <p className="text-xl leading-relaxed font-medium sm:text-2xl">
            {scenario.ask}
          </p>
        </Step>
        {scenario.steps.map((step, index) => (
          <Step
            key={`${chosen}-${index}`}
            who={`The assistant calls ${step.tool}`}
            color="bg-accent text-on-accent"
          >
            <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
              <JsonBlock
                label="It sends"
                text={callText(step.tool, step.arguments)}
              />
              <ToolOutput text={step.text} data={resultText(step.result)} />
            </div>
          </Step>
        ))}
        <Step who="The assistant answers" color="bg-topic-dosing">
          <p className="max-w-2xl text-lg leading-relaxed text-muted">
            It writes the reply itself, from these results. What it writes
            depends on the assistant, so it isn’t shown here. Ask it to quote
            the label and verify the quote.
          </p>
        </Step>
      </ol>
    </div>
  );
}

function Step({
  who,
  color,
  children,
}: {
  who: string;
  color: string;
  children: React.ReactNode;
}) {
  return (
    <li className="relative grid gap-3 pl-14">
      <span
        aria-hidden
        className={`absolute top-0.5 left-0 size-9 rounded-full ring-4 ring-soft ${color}`}
      />
      <h3 className="text-lg font-bold [overflow-wrap:anywhere]">{who}</h3>
      {children}
    </li>
  );
}
