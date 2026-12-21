"use client";

import { useEffect, useRef, useState } from "react";

export type SectionLink = { id: string; number: string | null; title: string };

/** The list of sections, marking the one being read. */
export function SectionNav({ links }: { links: SectionLink[] }) {
  const [current, setCurrent] = useState(links[0]?.id);
  const menu = useRef<HTMLDetailsElement>(null);

  // The label arrives after the page opens, too late for the browser to find the section
  // that a link from the search results points to.
  useEffect(() => {
    document
      .getElementById(window.location.hash.slice(1))
      ?.scrollIntoView({ behavior: "instant" });
  }, []);

  useEffect(() => {
    // The current section is the last one that starts above the upper third.
    const update = () => {
      const limit = window.innerHeight / 3;
      const passed = links.filter(({ id }) => {
        const element = document.getElementById(id);
        return element && element.getBoundingClientRect().top <= limit;
      });
      setCurrent((passed.at(-1) ?? links[0])?.id);
    };
    update();
    window.addEventListener("scroll", update, { passive: true });
    return () => window.removeEventListener("scroll", update);
  }, [links]);

  const list = (
    <ul>
      {links.map(({ id, number, title }) => (
        <li key={id}>
          <a
            href={`#${id}`}
            aria-current={id === current ? "location" : undefined}
            onClick={() => menu.current?.removeAttribute("open")}
            className="grid grid-cols-[2rem_1fr] rounded-xl px-3 py-2 leading-snug text-muted hover:text-ink aria-[current]:bg-soft aria-[current]:font-semibold aria-[current]:text-ink"
          >
            <span className="tabular-nums">{number}</span>
            <span className="[overflow-wrap:anywhere]">{title}</span>
          </a>
        </li>
      ))}
    </ul>
  );

  return (
    <>
      <details
        ref={menu}
        className="sticky top-18 z-10 rounded-3xl bg-page shadow-search ring-1 ring-line lg:hidden"
      >
        <summary className="cursor-pointer px-5 py-3.5 font-semibold">
          All sections
        </summary>
        <nav
          aria-label="Label sections"
          className="max-h-[60dvh] overflow-y-auto px-2 pb-3"
        >
          {list}
        </nav>
      </details>
      <nav
        aria-label="Label sections"
        className="sticky top-24 hidden max-h-[calc(100dvh-7rem)] self-start overflow-y-auto lg:block"
      >
        {list}
      </nav>
    </>
  );
}
