"use client";

import { useId, useState } from "react";

import type { components } from "@/lib/api/schema";
import {
  callText,
  type Input,
  readableProblem,
  resultText,
  type Tool,
  toArguments,
  toValues,
} from "@/lib/mcp";

import { JsonBlock, ToolOutput } from "./json-block";

type Reply = components["schemas"]["ToolReply"];
type State =
  | { step: "recorded" }
  | { step: "running" }
  | { step: "offline" }
  | { step: "done"; reply: Reply };

const field =
  "w-full rounded-2xl border border-line bg-white px-4 py-3 text-ink disabled:bg-soft disabled:text-muted focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-accent";

/** One tool with its recorded example, which can be changed and run. */
export function ToolTrial({ tool }: { tool: Tool }) {
  const inputs: Input[] = tool.inputs;
  const [values, setValues] = useState(() =>
    toValues(inputs, tool.example.arguments),
  );
  const [state, setState] = useState<State>({ step: "recorded" });
  const args = toArguments(inputs, values);
  const running = state.step === "running";

  async function run() {
    setState({ step: "running" });
    try {
      const response = await fetch("/api/tools", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ name: tool.name, arguments: args }),
      });
      if (!response.ok) throw new Error(`Status ${response.status}`);
      setState({ step: "done", reply: (await response.json()) as Reply });
    } catch {
      setState({ step: "offline" });
    }
  }

  return (
    <div className="grid gap-8 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
      <form
        className="grid min-w-0 content-start gap-5"
        onSubmit={(event) => {
          event.preventDefault();
          void run();
        }}
      >
        {inputs.map((input) => (
          <Field
            key={input.name}
            input={input}
            value={values[input.name]!}
            // The result must belong to the call that is shown.
            disabled={tool.outside || running}
            onChange={(value) => {
              setValues({ ...values, [input.name]: value });
              setState({ step: "recorded" });
            }}
          />
        ))}
        {tool.outside ? (
          <p className="text-muted">
            This one runs only in your own assistant, because it sends the name
            to another service.
          </p>
        ) : (
          <button
            type="submit"
            disabled={running}
            className="cursor-pointer justify-self-start rounded-full bg-accent px-6 py-3 font-semibold text-on-accent active:scale-[0.98] disabled:cursor-default disabled:opacity-70"
          >
            {running ? "Running…" : "Run it"}
          </button>
        )}
      </form>
      <div className="grid min-w-0 content-start gap-6">
        <JsonBlock
          label="What an assistant sends"
          text={callText(tool.name, args)}
        />
        <div role="status" className="min-w-0">
          <Outcome tool={tool} state={state} />
        </div>
      </div>
    </div>
  );
}

function Outcome({ tool, state }: { tool: Tool; state: State }) {
  if (state.step === "running") {
    return <p className="text-lg text-muted">Running {tool.name}…</p>;
  }
  if (state.step === "offline") {
    return (
      <p className="text-lg">
        The tool could not be reached. Check that the RxAssist API is running,
        then try again.
      </p>
    );
  }
  if (state.step === "recorded") {
    return (
      <ToolOutput
        text={tool.example.text}
        data={resultText(tool.example.result)}
      />
    );
  }
  const { is_error, text, data } = state.reply;
  if (is_error) {
    return (
      <div className="rounded-2xl bg-topic-avoid p-5 text-topic-ink">
        <p className="font-bold">The tool did not run</p>
        <p className="mt-1 [overflow-wrap:anywhere] whitespace-pre-wrap">
          {readableProblem(text)}
        </p>
      </div>
    );
  }
  return <ToolOutput live text={text} data={resultText(data)} />;
}

function Field({
  input,
  value,
  disabled,
  onChange,
}: {
  input: Input;
  value: string | boolean;
  disabled: boolean;
  onChange: (value: string | boolean) => void;
}) {
  const id = useId();
  const common = {
    id,
    disabled,
    required: input.required,
    "aria-describedby": `${id}-about`,
  };
  const label = (
    <label htmlFor={id} className="font-mono font-semibold">
      {input.name}
    </label>
  );
  const about = (
    <p id={`${id}-about`} className="text-muted">
      {input.about}
      {!input.required && " (optional)"}
    </p>
  );
  if (typeof value === "boolean") {
    return (
      <div className="grid grid-cols-[auto_minmax(0,1fr)] items-start gap-x-3">
        <input
          {...common}
          required={false}
          type="checkbox"
          checked={value}
          onChange={(event) => onChange(event.target.checked)}
          className="mt-1 size-5 accent-accent"
        />
        <div>
          {label}
          {about}
        </div>
      </div>
    );
  }
  const text = {
    ...common,
    value,
    onChange: (event: { target: { value: string } }) =>
      onChange(event.target.value),
  };
  return (
    <div className="grid gap-1.5">
      {label}
      {about}
      {input.choices ? (
        <select {...text} className={field}>
          {!input.required && <option value="">Default</option>}
          {input.choices.map((choice) => (
            <option key={choice} value={choice}>
              {choice.replaceAll("_", " ")}
            </option>
          ))}
        </select>
      ) : input.type === "array" || (input.longest ?? 0) > 300 ? (
        <textarea
          {...text}
          rows={3}
          maxLength={input.longest}
          className={field}
        />
      ) : (
        <input
          {...text}
          type={input.type === "integer" ? "number" : "text"}
          min={input.minimum}
          max={input.maximum}
          maxLength={input.longest}
          pattern={input.pattern}
          autoComplete="off"
          className={field}
        />
      )}
    </div>
  );
}
