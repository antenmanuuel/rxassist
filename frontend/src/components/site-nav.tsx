"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import { Suspense, useEffect, useRef, useState } from "react";

const pages = [
  { href: "/search", name: "Search" },
  { href: "/assistant", name: "Assistant" },
  { href: "/medications", name: "Medications" },
  { href: "/compare", name: "Compare" },
  { href: "/connect", name: "Connect" },
] as const;

/** Links in the top bar. Small screens show them behind a button. */
export function SiteNav() {
  const [open, setOpen] = useState(false);
  const button = useRef<HTMLButtonElement>(null);

  useEffect(() => {
    if (!open) return;
    const close = (event: KeyboardEvent) => {
      if (event.key !== "Escape") return;
      setOpen(false);
      button.current?.focus();
    };
    document.addEventListener("keydown", close);
    return () => document.removeEventListener("keydown", close);
  }, [open]);

  return (
    <nav aria-label="Main" className="ml-auto sm:ml-0">
      <button
        ref={button}
        type="button"
        aria-expanded={open}
        aria-controls="site-pages"
        onClick={() => setOpen(!open)}
        className="cursor-pointer rounded-full bg-soft px-5 py-2.5 font-semibold lg:hidden"
      >
        {open ? "Close" : "Menu"}
      </button>
      <ul
        id="site-pages"
        className={`${open ? "block" : "hidden"} absolute inset-x-0 top-full border-b border-line bg-page px-5 pt-2 pb-6 shadow-search sm:px-8 lg:static lg:flex lg:gap-8 lg:border-0 lg:p-0 lg:shadow-none`}
      >
        {/* The links show at once; which one is current can follow. */}
        <Suspense fallback={<Links onChoose={() => setOpen(false)} />}>
          <LinksWithCurrent onChoose={() => setOpen(false)} />
        </Suspense>
      </ul>
    </nav>
  );
}

function LinksWithCurrent({ onChoose }: { onChoose: () => void }) {
  return <Links onChoose={onChoose} pathname={usePathname()} />;
}

function Links({
  onChoose,
  pathname,
}: {
  onChoose: () => void;
  pathname?: string;
}) {
  return pages.map(({ href, name }) => (
    <li key={href}>
      <Link
        href={href}
        aria-current={pathname === href ? "page" : undefined}
        onClick={onChoose}
        className="block py-2.5 text-2xl font-extrabold tracking-[-0.02em] hover:text-accent aria-[current]:text-accent lg:py-0 lg:text-base lg:font-semibold lg:tracking-normal"
      >
        {name}
      </Link>
    </li>
  ));
}
