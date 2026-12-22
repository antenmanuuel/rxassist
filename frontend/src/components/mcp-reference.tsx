import { groups, reference } from "@/lib/mcp";

import { ToolTrial } from "./tool-trial";

/** Every tool with a form to try it, grouped by what it is for. */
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
                    <div className="mt-6">
                      <ToolTrial tool={tool} />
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
