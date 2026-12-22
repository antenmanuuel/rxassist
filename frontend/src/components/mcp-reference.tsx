import { callText, groups, reference, resultText } from "@/lib/mcp";

import { JsonBlock, ToolOutput } from "./json-block";

/** Every tool with its inputs and a real call, grouped by what it is for. */
export function ToolReference() {
  return (
    <div className="grid gap-14">
      {groups.map((group) => (
        <section key={group.id} aria-labelledby={`group-${group.id}`}>
          <div className="flex flex-wrap items-baseline gap-x-4 gap-y-1">
            <h3
              id={`group-${group.id}`}
              className={`rounded-full px-4 py-1.5 text-xl font-extrabold text-topic-ink ${group.color}`}
            >
              {group.name}
            </h3>
            <p className="text-lg text-muted">{group.about}</p>
          </div>
          <ul className="mt-5 divide-y divide-line border-y border-line">
            {reference.tools
              .filter((tool) => tool.group === group.id)
              .map((tool) => (
                <li key={tool.name}>
                  <details className="group py-5">
                    <summary className="flex cursor-pointer list-none items-start justify-between gap-6 [&::-webkit-details-marker]:hidden">
                      <span className="min-w-0">
                        <code className="block font-mono text-lg font-semibold [overflow-wrap:anywhere] text-ink">
                          {tool.name}
                        </code>
                        <span className="mt-1 block text-lg text-muted">
                          {tool.summary}
                          {tool.outside &&
                            ". Sends the name to the public RxNorm service"}
                        </span>
                      </span>
                      <span
                        aria-hidden
                        className="grid size-10 shrink-0 place-items-center rounded-full bg-soft text-2xl leading-none font-semibold transition-transform group-open:rotate-45"
                      >
                        +
                      </span>
                    </summary>
                    <div className="mt-6 grid gap-6">
                      <table className="w-full max-w-3xl text-left text-lg">
                        <caption className="sr-only">
                          Inputs of {tool.name}
                        </caption>
                        <thead className="text-sm text-muted">
                          <tr>
                            <th className="pr-6 pb-2 font-semibold">Input</th>
                            <th className="pb-2 font-semibold">What it is</th>
                          </tr>
                        </thead>
                        <tbody>
                          {tool.inputs.map((input) => (
                            <tr
                              key={input.name}
                              className="border-t border-line align-top"
                            >
                              <td className="py-2 pr-6">
                                <code className="font-mono">{input.name}</code>
                                {!input.required && (
                                  <span className="block text-sm text-muted">
                                    optional
                                  </span>
                                )}
                              </td>
                              <td className="py-2">{input.about || "—"}</td>
                            </tr>
                          ))}
                        </tbody>
                      </table>
                      <div className="grid gap-4 xl:grid-cols-[minmax(0,2fr)_minmax(0,3fr)]">
                        <JsonBlock
                          label="Example call"
                          text={callText(tool.name, tool.example.arguments)}
                        />
                        <ToolOutput
                          text={tool.example.text}
                          data={resultText(tool.example.result)}
                        />
                      </div>
                    </div>
                  </details>
                </li>
              ))}
          </ul>
        </section>
      ))}
    </div>
  );
}
